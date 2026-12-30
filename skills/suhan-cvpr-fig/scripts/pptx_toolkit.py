#!/usr/bin/env python3
from __future__ import annotations

"""Editable scientific figures. Geometry is in inches, typography in points."""

import argparse
import base64
from collections import Counter
import colorsys
from html import escape
from copy import deepcopy
from io import BytesIO
from itertools import accumulate
import json
import math
from pathlib import Path
import posixpath
import re
import shutil
import signal
import struct
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile

EMU = 914400
DEFAULT_FONT = "Times New Roman"
MISSING_GLYPHS = frozenset("∈⊕⊙∇⌊⌋✓ℝ∅⊥")
T6_PALETTE = {
    "ink": "#1F242B",
    "white": "#FFFFFF",
    "lavender": "#DFD1F2",
    "lavender_soft": "#EFE8FA",
    "aqua": "#BFE8F0",
    "aqua_zone": "#E4F6FA",
    "aqua_border": "#3799AB",
    "apricot": "#FCD5B5",
    "coral_hero": "#F27D52",
    "peach_zone": "#FDEEE2",
    "coral_border": "#D97745",
    "mint": "#CFE8CE",
    "mint_pill": "#DCEFD5",
    "mint_border": "#3E8E63",
    "periwinkle": "#CAD9F5",
    "periwinkle_zone": "#EBF2FC",
    "periwinkle_border": "#5A7FC4",
    "gray_pill": "#ECEFF4",
    "mask_cell": "#4E5560",
    "flame": "#FF6B1A",
    "flame_core": "#FFDC6D",
    "ice": "#1D9BE5",
    "loss_red": "#D93025",
    "matrix_pastel": ("#F4D06F", "#E88D72", "#6ABEA7", "#7BAED9", "#F2EFE9"),
}
NS = {
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}


def _rgb(value):
    from pptx.dml.color import RGBColor
    return RGBColor.from_string(value.lstrip("#").upper())


def _inches(value):
    return round(value * EMU)


def _line(shape, color, width, dash):
    from pptx.oxml.xmlchemy import OxmlElement
    from pptx.util import Pt
    shape.shadow.inherit = False
    # Impress otherwise rasterizes theme shadows despite the empty effectLst.
    effect = shape._element.find("p:style/a:effectRef", NS)
    if effect is not None:
        effect.set("idx", "0")
    line = shape.line
    if color is None:
        line.fill.background()
        return
    line.color.rgb = _rgb(color)
    line.width = Pt(width)
    if dash is not None:
        if dash not in ("dash", "dot"):
            raise ValueError("dash must be 'dash' or 'dot'")
        node = OxmlElement("a:prstDash")
        node.set("val", dash)
        shape._element.spPr.get_or_add_ln().append(node)


def create_canvas(width_in=13.333, height_in=8.333):
    from pptx import Presentation
    deck = Presentation()
    deck.slide_width = _inches(width_in)
    deck.slide_height = _inches(height_in)
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = _rgb("#FFFFFF")
    return deck, slide


def add_rounded_box(slide, x, y, w, h, fill_hex, border_hex="#2B2F36",
                    border_pt=1.2, dash=None, radius=0.08):
    """Radius is a fraction of the shorter side, in the range 0 to 0.5."""
    from pptx.enum.shapes import MSO_SHAPE
    shape = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE,
                                   *map(_inches, (x, y, w, h)))
    shape.adjustments[0] = max(0, min(radius, 0.5))
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(fill_hex)
    _line(shape, border_hex, border_pt, dash)
    return shape


def add_rich_text(shape_or_slide, runs, *, x=None, y=None, w=None, h=None,
                  align="center", valign="middle", margin_in=0.05, line_spacing=1.12):
    """Write run dictionaries. newline=True starts a paragraph before that run."""
    from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
    from pptx.util import Pt
    shape = shape_or_slide
    if hasattr(shape, "shapes"):
        if None in (x, y, w, h):
            raise ValueError("Text on a slide requires x, y, w and h")
        shape = shape.shapes.add_textbox(*map(_inches, (x, y, w, h)))
        shape.shadow.inherit = False
    frame = shape.text_frame
    frame.clear()
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = _inches(margin_in)
    frame.margin_top = frame.margin_bottom = _inches(margin_in)
    frame.vertical_anchor = {"top": MSO_ANCHOR.TOP, "middle": MSO_ANCHOR.MIDDLE,
                             "bottom": MSO_ANCHOR.BOTTOM}[valign]
    alignment = {"left": PP_ALIGN.LEFT, "center": PP_ALIGN.CENTER,
                 "right": PP_ALIGN.RIGHT}[align]

    def paragraph(p):
        p.alignment = alignment
        p.line_spacing = float(line_spacing)
        p.space_before = p.space_after = Pt(0)
        return p

    para = paragraph(frame.paragraphs[0])
    for spec in runs:
        if spec.get("newline"):
            para = paragraph(frame.add_paragraph())
        if not spec.get("text"):
            continue
        run = para.add_run()
        run.text = str(spec["text"])
        run.font.name = spec.get("font", DEFAULT_FONT)
        run.font.size = Pt(spec.get("size_pt", 14))
        run.font.bold = spec.get("bold", False)
        run.font.italic = spec.get("italic", False)
        run.font.color.rgb = _rgb(spec.get("color_hex", "#111111"))
        if spec.get("sub") or spec.get("sup"):
            run._r.get_or_add_rPr().set("baseline", "-25000" if spec.get("sub") else "30000")
    return shape


def add_arrow(slide, points, color_hex="#333333", width_pt=1.5, dash=None,
              head_end=True, head_start=False, arrow_w="med", arrow_len="med"):
    from pptx.enum.shapes import MSO_CONNECTOR
    from pptx.oxml.xmlchemy import OxmlElement
    points = list(points)
    if len(points) < 2:
        raise ValueError("An arrow requires at least two points")
    segments = []
    for i, (start, end) in enumerate(zip(points, points[1:])):
        segment = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,
                                             *map(_inches, (*start, *end)))
        _line(segment, color_hex, width_pt, dash)
        line = segment._element.spPr.get_or_add_ln()
        line.set("cap", "flat")
        for tag, enabled in (("headEnd", i == 0 and head_start),
                             ("tailEnd", i == len(points) - 2 and head_end)):
            if enabled:
                node = OxmlElement("a:" + tag)
                node.set("type", "triangle")
                node.set("w", arrow_w)
                node.set("len", arrow_len)
                line.append(node)
        segments.append(segment)
    return segments


def add_badge_circle(slide, cx, cy, diameter, text, fill_hex="#FFFFFF",
                     border_hex="#2B2F36", text_color="#111111", size_pt=11):
    from pptx.enum.shapes import MSO_SHAPE
    box = (cx - diameter / 2, cy - diameter / 2, diameter, diameter)
    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, *map(_inches, box))
    circle.fill.solid()
    circle.fill.fore_color.rgb = _rgb(fill_hex)
    _line(circle, border_hex, 1.2, None)
    return add_rich_text(circle, [dict(text=text, size_pt=size_pt, color_hex=text_color)],
                         margin_in=0, line_spacing=1)


def add_cropped_image(slide, image_path, x, y, w, h, border_hex=None, border_pt=0.8):
    """Center-crop via editable srcRect, preserving the original embedded image."""
    picture = slide.shapes.add_picture(str(image_path), *map(_inches, (x, y, w, h)))
    iw, ih = picture.image.size
    factor = (w / h) / (iw / ih)
    if factor < 1:
        picture.crop_left = picture.crop_right = (1 - factor) / 2
    else:
        picture.crop_top = picture.crop_bottom = (1 - 1 / factor) / 2
    _line(picture, border_hex, border_pt, None)
    return picture


def _custom_polygon(slide, points_in, fill_hex, border_hex="#1F242B", border_pt=1.2,
                    closed=True, dash=None):
    """Create an editable custom OOXML polygon/polyline in slide inches."""
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.oxml.xmlchemy import OxmlElement
    xs = [p[0] for p in points_in]
    ys = [p[1] for p in points_in]
    x0, y0 = min(xs), min(ys)
    w = max(max(xs) - x0, 1e-4)
    h = max(max(ys) - y0, 1e-4)
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, *map(_inches, (x0, y0, w, h)))
    sp_pr = shape._element.spPr
    geom = OxmlElement("a:custGeom")
    for key in ("avLst", "gdLst", "ahLst", "cxnLst"):
        geom.append(OxmlElement("a:" + key))
    rect = OxmlElement("a:rect")
    for attr in ("l", "t", "r", "b"):
        rect.set(attr, attr)
    geom.append(rect)
    path_lst = OxmlElement("a:pathLst")
    path = OxmlElement("a:path")
    path.set("w", str(_inches(w)))
    path.set("h", str(_inches(h)))
    path.set("fill", "norm" if fill_hex else "none")
    path.set("stroke", "1" if border_hex else "0")
    for i, (px, py) in enumerate(points_in):
        cmd = OxmlElement("a:moveTo" if i == 0 else "a:lnTo")
        pt = OxmlElement("a:pt")
        pt.set("x", str(_inches(px - x0)))
        pt.set("y", str(_inches(py - y0)))
        cmd.append(pt)
        path.append(cmd)
    if closed:
        path.append(OxmlElement("a:close"))
    path_lst.append(path)
    geom.append(path_lst)
    old_geom = sp_pr.find("{%s}prstGeom" % NS["a"])
    if old_geom is not None:
        sp_pr.replace(old_geom, geom)
    else:
        sp_pr.append(geom)
    if fill_hex is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = _rgb(fill_hex)
    _line(shape, border_hex, border_pt, dash)
    return shape


def add_trapezoid(slide, x, y, w, h, fill_hex, border_hex="#1F242B", border_pt=1.3,
                  taper="right", ratio=0.18):
    """T6 tapering encoder/decoder/MLP trapezoid ('right' or 'left' narrow end)."""
    dy = h * max(0.0, min(ratio, 0.4))
    if taper == "right":
        pts = [(x, y), (x + w, y + dy), (x + w, y + h - dy), (x, y + h)]
    elif taper == "left":
        pts = [(x, y + dy), (x + w, y), (x + w, y + h), (x, y + h - dy)]
    else:
        raise ValueError("taper must be 'right' or 'left'")
    return _custom_polygon(slide, pts, fill_hex, border_hex, border_pt, closed=True)


def add_vertical_pill(slide, x, y, w, h, text, fill_hex="#ECEFF4", border_hex="#1F242B",
                      border_pt=1.2, size_pt=10, bold=True, color_hex="#111111", radius=0.45):
    """T6 vertical rounded pill bar with -90 deg rotated editable Times New Roman label."""
    pill = add_rounded_box(slide, x, y, w, h, fill_hex, border_hex, border_pt, radius=radius)
    body_pr = pill._element.txBody.find("{%s}bodyPr" % NS["a"])
    if body_pr is not None:
        body_pr.set("rot", "-5400000")
        body_pr.set("vert", "horz")
    add_rich_text(pill, [dict(text=text, size_pt=size_pt, bold=bold, color_hex=color_hex)],
                  margin_in=0.02, line_spacing=1.0)
    # Impress wraps against the narrow unrotated width before rotating the text.
    pill.text_frame.word_wrap = False
    return pill


def add_zero_init_badge(slide, cx, cy, size=0.19, fill_hex="#1F242B", text_color="#FFFFFF"):
    """T6 signature solid-black rounded square badge with bold white '0' (Zero-Init)."""
    badge = add_rounded_box(slide, cx - size / 2, cy - size / 2, size, size,
                            fill_hex, None, 0, radius=0.22)
    return add_rich_text(badge, [dict(text="0", size_pt=max(7, size * 48), bold=True,
                                      color_hex=text_color)], margin_in=0, line_spacing=1.0)


def add_stop_grad_badge(slide, cx, cy, w=0.28, h=0.20, fill_hex="#1F242B", text_color="#FFFFFF"):
    """T6 signature solid-black rounded square badge with bold white 'sg' (Stop-Gradient)."""
    badge = add_rounded_box(slide, cx - w / 2, cy - h / 2, w, h,
                            fill_hex, None, 0, radius=0.24)
    return add_rich_text(badge, [dict(text="sg", size_pt=max(6.5, h * 42), bold=True,
                                      color_hex=text_color)], margin_in=0, line_spacing=1.0)


def add_pastel_matrix(slide, x, y, rows=5, cols=5, cell_size=0.14, palette=None,
                      mask_diag=False, border_hex="#1F242B", border_pt=0.6):
    """T6 multi-hue pastel heatmap / attention / reliability matrix (optional masked diagonal)."""
    from pptx.enum.shapes import MSO_SHAPE
    colors = list(palette or T6_PALETTE["matrix_pastel"])
    shapes = []
    for r in range(rows):
        for c in range(cols):
            cx, cy = x + c * cell_size, y + r * cell_size
            masked = mask_diag and r == c
            fill = T6_PALETTE["mask_cell"] if masked else colors[(r * 3 + c * 2 + (r == c)) % len(colors)]
            cell = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,
                                          *map(_inches, (cx, cy, cell_size, cell_size)))
            cell.fill.solid()
            cell.fill.fore_color.rgb = _rgb(fill)
            _line(cell, border_hex, border_pt, None)
            shapes.append(cell)
            if masked:
                pad = cell_size * 0.24
                shapes += add_arrow(slide, [(cx + pad, cy + pad),
                                            (cx + cell_size - pad, cy + cell_size - pad)],
                                    "#FFFFFF", 0.9, head_end=False)
                shapes += add_arrow(slide, [(cx + pad, cy + cell_size - pad),
                                            (cx + cell_size - pad, cy + pad)],
                                    "#FFFFFF", 0.9, head_end=False)
    return shapes


def add_isometric_slabs(slide, x, y, w=0.58, h=0.46, count=3, fill_hex="#DFD1F2",
                        side_hex="#C5B3DF", top_hex="#EFE8FA", border_hex="#1F242B",
                        border_pt=0.75, dx=0.07, dy=0.06, gap=0.08):
    """T6 stacked 2.5D isometric tensor slabs drawn natively without raster images."""
    created = []
    for i in range(count):
        sx = x + i * gap
        sy = y
        front = [(sx, sy + dy), (sx + w - dx, sy + dy),
                 (sx + w - dx, sy + h), (sx, sy + h)]
        top = [(sx, sy + dy), (sx + dx, sy), (sx + w, sy), (sx + w - dx, sy + dy)]
        side = [(sx + w - dx, sy + dy), (sx + w, sy), (sx + w, sy + h - dy), (sx + w - dx, sy + h)]
        created.append(_custom_polygon(slide, front, fill_hex, border_hex, border_pt))
        created.append(_custom_polygon(slide, top, top_hex, border_hex, border_pt))
        created.append(_custom_polygon(slide, side, side_hex, border_hex, border_pt))
    return created


def add_vector_op_circle(slide, cx, cy, diameter=0.22, op="add", fill_hex="#FFFFFF",
                         border_hex="#1F242B", border_pt=1.1):
    """Glyph-safe native vector operator circle: op='add' (⊕) or 'mul' (⊙)."""
    from pptx.enum.shapes import MSO_SHAPE
    r = diameter / 2
    circle = slide.shapes.add_shape(MSO_SHAPE.OVAL, *map(_inches, (cx - r, cy - r, diameter, diameter)))
    circle.fill.solid()
    circle.fill.fore_color.rgb = _rgb(fill_hex)
    _line(circle, border_hex, border_pt, None)
    parts = [circle]
    if op == "add":
        arm = r * 0.56
        parts += add_arrow(slide, [(cx - arm, cy), (cx + arm, cy)], border_hex, 1.15, head_end=False)
        parts += add_arrow(slide, [(cx, cy - arm), (cx, cy + arm)], border_hex, 1.15, head_end=False)
    elif op == "mul":
        dot_r = r * 0.24
        dot = slide.shapes.add_shape(MSO_SHAPE.OVAL,
                                     *map(_inches, (cx - dot_r, cy - dot_r, dot_r * 2, dot_r * 2)))
        dot.fill.solid()
        dot.fill.fore_color.rgb = _rgb(border_hex)
        _line(dot, None, 0, None)
        parts.append(dot)
    else:
        raise ValueError("op must be 'add' or 'mul'")
    return parts


def add_flame_icon(slide, cx, cy, height=0.24, outer_hex="#FF6B1A", inner_hex="#FFDC6D"):
    """Solid-fill native vector flame icon (Chrome headless safe; no gradFill)."""
    def _pt(nx, ny):
        return (cx + nx * height, cy + (ny - 0.5) * height)
    outer = [_pt(0.0, 0.0), _pt(0.28, 0.26), _pt(0.36, 0.56), _pt(0.25, 0.88),
             _pt(0.0, 1.0), _pt(-0.28, 0.86), _pt(-0.36, 0.54), _pt(-0.18, 0.26)]
    inner = [_pt(0.0, 0.42), _pt(0.16, 0.62), _pt(0.14, 0.86), _pt(0.0, 0.96),
             _pt(-0.15, 0.86), _pt(-0.16, 0.62)]
    return [_custom_polygon(slide, outer, outer_hex, "#B53D00", 0.5),
            _custom_polygon(slide, inner, inner_hex, None, 0)]


def add_snowflake_icon(slide, cx, cy, radius=0.11, color_hex="#1D9BE5"):
    """Native vector 6-branch frozen snowflake icon."""
    import math
    parts = []
    for i in range(6):
        ang = i * math.pi / 3
        dx, dy = math.sin(ang), -math.cos(ang)
        end = (cx + dx * radius, cy + dy * radius)
        parts += add_arrow(slide, [(cx, cy), end], color_hex, 1.05, head_end=False)
        bx, by = cx + dx * radius * 0.56, cy + dy * radius * 0.56
        for s in (-1, 1):
            tx = cx + (dx * 0.84 - dy * s * 0.26) * radius
            ty = cy + (dy * 0.84 + dx * s * 0.26) * radius
            parts += add_arrow(slide, [(bx, by), (tx, ty)], color_hex, 0.85, head_end=False)
    return parts


def add_lock_icon(slide, cx, cy, height=0.20, color_hex="#1F242B"):
    """Native vector padlock icon for causal/masked indicators."""
    from pptx.enum.shapes import MSO_SHAPE
    w = height * 0.74
    shackle = slide.shapes.add_shape(MSO_SHAPE.OVAL,
                                     *map(_inches, (cx - w * 0.34, cy - height * 0.48,
                                                    w * 0.68, height * 0.56)))
    shackle.fill.background()
    _line(shackle, color_hex, 1.15, None)
    body = add_rounded_box(slide, cx - w / 2, cy - height * 0.12, w, height * 0.62,
                           color_hex, None, 0, radius=0.18)
    dot_r = height * 0.08
    hole = slide.shapes.add_shape(MSO_SHAPE.OVAL,
                                  *map(_inches, (cx - dot_r, cy + height * 0.08,
                                                 dot_r * 2, dot_r * 2)))
    hole.fill.solid()
    hole.fill.fore_color.rgb = _rgb("#FFFFFF")
    _line(hole, None, 0, None)
    return [shackle, body, hole]


def merge_slides(sources, out_path, width_in=None, height_in=None, titles=None, font=DEFAULT_FONT):
    """Losslessly merge pure-vector PPTX slides at 1.0× scale onto one centered canvas."""
    from lxml import etree as LET
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.oxml.ns import qn
    result = dict(ok=False, mode="merge", out_path=str(out_path), slide_count=0,
                  width_in=None, height_in=None, errors=[])
    try:
        src_paths = [Path(p) for p in sources]
        if not src_paths:
            raise ValueError("merge requires at least one source PPTX")
        dims = []
        for sp in src_paths:
            with zipfile.ZipFile(sp) as z:
                cx, cy, slides = _presentation(z)
                if len(slides) != 1:
                    raise ValueError(f"{sp.name} has {len(slides)} slides; merge expects 1-slide figure decks")
                if any("media/" in n for n in z.namelist()):
                    raise ValueError(f"{sp.name} embeds media; merge currently supports pure-vector slides only")
                dims.append((cx, cy))
        target_w = _inches(width_in) if width_in else max(cx for cx, _ in dims)
        target_h = _inches(height_in) if height_in else max(cy for _, cy in dims)
        if any(cx > target_w or cy > target_h for cx, cy in dims):
            raise ValueError("A source slide exceeds the requested target canvas size")
        deck = Presentation()
        deck.slide_width = target_w
        deck.slide_height = target_h
        deck._element.find(qn("p:sldSz")).set("type", "custom")
        blank = deck.slide_layouts[6]
        for idx, (sp, (sw, sh)) in enumerate(zip(src_paths, dims)):
            slide = deck.slides.add_slide(blank)
            slide.background.fill.solid()
            slide.background.fill.fore_color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            if titles and idx < len(titles) and titles[idx]:
                slide.notes_slide.notes_text_frame.text = str(titles[idx])
            with zipfile.ZipFile(sp) as z:
                src_root = LET.fromstring(z.read("ppt/slides/slide1.xml"))
            src_tree = src_root.find("p:cSld/p:spTree", NS)
            dst_tree = slide._element.find("p:cSld/p:spTree", NS)
            dx, dy = (target_w - sw) // 2, (target_h - sh) // 2
            for child in src_tree:
                tag = child.tag.split("}")[-1]
                if tag in ("sp", "cxnSp", "grpSp"):
                    cloned = deepcopy(child)
                    xfrm = cloned.find("p:grpSpPr/a:xfrm" if tag == "grpSp" else "p:spPr/a:xfrm", NS)
                    off = xfrm.find("a:off", NS) if xfrm is not None else None
                    if off is None:
                        raise ValueError(f"{sp.name}: top-level <{tag}> missing a:off")
                    off.set("x", str(int(off.get("x")) + dx))
                    off.set("y", str(int(off.get("y")) + dy))
                    dst_tree.append(cloned)
            next_id = 2
            for cnv in dst_tree.findall(".//p:cNvPr", NS):
                cnv.set("id", str(next_id))
                next_id += 1
        rels = deck.part.package._rels
        for rid, rel in list(rels.items()):
            if rel.reltype.endswith("/thumbnail"):
                rels.pop(rid)
        raw, cleaned = BytesIO(), BytesIO()
        deck.save(raw)
        with zipfile.ZipFile(raw) as src_z, zipfile.ZipFile(cleaned, "w", zipfile.ZIP_DEFLATED) as dst_z:
            for item in src_z.infolist():
                data = src_z.read(item)
                if item.filename.startswith("ppt/") and item.filename.endswith(".xml"):
                    root = LET.fromstring(data)
                    for node in root.findall(".//p:style/a:effectRef", NS):
                        node.set("idx", "0")
                    if font:
                        for node in root.findall(".//*[@typeface]"):
                            node.set("typeface", font)
                    data = LET.tostring(root, encoding="utf-8", xml_declaration=True, standalone=True)
                dst_z.writestr(item, data)
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(cleaned.getvalue())
        result.update(ok=True, slide_count=len(src_paths),
                      width_in=target_w / EMU, height_in=target_h / EMU)
    except Exception as exc:
        result["errors"].append(str(exc))
    return result


def crop(image, box, out, normalized=False):
    from PIL import Image
    with Image.open(image) as src:
        raw = box.split(",")
        if len(raw) != 4:
            raise ValueError("Expected x1,y1,x2,y2")
        if normalized:
            values = list(map(float, raw))
            if not all(0 <= v <= 1 for v in values):
                raise ValueError("Normalized coordinates must be in [0,1]")
            coords = tuple(round(v * dim) for v, dim in zip(values, src.size * 2))
        else:
            coords = tuple(map(int, raw))
        x1, y1, x2, y2 = coords
        if not (0 <= x1 < x2 <= src.width and 0 <= y1 < y2 <= src.height):
            raise ValueError("Empty, inverted or out-of-bounds crop")
        result = src.crop(coords)
        out = Path(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        result.save(out, format="PNG")
    return dict(ok=True, mode="crop", image_path=str(image), out_path=str(out),
                width=result.width, height=result.height, error=None)


def _attr(node, path, key, default=""):
    child = node.find(path, NS) if node is not None else None
    return default if child is None else child.get(key, default)


def _rels(package, part):
    base, name = posixpath.split(part)
    path = posixpath.join(base, "_rels", name + ".rels")
    root = ET.fromstring(package.read(path))
    return {rel.attrib["Id"]: posixpath.normpath(posixpath.join(base, rel.attrib["Target"])).lstrip("/")
            for rel in root if rel.get("TargetMode") != "External"}


def _presentation(package):
    part = "ppt/presentation.xml"
    types = ET.fromstring(package.read("[Content_Types].xml"))
    if not any(n.get("PartName") == "/" + part and
               n.get("ContentType", "").endswith("presentation.main+xml") for n in types):
        raise ValueError("Missing PPTX presentation content type")
    root = ET.fromstring(package.read(part))
    if root.tag != "{%s}presentation" % NS["p"]:
        raise ValueError("Invalid presentation root")
    width = int(_attr(root, "p:sldSz", "cx", 0))
    height = int(_attr(root, "p:sldSz", "cy", 0))
    if min(width, height) <= 0:
        raise ValueError("Invalid slide dimensions")
    rels = _rels(package, part)
    slides = [rels[node.attrib["{%s}id" % NS["r"]]]
              for node in root.findall("p:sldIdLst/p:sldId", NS)]
    if not slides:
        raise ValueError("Presentation has no slides")
    if len(slides) != len(set(slides)):
        raise ValueError("Duplicate slide reference")
    return width, height, slides


def _slide(package, path):
    root = ET.fromstring(package.read(path))
    if root.tag != "{%s}sld" % NS["p"] or root.find("p:cSld/p:spTree", NS) is None:
        raise ValueError("Invalid slide: " + path)
    return root


def _items(tree, sx=1, sy=1, ox=0, oy=0):
    """Iterate in paint order, mapping nested group coordinates to slide EMUs."""
    for shape in tree:
        kind = shape.tag.split("}")[-1]
        if (kind not in ("sp", "cxnSp", "pic", "grpSp", "graphicFrame")
                or shape.tag != "{%s}%s" % (NS["p"], kind)):
            continue
        group = kind == "grpSp"
        path = "p:grpSpPr/a:xfrm" if group else "p:spPr/a:xfrm"
        transform = shape.find("p:xfrm" if kind == "graphicFrame" else path, NS)

        def coord(tag, name):
            return int(_attr(transform, "a:" + tag, name, 0))

        x, y = ox + sx * coord("off", "x"), oy + sy * coord("off", "y")
        w, h = sx * coord("ext", "cx"), sy * coord("ext", "cy")
        if group:
            cw, ch = coord("chExt", "cx"), coord("chExt", "cy")
            dx, dy = w / cw if cw and w else sx, h / ch if ch and h else sy
            yield from _items(shape, dx, dy, x - dx * coord("chOff", "x"),
                              y - dy * coord("chOff", "y"))
        else:
            yield kind, shape, (x, y, w, h)


def extract_palette(pptx_path):
    """Count explicit slide colors once, using the closest drawing context."""
    counts = {key: Counter() for key in ("fills", "strokes", "texts")}
    result = dict(ok=False, mode="extract-palette", pptx_path=str(pptx_path))

    def collect(node, category="fills"):
        tag = node.tag.rsplit("}", 1)[-1]
        if tag in ("ln", "lnRef"):
            category = "strokes"
        elif tag in ("txBody", "rPr", "defRPr", "endParaRPr", "fontRef"):
            category = "texts"
        elif node.tag == "{%s}srgbClr" % NS["a"]:
            value = node.get("val", "")
            if re.fullmatch("[0-9a-fA-F]{6}", value):
                counts[category]["#" + value.upper()] += 1
        for child in node:
            collect(child, category)

    def pastel(color):
        rgb = (channel / 255 for channel in bytes.fromhex(color[1:]))
        _, saturation, value = colorsys.rgb_to_hsv(*rgb)
        return value >= 0.75 and 0.02 <= saturation <= 0.40

    try:
        with zipfile.ZipFile(pptx_path) as package:
            _, _, slides = _presentation(package)
            for part in slides:
                collect(_slide(package, part))
        result.update({key: dict(counter.most_common()) for key, counter in counts.items()})
        result.update(ok=True, slide_count=len(slides), recommended={
            "pastels": [c for c in result["fills"] if pastel(c)][:8],
            "texts": list(result["texts"])[:5], "strokes": list(result["strokes"])[:5]})
    except (OSError, zipfile.BadZipFile, ET.ParseError, KeyError, ValueError, RuntimeError) as exc:
        result["error"] = str(exc)
    return result


def audit(pptx_path, expected_aspect=None, max_image_area_ratio=0.45,
          min_shapes=8, min_text_runs=12, allowed_fonts=(DEFAULT_FONT,),
          allow_grad_fill=False, allow_missing_glyphs=False):
    if isinstance(allowed_fonts, str):
        allowed_fonts = tuple(f.strip() for f in allowed_fonts.split(",") if f.strip())
    allowed_set = set(allowed_fonts) if allowed_fonts else set()
    enforce_fonts = bool(allowed_set) and "*" not in allowed_set
    result = dict(ok=False, mode="audit", pptx_path=str(pptx_path), slide_count=0,
                  width_in=None, height_in=None, aspect_ratio=None, sp_count=0,
                  cxn_count=0, pic_count=0, text_run_count=0, max_pic_area_ratio=0,
                  fonts_found=[], grad_fill_count=0, round_cap_arrow_count=0,
                  forbidden_missing_glyphs=[], errors=[], warnings=[])
    errors = result["errors"]
    fonts_found = set()
    bad_fonts = set()
    missing = set()
    try:
        with zipfile.ZipFile(pptx_path) as package:
            width, height, slides = _presentation(package)
            ratio = width / height
            result.update(width_in=width / EMU, height_in=height / EMU,
                          aspect_ratio=ratio, slide_count=len(slides))
            if expected_aspect is not None and not abs(ratio - expected_aspect) <= 0.08 + 1e-12:
                errors.append(f"aspect_ratio {ratio:.5f} differs from {expected_aspect} by > 0.08")
            if not 0 <= max_image_area_ratio <= 1:
                raise ValueError("max_image_area_ratio must be in [0,1]")
            for page, part in enumerate(slides, 1):
                content = _slide(package, part).find("p:cSld", NS)
                tree = content.find("p:spTree", NS)
                gradients = len(content.findall(".//a:gradFill", NS))
                result["grad_fill_count"] += gradients
                if gradients and not allow_grad_fill:
                    errors.append(f"Slide {page}: {gradients} a:gradFill found, use a:solidFill")
                page_missing = set()
                for kind, shape, (_, y, w, h) in _items(tree):
                    if kind == "cxnSp":
                        line = shape.find("p:spPr/a:ln", NS)
                        if any(_attr(line, tag, "type", "none") != "none"
                               for tag in ("a:headEnd", "a:tailEnd")):
                            cap = line.get("cap")
                            if cap == "rnd":
                                result["round_cap_arrow_count"] += 1
                                errors.append(f'Slide {page}: arrow cap="rnd", use cap="flat"')
                            elif cap != "flat":
                                result["warnings"].append(f'Slide {page}: arrow needs cap="flat"')
                    if kind == "pic":
                        result["pic_count"] += 1
                        if min(w, h) <= 0:
                            errors.append(f"Slide {page}: missing or invalid picture dimensions")
                            continue
                        area = w * h / (width * height)
                        result["max_pic_area_ratio"] = max(result["max_pic_area_ratio"], area)
                        if area > max_image_area_ratio:
                            errors.append(f"Slide {page}: max_pic_area_ratio {area:.5f} "
                                          f"exceeds {max_image_area_ratio}")
                    elif kind in ("sp", "cxnSp"):
                        result["sp_count" if kind == "sp" else "cxn_count"] += 1
                        title = (kind == "sp" and 0 <= y < 0.12 * height and w > width / 2
                                 and (_attr(shape, "p:nvSpPr/p:cNvSpPr", "txBox") in ("1", "true")
                                      or shape.find("p:spPr/a:prstGeom", NS) is None))
                        for run in shape.findall("p:txBody/a:p/a:r", NS):
                            text = run.findtext("a:t", "", NS)
                            if not text.strip():
                                continue
                            result["text_run_count"] += 1
                            face = _attr(run.find("a:rPr", NS), "a:latin", "typeface", "").strip()
                            fonts_found.add(face or "<inherited>")
                            if not face or face.startswith("+") or face.casefold() == DEFAULT_FONT.casefold():
                                page_missing.update(MISSING_GLYPHS.intersection(text))
                            if title and int(_attr(run, "a:rPr", "sz", 0)) >= 1600:
                                result["warnings"].append(
                                    f"Slide {page}: check top title for duplicate LaTeX \\caption{{}}")
                                title = False
                            if enforce_fonts and (not face or face.startswith("+") or face not in allowed_set):
                                bad_fonts.add((page, face or "<inherited>"))
                missing.update(page_missing)
                if page_missing and not allow_missing_glyphs:
                    errors.append(f"Slide {page}: {DEFAULT_FONT} missing glyphs "
                                  f"{''.join(sorted(page_missing))}, use add_vector_op_circle or vector paths")
            result["forbidden_missing_glyphs"] = sorted(missing)
            result["fonts_found"] = sorted(fonts_found)
            for page, face in sorted(bad_fonts):
                errors.append(
                    f"Slide {page}: disallowed or unexplicit font '{face}' "
                    f"(allowed: {sorted(allowed_set)})"
                )
            for key, minimum in (("sp_count", min_shapes), ("text_run_count", min_text_runs)):
                if result[key] < minimum:
                    errors.append(f"{key} {result[key]} < {minimum}")
    except (OSError, zipfile.BadZipFile, ET.ParseError, KeyError, ValueError, RuntimeError) as exc:
        errors.append(f"Cannot audit PPTX: {exc}")
    result["ok"] = not errors
    return result


def _color(node, default):
    value = _attr(node, "a:solidFill/a:srgbClr", "val")
    return "#" + value if re.fullmatch("[0-9a-fA-F]{6}", value) else default


def _text_html(body, scale, w, h, cell=None):
    if body is None:
        return ""
    anchor = _attr(cell, "a:tcPr", "anchor", _attr(body, "a:bodyPr", "anchor"))
    rot_deg = int(_attr(body, "a:bodyPr", "rot", 0)) / 60000
    valign = {"ctr": "center", "b": "flex-end"}.get(anchor, "flex-start")

    def inset(side, default):
        value = _attr(body, "a:bodyPr", side + "Ins", default)
        return int(_attr(cell, "a:tcPr", "mar" + side.upper(), value)) * scale

    margin = " ".join(f"{inset(side, default)}px" for side, default in
                      (("t", 45720), ("r", 91440), ("b", 45720), ("l", 91440)))
    paragraphs = []
    for para in body.findall("a:p", NS):
        align = {"ctr": "center", "r": "right"}.get(_attr(para, "a:pPr", "algn"), "left")
        spacing = int(_attr(para, "a:pPr/a:lnSpc/a:spcPct", "val", 100000)) / 100000
        spans = []
        for run in para:
            if run.tag == "{%s}br" % NS["a"]:
                spans.append("<br/>")
                continue
            text = run.findtext("a:t", "", NS)
            if not text:
                continue
            props = run.find("a:rPr", NS)
            font = re.sub(r"[^\w .-]", "", _attr(props, "a:latin", "typeface", DEFAULT_FONT))
            px = int(_attr(run, "a:rPr", "sz", 1400)) / 100 * 12700 * scale
            shift = int(_attr(run, "a:rPr", "baseline", 0)) / 100000
            bold = _attr(run, "a:rPr", "b") in ("1", "true")
            italic = _attr(run, "a:rPr", "i") in ("1", "true")
            style = (f"font-family:'{font}','Times New Roman','Arial Unicode MS',serif;"
                     f"color:{_color(props, '#111111')};"
                     f"font-size:{px * (0.65 if shift else 1)}px;"
                     f"font-weight:{700 if bold else 400};"
                     f"font-style:{'italic' if italic else 'normal'};"
                     f"vertical-align:{px * shift}px")
            spans.append(f'<span style="{style}">{escape(text)}</span>')
        paragraphs.append(f'<div style="text-align:{align};line-height:{spacing};'
                          f'font-size:0">{"".join(spans)}</div>')
    inner_style = (f"display:flex;flex-direction:column;justify-content:{valign};"
                   f"box-sizing:border-box;padding:{margin};white-space:pre-wrap;")
    if abs(rot_deg) in (90.0, 270.0):
        inner_style += (f"width:{h}px;height:{w}px;position:absolute;"
                        f"left:{(w - h) / 2}px;top:{(h - w) / 2}px;"
                        f"transform:rotate({rot_deg}deg);transform-origin:center;")
        return (f'<foreignObject width="{w}" height="{h}" overflow="visible">'
                f'<div xmlns="http://www.w3.org/1999/xhtml" style="position:relative;'
                f'width:{w}px;height:{h}px">'
                f'<div style="{inner_style}">{"".join(paragraphs)}</div></div></foreignObject>')
    inner_style += "height:100%;"
    if rot_deg:
        inner_style += f"transform:rotate({rot_deg}deg);transform-origin:center;"
    return (f'<foreignObject width="{w}" height="{h}" overflow="visible">'
            f'<div xmlns="http://www.w3.org/1999/xhtml" style="{inner_style}">'
            f'{"".join(paragraphs)}</div></foreignObject>')


def _table_svg(shape, w, h, scale):
    table = shape.find("a:graphic/a:graphicData/a:tbl", NS)
    if table is None:
        uri = _attr(shape, "a:graphic/a:graphicData", "uri", "unknown")
        raise RuntimeError(f"Unsupported p:graphicFrame ({uri}) in SVG")

    def edges(nodes, attr, extent):
        sizes = [int(node.get(attr, 0)) for node in nodes]
        if not sizes or min(sizes) <= 0:
            raise ValueError("Invalid table grid or row dimensions")
        total = sum(sizes)
        return [extent * v / total for v in accumulate(sizes, initial=0)]

    rows = table.findall("a:tr", NS)
    xs = edges(table.findall("a:tblGrid/a:gridCol", NS), "w", w)
    ys = edges(rows, "h", h)
    fills, borders, texts = [], [], []
    for r, row in enumerate(rows):
        for c, cell in enumerate(row.findall("a:tc", NS)):
            if any(cell.get(key) in ("1", "true") for key in ("hMerge", "vMerge")):
                continue
            end_c, end_r = c + int(cell.get("gridSpan", 1)), r + int(cell.get("rowSpan", 1))
            if not (c < end_c < len(xs) and r < end_r < len(ys)):
                raise ValueError("Invalid table cell span")
            x, y, right, bottom = xs[c], ys[r], xs[end_c], ys[end_r]
            cw, ch = right - x, bottom - y
            props = cell.find("a:tcPr", NS)
            fill = _color(props, "none")
            fills.append(f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" fill="{fill}"/>')
            for side, x1, y1, x2, y2 in (("L", x, y, x, bottom), ("R", right, y, right, bottom),
                                          ("T", x, y, right, y), ("B", x, bottom, right, bottom)):
                line = cell.find("a:tcPr/a:ln" + side, NS)
                if line is not None and line.find("a:noFill", NS) is not None:
                    continue
                color = _color(line, "#BFBFBF")
                weight = int(line.get("w", 12700) if line is not None else 6350) * scale
                borders.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                               f'stroke="{color}" stroke-width="{weight}"/>')
            text = _text_html(cell.find("a:txBody", NS), scale, cw, ch, cell)
            texts.append(f'<g transform="translate({x} {y})">{text}</g>')
    return "".join(fills + borders + texts)


def _picture_svg(package, rels, shape, w, h):
    rid = _attr(shape, "p:blipFill/a:blip", "{%s}embed" % NS["r"])
    path = rels[rid]
    mime = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".webp": "webp",
            ".gif": "gif", ".bmp": "bmp", ".svg": "svg+xml"}[Path(path).suffix.lower()]
    data = base64.b64encode(package.read(path)).decode("ascii")
    left, right, top, bottom = [int(_attr(shape, "p:blipFill/a:srcRect", edge, 0)) / 100000
                                for edge in "lrtb"]
    iw, ih = w / (1 - left - right), h / (1 - top - bottom)
    return (f'<svg width="{w}" height="{h}" overflow="hidden">'
            f'<image x="{-left * iw}" y="{-top * ih}" width="{iw}" height="{ih}" '
            f'preserveAspectRatio="none" href="data:image/{mime};base64,{data}"/></svg>')


def _connector_points(props, w, h):
    x = w if _attr(props, "a:xfrm", "flipH") in ("1", "true") else 0
    y = h if _attr(props, "a:xfrm", "flipV") in ("1", "true") else 0
    return [(x, y), (w - x, h - y)]


def _arrow_sizes(line, length, weight):
    """Marker depth and full width in stroke units, shared by SVG and cropping."""
    if line is None or length <= 0 or weight <= 0:
        return {}
    ends = {i: line.find(tag, NS) for i, tag in enumerate(("a:headEnd", "a:tailEnd"))
            if _attr(line, tag, "type") == "triangle"}
    ratio = {"sm": 2 / 3, "med": 1, "lg": 5 / 3}
    sizes = {}
    for i, end in ends.items():
        mw = 3.8 * ratio.get(end.get("len"), 1)
        mh = 2.8 * ratio.get(end.get("w"), 1)
        factor = min(1, 0.90 * length / (len(ends) * mw * weight))
        sizes[i] = mw * factor, mh * factor
    return sizes


def _preset_polygon(props, geom, w, h):
    adj = {gd.get("name"): int(gd.get("fmla").split()[1]) / 100000
           for gd in props.findall("a:prstGeom/a:avLst/a:gd", NS)
           if re.fullmatch(r"val -?\d+", gd.get("fmla", ""))}
    short = min(w, h)
    if geom in ("rightArrow", "leftArrow", "upArrow", "downArrow", "notchedRightArrow"):
        vertical = geom in ("upArrow", "downArrow")
        length, width = (h, w) if vertical else (w, h)
        shaft = min(1, max(0, adj.get("adj1", 0.5)))
        depth = min(length, short * max(0, adj.get("adj2", 0.5)))
        base, inset = length - depth, width * (1 - shaft) / 2
        points = [(0, inset), (base, inset), (base, 0), (length, width/2),
                  (base, width), (base, width - inset), (0, width - inset)]
        if geom == "notchedRightArrow":
            points.append((depth * shaft, width/2))
        if geom in ("leftArrow", "upArrow"):
            points = [(length - x, y) for x, y in points]
        if vertical:
            points = [(y, x) for x, y in points]
    elif geom == "diamond":
        points = [(0, h/2), (w/2, 0), (w, h/2), (w/2, h)]
    elif geom == "triangle":
        points = [(0, h), (w * min(1, max(0, adj.get("adj", 0.5))), 0), (w, h)]
    elif geom == "chevron":
        d = min(w, short * max(0, adj.get("adj", 0.5)))
        points = [(0, 0), (w-d, 0), (w, h/2), (w-d, h), (0, h), (d, h/2)]
    elif geom in ("hexagon", "trapezoid", "parallelogram"):
        d = short * max(0, adj.get("adj" if geom != "hexagon" else "adj1", 0.25))
        d = min(d, w if geom == "parallelogram" else w/2)
        if geom == "hexagon":
            points = [(0, h/2), (d, 0), (w-d, 0), (w, h/2), (w-d, h), (d, h)]
        elif geom == "trapezoid":
            points = [(0, h), (d, 0), (w-d, 0), (w, h)]
        else:
            points = [(0, h), (d, 0), (w, 0), (w-d, h)]
    else:
        raise RuntimeError(f"Unsupported preset geometry in SVG: {geom}")
    flip_x = _attr(props, "a:xfrm", "flipH") in ("1", "true")
    flip_y = _attr(props, "a:xfrm", "flipV") in ("1", "true")
    return " ".join(f"{w-x if flip_x else x},{h-y if flip_y else y}" for x, y in points)


def _shape_svg(package, rels, index, item, scale):
    kind, shape, bounds = item
    x, y, w, h = (v * scale for v in bounds)
    if kind == "graphicFrame":
        rotation = int(_attr(shape, "p:xfrm", "rot", 0)) / 60000
        return (f'<g transform="translate({x} {y}) rotate({rotation} {w/2} {h/2})">'
                + _table_svg(shape, w, h, scale) + "</g>")
    props = shape.find("p:spPr", NS)
    line = props.find("a:ln", NS)
    color = _color(line, "none")
    weight = int(_attr(props, "a:ln", "w", 12700)) * scale
    stroke = f'stroke="{color}" stroke-width="{weight}"'
    dash = _attr(line, "a:prstDash", "val")
    if dash in ("dash", "dot", "sysDot", "sysDash"):
        length = 1 if dash.lower().endswith("dot") else 4
        stroke += f' stroke-dasharray="{length * weight} {3 * weight}"'
    content = []
    rotation = int(_attr(props, "a:xfrm", "rot", 0)) / 60000
    if kind == "cxnSp":
        ends = _connector_points(props, w, h)
        points = list(ends)
        length = math.hypot(w, h)
        stroke += ' stroke-linecap="butt"'
        for i, (mw, mh) in _arrow_sizes(line, length, weight).items():
            px, py = ends[i]
            dx, dy = ends[1-i][0] - px, ends[1-i][1] - py
            rx = mw / 3.8
            trim = (mw - rx) * weight
            points[i] = px + dx / length * trim, py + dy / length * trim
            side = ("start", "end")[i]
            name = f"arrow{index}{side}"
            # Preserve the default marker spelling without rounding scaled tips or anchors.
            tip, height, ref, mid = (f"{v:.3f}" if v == round(v, 3) else str(v)
                                     for v in (mw, mh, rx, mh/2))
            content.append(f'<defs><marker id="{name}" markerWidth="{tip}" markerHeight="{height}" '
                           f'refX="{ref}" refY="{mid}" orient="auto-start-reverse" '
                           f'markerUnits="strokeWidth"><path d="M0,0 L{tip},{mid} '
                           f'L0,{height} L{0.65*rx},{mid} Z" fill="{color}"/></marker></defs>')
            stroke += f' marker-{side}="url(#{name})"'
        coords = " ".join(f"{px},{py}" for px, py in points)
        content.append(f'<polyline points="{coords}" fill="none" {stroke}/>')
    else:
        if kind == "pic":
            content.append(_picture_svg(package, rels, shape, w, h))
        fill = _color(props, "none")
        cust = props.find("a:custGeom/a:pathLst/a:path", NS)
        geom = _attr(props, "a:prstGeom", "prst")
        if cust is not None:
            pw = float(cust.get("w") or w or 1)
            ph = float(cust.get("h") or h or 1)
            sx, sy = (w / pw if pw else 1.0), (h / ph if ph else 1.0)
            cmds = []
            for seg in cust:
                tag = seg.tag.rsplit("}", 1)[-1]
                pts = [(float(pt.get("x", 0)) * sx, float(pt.get("y", 0)) * sy)
                       for pt in seg.findall("a:pt", NS)]
                if tag == "moveTo" and pts:
                    cmds.append(f"M{pts[0][0]:.2f},{pts[0][1]:.2f}")
                elif tag == "lnTo" and pts:
                    cmds.append(f"L{pts[0][0]:.2f},{pts[0][1]:.2f}")
                elif tag == "cubicBezTo" and len(pts) == 3:
                    cmds.append("C" + " ".join(f"{px:.2f},{py:.2f}" for px, py in pts))
                elif tag == "close":
                    cmds.append("Z")
            if cmds:
                content.append(f'<path d="{" ".join(cmds)}" fill="{fill}" {stroke}/>')
        elif geom == "ellipse":
            content.append(f'<ellipse cx="{w/2}" cy="{h/2}" rx="{w/2}" ry="{h/2}" '
                           f'fill="{fill}" {stroke}/>')
        elif geom not in ("", "rect", "roundRect"):
            coords = _preset_polygon(props, geom, w, h)
            if fill == "none" and props.find("a:noFill", NS) is None:
                fill = "#4F81BD"
            content.append(f'<polygon points="{coords}" fill="{fill}" {stroke}/>')
        else:
            radius = 0
            if geom == "roundRect":
                formula = _attr(props, "a:prstGeom/a:avLst/a:gd", "fmla", "val 16667")
                radius = min(w, h) * int(formula.split()[-1]) / 100000
            content.append(f'<rect width="{w}" height="{h}" rx="{radius}" '
                           f'fill="{fill}" {stroke}/>')
        content.append(_text_html(shape.find("p:txBody", NS), scale, w, h))
    return (f'<g transform="translate({x} {y}) rotate({rotation} {w/2} {h/2})">'
            + "".join(content) + "</g>")


def _tight_bounds(tree, pad_pt):
    """Union of transformed shape boxes, strokes and arrowhead vertices in EMUs."""
    left = top = math.inf
    right = bottom = -math.inf
    for kind, shape, (x, y, w, h) in _items(tree):
        props = shape.find("p:spPr", NS)
        line = shape.find("p:spPr/a:ln", NS)
        sw = int(line.get("w", 12700)) if line is not None and line.find("a:noFill", NS) is None else 0
        transform = "p:xfrm" if kind == "graphicFrame" else "p:spPr/a:xfrm"
        angle = math.radians(int(_attr(shape, transform, "rot", 0)) / 60000)
        cos, sin = math.cos(angle), math.sin(angle)
        if kind == "cxnSp":
            ends = _connector_points(props, w, h)
            points = list(ends)
            length = math.hypot(w, h)
            if length:
                arrows = _arrow_sizes(line, length, sw)
                for i, (px, py) in enumerate(ends):
                    ux = (ends[1-i][0] - px) / length
                    uy = (ends[1-i][1] - py) / length
                    mw, mh = arrows.get(i, (0, 1))
                    depth, half = mw * sw, mh * sw / 2
                    points.extend((px + ux * depth - uy * d, py + uy * depth + ux * d)
                                  for d in (-half, half))
                    if mh < 1:
                        trim = depth * (1 - 1 / 3.8)
                        points.extend((px + ux * trim - uy * d, py + uy * trim + ux * d)
                                      for d in (-sw/2, sw/2))
        else:
            points = [(px, py) for px in (-sw/2, w + sw/2) for py in (-sw/2, h + sw/2)]
        for px, py in points:
            dx, dy = px - w/2, py - h/2
            u, v = x + w/2 + dx*cos - dy*sin, y + h/2 + dx*sin + dy*cos
            left, right = min(left, u), max(right, u)
            top, bottom = min(top, v), max(bottom, v)
    if not math.isfinite(left):
        raise ValueError("Cannot tight-crop an empty slide")
    pad = pad_pt * 12700
    return left - pad, top - pad, right - left + 2*pad, bottom - top + 2*pad


def _html(package, part, width, height, scale, view_box=None):
    slide = _slide(package, part)
    tree = slide.find("p:cSld/p:spTree", NS)
    bg = _color(slide.find("p:cSld/p:bg/p:bgPr", NS), "#FFFFFF")
    rels = _rels(package, part) if tree.find(".//p:pic", NS) is not None else {}
    svg = "".join(_shape_svg(package, rels, i, item, scale)
                  for i, item in enumerate(_items(tree)))
    box = ""
    style = ""
    if view_box is not None:
        box = ' viewBox="' + " ".join(map(str, view_box)) + '"'
        style = (f'<style>@page {{ size: {width / 96:.6f}in {height / 96:.6f}in; margin: 0; }}'
                 'html,body { margin:0; padding:0; overflow:hidden; -webkit-print-color-adjust:exact; '
                 'print-color-adjust:exact } body > svg { display:block; position:absolute; left:0; top:0 }'
                 '</style>')
    return ('<!doctype html><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            'img-src data:; style-src \'unsafe-inline\'">'
            f'{style}<body style="margin:0;background:{bg};overflow:hidden">'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}"{box}>'
            f'{svg}</svg></body>')


def _command(args):
    proc = subprocess.run(list(map(str, args)), capture_output=True, timeout=90)
    if proc.returncode:
        reason = proc.stderr.decode("utf-8", "replace").strip()[-500:]
        if proc.returncode < 0 and not reason:
            reason = signal.Signals(-proc.returncode).name
        raise RuntimeError(f"{Path(args[0]).name} failed ({proc.returncode}): {reason}")


def _office():
    mac = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
    return shutil.which("soffice") or shutil.which("libreoffice") or (str(mac) if mac.is_file() else None)


def _office_pdf(office, deck, tmp, slide=None, bounds=None):
    # Isolated headless Impress builds may only see their bundled fonts.
    profile = tmp / "office"
    for font in Path("/System/Library/Fonts/Supplemental").glob("Times New Roman*.ttf"):
        fonts = profile / "user" / "fonts"
        fonts.mkdir(parents=True, exist_ok=True)
        link = fonts / font.name
        if not link.exists():
            link.symlink_to(font)
    target = "pdf"
    if slide is not None:
        target += ":impress_pdf_Export:" + json.dumps(
            {"PageRange": {"type": "string", "value": str(slide)}})
    if bounds is not None:
        # Move only top-level shapes, preserving group-local coordinates and the source deck.
        from pptx import Presentation
        copy = Presentation(deck)
        x, y, w, h = map(round, bounds)
        size = copy._element.sldSz
        size.set("cx", str(w))
        size.set("cy", str(h))
        for shape in copy.slides[slide - 1].shapes:
            shape.left -= x
            shape.top -= y
        deck = tmp / "cropped.pptx"
        copy.save(deck)
    _command([office, "--headless", "-env:UserInstallation=" + profile.as_uri(),
              "--convert-to", target, "--outdir", tmp, deck])
    return tmp / (deck.stem + ".pdf")


def _pdf_preview(converter, pdf, tmp, width, height, slide):
    prefix = tmp / f"office-preview-{slide}"
    _command([converter, "-f", str(slide), "-l", str(slide), "-png", "-singlefile",
              "-scale-to-x", width, "-scale-to-y", height, pdf, prefix])
    return prefix.with_suffix(".png")


def _chrome(tmp, page, *flags):
    chrome = next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                               shutil.which("google-chrome"), shutil.which("chromium"))
                   if p and Path(p).is_file()), None)
    if not chrome:
        raise RuntimeError("Google Chrome not found")
    _command([chrome, "--headless", "--disable-gpu", "--no-first-run",
              "--use-mock-keychain", "--no-pings", "--disable-extensions",
              "--no-default-browser-check", "--disable-background-networking",
              "--disable-sync", "--force-device-scale-factor=1", "--hide-scrollbars",
              "--user-data-dir=" + str(tmp / "profile"), *flags, page.as_uri()])


def _chrome_preview(tmp, page, width, height):
    shot = page.with_suffix(".png")
    _chrome(tmp, page, f"--window-size={width},{height}", "--screenshot=" + str(shot))
    return shot


def _png_bytes(shot, width, height):
    data = shot.read_bytes()
    if (not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 33
            or struct.unpack(">II", data[16:24]) != (width, height)):
        raise ValueError("Invalid preview PNG or unexpected dimensions")
    return data


def _pages(slides, slide, all_slides):
    if all_slides:
        return range(1, len(slides) + 1)
    if not 1 <= slide <= len(slides):
        raise ValueError(f"slide must be in 1..{len(slides)}")
    return [slide]


def render(pptx_path, out, width=1920, slide=1, all_slides=False):
    result = dict(ok=False, mode="render", pptx_path=str(pptx_path), preview_path=str(out),
                  preview_paths=[], renderer=None, width=None, height=None, error=None)
    try:
        deck, out = Path(pptx_path).resolve(), Path(out)
        if deck == out.resolve() or width < 1:
            raise ValueError("Use a distinct preview path and a positive width")
        office, converter = _office(), shutil.which("pdftoppm")
        with zipfile.ZipFile(deck) as package, tempfile.TemporaryDirectory(prefix="pptx-preview-") as folder:
            cx, cy, slides = _presentation(package)
            height = max(1, round(width * cy / cx))
            tmp = Path(folder).resolve()
            pdf = None
            for n in _pages(slides, slide, all_slides):
                part = slides[n - 1]
                _slide(package, part)
                path = out
                if all_slides:
                    path = (out.with_name(f"{out.stem}_slide{n}.png") if out.suffix.lower() == ".png"
                            else out / f"slide_{n}.png")
                failures = []
                for engine in ("libreoffice", "chrome"):
                    if engine == "libreoffice" and not (office and converter):
                        continue
                    result["renderer"] = engine
                    try:
                        if engine == "libreoffice":
                            pdf = pdf or _office_pdf(office, deck, tmp)
                            shot = _pdf_preview(converter, pdf, tmp, width, height, n)
                        else:
                            page = tmp / f"slide-{n}.html"
                            page.write_text(_html(package, part, width, height, width / cx), encoding="utf-8")
                            shot = _chrome_preview(tmp, page, width, height)
                        data = _png_bytes(shot, width, height)
                        break
                    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
                        failures.append(f"{engine}: {exc}")
                else:
                    raise RuntimeError(f"Slide {n}: " + " | ".join(failures))
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                result["preview_paths"].append(str(path))
                result.update(preview_path=result["preview_paths"][0], width=width, height=height)
        result["ok"] = True
    except Exception as exc:
        result["error"] = str(exc)
    return result


def _pdf_bytes(path):
    data = path.read_bytes()
    if not data.startswith(b"%PDF-") or not data.rstrip().endswith(b"%%EOF"):
        raise ValueError("Invalid PDF output")
    return data


def _export_page(package, deck, part, n, bounds, tight, path, svg, png):
    scale = 96 / EMU
    view = tuple(v * scale for v in bounds)
    width, height = view[2:]
    if min(width, height) <= 0:
        raise ValueError("Empty export area")
    pw, ph = max(1, round(width * 1.5)), max(1, round(height * 1.5))
    with tempfile.TemporaryDirectory(prefix="pptx-pdf-") as folder:
        tmp = Path(folder).resolve()
        page = tmp / "slide.html"
        pdf = tmp / "slide.pdf"
        html = None
        try:
            html = _html(package, part, width, height, scale, view)
            page.write_text(html, encoding="utf-8")
            _chrome(tmp, page, "--no-pdf-header-footer", "--print-to-pdf=" + str(pdf))
            data = _pdf_bytes(pdf)
            engine = "chrome"
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
            office = _office()
            if not office:
                raise RuntimeError(f"Slide {n}: {exc} | LibreOffice not found") from exc
            pdf = _office_pdf(office, deck, tmp, n, bounds if tight else None)
            data = _pdf_bytes(pdf)
            engine = "libreoffice"
        if svg:
            if html is not None:
                vector = html[html.index("<svg"):html.rindex("</svg>") + 6]
            else:
                # A frame or preset unsupported by SVG must also survive in the sidecar.
                converter = shutil.which("pdftocairo")
                if not converter:
                    raise RuntimeError("LibreOffice PDF needs pdftocairo for --svg")
                sidecar = tmp / "slide.svg"
                _command([converter, "-svg", pdf, sidecar])
                vector = sidecar.read_text(encoding="utf-8")
        if png:
            if engine == "chrome":
                # Scale the outer viewport only. The viewBox keeps text and nested images aligned.
                page.write_text(html.replace(f'width="{width}" height="{height}"',
                                             f'width="{pw}" height="{ph}"', 1), encoding="utf-8")
                shot = _chrome_preview(tmp, page, pw, ph)
            else:
                shot = _pdf_preview("pdftoppm", pdf, tmp, pw, ph, 1)
            preview = _png_bytes(shot, pw, ph)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        if svg:
            path.with_suffix(".svg").write_text(vector, encoding="utf-8")
        if png:
            path.with_suffix(".png").write_bytes(preview)
    return engine


def export_pdf(pptx_path, out, out_dir=None, slide=1, all_slides=False,
               tight=False, pad_pt=4.0, svg=False, png=False):
    result = dict(ok=False, mode="export-pdf", pptx_path=str(pptx_path),
                  pdf_path=None, pdf_paths=[], svg_paths=[], png_paths=[], renderer=None, error=None)
    try:
        deck = Path(pptx_path).resolve()
        if not out and not out_dir:
            raise ValueError("export-pdf requires --out or --out-dir")
        out = Path(out) if out else Path(f"fig{slide}.pdf")
        if all_slides and (out_dir or out.is_dir() or out.suffix.lower() != ".pdf"):
            out_dir = Path(out_dir or out)
            out = Path("fig.pdf")
        if out.suffix.lower() != ".pdf" or not math.isfinite(pad_pt) or pad_pt < 0:
            raise ValueError("Use a .pdf output and a finite non-negative pad-pt")
        if out_dir:
            out = Path(out_dir) / out.name
        with zipfile.ZipFile(deck) as package:
            cx, cy, slides = _presentation(package)
            for n in _pages(slides, slide, all_slides):
                part = slides[n - 1]
                path = out
                if all_slides:
                    path = out.with_name(f"fig{n}.pdf" if out_dir else f"{out.stem}_slide{n}.pdf")
                if path.resolve() == deck:
                    raise ValueError("Use a distinct PDF path")
                bounds = (0, 0, cx, cy)
                if tight:
                    tree = _slide(package, part).find("p:cSld/p:spTree", NS)
                    bounds = _tight_bounds(tree, pad_pt)
                result["renderer"] = _export_page(package, deck, part, n, bounds, tight, path, svg, png)
                result["pdf_paths"].append(str(path))
                result["pdf_path"] = result["pdf_paths"][0]
                if svg:
                    result["svg_paths"].append(str(path.with_suffix(".svg")))
                if png:
                    result["png_paths"].append(str(path.with_suffix(".png")))
        result["ok"] = True
    except Exception as exc:
        result["error"] = str(exc)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    clip = commands.add_parser("crop", help="Crop an image to PNG")
    clip.add_argument("--image", required=True)
    clip.add_argument("--box", required=True, metavar="X1,Y1,X2,Y2")
    clip.add_argument("--out", required=True)
    clip.add_argument("--normalized", action="store_true")
    check = commands.add_parser("audit", help="Check OOXML editability")
    check.add_argument("pptx_path")
    check.add_argument("--expected-aspect", type=float)
    check.add_argument("--max-image-area-ratio", type=float, default=0.45)
    check.add_argument("--min-shapes", type=int, default=8)
    check.add_argument("--min-text-runs", type=int, default=12)
    check.add_argument("--allowed-fonts", default=DEFAULT_FONT,
                       help="Comma-separated allowed Latin fonts (default 'Times New Roman'; '*' to disable)")
    check.add_argument("--allow-grad-fill", action="store_true")
    check.add_argument("--allow-missing-glyphs", action="store_true")
    palette = commands.add_parser("extract-palette", help="Count slide sRGB colors by role")
    palette.add_argument("pptx_path")
    preview = commands.add_parser("render", help="Render selected slides to PNG")
    preview.add_argument("--width", type=int, default=1920)
    export = commands.add_parser("export-pdf", help="Print one vector PDF per selected slide")
    export.add_argument("--out-dir")
    export.add_argument("--tight", action="store_true")
    export.add_argument("--pad-pt", type=float, default=4.0)
    export.add_argument("--svg", action="store_true")
    export.add_argument("--png", action="store_true")
    for cmd in (preview, export):
        cmd.add_argument("pptx_path")
        cmd.add_argument("--out", required=cmd is preview)
        selection = cmd.add_mutually_exclusive_group()
        selection.add_argument("--slide", type=int, default=1, help="1-based slide number (default 1)")
        selection.add_argument("--all-slides", action="store_true")
    join = commands.add_parser("merge", help="Losslessly merge 1-slide pure-vector PPTXs")
    join.add_argument("sources", nargs="+")
    join.add_argument("--out", required=True)
    join.add_argument("--width-in", type=float)
    join.add_argument("--height-in", type=float)
    for cmd in (clip, check, preview, join, palette, export):
        cmd.add_argument("--json", action="store_true")
    options = vars(parser.parse_args(argv))
    mode = options.pop("mode")
    compact = options.pop("json")
    if mode == "crop":
        try:
            result = crop(**options)
        except (ValueError, OSError, ImportError) as exc:
            result = dict(ok=False, mode=mode, error=str(exc))
    elif mode == "audit":
        result = audit(**options)
    elif mode == "extract-palette":
        result = extract_palette(**options)
    elif mode == "export-pdf":
        if not options["out"] and not options["out_dir"]:
            export.error("provide --out or --out-dir")
        result = export_pdf(**options)
    elif mode == "merge":
        out = options.pop("out")
        result = merge_slides(options.pop("sources"), out, **options)
    else:
        result = render(**options)
    print(json.dumps(result, ensure_ascii=False, indent=None if compact else 2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
