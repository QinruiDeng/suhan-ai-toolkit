#!/usr/bin/env python3
"""Edit by original 1-based slide number, then select slides in output order."""
import argparse
import json
import os
import re
from copy import deepcopy
from pathlib import Path
from zipfile import ZipFile

from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement

TOKEN = re.compile(r"([A-Za-z0-9][A-Za-z0-9._%+/:\-]*)")


def same_path(a: Path, b: Path) -> bool:
    if a.resolve() == b.resolve():
        return True
    try:
        return a.exists() and b.exists() and os.path.samefile(a, b)
    except OSError:
        return False


def make_run(source, value, split):
    out = deepcopy(source)
    out.find(qn("a:t")).text = value
    if split:
        props = out.get_or_add_rPr()
        latin = props.get_or_add_latin()
        latin.set("typeface", "Times New Roman")
        ea = props.find(qn("a:ea"))
        if ea is None:
            ea = OxmlElement("a:ea")
            latin.addnext(ea)
        if ea.get("typeface") not in (
            "Microsoft YaHei", "微软雅黑", "Microsoft YaHei UI",
            "DengXian", "等线", "DengXian Light",
            "KaiTi", "楷体", "SimHei", "黑体", "SimSun", "宋体", "FangSong", "仿宋",
        ):
            ea.set("typeface", "Microsoft YaHei")
        props.set("lang", "en-US" if TOKEN.fullmatch(value) else "zh-CN")
    return out


def collect_groups(root):
    groups = []
    for paragraph in root.iter(qn("a:p")):
        group = []
        for node in [*paragraph, None]:
            if node is not None and node.tag == qn("a:r"):
                group.append(node)
            elif group:
                groups.append(group)
                group = []
    return groups


def replace_group(runs, match, replacement, split, target_indices=None):
    """Map paragraph character offsets to runs without reformatting neighbours."""
    ranges = []
    text = ""
    for r in runs:
        start = len(text)
        text += r.findtext(qn("a:t")) or ""
        ranges.append((start, len(text), r))
    matches = list(re.finditer(re.escape(match), text))
    if not matches:
        return 0
    selected = [m for idx, m in enumerate(matches) if target_indices is None or idx in target_indices]
    if not selected:
        return 0
    pieces = []

    def keep(lo, hi):
        for start, end, r in ranges:
            if max(start, lo) < min(end, hi):
                pieces.append(make_run(r, text[max(start, lo):min(end, hi)], False))

    pos = 0
    for m in selected:
        keep(pos, m.start())
        src = next(r for a, b, r in ranges if a <= m.start() < b)
        for idx, line in enumerate(replacement.split("\n")):
            if idx:
                pieces.append(OxmlElement("a:br"))
            for part in filter(None, TOKEN.split(line) if split else [line]):
                pieces.append(make_run(src, part, split))
        pos = m.end()
    keep(pos, len(text))
    p = runs[0].getparent()
    index = p.index(runs[0])
    for r in runs:
        p.remove(r)
    for offset, r in enumerate(pieces):
        p.insert(index+offset, r)
    return len(selected)


def is_strict_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def resolve_scope(slide, item):
    if "cell" not in item:
        return slide._element
    cell_spec = item["cell"]
    if not (isinstance(cell_spec, list) and len(cell_spec) == 2 and all(is_strict_int(v) for v in cell_spec)):
        raise ValueError("cell 必须为 [row, col] 非负整数数组（从 0 开始）")
    row_i, col_i = cell_spec
    tables = [s.table for s in slide.shapes if getattr(s, "has_table", False)]
    table_idx = item.get("table_index", 0)
    if not is_strict_int(table_idx):
        raise ValueError("table_index 必须为整数")
    if not tables or table_idx < 0 or table_idx >= len(tables):
        raise ValueError(f"第 {item['slide']} 页未找到 table_index={table_idx} 的表格")
    tbl = tables[table_idx]
    if row_i < 0 or row_i >= len(tbl.rows) or col_i < 0 or col_i >= len(tbl.columns):
        raise ValueError(f"第 {item['slide']} 页表格单元格越界: {cell_spec}")
    return tbl.cell(row_i, col_i)._tc


def edit(slide, item):
    match = item["match"]
    if not match:
        raise ValueError("match 不得为空")
    scope = resolve_scope(slide, item)
    groups = collect_groups(scope)
    hits = []
    for g_idx, group in enumerate(groups):
        text = "".join(r.findtext(qn("a:t")) or "" for r in group)
        for m_idx, _ in enumerate(re.finditer(re.escape(match), text)):
            hits.append((g_idx, m_idx))
    if not hits:
        raise ValueError(f"第 {item['slide']} 页未匹配 {match!r}")

    allow_multiple = item.get("allow_multiple", False)
    if not isinstance(allow_multiple, bool):
        raise ValueError("allow_multiple 必须为布尔值 true/false")
    occurrence = item.get("occurrence")
    if occurrence is not None:
        if not is_strict_int(occurrence) or occurrence < 1 or occurrence > len(hits):
            raise ValueError(f"第 {item['slide']} 页 occurrence={occurrence!r} 不合法（须为 1..{len(hits)} 的整数）")
        chosen = {hits[occurrence - 1]}
    elif len(hits) > 1 and not allow_multiple:
        raise ValueError(
            f"第 {item['slide']} 页 {match!r} 命中 {len(hits)} 处，为防批量误改已拒绝执行；"
            "请使用唯一占位符，或显式指定 cell / occurrence / allow_multiple: true"
        )
    else:
        chosen = set(hits)

    by_group = {}
    for g_idx, m_idx in chosen:
        by_group.setdefault(g_idx, set()).add(m_idx)

    count = 0
    split = item.get("preserve_font_split", True)
    for g_idx, target_indices in by_group.items():
        count += replace_group(groups[g_idx], match, item["new_text"], split, target_indices)
    return count


def prune_dangling_slide_refs(kept_slides, dropped_parts):
    if not dropped_parts:
        return
    r_id_attr = qn("r:id")
    for slide in kept_slides:
        bad_rids = [
            rid for rid, rel in list(slide.part.rels.items())
            if not rel.is_external and rel.target_part in dropped_parts
        ]
        for rid in bad_rids:
            for elem in list(slide._element.iter()):
                if elem.get(r_id_attr) == rid:
                    parent = elem.getparent()
                    if parent is not None and elem.tag.endswith(("hlinkClick", "hlinkMouseOver", "sndTgt")):
                        parent.remove(elem)
                    else:
                        elem.attrib.pop(r_id_attr, None)
            while rid in slide.part.rels:
                slide.part.drop_rel(rid)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("edits", type=Path)
    parser.add_argument("-o", type=Path, required=True)
    args = parser.parse_args()
    if same_path(args.input, args.o) or same_path(args.edits, args.o):
        parser.error("禁止覆盖输入文件")
    plan = json.loads(args.edits.read_text(encoding="utf-8"))
    deck = Presentation(args.input)
    slides = deck.slides
    ids = slides._sldIdLst
    original = dict(enumerate(list(ids), 1))
    order = plan.get("selected_slides", list(original))
    if not order or len(order) != len(set(order)) or not set(order) <= original.keys():
        parser.error("selected_slides 须为不重复的有效原页码")
    count = 0
    for item in plan.get("edits", []):
        if item["slide"] not in order:
            parser.error("edits.slide 须指向所选的原始页码")
        count += edit(slides[item["slide"]-1], item)

    dropped_parts = set()
    kept_slides = [slides[i-1] for i in order]
    for i, slide_id in original.items():
        ids.remove(slide_id)
        if i not in order:
            rel = deck.part.rels[slide_id.rId]
            if not rel.is_external:
                dropped_parts.add(rel.target_part)
            deck.part.drop_rel(slide_id.rId)

    prune_dangling_slide_refs(kept_slides, dropped_parts)

    for n, i in enumerate(order, 1):
        ids.append(original[i])
        for field in slides[n-1]._element.xpath('.//a:fld[@type="slidenum"]/a:t'):
            field.text = str(n)

    args.o.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = args.o.parent / f".{args.o.name}.{os.getpid()}.tmp"
    try:
        deck.save(tmp_out)
        with ZipFile(tmp_out) as z:
            archived_slides = [n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
        if len(archived_slides) != len(order):
            raise RuntimeError(
                f"归档安全校验失败：期望 {len(order)} 页，但输出压缩包残留 {len(archived_slides)} 个幻灯片 XML ({archived_slides})"
            )
        os.replace(tmp_out, args.o)
    finally:
        if tmp_out.exists():
            tmp_out.unlink(missing_ok=True)
    print(f"{args.o}  {len(order)} slides  {count} replacements")


if __name__ == "__main__":
    main()
