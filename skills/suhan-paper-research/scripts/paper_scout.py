#!/usr/bin/env python3
"""四源论文检索与两级分类。仅使用 Python 3.9+ 标准库。

--taxonomy 文件格式（每类 2–4 个方向，最多 5 类）：
{"categories": [{"name": "生态学", "subtopics": [
  {"name": "种群", "keywords": ["population", "种群"]},
  {"name": "生态系统", "keywords": ["ecosystem", "生态系统"]}]}]}
--offline-input 接受统一字段的论文列表，也可重新读取本工具的 papers JSON。
"""

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import html
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import time
import unicodedata
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit, unquote
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ET


API = {
    "arxiv": "https://export.arxiv.org/api/query",
    "openalex": "https://api.openalex.org/works",
    "s2": "https://api.semanticscholar.org/graph/v1/paper/search",
    "crossref": "https://api.crossref.org/works",
}
MISSING = "未查到（待 GPT-6.3-Astra 深度核验）"
CONTRIBUTION_NOTE = "摘要初提，深度核验时以原文 Introduction 为准"


def clean(value):
    return " ".join(value.split()) if isinstance(value, str) else ""


def plain(value):
    """去掉来源的 JATS/HTML 标记，保留摘要正文。"""
    return clean(html.unescape(re.sub(r"</?[\w:.-]+(?:\s[^<>]*)?\s*/?>", " ", value or "")))


def strings(value):
    if isinstance(value, str):
        value = [value]
    return [clean(x) for x in value or [] if clean(x)]


def number(value):
    if isinstance(value, (str, int)) and str(value).isascii() and str(value).isdigit():
        return int(value)
    return None


def restore_abstract(index):
    positions = sorted((pos, word) for word, indices in (index or {}).items()
                       for pos in indices if isinstance(pos, int) and pos >= 0)
    return " ".join(word for _, word in positions) or None


def fetch(url, params):
    request = Request(url + "?" + urlencode(params), headers={
        "User-Agent": "PaperResearchScout/1.0 (scholarly metadata research tool)",
        "Accept": "application/atom+xml" if url == API["arxiv"] else "application/json",
    })
    for attempt in range(3):
        try:
            with urlopen(request, timeout=15) as response:
                return response.read()
        except HTTPError as exc:
            if exc.fp is not None:
                exc.close()
            if attempt == 2 or not (exc.code == 429 or 500 <= exc.code < 600):
                raise
            time.sleep(2 ** attempt)


def arxiv_rows(payload):
    ns = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
    root = ET.fromstring(payload)
    if root.tag != "{http://www.w3.org/2005/Atom}feed":
        raise ValueError("无效的 Atom feed")
    for entry in root.findall("a:entry", ns):
        def field(path):
            return clean(entry.findtext(path, "", ns))

        if field("a:id").startswith("https://arxiv.org/api/errors") or field("a:title") == "Error":
            raise ValueError(field("a:summary"))
        links = entry.findall("a:link", ns)
        yield dict(title=field("a:title"), authors=[clean(e.text) for e in entry.findall("a:author/a:name", ns)],
                   year=field("a:published")[:4], abstract=field("a:summary"),
                   venue=field("x:journal_ref") or "arXiv", doi=field("x:doi"),
                   arxiv_id=field("a:id"), paper_url=field("a:id"),
                   pdf_url=next((e.get("href") for e in links if e.get("title") == "pdf"
                                 or e.get("type") == "application/pdf"), None),
                   metadata=[field("x:comment")] + [e.get("href") for e in links])


def openalex_row(item):
    location = item.get("primary_location") or {}
    oa_url = (item.get("open_access") or {}).get("oa_url")
    locations = [location, item.get("best_oa_location") or {}] + (item.get("locations") or [])
    pdf = next((loc["pdf_url"] for loc in locations if loc and loc.get("pdf_url")), None)
    if not pdf and oa_url and re.search(r"(?:\.pdf(?:$|[?#])|/pdf/)", oa_url, re.I):
        pdf = oa_url
    return dict(title=item.get("title") or item.get("display_name"),
                authors=[(a.get("author") or {}).get("display_name") for a in item.get("authorships") or []],
                year=item.get("publication_year"), venue=(location.get("source") or {}).get("display_name"),
                citations=item.get("cited_by_count"), doi=item.get("doi"),
                abstract=restore_abstract(item.get("abstract_inverted_index")),
                paper_url=location.get("landing_page_url") or oa_url or item.get("id"), pdf_url=pdf,
                oa_url=oa_url, metadata=[loc.get("landing_page_url") for loc in locations if loc])


def s2_row(item):
    ids = item.get("externalIds") or {}
    return dict(title=item.get("title"), authors=[a.get("name") for a in item.get("authors") or []],
                year=item.get("year"), venue=item.get("venue"), abstract=item.get("abstract"),
                citations=item.get("citationCount"), arxiv_id=ids.get("ArXiv"), doi=ids.get("DOI"),
                paper_url=item.get("url"), pdf_url=(item.get("openAccessPdf") or {}).get("url"))


def crossref_row(item):
    year = None
    for key in ("published", "published-print", "published-online", "issued"):
        dates = (item.get(key) or {}).get("date-parts") or [[]]
        if dates[0]:
            year = dates[0][0]
            break
    links = item.get("link") or []
    return dict(title=plain(next(iter(item.get("title") or []), "")),
                authors=[a.get("name") or clean((a.get("given") or "") + " " + (a.get("family") or ""))
                         for a in item.get("author") or []], year=year,
                venue=next(iter(item.get("container-title") or []), None),
                abstract=plain(item.get("abstract")), citations=item.get("is-referenced-by-count"),
                doi=item.get("DOI"), paper_url=item.get("URL"),
                pdf_url=next((link.get("URL") for link in links if link.get("content-type") == "application/pdf"), None),
                metadata=[item.get("abstract"), item.get("relation")] + [link.get("URL") for link in links])


def search_page(source, query, since, offset, size):
    if source == "arxiv":
        terms = ' AND '.join('all:"' + term.replace('"', '') + '"' for term in query.split())
        params = {"search_query": f"({terms}) AND submittedDate:[{since:04d}01010000 TO 999912312359]",
                  "start": offset, "max_results": size}
        return list(arxiv_rows(fetch(API[source], params)))
    if source == "openalex":
        params = {"search": query, "filter": f"from_publication_date:{since:04d}-01-01",
                  "per_page": size, "page": 1 + offset // size}
        items = json.loads(fetch(API[source], params))["results"]
        if not isinstance(items, list):
            raise ValueError("openalex results is not a list")
        return [openalex_row(item) for item in items]
    if source == "s2":
        params = {"query": query, "year": f"{since}-", "limit": size, "offset": offset,
                  "fields": "title,authors,year,venue,citationCount,externalIds,abstract,url,openAccessPdf"}
        items = json.loads(fetch(API[source], params))["data"]
        if not isinstance(items, list):
            raise ValueError("s2 data is not a list")
        return [s2_row(item) for item in items]
    params = {"query.bibliographic": query, "filter": f"from-pub-date:{since:04d}-01-01",
              "offset": offset, "rows": size}
    items = json.loads(fetch(API[source], params))["message"]["items"]
    if not isinstance(items, list):
        raise ValueError("crossref items is not a list")
    return [crossref_row(item) for item in items]


def search(sources, query, since, top, warnings):
    rows = []
    received_page = False
    for source in sources:
        # Fetch a pool larger than K to allow cross-source fusion and reranking.
        target = max(20, top * 2)
        size = min(100, target)
        try:
            for offset in range(0, target, size):
                page = search_page(source, query, since, offset, size)
                received_page = True
                rows.extend(dict(item, sources=[source]) for item in page[:target - offset])
                if len(page) < size:
                    break
        except Exception as exc:
            # Isolate transport, XML/JSON and provider schema errors at the source boundary.
            warnings.append(f"{source}: {type(exc).__name__}: {exc}")
    return rows if received_page else None


def normalized(text):
    return " ".join(re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text or "").casefold()))


def web_url(value):
    value = clean(value)
    if not value or re.search(r'[\s<>"\\]', value):
        return None
    try:
        parts = urlsplit(value)
        if parts.scheme.lower() in ("https", "http") and parts.hostname and not parts.username:
            return value
    except ValueError:
        pass
    return None


def doi_id(value):
    value = re.sub(r"^(?:https?://(?:dx\.)?doi\.org/|doi:\s*)", "", clean(value), flags=re.I)
    return value.lower() if re.fullmatch(r"10\.\d{4,9}/[^\s<>\"\\]+", value, re.I) else None


def arxiv_id(value):
    match = re.fullmatch(r"(?:https?://(?:www\.|export\.)?arxiv\.org/(?:abs|pdf)/|arxiv:\s*)?"
                         r"(\d{4}\.\d{4,5}|[a-z][a-z.\-]+/\d{7})(?:v\d+)?(?:\.pdf)?",
                         clean(value), re.I)
    return match.group(1).lower() if match else None


URL = re.compile(r"""(?<![\w./@=-])(?:https?://[^\s<>"'`，。；、（）]+|(?:www\.)?(?:github\.com|gitlab\.com|huggingface\.co|kaggle\.com)/[^\s<>"'`，。；、（）]+)""", re.I)
DATA_HOSTS = {"image-net.org", "cocodataset.org", "openneuro.org", "physionet.org",
              "archive.ics.uci.edu", "data.mendeley.com", "data.dryad.org"}
DATA_NAMES = re.compile(r"(?<!\w)(?:ImageNet(?:-\d+[kK]?)?|MS[- ]COCO|COCO|CIFAR-\d+|"
                        r"MNIST|Cityscapes|KITTI|LibriSpeech|SQuAD|Open Images|"
                        r"nuScenes|ModelNet\d*|MIMIC-I[IV]+|UK Biobank)(?!\w)", re.I)
NAMED_DATA = re.compile(r"\b([A-Z][\w-]*(?: [A-Z][\w-]*){0,3})\s+(?i:dataset|corpus)\b")
DATA_LABEL = re.compile(r"\b(?:data(?:sets?)?|benchmarks?)\s*[:：]\s*[<(\[]?\s*$", re.I)
CURRENT_CLAIM = re.compile(r"\bwe (?:\w+ly )?(?:propos\w*|introduc\w*|present\w*|develop\w*|"
                           r"demonstrat\w*|are the first)\b|\bour contributions?\b|我们(?:提出|引入)", re.I)
CONTRIBUTION = re.compile(r"\b(?:first|specifically)\b|首次|具体而言", re.I)
PRIOR_WORK = re.compile(r"\b(?:(?:prior|previous|earlier) (?:works?|studies|methods?)|existing methods?)\b", re.I)


def links_and_names(evidence):
    repos, datasets, names = set(), set(), set()
    for text in evidence:
        text = html.unescape(text)
        for match in URL.finditer(text):
            url = match.group().rstrip(".,;:!?)]}。，；")
            if "://" not in url:
                url = "https://" + url
            if not web_url(url):
                continue
            parts = urlsplit(url)
            host = parts.hostname.lower().removeprefix("www.")
            path = parts.path.strip("/")
            prefix = text[max(0, match.start() - 60):match.start()]
            labeled_data = bool(DATA_LABEL.search(text, 0, match.start())) or bool(
                re.search(r"\b(?:dataset|benchmark|corpus)\b[^.!?\n]{0,45}$", prefix, re.I)
            )
            if labeled_data:
                datasets.add(url)
            if host in ("github.com", "gitlab.com"):
                if labeled_data:
                    continue
                path = path.split("/-/")[0] if host == "gitlab.com" else "/".join(path.split("/")[:2])
                path = path.removesuffix(".git")
                if re.fullmatch(r"[\w.-]+(?:/[\w.-]+)+", path) and path.split("/")[0].lower() not in {
                        "topics", "orgs", "users", "features", "collections", "settings", "marketplace",
                        "search", "explore", "groups"}:
                    repos.add(f"https://{host}/{path}")
            elif host in ("huggingface.co", "kaggle.com"):
                pieces = path.split("/")
                if pieces[0] != "datasets" or len(pieces) < (2 if host == "huggingface.co" else 3):
                    continue
                root = pieces[:3]
                if host == "huggingface.co" and len(root) == 3 and root[2] in {"tree", "blob", "resolve", "viewer"}:
                    root.pop()
                if all(re.fullmatch(r"[\w.%~-]+", piece) for piece in root):
                    datasets.add(f"https://{host}/" + "/".join(root))
                    names.add(unquote(root[-1]))
            elif host in DATA_HOSTS:
                datasets.add(url)
        prose = URL.sub(" ", text)
        names.update(m.group() for m in DATA_NAMES.finditer(prose))
        for m in NAMED_DATA.finditer(prose):
            name = re.sub(r"^(?:The|Our|This|A|An)\s+", "", m.group(1))
            if name.casefold() not in {"the", "our", "this", "a", "an", "new", "each"}:
                names.add(name)
    return sorted(repos), sorted(datasets), sorted(names)


def contributions(abstract):
    # Only split at sentence boundaries; preserve "et al.", "e.g.", "i.e.", and URLs.
    sentences = re.split(r"(?<!\bet al\.)(?<!\bfig\.)(?<!\beq\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<=[.!?])\s+|(?<=[。！？])", abstract or "", flags=re.I)
    return [s.strip() for s in sentences if CURRENT_CLAIM.search(s)
            or (CONTRIBUTION.search(s) and not PRIOR_WORK.search(s) and not re.search(r"\bet al\.", s, re.I))]


def metadata_text(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for child in value.values() if isinstance(value, dict) else value:
            yield from metadata_text(child)


def prepare(row):
    title = clean(row.get("title"))
    abstract = clean(row.get("abstract")) or None
    paper_url = web_url(row.get("paper_url")) or web_url(row.get("url"))
    pdf = web_url(row.get("pdf_url"))
    metadata = list(metadata_text(row.get("metadata")))
    doi = doi_id(row.get("doi")) or (doi_id(paper_url) if paper_url and
          re.match(r"https?://(?:dx\.)?doi\.org/", paper_url, re.I) else None)
    doi_arxiv = doi.removeprefix("10.48550/arxiv.") if doi and doi.startswith("10.48550/arxiv.") else None
    aid = next((aid for value in [row.get("arxiv_id"), doi_arxiv, paper_url, pdf] + metadata
                if (aid := arxiv_id(value))), None)
    evidence = [title, abstract or "", paper_url or ""] + metadata
    evidence.extend(strings(row.get("github_urls")))
    evidence.extend("Dataset: " + url for url in strings(row.get("dataset_urls")))
    repos, data_urls, names = links_and_names(evidence)
    return dict(title=title, authors=strings(row.get("authors")), year=number(row.get("year")),
                id=clean(row.get("id")), paper_id=clean(row.get("paper_id")),
                venue=clean(row.get("venue")) or None, citations=number(row.get("citations")),
                doi=doi, arxiv_id=aid, abstract=abstract, paper_url=paper_url, pdf_url=pdf,
                oa_url=web_url(row.get("oa_url")), github_urls=repos, dataset_urls=data_urls,
                datasets=sorted(set(names + strings(row.get("datasets")))),
                sources=strings(row.get("sources") or row.get("source")))


def formal_venue(venue):
    return bool(venue and venue.strip()) and not re.search(
        r"arxiv|preprint|corr|under[\s-]+review|rolling[\s-]+review|submitted|biorxiv|medrxiv|在审|审稿中|投稿中|预印本",
        venue,
        re.I,
    )


def merge_group(rows):
    def longest(field):
        return max((r[field] for r in rows if r[field]), key=len, default=None)

    def union(field):
        return sorted({value for r in rows for value in r[field]})

    # Prefer the publication year/identifier of a formal edition to its preprint.
    ordered = sorted(rows, key=lambda r: formal_venue(r["venue"]), reverse=True)
    paper = {k: next((r[k] for r in ordered if r[k]), None)
             for k in ("venue", "year", "doi", "arxiv_id", "pdf_url", "oa_url")}
    authors = max((r["authors"] for r in rows), key=lambda names: (len(names), sum(map(len, names))))
    paper.update(title=ordered[0]["title"], authors=authors, abstract=longest("abstract"))
    # 离线重读时只保留所选版本原有的编号，不用排名猜测或替换编号。
    for key in ("id", "paper_id"):
        if ordered[0].get(key):
            paper[key] = ordered[0][key]
    for k in ("sources", "github_urls", "dataset_urls", "datasets"):
        paper[k] = union(k)
    # Older exports or another source can also list a labeled dataset as code.
    dataset_repos, _, _ = links_and_names(paper["dataset_urls"])
    paper["github_urls"] = sorted(set(paper["github_urls"]).difference(dataset_repos))
    paper["citations"] = max((r["citations"] for r in rows if r["citations"] is not None), default=None)
    paper["citations_known"] = paper["citations"] is not None
    urls = [r["paper_url"] for r in ordered if r["paper_url"]]
    if paper["doi"]:
        paper["paper_url"] = "https://doi.org/" + paper["doi"]
    else:
        publisher = next((r["paper_url"] for r in ordered if formal_venue(r["venue"]) and r["paper_url"]
                          and urlsplit(r["paper_url"]).hostname not in
                          {"openalex.org", "semanticscholar.org", "www.semanticscholar.org"}
                          and not arxiv_id(r["paper_url"])), None)
        preprint = "https://arxiv.org/abs/" + paper["arxiv_id"] if paper["arxiv_id"] else None
        paper["paper_url"] = publisher or preprint or next(iter(urls), None)
    paper["extracted_contributions"] = contributions(paper["abstract"])
    paper["reproducibility_hint"] = "有开源代码链接" if paper["github_urls"] else "未在摘要发现开源链接"
    return paper


def merge_papers(rows):
    rows = [prepare(row) for row in rows if clean(row.get("title"))]
    # Resolve strong aliases first so a title-only bridge cannot hide an ID conflict.
    parent = list(range(len(rows)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    seen = {}
    titles = defaultdict(list)
    for i, row in enumerate(rows):
        for field in ("doi", "arxiv_id"):
            value = row[field]
            if value:
                previous = seen.setdefault((field, value), i)
                parent[root(previous)] = root(i)
        title = normalized(row["title"])
        if title:
            titles[title].append(i)

    identifiers = defaultdict(set)
    for (field, value), index in seen.items():
        identifiers[root(index)].add((field, value))
    for indices in titles.values():
        roots = {root(i) for i in indices}
        if len(roots) < 2:
            continue
        known = set().union(*(identifiers[r] for r in roots))
        if len(known) != len({field for field, value in known}):
            continue  # Ambiguous title: keep the independently identified groups.
        target = min(roots)
        for r in roots:
            parent[r] = target
        identifiers[target] = known
    groups = defaultdict(list)
    for i, row in enumerate(rows):
        groups[root(i)].append(row)
    return [merge_group(group) for group in groups.values()]


# A fixed hierarchy supplies comparable labels; corpus-derived terms refine its leaves.
DEFAULT_RULES = {
    "基础理论与表征架构": {
        "基础理论与机理": "theory|theoretical|theorem|proof|mechanism|analytical|causal|理论|机理|机制",
        "表征与架构": "representation|representations|architecture|architectures|embedding|encoder|表征|架构",
    },
    "核心算法与训练范式": {
        "算法与优化方法": "algorithm|algorithms|optimization|estimation|solver|algorithmic|算法|优化方法",
        "训练与学习范式": "training|learning|pretraining|pre training|fine tuning|distillation|训练|学习",
    },
    "推理规划与多模态/交互": {
        "推理与规划": "reasoning|planning|inference|decision making|推理|规划",
        "多模态与交互": "multimodal|multi modal|interaction|interactive|sensor fusion|多模态|交互",
    },
    "评测基准、数据集与仿真平台": {
        "评测与基准": "benchmark|benchmarks|benchmarking|evaluation|metric|metrics|评测|基准",
        "数据集与语料": "dataset|datasets|corpus|corpora|data collection|数据集|语料",
        "仿真与实验平台": "simulation|simulator|testbed|simulation platform|仿真|实验平台",
    },
    "高效部署、系统优化与真机/真实场景应用": {
        "高效部署与系统优化": "deployment|latency|quantization|compression|throughput|hardware|部署|系统优化",
        "真机与真实场景应用": "real world|field trial|clinical|in situ|real robot|in vivo|application|临床|真机|应用",
    },
}


def default_taxonomy():
    return [{"name": category, "subtopics": [
        {"name": name, "keywords": words.split("|")} for name, words in leaves.items()
    ]} for category, leaves in DEFAULT_RULES.items()]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_taxonomy(path):
    raw = read_json(path)
    categories = raw.get("categories") if isinstance(raw, dict) else raw
    if not isinstance(categories, list) or not 1 <= len(categories) <= 5:
        raise ValueError("taxonomy.categories 必须含 1–5 个大类")

    def name_of(node, seen):
        name = clean(node.get("name")) if isinstance(node, dict) else ""
        if not name or name in seen:
            raise ValueError("同级分类名称必须非空且唯一")
        seen.add(name)
        return name

    def keywords(value):
        if not isinstance(value, list) or not all(isinstance(k, str) and normalized(k) for k in value):
            raise ValueError("keywords 必须为非空关键词组成的列表")
        return list(dict.fromkeys(strings(value)))

    result = []
    seen = set()
    for node in categories:
        name = name_of(node, seen)
        leaves = node.get("subtopics")
        if not isinstance(leaves, list) or not 2 <= len(leaves) <= 4:
            raise ValueError(f"{name} 必须含 2–4 个小方向")
        category = dict(name=name, keywords=keywords(node.get("keywords", [])), subtopics=[])
        leaf_names = set()
        for leaf in leaves:
            label = name_of(leaf, leaf_names)
            words = keywords(leaf.get("keywords"))
            if not words:
                raise ValueError(f"{label} 缺少关键词")
            category["subtopics"].append(dict(name=label, keywords=words))
        result.append(category)
    return result


STOP_WORDS = set("""a an and as at by for from in into of on or the to with we our this that
these those it are was were is its be been have has had can may will than which their they
propose proposes proposed introduce introduces present paper research study studies approach
method methods results using used use based new novel show demonstrate more also such
model models data abstract across between through under over without both provide
first specifically contributions code available github https""".split())


def tokens(value):
    return set(normalized(value).split()) - STOP_WORDS


def matches(word, corpus):
    if re.search(r"[\u3400-\u9fff]", word):
        return word in corpus
    return " " + word + " " in " " + corpus + " "


def classify(papers, taxonomy, discover=True, topic="", limit=None):
    """Learn on the eligible pool; only count the ranked slice exported in the report."""
    paths = []
    for category in taxonomy:
        for leaf in category["subtopics"]:
            paths.append((category["name"], leaf["name"],
                          set(map(normalized, category.get("keywords", []))),
                          set(map(normalized, leaf["keywords"] + [leaf["name"]]))))
    groups = defaultdict(list)
    topic_tokens = tokens(topic)
    frequent = defaultdict(Counter)
    selected = []
    for paper in papers:
        title, abstract = normalized(paper["title"]), normalized(paper["abstract"])

        def hits(words):
            return sum(3 * matches(k, title) + matches(k, abstract) for k in words)

        scores = [hits(parent) + hits(leaf) for _, _, parent, leaf in paths]
        best = max(range(len(paths)), key=scores.__getitem__)
        words = {w for w in tokens(title + " " + abstract) - topic_tokens
                 if len(w) >= 4 and not w.isdigit()}
        selected.append((paper, best, scores[best], words))
        if scores[best]:
            frequent[best].update(words)

    # Document frequency across distinct papers prevents a repeated word in one abstract
    # becoming a topic. Resolve unmatched papers by their overlap with learned labels.
    labels = {}
    for i, (_, _, _, keywords) in enumerate(paths):
        candidates = sorted(frequent[i].items(), key=lambda pair: (-pair[1], pair[0]))
        labels[i] = [w for w, count in candidates if count >= 2 and w not in keywords][:3] if discover else []

    for paper, best, strength, words in selected[:limit]:
        method = "关键词匹配"
        if not strength:
            overlaps = [len(words.intersection(labels[i])) for i in range(len(paths))]
            best = max(range(len(paths)), key=overlaps.__getitem__)
            method = "语料标签匹配" if overlaps[best] else "无关键词命中，暂列首方向（待核验）"
        category, subtopic = paths[best][:2]
        paper.update(category=category, subtopic=subtopic, classification_basis=method,
                     discovered_tags=sorted(words.intersection(labels[best])))
        groups[category, subtopic].append(paper)
    summary = []
    i = 0
    for category in taxonomy:
        leaves = []
        for leaf in category["subtopics"]:
            count = len(groups[category["name"], leaf["name"]])
            leaves.append(dict(name=leaf["name"], count=count, discovered_tags=labels[i]))
            i += 1
        summary.append(dict(name=category["name"], count=sum(x["count"] for x in leaves), subtopics=leaves))
    return summary


CONFERENCES = "CVPR ICCV ECCV NeurIPS NIPS ICML ICLR AAAI IJCAI ACL EMNLP NAACL ICRA IROS RSS CoRL SIGGRAPH KDD WWW".split()
VENUE_NAMES = "|".join(CONFERENCES) + (
    "|TPAMI|IJCV|JMLR|IJRR|TRO|T-RO|"
    "computer vision and pattern recognition|international conference on computer vision|"
    "european conference on computer vision|neural information processing systems|"
    "international conference on machine learning|international conference on learning representations|"
    "AAAI conference on artificial intelligence|international joint conference on artificial intelligence|"
    "annual meeting of the association for computational linguistics|"
    "empirical methods in natural language processing|north american chapter of the association for computational linguistics|"
    "international conference on robotics and automation|intelligent robots and systems|"
    "robotics science and systems|conference on robot learning|"
    "knowledge discovery and data mining|world wide web conference|the web conference|"
    "transactions on pattern analysis and machine intelligence|international journal of computer vision|"
    "journal of machine learning research|international journal of robotics research|transactions on robotics"
)
TOP_VENUE = re.compile(r"\b(?:" + VENUE_NAMES + r")\b", re.I)


NON_MAIN_TRACK = re.compile(
    r"(?<![A-Za-z])(?:workshop|workshops|findings|demo|demos|poster|posters|tutorial|tutorials|"
    r"extended[\s-]+abstract|doctoral[\s-]+consortium|challenge|companion)(?![A-Za-z])|研讨会|工作坊",
    re.I,
)


def top_venue(name):
    if not formal_venue(name) or NON_MAIN_TRACK.search(name):
        return False
    return bool(TOP_VENUE.search(name)) or name.casefold() in {"nature", "science"}


def anchor_stats(papers, year):
    stats = dict(formal_anchor_year=0, formal_top_venue_anchor_year=0, preprint_anchor_year=0,
                 formal_prior_years=0, preprint_prior_years=0)
    for paper in papers:
        formal = formal_venue(paper["venue"])
        paper["is_formal_venue"] = formal
        paper["is_anchor_year_formal"] = formal and paper["year"] == year
        if paper["year"] == year:
            stats["formal_anchor_year" if formal else "preprint_anchor_year"] += 1
            if formal and top_venue(paper["venue"]):
                stats["formal_top_venue_anchor_year"] += 1
        elif paper["year"] < year:
            stats["formal_prior_years" if formal else "preprint_prior_years"] += 1
    return stats


def score_paper(paper, topic, current_year):
    age = max(0, current_year - paper["year"])
    recency = 1 / (1 + 0.2 * age)
    name = paper.get("venue") or ""
    venue = 0.65 if formal_venue(name) else 0.35
    if top_venue(name):
        venue = 1.0
    citations = paper.get("citations")
    velocity = 0.35 if citations is None else min(1.0, math.log1p(citations / (age + 1)) / math.log1p(80))
    terms = tokens(topic)
    corpus = normalized(paper["title"] + " " + (paper.get("abstract") or ""))
    relevance = sum(matches(t, corpus) for t in terms) / len(terms) if terms else 0.5
    paper["score_components"] = dict(recency=recency, venue=venue, citation_velocity=velocity,
                                     topic_relevance=relevance)
    paper["score"] = round(100 * (0.30 * recency + 0.25 * venue + 0.30 * velocity + 0.15 * relevance), 2)
    return paper["score"]


def md_text(value):
    return re.sub(r"([\\`*_\[\]|])", r"\\\1", html.escape(str(value), quote=False))


def urls_text(values):
    return "、".join("<" + u.replace("<", "%3C").replace(">", "%3E") + ">" for u in values if u) or MISSING


def mermaid_text(value):
    return re.sub(r'["#&<>`]', lambda m: f"#{ord(m.group())};", value)


def markdown(report):
    papers = report["papers"]
    summary = report["taxonomy_summary"]
    year = report.get("anchor_year", 2026)
    stats = report.get("anchor_year_stats") or anchor_stats(papers, year)
    lines = [f"# 论文调研 {report['version']}", "", "## 30 秒一页纸总览", "",
             f"共收录 {len(papers)} 篇论文。其中 {stats['formal_anchor_year']} 篇标有 {year} 年正式会刊出处，"
             f"有 {stats['formal_top_venue_anchor_year']} 篇匹配常见顶会或顶刊名称。",
             "建议先读这些论文的失败案例，再查同年的新方法是否已经解决了问题。", "",
             f"- 研究方向：{md_text(report['topic'] or MISSING)}",
             f"- 检索词：{md_text(report['query'] or MISSING)}", f"- 生成时间：{report['generated_at']}",
             "", f"## {year} 年论文覆盖与核验统计", "",
             f"- {year} 年预印本或出处待核验：{stats['preprint_anchor_year']} 篇。",
             f"- 更早的正式论文：{stats['formal_prior_years']} 篇。更早的预印本或出处待核验："
             f"{stats['preprint_prior_years']} 篇。",
             "- 以上按收录论文的会刊名称初筛。引用前请核对官方名录、原文和表号。",
             f"- 来源：{', '.join(report['sources'])}；起始年份：{report['since']}；"
             f"原始记录：{report['retrieved']}；符合年份的去重论文：{report['eligible']}；收录：{len(papers)}",
             "", "## 检索警告", ""]
    lines.extend(["- " + md_text(w) for w in report["warnings"]] or ["无"])
    lines.extend(["", "## 方向地图", "", "| 大类 | 类内篇数 | 小方向 | 篇数 | 语料高频标签 |",
                  "| --- | ---: | --- | ---: | --- |"])
    graph = ["", "```mermaid", "flowchart LR"]
    for i, category in enumerate(summary):
        name = category["name"]
        graph.append(f'  C{i}["{mermaid_text(name)}"]')
        for j, leaf in enumerate(category["subtopics"]):
            label = leaf["name"]
            tags = "、".join(map(md_text, leaf["discovered_tags"])) or "—"
            lines.append(f"| {md_text(name)} | {category['count']} | {md_text(label)} | {leaf['count']} | {tags} |")
            graph.append(f'  C{i} --> S{i}_{j}["{mermaid_text(label)} ({leaf["count"]})"]')
    lines.extend(graph + ["```", "", "## 论文通俗档案卡", "",
                          "综合分方便安排阅读顺序。先看论文解决了什么问题，再看哪些结果可以自己复现。", ""])
    groups = defaultdict(list)
    for rank, paper in enumerate(papers, 1):
        groups[paper["category"], paper["subtopic"]].append((rank, paper))
    for category in summary:
        if category["count"]:
            lines.extend(["### " + md_text(category["name"]), ""])
        for leaf in category["subtopics"]:
            group = groups[category["name"], leaf["name"]]
            if not group:
                continue
            lines.extend(["#### " + md_text(leaf["name"]), "", "| 总排名 | 论文 | 年份 | 出处 | 引用数 | 综合分 |",
                          "| ---: | --- | ---: | --- | ---: | ---: |"])
            for rank, p in group:
                cited = p["citations"] if p["citations_known"] else MISSING
                lines.append(f"| {rank} | {md_text(p['title'])} | {p['year']} | {md_text(p['venue'] or MISSING)} "
                             f"| {cited} | {p['score']:.2f} |")
            for rank, p in group:
                names = "、".join(map(md_text, p["datasets"])) or MISSING
                lines.extend(["", f"##### {rank}. {md_text(p['title'])}", "",
                              f"1. 论文链接：{urls_text([p['paper_url']])}；PDF：{urls_text([p['pdf_url']])}",
                              f"2. GitHub / GitLab 源码链接：{urls_text(p['github_urls'])}",
                              f"3. 数据集名称：{names}；数据集链接：{urls_text(p['dataset_urls'])}",
                              f"4. 原文摘要：{md_text(p['abstract'] or MISSING)}",
                              f"5. 论文创新点（{CONTRIBUTION_NOTE}）："])
                lines.extend("   - " + md_text(s) for s in p["extracted_contributions"] or [MISSING])
                lines.extend(["", f"复现提示：{p['reproducibility_hint']}。分类依据：{p['classification_basis']}。", ""])
    lines.extend([f"## {year} 年 3–4 个核心痛点：用顶会论文般通俗易懂的语言讲透", "",
                  "请精准提炼 3–4 个 2026 真实痛点（不多不少），每条按“一句话大白话 → 论文图 1 级出错画面 → 论文级通俗解释段（可直接改写进顶会引言）”展开：", "",
                  "### 痛点 1（待填写）",
                  "- 一句话大白话定位：谁在什么场景下仍会犯什么错？",
                  "- 论文级通俗解释：像顶会论文引言一样平实讲清 2026 方法做了什么、为何在这失效、带来什么后果。", "",
                  "### 痛点 2（待填写）",
                  "- 一句话大白话定位 / 论文级通俗解释（同上结构）。", "",
                  "### 痛点 3（待填写）",
                  "- 一句话大白话定位 / 论文级通俗解释（同上结构）。", "",
                  "### 痛点 4（可选，若 3 条已构成完整闭环则删除）",
                  "- 一句话大白话定位 / 论文级通俗解释（同上结构）。", "",
                  "### 把这 3–4 个痛点串成一段顶会论文引言（待填写）",
                  "- 用 200–350 字通俗流畅的学术中文，把上述 3–4 个痛点按因果/递进逻辑串成完整动机段。", "",
                  f"## {year} 年论文支撑与未解决反证", "",
                  "待核验：每条核心痛点至少由哪两篇 2026 正式顶会/顶刊论文正文实证支撑？请写出论文名、官方链接和表号。",
                  "再对照最新方法和预印本，说明它们还在哪些条件下会失败。", "",
                  "## 顶会审稿人评判：这 3–4 个痛点够不够发顶会？", "",
                  "尚待评审。请说明问题影响多大、同行做到了哪一步、还缺什么证据。", "",
                  "## 开源方案与切入方向", "",
                  "待填写：用哪份公开代码和数据重现错误？先做哪个小实验，什么结果会推翻猜想？", ""])
    return "\n".join(lines)


BIB_ESCAPES = {c: "\\" + c for c in "&%$#_{}"}
BIB_ESCAPES.update({"\\": r"\textbackslash{}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"})


def bib_escape(value):
    return "".join(BIB_ESCAPES.get(c, c) for c in str(value))


def bib_slug(value):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", value).lower())


def assign_stable_ids(papers):
    """Preserve existing paper IDs and assign sequential P1, P2, ... to unnumbered papers."""
    used = set()
    for p in papers:
        existing = clean(p.get("id") or p.get("paper_id"))
        if existing:
            p["id"] = existing
            used.add(existing)
    counter = 1
    for p in papers:
        if not clean(p.get("id")):
            while f"P{counter}" in used:
                counter += 1
            p["id"] = f"P{counter}"
            used.add(p["id"])


def bibtex(papers):
    entries, used = [], set()
    for p in sorted(papers, key=lambda p: (p["title"].casefold(), p.get("doi") or "", p.get("arxiv_id") or "")):
        authors = p["authors"]
        surname = authors[0].split(",")[0].split()[-1] if authors else ""
        stem = (bib_slug(surname) or "paper") + str(p["year"]) + bib_slug(p["title"].split()[0])[:20]
        key = stem
        suffix = 1
        while key in used:
            suffix += 1
            key = stem + "-" + str(suffix)
        used.add(key)
        p["bibtex_key"] = key
        fields = {"title": p["title"], "author": " and ".join(authors), "year": p["year"],
                  "doi": p["doi"], "url": p["paper_url"]}
        kind = "misc"
        if formal_venue(p["venue"]):
            proceedings = re.search(r"conference|proceedings|symposium|workshop|meeting|\bsiggraph\b", p["venue"], re.I)
            acronym = p["venue"].casefold() in {name.casefold() for name in CONFERENCES}
            kind = "inproceedings" if proceedings or acronym else "article"
            fields["booktitle" if kind == "inproceedings" else "journal"] = p["venue"]
        if p["arxiv_id"]:
            fields.update(eprint=p["arxiv_id"], archivePrefix="arXiv")
        if p.get("id"):
            fields["note"] = f"Survey ID: {p['id']}"
        body = ",\n".join(f"  {k} = {{{bib_escape(v)}}}" for k, v in fields.items() if v)
        entries.append(f"@{kind}{{{key},\n{body}\n}}\n")
    return "\n".join(entries)


VERSION = re.compile(r"v([1-9]\d*)\.(\d{4})")
OUTPUT_NAME = re.compile(
    r"(?:survey_report_(v\d+\.\d{4})\.md|papers_(v\d+\.\d{4})\.json|references_(v\d+\.\d{4})\.bib|"
    r"focus_direction_brief_(v\d+\.\d{4})\.md|painpoint_review_report_(v\d+\.\d{4})\.md|"
    r"painpoint_review_verdict_(v\d+\.\d{4})\.json)"
)


def default_tmp_dir(out):
    resolved = out.resolve()
    if resolved.name in {"paper_survey_outputs", "outputs", "survey_outputs"}:
        return resolved.parent / "tmp" / "suhan-paper-research"
    return resolved / "tmp" / "suhan-paper-research"


def version_history(out, tmp_dir=None):
    versions = set()
    manifest = out / "versions.json"
    if manifest.exists():
        data = read_json(manifest)
        entries = data.get("versions", []) if isinstance(data, dict) else data
        if not isinstance(entries, list):
            raise ValueError("versions.json 的 versions 必须是列表")
        if isinstance(data, dict) and data.get("latest"):
            entries = entries + [data["latest"]]
        for entry in entries:
            version = entry.get("version") if isinstance(entry, dict) else entry
            if not isinstance(version, str) or not VERSION.fullmatch(version):
                raise ValueError("versions.json 中的版本号无效")
            versions.add(version)
    scan_dirs = [out]
    if tmp_dir and tmp_dir.is_dir():
        scan_dirs.append(tmp_dir)
    for directory in scan_dirs:
        for path in directory.iterdir():
            match = OUTPUT_NAME.fullmatch(path.name)
            if match:
                version = next(v for v in match.groups() if v)
                if VERSION.fullmatch(version):
                    versions.add(version)
    return sorted(versions, key=lambda v: tuple(map(int, VERSION.fullmatch(v).groups())))


def archive_previous_versions(out, keep_version, tmp_dir):
    archived = []
    candidates = []
    for path in sorted(out.iterdir()):
        if not path.is_file():
            continue
        match = OUTPUT_NAME.fullmatch(path.name)
        if not match:
            continue
        version = next(v for v in match.groups() if v)
        if version != keep_version:
            candidates.append(path)
    if not candidates:
        return archived
    tmp_dir.mkdir(parents=True, exist_ok=True)
    for src in candidates:
        dst = tmp_dir / src.name
        if dst.exists():
            stamp = datetime.now(timezone.utc).astimezone().strftime("%Y%m%d-%H%M%S")
            dst = tmp_dir / f"{src.stem}_{stamp}{src.suffix}"
            idx = 1
            while dst.exists():
                dst = tmp_dir / f"{src.stem}_{stamp}_{idx}{src.suffix}"
                idx += 1
        shutil.move(str(src), str(dst))
        archived.append((src, dst))
    return archived


def next_version(history, bump):
    major, minor = map(int, VERSION.fullmatch(history[-1] if history else "v1.0000").groups())
    if bump == "major" or minor == 9999:
        return f"v{major + 1}.0000"
    return f"v{major}.{minor + 1:04d}"


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def export(report, out, fmt, bump, tmp_dir=None, archive_old=True):
    out.mkdir(parents=True, exist_ok=True)
    archive_dir = tmp_dir.resolve() if tmp_dir else default_tmp_dir(out)
    # Reserve a writer before allocating the version. Stage all files on the same
    # filesystem and publish the history last.
    lock = out / ".paper_scout.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError(f"输出目录存在写锁 {lock}，请在确认无写入进程后重试") from None
    try:
        history = version_history(out, archive_dir)
        version = next_version(history, bump)
        report["version"] = version
        files = {}
        bib_content = bibtex(report["papers"])
        if fmt in ("md", "all"):
            files[f"survey_report_{version}.md"] = markdown(report)
        if fmt in ("json", "all"):
            files[f"papers_{version}.json"] = json_text(report)
        if fmt in ("bib", "all"):
            files[f"references_{version}.bib"] = bib_content
        files["versions.json"] = json_text(dict(latest=version, versions=history + [version]))
        with tempfile.TemporaryDirectory(dir=out) as temp:
            staging = Path(temp)
            for name, content in files.items():
                with (staging / (name + ".tmp")).open("w", encoding="utf-8") as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
            manifest = staging / "versions.json.tmp"
            artifacts = [out / name for name in files if name != "versions.json"]
            try:
                for path in artifacts:
                    os.replace(staging / (path.name + ".tmp"), path)
                os.replace(manifest, out / "versions.json")
            finally:
                # The manifest rename commits the version. The writer lock and
                # version allocation reserve these artifact names for this run.
                if manifest.exists():
                    for path in artifacts:
                        path.unlink(missing_ok=True)
        archived = archive_previous_versions(out, version, archive_dir) if archive_old else []
        return version, archived, archive_dir
    finally:
        lock.rmdir()


def parse_sources(value):
    names = [s.strip().lower() for s in value.split(",")]
    if any(s not in API for s in names):
        raise argparse.ArgumentTypeError("--sources 仅支持 " + ", ".join(API))
    return list(dict.fromkeys(names))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--topic", help="研究大方向（在线检索必填）")
    parser.add_argument("--query", help="自定义检索词，默认使用研究方向")
    parser.add_argument("--taxonomy", type=Path, help="自定义两级分类 JSON 文件")
    parser.add_argument("--since", type=int, help="含该年份起收录，默认 2023；重读报告时继承原值")
    parser.add_argument("--anchor-year", type=int, default=2026, help="统计正式论文和预印本的基准年份，默认 2026")
    parser.add_argument("--top", type=int, help="综合分最高的 K 篇，默认 20；重读报告时继承原值")
    parser.add_argument("--sources", type=parse_sources, default="arxiv,openalex,s2",
                        help="逗号分隔，可选 arxiv,openalex,s2,crossref")
    parser.add_argument("--format", choices=("md", "json", "bib", "all"), default="all")
    parser.add_argument("--out", type=Path, default=Path("./outputs"))
    parser.add_argument("--tmp-dir", type=Path, help="前代/老旧版本产物归档目录（默认归入项目 tmp/suhan-paper-research）")
    parser.add_argument("--no-archive-old", action="store_true", help="禁用自动将前代版本产物移入项目 tmp/")
    parser.add_argument("--bump", choices=("minor", "major"), default="minor")
    parser.add_argument("--offline-input", type=Path, help="本地论文 JSON 列表或已导出的报告 JSON")
    args = parser.parse_args(argv)
    if not 1 <= args.anchor_year <= 9999:
        parser.error("--anchor-year 应为 1–9999 的年份")
    topic = clean(args.topic)
    query = clean(args.query)
    if not topic and args.offline_input is None:
        parser.error("在线检索需要 --topic")
    try:
        taxonomy = load_taxonomy(args.taxonomy) if args.taxonomy else default_taxonomy()
        warnings = []
        since = 2023
        top = 20
        if args.offline_input:
            rows = read_json(args.offline_input)
            if isinstance(rows, dict):
                since = rows.get("since", since)
                top = rows.get("top", top)
                topic = topic or clean(rows.get("topic"))
                if not args.topic:
                    query = query or clean(rows.get("query"))
                rows = rows.get("papers")
            if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
                raise ValueError("--offline-input 必须含有论文对象列表")
            sources = ["offline"]
        else:
            sources = args.sources
        since = args.since if args.since is not None else since
        top = args.top if args.top is not None else top
        if type(top) is not int or top < 1 or type(since) is not int or not 1 <= since <= 9999:
            raise ValueError("--top 必须为正整数，--since 应为 1–9999 的年份")
        if not args.offline_input:
            rows = search(sources, query or topic, since, top, warnings)
            if rows is None:
                print("所有在线数据源检索失败", *warnings, sep="\n", file=sys.stderr)
                return 1
        clock = datetime.now(timezone.utc)
        merged = merge_papers(rows)
        missing_title = sum(not clean(r.get("title")) for r in rows)
        missing_year = sum(p["year"] is None for p in merged)
        if missing_title or missing_year:
            warnings.append(f"过滤缺失项：原始记录缺标题 {missing_title} 条，合并后缺年份 {missing_year} 篇")
        eligible = [p for p in merged if p["year"] is not None and p["year"] >= since]
        for paper in eligible:
            score_paper(paper, topic or query, clock.year)
        eligible.sort(key=lambda p: (-p["score"], -p["year"], normalized(p["title"]), p["doi"] or ""))
        papers = eligible[:top]
        assign_stable_ids(papers)
        summary = classify(eligible, taxonomy, discover=args.taxonomy is None, topic=topic, limit=top)
        report = dict(generated_at=clock.isoformat(timespec="seconds"), topic=topic or None, query=query or topic or None,
                      anchor_year=args.anchor_year, anchor_year_stats=anchor_stats(papers, args.anchor_year),
                      sources=sources, since=since, top=top, retrieved=len(rows), eligible=len(eligible),
                      warnings=warnings, taxonomy_summary=summary, contribution_note=CONTRIBUTION_NOTE, papers=papers)
        version, archived, archive_dir = export(
            report,
            args.out,
            args.format,
            args.bump,
            tmp_dir=args.tmp_dir,
            archive_old=not args.no_archive_old,
        )
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    for warning in warnings:
        print(warning, file=sys.stderr)
    print(f"{version}  收录 {len(papers)} 篇  {args.out}")
    if archived:
        print(f"已将 {len(archived)} 个前代版本文件归档至 {archive_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
