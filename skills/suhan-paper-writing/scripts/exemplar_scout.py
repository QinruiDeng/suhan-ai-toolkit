#!/usr/bin/env python3
"""Rank paper exemplars and create a six-section style worksheet from available text."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
from statistics import median
import subprocess
import sys
import time
import unicodedata
from urllib.error import HTTPError
from urllib.parse import unquote, urlencode, urlsplit, urlunsplit
import urllib.request
import xml.etree.ElementTree as ET

from validate_paper_structure import (CITATION, DISPLAY, SECTIONS, _section_spans, brace_group,
                                      clean_heading, count_prose_words, matched_section_bodies, prose,
                                      strip_comments)


API = {
    "openalex": "https://api.openalex.org/works",
    "arxiv": "https://export.arxiv.org/api/query",
    "s2": "https://api.semanticscholar.org/graph/v1/paper/search",
    "crossref": "https://api.crossref.org/works",
}
VENUES = {
    "cvpr": "computer vision and pattern recognition",
    "iccv": "international conference on computer vision",
    "eccv": "european conference on computer vision",
    "neurips": "neural information processing systems",
    "iclr": "international conference on learning representations",
    "icml": "international conference on machine learning",
    "acl": "annual meeting of the association for computational linguistics",
    "emnlp": "empirical methods in natural language processing",
    "tpami": "transactions on pattern analysis and machine intelligence",
    "ijcv": "international journal of computer vision",
    "jmlr": "journal of machine learning research",
    "icra": "international conference on robotics and automation",
    "corl": "conference on robot learning",
    "aaai": "aaai conference on artificial intelligence",
}
ARXIV = re.compile(r'(?<![\w.])((?:\d{4}\.\d{4,5}|[a-z][a-z.-]*/\d{7}))(?:v\d+)?(?!\w)', re.I)
DOI = re.compile(r'(?<![\w.])(10\.\d{4,9}/[^\s?#]+)', re.I)
SECTION_NAMES = {"related work": "related_work", "methodology": "method"}
SCHEMA_SECTIONS = ("abstract", "introduction", "related_work", "method", "experiments", "conclusion")
SCHEMA_MOVES = {
    "context", "task", "prior_work", "comparison", "gap", "hypothesis", "motivation", "overview",
    "mechanism", "contribution", "formulation", "assumption", "derivation", "proof", "training",
    "inference", "protocol", "baseline", "metric", "result", "analysis", "ablation", "cost", "failure",
    "implication", "limitation", "outlook", "summary",
}
SCHEMA_DEVICES = {
    "question", "contrast_pair", "running_example", "contribution_list", "overview_figure", "algorithm",
    "definition", "theorem", "proof", "inline_result", "failure_case", "summary_table", "cross_reference",
}
TRANSITION = re.compile(
    r"^(?:CONTEXT|CLAIM|GAP|CAUSE|CONTRAST|QUESTION|ACTION|EVIDENCE|RESULT|SCOPE|LIMIT)\[SLOT\]"
    r"(?: -> (?:CONTEXT|CLAIM|GAP|CAUSE|CONTRAST|QUESTION|ACTION|EVIDENCE|RESULT|SCOPE|LIMIT)\[SLOT\]){1,3}$"
)


def normalized(value):
    return re.sub(r'[\W_]+', '', unicodedata.normalize("NFKC", str(value)).casefold())


def normalized_url(value):
    text = unquote(str(value).strip())
    match = re.search(r'https?://[^\s<>{}\[\]"\']+', text, re.I)
    if match:
        text = match.group(0)
    text = text.rstrip('.,;:)]}>')
    try:
        parsed = urlsplit(text)
    except ValueError:
        return None
    if parsed.scheme.casefold() not in {"http", "https"} or not parsed.netloc:
        return None
    host = parsed.hostname.casefold() if parsed.hostname else ""
    if host.startswith("www."):
        host = host[4:]
    port = parsed.port
    netloc = host
    if port and not ((parsed.scheme.casefold() == "http" and port == 80) or
                     (parsed.scheme.casefold() == "https" and port == 443)):
        netloc += f":{port}"
    path = parsed.path.rstrip("/") or "/"
    return urlunsplit(("http", netloc, path, parsed.query, "")).casefold()


def identifiers(value):
    value = unquote(str(value)).casefold()
    keys = {"doi:" + item.rstrip(".,;)]}") for item in DOI.findall(value)}
    keys.update("arxiv:" + item for item in ARXIV.findall(value.replace("/arxiv.", "/arxiv:")))
    for match in re.finditer(r'https?://[^\s<>{}\[\]"\']+', value, re.I):
        url = normalized_url(match.group(0))
        if url:
            keys.add("url:" + url)
    return keys


def dedupe(values):
    return list(dict.fromkeys(str(value) for value in values))


def exclusion_parts(exclusions):
    blocked, fragments = set(), set()
    for rule in exclusions:
        ids = identifiers(rule)
        if ids:
            blocked.update(ids)
        elif normalized(rule):
            fragments.add(normalized(rule))
    return blocked, fragments


def matches_exclusion(values, blocked, fragments):
    keys = set()
    for value in values:
        keys.update(identifiers(value))
    if keys & blocked:
        return True
    return any(fragment and fragment in normalized(value) for value in values for fragment in fragments)


def row_keys(row):
    keys = set()
    for field in ("arxiv_id", "arxiv", "arXiv", "doi", "DOI", "url", "paper_url", "pdf_url",
                  "id", "externalIds", "ids", "filename"):
        value = row.get(field)
        for item in value.values() if isinstance(value, dict) else [value]:
            keys.update(identifiers(item))
    if row.get("title") and normalized(row["title"]):
        keys.add("title:" + normalized(row["title"]))
    return keys


def rank(rows, exclusions, venues, target, since):
    """Join transitively by any identifier before filtering, even for incomplete records."""
    blocked, fragments = exclusion_parts(exclusions)

    groups = {}
    owners = {}
    for i, row in enumerate(rows):
        keys = row_keys(row)
        if not keys:
            continue
        records = [row]
        for owner in {owners[k] for k in keys if k in owners}:
            other_keys, other_rows = groups.pop(owner)
            keys.update(other_keys)
            records.extend(other_rows)
        groups[i] = keys, records
        for k in keys:
            owners[k] = i

    preferred = {v.strip().casefold() for v in venues.split(",") if v.strip()}
    target = target.strip().casefold()

    def score(row):
        venue = str(row.get("venue") or "").casefold()
        matches = set(re.findall(r'[a-z0-9]+', venue))
        matches.update(k for k, phrase in VENUES.items() if phrase in venue)
        matches.add(venue)
        formal = bool(matches & VENUES.keys()) and "workshop" not in venue
        return (row.get("source") == "user", formal, bool(matches & preferred),
                target in matches, bool(venue and venue not in {"arxiv", "corr", "preprint"}),
                int(row.get("year") or 0))

    selected = []
    for keys, records in groups.values():
        titles = [k[6:] for k in keys if k.startswith("title:")]
        titles.extend(normalized(row["filename"]) for row in records if row.get("filename"))
        if keys & blocked or any(f in title for title in titles for f in fragments):
            continue
        valid = []
        for row in records:
            if not row.get("title"):
                continue
            year = re.match(r'\d{4}', str(row.get("year", "")))
            row = dict(row, year=int(year[0]) if year else None)
            if not row["year"] or row["year"] >= since or row.get("source") == "user":
                valid.append(row)
        if valid:
            best = max(valid, key=score).copy()
            for k in sorted(keys):
                kind, value = k.split(":", 1)
                if kind != "title":
                    field = "arxiv_id" if kind == "arxiv" else kind
                    if not best.get(field):
                        best[field] = value
            selected.append(best)
    return sorted(selected, key=score, reverse=True)


def fetch(source, params):
    request = urllib.request.Request(API[source] + "?" + urlencode(params),
                                     headers={"User-Agent": "PaperWritingExemplarScout/3.1"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=15) as response:
                return response.read()
        except HTTPError as exc:
            if exc.fp is not None:
                exc.close()
            if attempt == 2 or not (exc.code == 429 or 500 <= exc.code < 600):
                raise
            time.sleep(2 ** attempt)


def search(source, query, since, size):
    if source == "arxiv":
        terms = " AND ".join('all:"' + word.replace('"', '') + '"' for word in query.split())
        payload = fetch(source, {"search_query": f"({terms}) AND submittedDate:[{since:04d}01010000 TO 999912312359]",
                                 "max_results": size})
        root = ET.fromstring(payload)
        if root.tag != "{http://www.w3.org/2005/Atom}feed":
            raise ValueError("invalid arXiv feed")
        for item in root.findall("{*}entry"):
            title = " ".join(item.findtext("{*}title", "").split())
            if title == "Error":
                raise ValueError(item.findtext("{*}summary", "arXiv error"))
            yield dict(title=title, year=item.findtext("{*}published", "")[:4],
                       venue=item.findtext("{*}journal_ref") or "arXiv", doi=item.findtext("{*}doi"),
                       url=item.findtext("{*}id"))
    elif source == "openalex":
        data = json.loads(fetch(source, {"search": query, "filter": f"from_publication_date:{since:04d}-01-01",
                                         "per_page": size}))
        for item in data["results"]:
            loc = item.get("primary_location") or {}
            yield dict(title=item.get("title") or item.get("display_name"), year=item.get("publication_year"),
                       venue=(loc.get("source") or {}).get("display_name"), doi=item.get("doi"),
                       url=loc.get("landing_page_url") or item.get("id"), pdf_url=loc.get("pdf_url"),
                       ids=item.get("ids"))
    elif source == "s2":
        data = json.loads(fetch(source, {"query": query, "year": f"{since}-", "limit": size,
                                         "fields": "title,year,venue,externalIds,url"}))
        for item in data["data"]:
            ids = item.get("externalIds") or {}
            yield dict(title=item.get("title"), year=item.get("year"), venue=item.get("venue"),
                       doi=ids.get("DOI"), arxiv_id=ids.get("ArXiv"), url=item.get("url"))
    else:
        data = json.loads(fetch(source, {"query.bibliographic": query, "rows": size,
                                         "filter": f"from-pub-date:{since:04d}-01-01"}))
        for item in data["message"]["items"]:
            date = next((item[key]["date-parts"][0][0] for key in
                         ("published", "published-print", "published-online", "issued")
                         if (item.get(key) or {}).get("date-parts", [[]])[0]), None)
            yield dict(title=re.sub("<[^>]+>", "", (item.get("title") or [""])[0]), year=date,
                       venue=(item.get("container-title") or [""])[0], doi=item.get("DOI"), url=item.get("URL"))


ABBREV = re.compile(r'\b(?:e\.g|i\.e|et al|cf|vs|fig|figs|eq|eqs|tab|sec|ref|dr|mr|ms|prof)\.', re.I)
FIG_TAB_REF = re.compile(
    r'\\(?:ref|cref|Cref|autoref)\*?\{[^}]*(?:fig|tab)[^}]*\}|'
    r'\b(?:Fig(?:ure)?s?|Tab(?:le)?s?)\.?[\s~]*\d+|[图表][\s~]*\d+',
    re.I,
)
BRACKET_CITATION = re.compile(r'\[(?=[^\]]*(?:@[\w:.-]+|\b\d+\b))[^\]]+\]')


def empty_density():
    return {
        "sentences_per_paragraph": 0.0,
        "citation_groups_per_10_sentences": 0.0,
        "display_equations_per_10_sentences": 0.0,
        "figure_table_refs_per_10_sentences": 0.0,
    }


def empty_section():
    return {
        "word_count": 0,
        "paragraph_count": 0,
        "rhetorical_moves": [],
        "transition_patterns": [],
        "density_metrics": empty_density(),
        "special_devices": [],
    }


def count_sentences(text):
    cleaned = ABBREV.sub("ABBR", prose(text))
    cleaned = re.sub(r'(?<=\d)\.(?=\d)', 'DEC', cleaned)
    parts = [s.strip() for s in re.split(r'[.!?。！？]+', cleaned)
             if re.search(r'[A-Za-z0-9\u4e00-\u9fff]', s)]
    return len(parts)


FLOAT_ENV = re.compile(r'\\begin\s*\{(figure|table)\*?\}[\s\S]*?\\end\s*\{\1\*?\}', re.I)


def _strip_command_arg(text, command):
    out, pos = [], 0
    pat = re.compile(r'\\' + command + r'\*?(?:\[[^\]]*\])?(?=\s*\{)')
    for m in pat.finditer(text):
        if m.start() < pos:
            continue
        out.append(text[pos:m.start()])
        grp = brace_group(text, m.end())
        if grp is None:
            pos = m.end()
        else:
            pos = grp[1]
    out.append(text[pos:])
    return "".join(out)


def _strip_non_prose(body):
    cleaned = FLOAT_ENV.sub("\n", body)
    cleaned = _strip_command_arg(cleaned, "caption")
    cleaned = _strip_command_arg(cleaned, "footnote")
    return cleaned


def density(body, tex=True):
    clean_body = _strip_non_prose(body)
    paragraphs = sum(bool(re.search(r'\w', prose(p))) for p in re.split(r'\n\s*\n|\\par\b', clean_body))
    sentences = count_sentences(clean_body)
    if paragraphs and not sentences:
        sentences = paragraphs
    display_eqs = len(DISPLAY.findall(clean_body.replace("$$", ""))) + clean_body.count("$$") // 2
    cit_groups = len(re.findall(CITATION, clean_body)) + len(BRACKET_CITATION.findall(clean_body))
    fig_tab_refs = len(FIG_TAB_REF.findall(clean_body))
    scale = (10.0 / sentences) if sentences else 0.0
    return {
        "word_count": count_prose_words(body, tex=tex),
        "paragraph_count": paragraphs,
        "density_metrics": {
            "sentences_per_paragraph": round(sentences / paragraphs, 2) if paragraphs else 0.0,
            "citation_groups_per_10_sentences": round(cit_groups * scale, 2),
            "display_equations_per_10_sentences": round(display_eqs * scale, 2),
            "figure_table_refs_per_10_sentences": round(fig_tab_refs * scale, 2),
        },
    }


def section_dna(text=None, tex=True):
    spans = []
    if text is not None:
        # Plain text and pdftotext commonly use a bare, numbered section title.
        lines = []
        for line in text.splitlines():
            title = clean_heading(line)
            if not line.startswith(("#", "\\")) and (title in {"references", "bibliography", "appendix"} or
                    any(re.fullmatch(pattern, title) for pattern in SECTIONS.values())):
                line = "# " + line
            lines.append(line)
        spans = list(_section_spans("\n".join(lines)))
    dna = {}
    for name, pattern in SECTIONS.items():
        key = SECTION_NAMES.get(name, name)
        bodies = matched_section_bodies(spans, pattern)
        entry = empty_section()
        if bodies:
            entry.update(density("\n\n".join(bodies), tex=tex))
        dna[key] = entry
    return dna


def pdf_text(path):
    binary = shutil.which("pdftotext")
    if binary:
        try:
            data = subprocess.run([binary, "-enc", "UTF-8", str(path.resolve()), "-"],
                                  capture_output=True, timeout=30, check=True).stdout.decode("utf-8")
            if len(re.findall(r'[^\W\d_]', data)) >= 10 and not re.search(r'[\x00-\x08\ufffd]', data):
                return data
        except (subprocess.SubprocessError, OSError, UnicodeError):
            pass
    return None


def _header_title(header, suffix):
    if suffix == ".tex":
        command = re.search(r'\\title\s*(?=\{)', header)
        group = brace_group(header, command.end()) if command else None
        return prose(group[0]) if group else ""
    first = next((ln.strip(" #\t") for ln in header.splitlines() if ln.strip()), "")
    if first and not any(re.fullmatch(p, clean_heading(first)) for p in SECTIONS.values()):
        return first[:300]
    return ""


def pdf_header_text(path):
    """Read only PDF metadata or page-1 title header before deciding whether to parse full text."""
    chunks = []
    pdfinfo = shutil.which("pdfinfo")
    if pdfinfo:
        try:
            info = subprocess.run([pdfinfo, str(path.resolve())],
                                  capture_output=True, timeout=15, check=True).stdout.decode("utf-8", "replace")
            for line in info.splitlines():
                if line.lower().startswith(("title:", "subject:", "keywords:")):
                    chunks.append(line.split(":", 1)[1].strip())
        except (subprocess.SubprocessError, OSError):
            pass
    pdftotext = shutil.which("pdftotext")
    if pdftotext:
        try:
            page1 = subprocess.run([pdftotext, "-f", "1", "-l", "1", "-enc", "UTF-8", str(path.resolve()), "-"],
                                   capture_output=True, timeout=15, check=True).stdout.decode("utf-8", "replace")
            head = re.split(r'\b(?:abstract|1\.?\s+introduction)\b', page1[:2048], maxsplit=1, flags=re.I)[0]
            chunks.append(head[:1024])
        except (subprocess.SubprocessError, OSError):
            pass
    return "\n".join(c for c in chunks if c)


def _local_exemplar_excluded(path, exclusions):
    if not exclusions:
        return False
    blocked, fragments = exclusion_parts(exclusions)
    uri = path.resolve().as_uri()
    values = [str(path), str(path.resolve()), path.name, path.stem, uri]
    if matches_exclusion(values, blocked, fragments):
        return True
    with path.open("rb") as fh:
        header = fh.read(2048).decode("utf-8", "replace")
    suffix = path.suffix.lower()
    title = _header_title(header, suffix)
    values.extend((title, header))
    if matches_exclusion(values, blocked, fragments):
        return True
    if suffix == ".pdf":
        pdf_head = pdf_header_text(path)
        if pdf_head and matches_exclusion([_header_title(pdf_head, ".txt"), pdf_head], blocked, fragments):
            return True
    return False


def user_exemplar(value, exclusions=None):
    path = Path(value).expanduser()
    if not path.is_file():
        arxiv = next((k[6:] for k in identifiers(value) if k.startswith("arxiv:")), None)
        if not arxiv or not re.fullmatch(r'(?:(?:https?://)?(?:www\.)?arxiv\.org/(?:abs|pdf|html)/|arxiv:\s*)?'
                                         + re.escape(arxiv) + r'(?:v\d+)?(?:\.pdf)?(?:[?#].*)?', value, re.I):
            raise ValueError(f"expected local exemplar or arXiv ID/URL: {value}")
        if matches_exclusion([value, "arXiv:" + arxiv, "https://arxiv.org/abs/" + arxiv],
                            *exclusion_parts(exclusions or [])):
            return None
        return dict(title="arXiv:" + arxiv, source="user", arxiv_id=arxiv,
                    venue="arXiv", url="https://arxiv.org/abs/" + arxiv)
    suffix = path.suffix.lower()
    if suffix not in {".tex", ".md", ".txt", ".pdf"}:
        raise ValueError(f"unsupported exemplar: {path}")
    if _local_exemplar_excluded(path, exclusions or []):
        return None
    text = pdf_text(path) if suffix == ".pdf" else path.read_text(encoding="utf-8-sig")
    title = path.stem
    if text:
        if suffix == ".tex":
            text = strip_comments(text)
        command = re.search(r'\\title\s*(?=\{)', text)
        group = brace_group(text, command.end()) if command else None
        if group:
            title = prose(group[0])
        elif suffix != ".tex":
            first = next((ln.strip(" #\t") for ln in text.splitlines() if ln.strip()), "")
            if first and not any(re.fullmatch(p, clean_heading(first)) for p in SECTIONS.values()):
                title = first[:300]
    row = dict(title=title, filename=path.stem, source="user", path=str(path),
               section_dna=section_dna(text, tex=(suffix == ".tex")))
    if text:
        # Only read declared identifiers from the header, never the bibliography.
        header = re.split(r'\\(?:section|begin\{abstract\}|bibliography)|^#{1,6}\s+(?:abstract|references)\b',
                          text[:2048], maxsplit=1, flags=re.I | re.M)[0]
        for line in header.splitlines():
            if re.match(r'^\s*(?:doi\s*:|arxiv\s*:|https?://(?:doi\.org|arxiv\.org)/)', line, re.I):
                for key in identifiers(line):
                    kind, value = key.split(":", 1)
                    row["arxiv_id" if kind == "arxiv" else kind] = value
    if suffix == ".pdf":
        row["needs_agent_pdf_read"] = text is None
    if exclusions and matches_exclusion([title, *(v for k, v in row.items() if k in ("doi", "arxiv_id", "url") and v)],
                                        *exclusion_parts(exclusions)):
        return None
    return row


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def validate_section_dna(value):
    if not isinstance(value, dict) or set(value) != set(SCHEMA_SECTIONS):
        raise ValueError("offline section_dna must contain exactly the six schema sections")
    result = {}
    metric_names = ("sentences_per_paragraph", "citation_groups_per_10_sentences",
                    "display_equations_per_10_sentences", "figure_table_refs_per_10_sentences")
    for section in SCHEMA_SECTIONS:
        entry = value[section]
        if not isinstance(entry, dict) or set(entry) | {"word_count"} != set(empty_section()):
            raise ValueError(f"offline section_dna.{section} has invalid fields")
        for field in ("paragraph_count", "word_count"):
            count = entry.get(field, 0)
            if type(count) is not int or count < 0:
                raise ValueError(f"offline section_dna.{section}.{field} must be a non-negative integer")
        if not isinstance(entry["rhetorical_moves"], list) or any(item not in SCHEMA_MOVES for item in entry["rhetorical_moves"]):
            raise ValueError(f"offline section_dna.{section}.rhetorical_moves contains an invalid value")
        if not isinstance(entry["transition_patterns"], list) or len(set(entry["transition_patterns"])) != len(entry["transition_patterns"]):
            raise ValueError(f"offline section_dna.{section}.transition_patterns must be a unique array")
        if any(not isinstance(item, str) or not TRANSITION.fullmatch(item) for item in entry["transition_patterns"]):
            raise ValueError(f"offline section_dna.{section}.transition_patterns contains an invalid value")
        if not isinstance(entry["special_devices"], list) or len(set(entry["special_devices"])) != len(entry["special_devices"]):
            raise ValueError(f"offline section_dna.{section}.special_devices must be a unique array")
        if any(item not in SCHEMA_DEVICES for item in entry["special_devices"]):
            raise ValueError(f"offline section_dna.{section}.special_devices contains an invalid value")
        metrics = entry["density_metrics"]
        if not isinstance(metrics, dict) or set(metrics) != set(metric_names):
            raise ValueError(f"offline section_dna.{section}.density_metrics has invalid fields")
        if any(isinstance(metrics[name], bool) or not isinstance(metrics[name], (int, float)) or metrics[name] < 0
               for name in metric_names):
            raise ValueError(f"offline section_dna.{section}.density_metrics contains an invalid value")
        result[section] = {
            "word_count": entry.get("word_count", 0),
            "paragraph_count": entry["paragraph_count"],
            "rhetorical_moves": list(entry["rhetorical_moves"]),
            "transition_patterns": list(entry["transition_patterns"]),
            "density_metrics": {name: metrics[name] for name in metric_names},
            "special_devices": list(entry["special_devices"]),
        }
    return result


def collect(args):
    exclusions = dedupe(args.exclude)
    has_user_exemplars = bool(args.user_exemplars)
    user_rows = [user_exemplar(value, exclusions) for value in args.user_exemplars]
    user_rows = [row for row in user_rows if row is not None]
    rows = list(user_rows)
    query = args.domain
    if args.fact_sheet:
        fact = load_json(args.fact_sheet)
        domain = fact.get("inferred_domain") if isinstance(fact, dict) else None
        if not isinstance(domain, dict):
            raise ValueError("expected inferred_domain in fact sheet")
        if not query:
            parts = []
            primary = str(domain.get("primary_area") or "").strip()
            if primary:
                parts.append(primary)
            for kw in (domain.get("keywords") or [])[:3]:
                kw_s = str(kw).strip()
                if kw_s and kw_s.casefold() not in primary.casefold():
                    parts.append(kw_s)
            query = " ".join(parts).strip() or None
    if args.offline_input:
        data = load_json(args.offline_input)
        if isinstance(data, dict):
            data = next((data[k] for k in ("exemplars", "candidates", "papers", "results", "items", "data")
                         if k in data), None)
        if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
            raise ValueError("expected an array of paper objects in --offline-input")
        for row in data:
            if "section_dna" in row:
                row = dict(row, section_dna=validate_section_dna(row["section_dna"]))
            rows.append(row)
        mode = "hybrid" if has_user_exemplars else "auto_scouted"
    elif has_user_exemplars and not (len(user_rows) < args.count and isinstance(query, str) and query.strip()):
        mode = "user_provided"
    else:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("provide --fact-sheet, --domain, --offline-input or --user-exemplars")
        sources = list(dict.fromkeys(s.strip().lower() for s in args.sources.split(",")))
        if not set(sources) <= API.keys():
            raise ValueError("unknown source in --sources")
        mode = "hybrid" if has_user_exemplars else "auto_scouted"
        for source in sources:
            try:
                rows.extend(dict(item, source=source) for item in search(source, query, args.since,
                                                                        min(100, max(20, 3 * args.count))))
            except (OSError, ValueError, ET.ParseError, KeyError, IndexError, TypeError, AttributeError) as exc:
                print(f"warning: {source}: {exc}", file=sys.stderr)
    return mode, rank(rows, exclusions, args.venues, args.target_venue, args.since), exclusions


def to_schema_exemplar(row, index):
    raw_id = row.get("doi") or (f"arxiv:{row['arxiv_id']}" if row.get("arxiv_id") else None) or row.get("id")
    ex_id = re.sub(r'\s+', '-', str(raw_id or f"exemplar-{index + 1}").strip())
    url = str(row.get("url") or "").strip()
    if not url and row.get("path"):
        url = Path(row["path"]).resolve().as_uri()
    elif not url and row.get("arxiv_id"):
        url = f"https://arxiv.org/abs/{row['arxiv_id']}"
    elif not url and row.get("doi"):
        url = f"https://doi.org/{row['doi']}"
    elif not url:
        url = None
    suffix = Path(row["path"]).suffix.lower() if row.get("path") else ""
    if suffix == ".tex":
        source_type = "tex"
    elif suffix == ".md":
        source_type = "markdown"
    elif suffix == ".txt":
        source_type = "text"
    elif suffix == ".pdf":
        source_type = "pdf"
    elif row.get("arxiv_id") or (url and "arxiv.org" in url.casefold()):
        source_type = "arxiv"
    else:
        source_type = row.get("source_type")
    year = row.get("year")
    year_match = re.match(r"\d{4}", str(year)) if year is not None else None
    year_int = int(year_match[0]) if year_match and 1900 <= int(year_match[0]) <= 9999 else None
    if year_int is None or url is None or source_type is None:
        print(f"warning: exemplar {ex_id} is missing year or url. Manual or retrieval completion is required.",
              file=sys.stderr)
    dna = validate_section_dna(row["section_dna"]) if row.get("section_dna") else section_dna()
    section_total = sum(section["word_count"] for section in dna.values())
    raw_total = row.get("total_word_count")
    if raw_total is not None:
        if type(raw_total) is not int or raw_total < 0:
            raise ValueError(f"exemplar {ex_id} total_word_count must be a non-negative integer")
        total_words = section_total if section_total > 0 else raw_total
    else:
        total_words = section_total
    out = {
        "id": ex_id,
        "title": str(row.get("title") or f"Exemplar {index + 1}").strip(),
        "venue": str(row.get("venue") or "Unknown").strip(),
        "year": year_int,
        "url": url,
        "source_type": source_type,
        "why_direction_matched": str(row.get("why_direction_matched") or "Pending full-text direction verification by agent.").strip(),
        "section_dna": dna,
        "total_word_count": total_words,
    }
    if "main_body_pages" in row and row["main_body_pages"] is not None:
        pages = row["main_body_pages"]
        if isinstance(pages, bool) or not isinstance(pages, (int, float)) or pages < 0:
            raise ValueError(f"exemplar {ex_id} main_body_pages must be a non-negative number")
        out["main_body_pages"] = pages
    return out


def synthesize_contract(exemplars):
    consensus = {}
    for sk in SCHEMA_SECTIONS:
        if not exemplars:
            consensus[sk] = empty_section()
            continue
        entries = [e["section_dna"][sk] for e in exemplars]
        dm = {}
        for mk in ("sentences_per_paragraph", "citation_groups_per_10_sentences",
                   "display_equations_per_10_sentences", "figure_table_refs_per_10_sentences"):
            dm[mk] = round(median(float(entry["density_metrics"][mk]) for entry in entries), 2)
        consensus[sk] = {
            "paragraph_count": int(median(entry["paragraph_count"] for entry in entries)),
            "word_count": int(median(entry.get("word_count", 0) for entry in entries)),
            "rhetorical_moves": [],
            "transition_patterns": [],
            "density_metrics": dm,
            "special_devices": [],
        }
    return {
        "section_consensus": consensus,
        "anti_plagiarism_guardrails": {
            "abstract_patterns_only": True,
            "independent_terminology": True,
            "independent_evidence": True,
            "overlap_review_required": True,
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fact-sheet", type=Path)
    parser.add_argument("--domain")
    parser.add_argument("--venues", default="")
    parser.add_argument("--since", type=int, default=2023)
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--exclude", action="append", default=[])
    parser.add_argument("--user-exemplars", action="append", default=[])
    parser.add_argument("--offline-input", type=Path)
    parser.add_argument("--sources", default=",".join(API))
    parser.add_argument("--target-venue", default="CVPR")
    parser.add_argument("--out", type=Path, default=Path("./exemplar_outputs"))
    args = parser.parse_args(argv)
    if args.count < 1 or not 1 <= args.since <= 9999:
        parser.error("expected positive --count and four-digit year range for --since")
    try:
        mode, candidates, exclusions = collect(args)
        for row in candidates:
            if "section_dna" not in row:
                row["section_dna"] = section_dna()
        args.out.mkdir(parents=True, exist_ok=True)
        cand_report = dict(schema_version="3.1", selection_mode=mode, excluded_blind_targets=exclusions,
                           target_venue=args.target_venue, exemplars=candidates,
                           synthesized_style_contract=synthesize_contract(candidates[:args.count]))
        (args.out / "exemplar_candidates.json").write_text(
            json.dumps(cand_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        schema_exemplars = [to_schema_exemplar(r, i) for i, r in enumerate(candidates[:args.count])]
        dna_report = dict(schema_version="3.1", selection_mode=mode, excluded_blind_targets=exclusions,
                          target_venue=args.target_venue, exemplars=schema_exemplars,
                          synthesized_style_contract=synthesize_contract(schema_exemplars))
        (args.out / "exemplar_dna_skeleton.json").write_text(
            json.dumps(dna_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if len(schema_exemplars) < 3 and args.count >= 3:
            print(f"warning: only {len(schema_exemplars)} schema exemplar(s) selected. The schema requires 3 exemplars.",
                  file=sys.stderr)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
