#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-dependency deliverable auditor for suhan-paper-research (v1.6).

Checks three invariants across a formal research project directory:
1. Local Markdown links: zero broken relative file links across all active .md files.
2. Citation integrity (optional --papers-json & --bib): 100% alignment between JSON
   paper IDs / BibTeX keys and P\\d+ references in Markdown deliverables.
3. Clean-workspace / tmp-archive hygiene: detects multiple superseded vX.XXXX versions
   of the same stem or lingering legacy/deprecated folders/files in the active tree.
Optionally checks plain-language reports, review evidence and verdict alignment.
"""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

import research_gate

VERSION_RE = re.compile(r"^(?P<stem>.+?)_v(?P<major>\d+)\.(?P<minor>\d{4})(?P<ext>\.[^./]+)?$")
LEGACY_PATTERNS = ("历史保留", "历史版本", "old_", "_old", "deprecated", "superseded", ".bak")
LINK_RE = re.compile(r"\]\(([^)]+)\)")
# Match explicit bracket paper citations like [P1], [P41] (all >= 1) and parenthetical/bold citations (P41), **P41** (> 1, skipping P0/P1 priorities & P50/P95/P99 percentiles).
PAPER_BRACKET_CITE_RE = re.compile(r"\[P0*(\d+)\]")
PAPER_CITE_RE = re.compile(r"(?:\(|（|\*\*)P0*(\d+)(?:\)|）|\s|\*)")
PERCENTILE_IGNORE = {50, 90, 95, 99}
BIB_KEY_RE = re.compile(r"@\w+\{([^,\s]+),")
BIB_ID_RE = re.compile(r"Survey ID:\s*(P\d+)")


def active_markdown(project_dir):
    return sorted(p for p in project_dir.rglob("*.md") if p.is_file() and
                  not any(part == "tmp" or part.startswith(".") for part in p.relative_to(project_dir).parts))


def audit_links(project_dir: Path):
    broken = []
    md_files = active_markdown(project_dir)
    for md in md_files:
        text = md.read_text(encoding="utf-8", errors="replace")
        for raw_link in LINK_RE.findall(text):
            link = raw_link.strip()
            if not link or link.startswith(("http://", "https://", "#", "mailto:", "file://")):
                continue
            path_part = link.split("#", 1)[0].split("?", 1)[0]
            if not path_part:
                continue
            target = (md.parent / path_part).resolve()
            if not target.exists():
                broken.append({"file": str(md.relative_to(project_dir)), "link": raw_link})
    return len(md_files), broken


def audit_citations(project_dir: Path, papers_json: Path, bib_file: Path):
    issues = {}
    data = json.loads(papers_json.read_text(encoding="utf-8"))
    papers = data.get("papers") if isinstance(data, dict) else data
    if not isinstance(papers, list) or not all(isinstance(p, dict) for p in papers):
        raise ValueError("--papers-json 必须含论文对象列表")
    for p in papers:
        if any(p.get(k) is not None and not isinstance(p[k], str) for k in ("id", "paper_id", "bibtex_key")):
            raise ValueError("论文编号和 BibTeX 键必须为字符串")
    json_ids = {pid for p in papers if (pid := p.get("id") or p.get("paper_id"))}
    json_keys = {p["bibtex_key"] for p in papers if p.get("bibtex_key")}

    bib_text = bib_file.read_text(encoding="utf-8")
    bib_active = "\n".join(re.sub(r"(?<!\\)%.*$", "", line) for line in bib_text.splitlines())
    bib_keys = set(BIB_KEY_RE.findall(bib_active))
    bib_ids = set(BIB_ID_RE.findall(bib_active))

    if len(papers) > 0 and len(bib_keys) == 0:
        issues["empty_bib_file"] = "BibTeX 文件为空或缺少合法文献条目"
    if json_keys:
        missing_keys = sorted(json_keys - bib_keys)
        extra_keys = sorted(bib_keys - json_keys)
        if missing_keys:
            issues["missing_bib_keys"] = missing_keys
        if extra_keys:
            issues["extra_bib_keys"] = extra_keys
    elif len(papers) > 0 and len(bib_keys) < len(papers):
        issues["bib_count_mismatch"] = f"JSON 含 {len(papers)} 篇论文，但 BibTeX 仅含 {len(bib_keys)} 条"
    if bib_ids and json_ids:
        missing_ids = sorted(json_ids - bib_ids)
        if missing_ids:
            issues["missing_bib_survey_ids"] = missing_ids

    json_nums = {int(pid[1:]) for pid in json_ids if pid.startswith("P") and pid[1:].isdigit()}
    orphan_by_file = {}
    for md in active_markdown(project_dir):
        text = md.read_text(encoding="utf-8", errors="replace")
        cited_nums = {
            int(m) for m in PAPER_BRACKET_CITE_RE.findall(text)
            if int(m) >= 1 and int(m) not in PERCENTILE_IGNORE
        } | {
            int(m) for m in PAPER_CITE_RE.findall(text)
            if int(m) > 1 and int(m) not in PERCENTILE_IGNORE
        }
        orphans = sorted(f"P{n}" for n in (cited_nums - json_nums))
        if orphans:
            orphan_by_file[str(md.relative_to(project_dir))] = orphans
    if orphan_by_file:
        issues["orphan_paper_ids"] = orphan_by_file

    return {
        "json_papers": len(json_ids),
        "bib_keys": len(bib_keys),
        "bib_survey_ids": len(bib_ids),
        "issues": issues,
    }


def audit_cleanliness(project_dir: Path):
    version_groups = defaultdict(list)
    legacy_hits = []

    for item in sorted(project_dir.rglob("*")):
        rel_parts = item.relative_to(project_dir).parts
        if any(part.startswith(".") or part == "tmp" for part in rel_parts):
            continue
        name_lower = item.name.lower()
        if any(pat in name_lower or pat in item.name for pat in LEGACY_PATTERNS):
            legacy_hits.append(str(item.relative_to(project_dir)))
        if item.is_file():
            m = VERSION_RE.match(item.name)
            if m:
                key = (str(item.parent.relative_to(project_dir)), m.group("stem"), m.group("ext") or "")
                ver = (int(m.group("major")), int(m.group("minor")))
                version_groups[key].append((ver, item.name))

    duplicate_versions = []
    for (rel_dir, stem, ext), entries in sorted(version_groups.items()):
        if len(entries) > 1:
            entries.sort()
            duplicate_versions.append({
                "dir": rel_dir,
                "stem": f"{stem}{ext}",
                "versions": [name for _, name in entries],
                "suggested_archive_to_tmp": [name for _, name in entries[:-1]],
            })
    return duplicate_versions, legacy_hits


def main(argv=None):
    parser = argparse.ArgumentParser(description="Audit formal research deliverables (links, citations, tmp hygiene).")
    parser.add_argument("--project-dir", required=True, help="Path to active formal project directory")
    parser.add_argument("--papers-json", help="Optional path to papers_v1.xxxx.json")
    parser.add_argument("--bib", help="Optional path to references_v1.xxxx.bib")
    parser.add_argument("--check-plain-language", action="store_true")
    parser.add_argument("--verdict", type=Path)
    parser.add_argument("--anchor-year", type=research_gate.anchor_year_arg, default=2026)
    parser.add_argument("--min-2026-formal", type=research_gate.min_formal_arg, default=2)
    parser.add_argument("--min-core-painpoints", type=research_gate.core_count_arg, default=3)
    parser.add_argument("--max-core-painpoints", type=research_gate.core_count_arg, default=4)
    parser.add_argument("--strict-ccf-a", action="store_true")
    parser.add_argument("--json", action="store_true", help="Output structured JSON")
    args = parser.parse_args(argv)
    try:
        return run_audit(args)
    except (OSError, ValueError) as exc:
        if args.json:
            print(json.dumps({"ok": False, "errors": [str(exc)]}, ensure_ascii=False))
        else:
            print(f"Error: {exc}", file=sys.stderr)
        return 2


def run_audit(args):
    project_dir = Path(args.project_dir).expanduser().resolve()
    if not project_dir.is_dir():
        raise ValueError(f"project directory not found: {project_dir}")
    papers_path = Path(args.papers_json).expanduser().resolve() if args.papers_json else None
    bib_path = Path(args.bib).expanduser().resolve() if args.bib else None
    for path in (papers_path, bib_path):
        if path is not None and not path.is_file():
            raise ValueError(f"file not found: {path}")

    md_count, broken_links = audit_links(project_dir)
    duplicate_versions, legacy_hits = audit_cleanliness(project_dir)
    citation_report = None
    if papers_path and bib_path:
        citation_report = audit_citations(project_dir, papers_path, bib_path)
    elif papers_path and not args.verdict:
        research_gate.load_papers(papers_path)

    review = None
    reports = []
    missing_reports_error = None
    verdict = research_gate.load_verdict(args.verdict.expanduser()) if args.verdict else None
    papers_index = research_gate.load_papers(papers_path) if (papers_path and verdict) else None
    if verdict:
        review = research_gate.evaluate_review(
            verdict, papers_index, args.anchor_year, args.min_2026_formal, args.strict_ccf_a,
            min_core_painpoints=args.min_core_painpoints,
            max_core_painpoints=args.max_core_painpoints,
        )
    if args.check_plain_language or verdict:
        for md in active_markdown(project_dir):
            if md.name.lower() in ("readme.md", "changelog.md"):
                continue
            reports.append(research_gate.check_report(
                md, verdict=verdict, papers=papers_index, anchor_year=args.anchor_year,
                plain=args.check_plain_language
            ))
        if not reports:
            missing_reports_error = "missing_deliverable_reports: 正式目录中未找到任何待审计的用户 Markdown 报告"

    ok = (
        len(broken_links) == 0
        and len(duplicate_versions) == 0
        and len(legacy_hits) == 0
        and (citation_report is None or len(citation_report["issues"]) == 0)
        and (review is None or review["ok"])
        and missing_reports_error is None
        and all(report["ok"] for report in reports)
    )

    result = {
        "ok": ok,
        "project_dir": str(project_dir),
        "markdown_files_checked": md_count,
        "broken_local_links": broken_links,
        "duplicate_version_groups": duplicate_versions,
        "legacy_naming_hits": legacy_hits,
        "citations": citation_report,
    }
    if review is not None:
        result["review"] = review
    if args.check_plain_language or verdict:
        result["reports"] = reports
        if missing_reports_error is not None:
            result["missing_deliverable_reports"] = missing_reports_error

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] Deliverable Audit: {project_dir}")
        print(f"  Markdown files checked : {md_count}")
        print(f"  Broken local links     : {len(broken_links)}")
        for item in broken_links:
            print(f"    - {item['file']} -> {item['link']}")
        print(f"  Duplicate versions     : {len(duplicate_versions)}")
        for grp in duplicate_versions:
            print(f"    - {grp['dir']}/{grp['stem']}: {grp['versions']} (archive: {grp['suggested_archive_to_tmp']})")
        print(f"  Legacy naming hits     : {len(legacy_hits)}")
        for hit in legacy_hits:
            print(f"    - {hit}")
        if citation_report is not None:
            print(f"  Citations              : JSON={citation_report['json_papers']}, BibKeys={citation_report['bib_keys']}, BibIDs={citation_report['bib_survey_ids']}, Issues={len(citation_report['issues'])}")
            for k, v in citation_report["issues"].items():
                print(f"    - {k}: {v}")
        if review is not None:
            print(f"  审稿裁决 {review['effective_decision']}（{review['aggregate_score']} 分）")
            for error in review["errors"]:
                print(f"    - {error}")
        if missing_reports_error is not None:
            print(f"  [FAIL] {missing_reports_error}")
        for report in reports:
            print(f"  [{'PASS' if report['ok'] else 'FAIL'}] {report['report']}")
            for error in report["errors"]:
                print(f"    - {error}")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
