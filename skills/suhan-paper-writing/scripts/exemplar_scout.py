#!/usr/bin/env python3
"""Rank paper exemplars and create a six-section style worksheet from available text."""
from __future__ import annotations

import argparse
from collections import Counter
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

from validate_paper_structure import (CITATION, CODE, DISPLAY, INLINE, NON_PROSE_ENV, PROSE_WORD,
                                      SECTIONS, brace_group, clean_heading, count_prose_words,
                                      partition_section_bodies, prose, strip_comments)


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


def _file_key(value):
    text = str(value).strip()
    if text.lower().startswith("file://"):
        parsed = urlsplit(text)
        raw_path = unquote(parsed.path)
        if raw_path:
            return "file:" + str(Path(raw_path).resolve()).casefold()
    if text.startswith(("/", "./", "../", "~")) or ("/" in text and not re.match(r'^[a-z]+://', text, re.I)):
        try:
            cand = Path(text).expanduser()
            if cand.exists() or text.startswith(("/", "./", "../", "~")):
                return "file:" + str(cand.resolve()).casefold()
        except OSError:
            pass
    return None


def exclusion_parts(exclusions):
    blocked, fragments = set(), set()
    for rule in exclusions:
        ids = identifiers(rule)
        fkey = _file_key(rule)
        if fkey:
            blocked.add(fkey)
        if ids:
            blocked.update(ids)
        elif not fkey and normalized(rule):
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
                                     headers={"User-Agent": "PaperWritingExemplarScout/3.2"})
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


def _plain_pages(text):
    # Embedded font glyphs may decode to control codes. Keep the page and line boundaries.
    text = re.sub(r'[\x00-\x08\x0b\x0e-\x1f\x7f]', ' ', text)
    pages = [p.strip().splitlines() for p in unicodedata.normalize("NFKC", text).split("\f") if p.strip()]
    edges = Counter(line.strip() for page in pages for line in set((page[0], page[-1])))
    cleaned = []
    for page in pages:
        lines = []
        for i, line in enumerate(page):
            line = line.strip()
            if not line or line.startswith("#"):
                lines.append(line)
                continue
            if (i in (0, len(page)-1) and edges[line] > 1 and len(line) < 150
                    or re.fullmatch(r'(?i)(?:page\s*)?[-–]?\s*\d+(?:\s*(?:of|/)\s*\d+|\.\d+)?\s*[-–]?', line)
                    or re.search(r'^(?:Proceedings of the |Published as a conference paper at |Preprint$)'
                                 r'|©\s*\d{4}\s+Association for Computational Linguistics', line, re.I)):
                continue
            lines.append(line)
        cleaned.append('\n'.join(lines).strip())
    return '\n'.join(cleaned)


def _partition(text, tex):
    pdf = not tex and '\f' in text
    if tex:
        text = strip_comments(text)
    else:
        text = _plain_pages(text)
    text = CODE.sub('\n', text)
    lines = []
    # PDF small caps can arrive as "R ELATED W ORK", with a detached section number.
    aliases = {normalized(t): t for t in (*SECTIONS, 'method', 'methods', 'related works',
               'approach', 'evaluation', 'conclusions', 'references', 'bibliography', 'appendix',
               'acknowledgments', 'acknowledgment', 'limitations', 'limitation')}
    current = None
    for line in text.splitlines():
        title = clean_heading(line)
        if not tex and not line.startswith(("#", "\\")):
            if line.isupper():
                # Resolve these before interpreting a standalone I or C as a Roman numeral.
                title = aliases.get(normalized(re.sub(r'^\d+\.?\s+', '', line)), title)
            # Some papers name the contribution itself instead of using "Method".
            if (current == 'related work' and line.isupper()
                    and normalized(title).endswith(('platform', 'architecture', 'framework', 'llm'))):
                title = 'method'
        bucket = next((k for k, p in SECTIONS.items() if re.fullmatch(p, title)), None)
        if not line.startswith(("#", "\\")) and (title in aliases.values() or bucket):
            if pdf and current == 'experiments' and bucket == 'methodology':
                continue
            current = bucket
            line = "# " + title
        lines.append(line)
    return partition_section_bodies("\n".join(lines), SECTIONS)


def _pdf_paragraphs(body):
    """Discard isolated labels and table columns around long PDF prose blocks."""
    body = re.sub(r'(?<=[A-Za-z])-\s*\n\s*(?=[a-z])', '', body)
    blocks = [p.strip() for p in re.split(r'\n\s*\n', body) if p.strip()]
    long_prose = any(len(PROSE_WORD.findall(p)) >= 50 for p in blocks)
    fragments = [len(p) < 250 and not re.search(r'[.!?。！？]["”]?$|[\u3400-\u9fff]', p) for p in blocks]
    for i, block in enumerate(blocks):
        if re.match(r'^(?:Figure|Table) \d+[:.]', block):
            # A caption and the following paragraph can be emitted as one block.
            _, boundary, block = block.partition('.\n')
            if not boundary or not block.strip():
                continue
        if long_prose:
            words = PROSE_WORD.findall(block)
            # Runs of short, unfinished strings are characteristic of diagrams and table rows.
            if (fragments[i] and (i and fragments[i-1] or i+1 < len(blocks) and fragments[i+1])
                    or block.endswith(('...', '…'))):
                continue
            if re.match(r'^(?:Image|Instruction|Step)\s*\d*\s*:', block, re.I):
                continue
            if len(words) < 6 and not re.search(r'[!?。！？]|[a-z]\.$', block):
                continue
            if (len(words) < 50 and (block.startswith(('...', '…')) or re.search(r'[↑↓]', block)
                    or len(re.findall(r'\d+', block)) > len(words) / 3
                    or len(re.findall(r'\b[a-z]{2,}\b|[\u3400-\u9fff]', block)) < len(words) / 3)):
                continue
        yield block


def extract_sections_text(text, tex=True) -> dict[str, list[str]]:
    partitioned = _partition(text, tex)
    pdf = not tex and '\f' in text
    sections = {name: [] for name in SCHEMA_SECTIONS}
    for name, bodies in partitioned.items():
        paragraphs = sections[SECTION_NAMES.get(name, name)]
        for body in bodies:
            body = NON_PROSE_ENV.sub('\n\n', body)
            body = re.sub(r'^[ \t]*(?:#{1,6}\s+.*|\|.*\|)[ \t]*$', '\n', body, flags=re.M)
            body = INLINE.sub(' ', body)
            for paragraph in _pdf_paragraphs(body) if pdf else re.split(r'\n\s*\n|\\par\b', body):
                paragraph = re.sub(r'(?<=[A-Za-z])[-\u00ad]\s*\n\s*(?=[a-z])', '', paragraph)
                paragraph = re.sub(r'(?<=[\u3400-\u9fff。，])\s*\n\s*(?=[\u3400-\u9fff])', '', paragraph)
                clean = prose(BRACKET_CITATION.sub('', paragraph))
                clean = re.sub(r'\s+([.,;:!?。，、；：！？])', r'\1', clean)
                if PROSE_WORD.search(clean):
                    paragraphs.append(clean)
    if pdf and any(len(PROSE_WORD.findall(p)) >= 80 for p in sections["abstract"]):
        # In two-column proceedings the adjacent diagram may sit between Abstract and Introduction.
        sections["abstract"] = [p for p in sections["abstract"] if len(PROSE_WORD.findall(p)) >= 40]
    return sections


def section_dna(text=None, tex=True):
    partitioned = _partition(text or "", tex)
    dna = {}
    for name in SECTIONS:
        key = SECTION_NAMES.get(name, name)
        bodies = partitioned[name]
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
            if len(re.findall(r'[^\W\d_]', data)) >= 10 and not re.search(r'[\x00\ufffd]', data):
                return data
        except (subprocess.SubprocessError, OSError, UnicodeError):
            pass
    return None


def _header_title(header, suffix):
    if suffix == ".tex":
        command = re.search(r'\\title\s*(?=\{)', header)
        group = brace_group(header, command.end()) if command else None
        return prose(group[0]) if group else ""
    if suffix == '.pdf':
        header = re.sub(r'(?im)^preprint\s*', '', header).strip()
        lines = header.splitlines()
        if len(lines) >= 2 and lines[1].strip() and not re.search(r'[\d@*]', lines[1]):
            return ' '.join(lines[:2])[:300]
    first = next((ln.strip(" #\t") for ln in header.splitlines() if ln.strip()), "")
    if first and not any(re.fullmatch(p, clean_heading(first)) for p in SECTIONS.values()):
        return first[:300]
    return ""


def pdf_header_text(path, check_arxiv=False):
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
            page1 = subprocess.run([pdftotext, "-f", "1", "-l", "1", "-W", "1200", "-H", "160",
                                    "-enc", "UTF-8", str(path.resolve()), "-"],
                                   capture_output=True, timeout=15, check=True).stdout.decode("utf-8", "replace")
            head = re.split(r'\b(?:abstract|1\.?\s+introduction)\b', page1[:2048], maxsplit=1, flags=re.I)[0]
            chunks.append(head[:1024])
            if check_arxiv:
                # arXiv stamps run vertically along the left page margin, outside the title crop.
                margin = subprocess.run([pdftotext, "-f", "1", "-l", "1", "-W", "65", "-H", "1000",
                                         "-enc", "UTF-8", str(path.resolve()), "-"],
                                        capture_output=True, timeout=15, check=True).stdout.decode("utf-8", "replace")
                chunks.extend("arXiv:" + identifier for identifier in ARXIV.findall(margin))
        except (subprocess.SubprocessError, OSError):
            pass
    return "\n".join(c for c in chunks if c)


def _harvest_header_ids(path, extra_exclusions):
    if extra_exclusions is None:
        return
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        header = pdf_header_text(path, check_arxiv=True)
    else:
        try:
            with path.open("rb") as fh:
                header = fh.read(2048).decode("utf-8-sig", "replace")
        except OSError:
            return
    header = re.split(r'\\(?:section|begin\{abstract\}|bibliography)|^(?:#{1,6}\s+)?(?:abstract|references)\b',
                      header, maxsplit=1, flags=re.I | re.M)[0]
    for key in identifiers(header):
        if key.startswith(("doi:", "arxiv:")):
            extra_exclusions.append(key.split(":", 1)[1])


def _local_header(path, exclusions, extra_exclusions=None):
    """Return only header metadata, or None if the path or header is excluded."""
    blocked, fragments = exclusion_parts(exclusions)
    uri = path.resolve().as_uri()
    fkey = "file:" + str(path.resolve()).casefold()
    # Match explicit path/URI exclusions on the full path, but match title fragments only on filename/header
    # so saving reference papers inside a project folder named after the target does not false-exclude them.
    if (fkey in blocked or matches_exclusion([str(path), str(path.resolve()), uri], blocked, set())
            or matches_exclusion([path.name, path.stem], blocked, fragments)):
        _harvest_header_ids(path, extra_exclusions)
        return None
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        header = pdf_header_text(path, check_arxiv=any(k.startswith("arxiv:") for k in blocked))
    else:
        with path.open("rb") as fh:
            header = fh.read(2048).decode("utf-8-sig", "replace")
            # A long package preamble can push the title beyond the initial header.
            if (suffix == ".tex" and r"\documentclass" in header and not _header_title(header, suffix)
                    and not re.search(r'\\(?:begin\s*\{document\}|section\b)', header)):
                for line in fh:
                    header += line.decode("utf-8", "replace")
                    if (re.search(r'\\(?:begin\s*\{document\}|section\b)', header)
                            or _header_title(header, suffix)):
                        break
    header = re.split(r'\\(?:section|begin\{abstract\}|bibliography)|^(?:#{1,6}\s+)?(?:abstract|references)\b',
                      header, maxsplit=1, flags=re.I | re.M)[0]
    title = _header_title(header, suffix)
    # For Markdown/text notes, avoid matching target title mentions inside free body paragraphs.
    check_values = [title] if suffix in {".md", ".txt"} and title else [title, header]
    if suffix in {".md", ".txt"}:
        meta_lines = "\n".join(ln for ln in header.splitlines()
                               if re.match(r'^\s*(?:#|doi\s*:|arxiv\s*:|url\s*:|https?://)', ln, re.I))
        check_values.append(meta_lines)
    if matches_exclusion(check_values, blocked, fragments):
        if extra_exclusions is not None:
            for key in identifiers(header):
                if key.startswith(("doi:", "arxiv:")):
                    extra_exclusions.append(key.split(":", 1)[1])
        return None
    return header


def user_exemplar(value, exclusions=None, *, metadata_only=False, extra_exclusions=None):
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
    header = _local_header(path, exclusions or [], extra_exclusions=extra_exclusions)
    if header is None:
        return None
    title = _header_title(header, suffix) or path.stem
    row = dict(title=title, filename=path.stem, source="user", path=str(path))
    for line in header.splitlines():
        if re.match(r'^\s*(?:doi\s*:|arxiv\s*:|https?://(?:doi\.org|arxiv\.org)/)', line, re.I):
            for key in identifiers(line):
                kind, value = key.split(":", 1)
                row["arxiv_id" if kind == "arxiv" else kind] = value
    if not metadata_only:
        _read_local(row)
    return row


def _read_local(row):
    path = Path(row["path"])
    tex = path.suffix.lower() == ".tex"
    if path.suffix.lower() == ".pdf":
        text = pdf_text(path)
        row["needs_agent_pdf_read"] = text is None
    else:
        text = path.read_text(encoding="utf-8-sig")
    row["section_dna"] = section_dna(text, tex=tex)
    return text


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


def collect(args, section_texts=None):
    exclusions = dedupe(args.exclude)
    extra_exclusions = []
    has_user_exemplars = bool(args.user_exemplars)
    user_rows = [user_exemplar(value, exclusions, metadata_only=True, extra_exclusions=extra_exclusions)
                 for value in args.user_exemplars]
    user_rows = [row for row in user_rows if row is not None]
    effective_exclusions = dedupe(exclusions + extra_exclusions)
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
    candidates = rank(rows, effective_exclusions, args.venues, args.target_venue, args.since)
    # Resolve transitive blind aliases before any full-text access. Offline metadata
    # alone must never authorize opening an arbitrary path.
    local_paths = {row["path"] for row in user_rows if "path" in row}
    for index, row in enumerate(candidates):
        if row.get("path") in local_paths:
            text = _read_local(row)
            if text and section_texts is not None and index < args.count:
                section_texts[index] = extract_sections_text(text, tex=Path(row["path"]).suffix.lower() == ".tex")
    return mode, candidates, exclusions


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
        total_words = max(raw_total, section_total)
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
        section_texts = {}
        mode, candidates, exclusions = collect(args, section_texts)
        for row in candidates:
            if "section_dna" not in row:
                row["section_dna"] = section_dna()
        args.out.mkdir(parents=True, exist_ok=True)
        cand_report = dict(schema_version="3.2", selection_mode=mode, excluded_blind_targets=exclusions,
                           target_venue=args.target_venue, exemplars=candidates,
                           synthesized_style_contract=synthesize_contract(candidates[:args.count]))
        (args.out / "exemplar_candidates.json").write_text(
            json.dumps(cand_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        schema_exemplars = [to_schema_exemplar(r, i) for i, r in enumerate(candidates[:args.count])]
        dna_report = dict(schema_version="3.2", selection_mode=mode, excluded_blind_targets=exclusions,
                          target_venue=args.target_venue, exemplars=schema_exemplars,
                          synthesized_style_contract=synthesize_contract(schema_exemplars))
        (args.out / "exemplar_dna_skeleton.json").write_text(
            json.dumps(dna_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        section_report = dict(schema_version="3.2", selection_mode=mode,
                              excluded_blind_targets=exclusions, exemplars=[])
        for i, sample in enumerate(schema_exemplars):
            entry = {k: sample[k] for k in ("id", "title", "venue", "year", "url", "source_type")}
            sections = section_texts.get(i, {key: [] for key in SCHEMA_SECTIONS})
            entry["sections"] = sections
            entry["section_word_counts"] = {key: len(PROSE_WORD.findall(" ".join(parts)))
                                            for key, parts in sections.items()}
            section_report["exemplars"].append(entry)
        (args.out / "exemplar_sections.json").write_text(
            json.dumps(section_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if len(schema_exemplars) < 3 and args.count >= 3:
            print(f"warning: only {len(schema_exemplars)} schema exemplar(s) selected. The schema requires 3 exemplars.",
                  file=sys.stderr)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
