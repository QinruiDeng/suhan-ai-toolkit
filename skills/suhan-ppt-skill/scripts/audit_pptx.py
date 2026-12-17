#!/usr/bin/env python3
"""Audit explicit OOXML fonts, source lines and leftover template text."""
import argparse
import json
import os
import posixpath
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
EA = {
    "Microsoft YaHei", "微软雅黑", "Microsoft YaHei UI",
    "DengXian", "等线", "DengXian Light",
    "KaiTi", "楷体", "SimHei", "黑体", "SimSun", "宋体", "FangSong", "仿宋",
}
LATIN = re.compile("[A-Za-z0-9]")
HAN = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U000323af]")
JUNK = re.compile(r"这里输入|待填写|xxx|lorem\s+ipsum|点击此处|单击此处|\bTODO\b", re.I)
PLACEHOLDER = re.compile(r"\[[^\[\]\n]*[a-zA-Z\u3400-\u9fff][^\[\]\n]*\]")
LOCATOR = re.compile(r"(?:图|表|第)\s*\d+(?:\.\d+)*(?:\s*[章节页])?|(?:fig(?:ure)?|table|sec(?:tion)?|pp?|page)\.?\s*\d+|\d+\s*页", re.I)


def slides(z):
    pres = ET.fromstring(z.read("ppt/presentation.xml"))
    rels = {e.get("Id"): e.get("Target") for e in ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))}
    for s in pres.findall("p:sldIdLst/p:sldId", NS):
        name = rels[s.get("{"+NS["r"]+"}id")]
        yield ET.fromstring(z.read(posixpath.normpath(posixpath.join("ppt", name)).lstrip("/")))


def font(run, tag):
    node = run.find("a:rPr/a:"+tag, NS)
    return (node.get("typeface", "") if node is not None else "").strip()


def audit(args):
    skip = {int(i) for i in re.split(r"[,，\s]+", args.exclude_font_slides) if i}
    keys = ("font_issues", "ea_font_issues", "unresolved_fonts", "source_issues",
            "placeholder_issues", "ellipsis_truncation", "capacity_issues")
    counts = dict.fromkeys(keys, 0)
    details = []
    total = sources = 0

    def issue(category, value, **extra):
        counts[category] += 1
        details.append(dict(slide=total, category=category, text=value, **extra))

    with ZipFile(args.deck) as z:
        for total, slide in enumerate(slides(z), 1):
            for paragraph in slide.findall(".//a:p", NS):
                text = "".join(t.text or "" for t in paragraph.findall(".//a:t", NS)).strip()
                if not text:
                    continue
                if re.match(r"^reference\s*[:：]", text, re.I):
                    sources += 1
                    ref_body = re.sub(r"^reference\s*[:：]\s*", "", text, flags=re.I).strip()
                    if (not text.startswith("Reference: ") or not ref_body
                            or (args.expected_source and args.expected_source not in ref_body)):
                        issue("source_issues", text)
                elif text.startswith("来源") or re.match(r"^source\s*[:：]", text, re.I):
                    sources += 1
                    title = text[3:].strip()
                    if (not text.startswith("来源：") or not title or LOCATOR.search(title)
                            or (args.expected_source and title != args.expected_source)):
                        issue("source_issues", text)
                if (JUNK.search(text) or re.search(r"\[\s*\]", text)
                        or (not args.allow_template_placeholders and PLACEHOLDER.search(text))):
                    issue("placeholder_issues", text)
                if re.search(r"\.{3,}|…", text):
                    issue("ellipsis_truncation", text)
                if len(text) > 250:
                    issue("capacity_issues", text)
                if total in skip:
                    continue
                for run in paragraph:
                    if run.tag not in ("{"+NS["a"]+"}r", "{"+NS["a"]+"}fld"):
                        continue
                    value = run.findtext("a:t", "", NS)
                    if not value.strip():
                        continue
                    latin, ea = font(run, "latin"), font(run, "ea")
                    if LATIN.search(value) and latin != "Times New Roman":
                        issue("font_issues", value, latin=latin)
                    if HAN.search(value) and ea not in EA:
                        issue("ea_font_issues", value, ea=ea)
                    if not latin or not ea or latin.startswith("+") or ea.startswith("+"):
                        issue("unresolved_fonts", value, latin=latin, ea=ea)
    if args.expected_source and not sources:
        issue("source_issues", "未找到预期来源")
    if not total:
        issue("capacity_issues", "无幻灯片")
    return dict(status="needs_review" if details else "automated_checks_clear_visual_review_required",
                slides=total, **counts, details=details)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("deck", type=Path)
    p.add_argument("--output", type=Path)
    p.add_argument("--exclude-font-slides", default="", help="逗号分隔的页码")
    p.add_argument("--expected-source")
    p.add_argument("--allow-template-placeholders", action="store_true")
    args = p.parse_args()
    if args.output and (
        args.output.resolve() == args.deck.resolve()
        or (args.output.exists() and args.deck.exists() and os.path.samefile(args.output, args.deck))
    ):
        p.error("--output 禁止与输入 PPTX 指向同一文件")
    report = audit(args)
    result = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result+"\n", encoding="utf-8")
    print(result)
    return int(bool(report["details"]))


if __name__ == "__main__":
    raise SystemExit(main())
