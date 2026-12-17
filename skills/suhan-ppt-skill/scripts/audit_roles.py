#!/usr/bin/env python3
"""Verify contract claims against actual slide shapes in presentation order."""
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
COLORS = {"uestc-blue": "004098", "academic-red": "A61C1C", "uestc-ginkgo": "0B2D5C"}


def read_slides(deck):
    with ZipFile(deck) as z:
        pres = ET.fromstring(z.read("ppt/presentation.xml"))
        rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))}
        for node in pres.findall("p:sldIdLst/p:sldId", NS):
            name = rels[node.get("{"+NS["r"]+"}id")]
            yield ET.fromstring(z.read(posixpath.normpath(posixpath.join("ppt", name)).lstrip("/")))


def audit(deck, contract):
    pages = dict(enumerate(read_slides(deck), 1))
    body = contract["body_slides"]
    color = COLORS.get(contract.get("theme"))
    if not color:
        custom = str(contract.get("claim_color", "")).lstrip("#").upper()
        if re.fullmatch(r"[0-9A-F]{6}", custom):
            color = custom
    claims = [r for r in contract["roles"] if r["role"] == "claim"]
    problems = []

    def fail(i, reason):
        problems.append({"slide": i, "reason": reason})

    if not color or len(set(body)) != len(body) or not pages:
        fail(None, "主题、正文页码或幻灯片数量不合法")
    for role in claims:
        if role["slide"] not in body:
            fail(role["slide"], "claim 不在 body_slides 中")
    for i in body:
        if i not in pages:
            fail(i, "正文页不存在")
    for i, slide in pages.items():
        shapes = slide.findall(".//p:sp", NS)
        named = [s for s in shapes if s.find("p:nvSpPr/p:cNvPr", NS).get("name") == "claim"]
        layout = slide.find("p:cSld", NS).get("name", "")
        if i not in body:
            if named or layout in {f"L{k:02}" for k in range(1, 18)}:
                fail(i, "正文页未登记")
            continue
        roles = [r for r in claims if r["slide"] == i]
        if len(roles) != 1:
            fail(i, "每页必须恰好登记一个 claim")
            continue
        role = roles[0]
        if not role.get("text", "").strip() or role.get("bold") is not True or role.get("color", "").upper() != color:
            fail(i, "契约文字、字重或主题色错误")
            continue
        matches = [s for s in shapes if "\n".join(
            "".join(t.text or "" for t in p.findall(".//a:t", NS))
            for p in s.findall("p:txBody/a:p", NS)) == role["text"]]
        if len(matches) != 1 or (named and matches != named):
            fail(i, "未找到唯一且文本相符的 claim 形状")
            continue
        for t in matches[0].findall("p:txBody/a:p/*", NS):
            value = t.findtext("a:t", "", NS)
            if not value.strip():
                continue
            props = t.find("a:rPr", NS)
            rgb = t.find("a:rPr/a:solidFill/a:srgbClr", NS)
            if props is None or props.get("b") not in ("1", "true"):
                fail(i, f"未显式加粗 {value!r}")
            if rgb is None or rgb.get("val", "").upper() != color or len(rgb):
                fail(i, f"未显式使用主色 {value!r}")
    return dict(status="needs_review" if problems else "role_checks_pass_visual_and_content_review_required",
                body_slides=body, issues=len(problems), details=problems)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("deck", type=Path)
    p.add_argument("contract", type=Path)
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    if args.output:
        for src in (args.deck, args.contract):
            if args.output.resolve() == src.resolve() or (
                args.output.exists() and src.exists() and os.path.samefile(args.output, src)
            ):
                p.error("--output 禁止与输入文件指向同一路径")
    report = audit(args.deck, json.loads(args.contract.read_text(encoding="utf-8")))
    result = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(result+"\n", encoding="utf-8")
    print(result)
    return int(bool(report["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
