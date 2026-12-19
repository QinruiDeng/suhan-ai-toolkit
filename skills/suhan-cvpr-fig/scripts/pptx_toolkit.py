#!/usr/bin/env python3
from __future__ import annotations

"""Editable scientific figures. Geometry is in inches, typography in points."""

import argparse
import base64
from html import escape
import json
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
              head_end=True, head_start=False):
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
        for tag, enabled in (("headEnd", i == 0 and head_start),
                             ("tailEnd", i == len(points) - 2 and head_end)):
            if enabled:
                node = OxmlElement("a:" + tag)
                node.set("type", "triangle")
                segment._element.spPr.get_or_add_ln().append(node)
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
        if kind not in ("sp", "cxnSp", "pic", "grpSp") or shape.tag != "{%s}%s" % (NS["p"], kind):
            continue
        group = kind == "grpSp"
        props = shape.find("p:grpSpPr" if group else "p:spPr", NS)
        transform = props.find("a:xfrm", NS) if props is not None else None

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


def audit(pptx_path, expected_aspect=None, max_image_area_ratio=0.45,
          min_shapes=8, min_text_runs=12, allowed_fonts=(DEFAULT_FONT,)):
    if isinstance(allowed_fonts, str):
        allowed_fonts = tuple(f.strip() for f in allowed_fonts.split(",") if f.strip())
    allowed_set = set(allowed_fonts) if allowed_fonts else set()
    enforce_fonts = bool(allowed_set) and "*" not in allowed_set
    result = dict(ok=False, mode="audit", pptx_path=str(pptx_path), slide_count=0,
                  width_in=None, height_in=None, aspect_ratio=None, sp_count=0,
                  cxn_count=0, pic_count=0, text_run_count=0, max_pic_area_ratio=0,
                  fonts_found=[], errors=[], warnings=[])
    errors = result["errors"]
    fonts_found = set()
    bad_fonts = set()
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
                tree = _slide(package, part).find("p:cSld/p:spTree", NS)
                for kind, shape, (_, _, w, h) in _items(tree):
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
                    else:
                        result["sp_count" if kind == "sp" else "cxn_count"] += 1
                        for run in shape.findall("p:txBody/a:p/a:r", NS):
                            text = run.findtext("a:t", "", NS)
                            if not text.strip():
                                continue
                            result["text_run_count"] += 1
                            face = _attr(run.find("a:rPr", NS), "a:latin", "typeface", "").strip()
                            fonts_found.add(face or "<inherited>")
                            if enforce_fonts and (not face or face.startswith("+") or face not in allowed_set):
                                bad_fonts.add((page, face or "<inherited>"))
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


def _text_html(body, scale, w, h):
    if body is None:
        return ""
    anchor = _attr(body, "a:bodyPr", "anchor")
    valign = {"ctr": "center", "b": "flex-end"}.get(anchor, "flex-start")
    margin = " ".join(f'{int(_attr(body, "a:bodyPr", side + "Ins", default))*scale}px'
                      for side, default in (("t", 45720), ("r", 91440),
                                            ("b", 45720), ("l", 91440)))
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
    return (f'<foreignObject width="{w}" height="{h}" overflow="visible">'
            f'<div xmlns="http://www.w3.org/1999/xhtml" style="display:flex;'
            f'flex-direction:column;justify-content:{valign};box-sizing:border-box;'
            f'height:100%;padding:{margin};white-space:pre-wrap">{"".join(paragraphs)}'
            '</div></foreignObject>')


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


def _shape_svg(package, rels, index, item, scale):
    kind, shape, bounds = item
    x, y, w, h = (v * scale for v in bounds)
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
        flip_h = _attr(props, "a:xfrm", "flipH") in ("1", "true")
        flip_v = _attr(props, "a:xfrm", "flipV") in ("1", "true")
        x1, y1 = w if flip_h else 0, h if flip_v else 0
        for tag, side in (("headEnd", "start"), ("tailEnd", "end")):
            if _attr(line, "a:" + tag, "type") == "triangle":
                name = f"arrow{index}{side}"
                content.append(f'<defs><marker id="{name}" markerWidth="3" markerHeight="3" '
                               f'refX="3" refY="1.5" orient="auto-start-reverse">'
                               f'<path d="M0,0 L3,1.5 L0,3 Z" fill="{color}"/></marker></defs>')
                stroke += f' marker-{side}="url(#{name})"'
        content.append(f'<polyline points="{x1},{y1} {w-x1},{h-y1}" fill="none" {stroke}/>')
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


def _html(package, part, width, height, scale):
    slide = _slide(package, part)
    tree = slide.find("p:cSld/p:spTree", NS)
    bg = _color(slide.find("p:cSld/p:bg/p:bgPr", NS), "#FFFFFF")
    rels = _rels(package, part) if tree.find(".//p:pic", NS) is not None else {}
    svg = "".join(_shape_svg(package, rels, i, item, scale)
                  for i, item in enumerate(_items(tree)))
    return ('<!doctype html><meta charset="utf-8">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; '
            'img-src data:; style-src \'unsafe-inline\'">'
            f'<body style="margin:0;background:{bg};overflow:hidden">'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">'
            f'{svg}</svg></body>')


def _command(args):
    proc = subprocess.run(list(map(str, args)), capture_output=True, timeout=90)
    if proc.returncode:
        reason = proc.stderr.decode("utf-8", "replace").strip()[-500:]
        if proc.returncode < 0 and not reason:
            reason = signal.Signals(-proc.returncode).name
        raise RuntimeError(f"{Path(args[0]).name} failed ({proc.returncode}): {reason}")


def _office_render(office, converter, deck, tmp, width, height):
    _command([office, "--headless", "-env:UserInstallation=" + (tmp / "office").as_uri(),
              "--convert-to", "pdf", "--outdir", tmp, deck])
    pdf = tmp / (deck.stem + ".pdf")
    _command([converter, "-f", "1", "-l", "1", "-png", "-singlefile",
              "-scale-to-x", width, "-scale-to-y", height, pdf, tmp / "office-preview"])
    return tmp / "office-preview.png"


def _chrome_render(deck, tmp, width, height):
    chrome = next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                               shutil.which("google-chrome"), shutil.which("chromium"))
                   if p and Path(p).is_file()), None)
    if not chrome:
        raise RuntimeError("Google Chrome not found")
    page = tmp / "slide.html"
    with zipfile.ZipFile(deck) as package:
        cx, _, slides = _presentation(package)
        page.write_text(_html(package, slides[0], width, height, width / cx), encoding="utf-8")
    shot = tmp / "chrome-preview.png"
    _command([chrome, "--headless", "--disable-gpu", "--no-first-run",
              "--use-mock-keychain", "--no-pings", "--disable-extensions",
              "--no-default-browser-check", "--disable-background-networking",
              "--disable-sync", "--force-device-scale-factor=1", "--hide-scrollbars",
              "--user-data-dir=" + str(tmp / "profile"), f"--window-size={width},{height}",
              "--screenshot=" + str(shot), page.as_uri()])
    return shot


def render(pptx_path, out, width=1920):
    result = dict(ok=False, mode="render", pptx_path=str(pptx_path), preview_path=str(out),
                  renderer=None, width=None, height=None, error=None)
    try:
        deck, out = Path(pptx_path).resolve(), Path(out).resolve()
        if deck == out or width < 1:
            raise ValueError("Use a distinct preview path and a positive width")
        with zipfile.ZipFile(deck) as package:
            cx, cy, slides = _presentation(package)
            _slide(package, slides[0])
        height = max(1, round(width * cy / cx))
        office = shutil.which("soffice") or shutil.which("libreoffice")
        mac_office = Path("/Applications/LibreOffice.app/Contents/MacOS/soffice")
        if not office and mac_office.is_file():
            office = str(mac_office)
        converter = shutil.which("pdftoppm")
        with tempfile.TemporaryDirectory(prefix="pptx-preview-") as folder:
            tmp = Path(folder).resolve()
            failures = []
            for engine in ("libreoffice", "chrome"):
                if engine == "libreoffice" and not (office and converter):
                    continue
                result["renderer"] = engine
                try:
                    if engine == "libreoffice":
                        shot = _office_render(office, converter, deck, tmp, width, height)
                    else:
                        shot = _chrome_render(deck, tmp, width, height)
                    data = shot.read_bytes()
                    if (not data.startswith(b"\x89PNG\r\n\x1a\n") or len(data) < 33
                            or struct.unpack(">II", data[16:24]) != (width, height)):
                        raise ValueError("Invalid preview PNG or unexpected dimensions")
                except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
                    failures.append(f"{engine}: {exc}")
                    continue
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(data)
                result.update(ok=True, width=width, height=height)
                break
            if not result["ok"]:
                result["error"] = " | ".join(failures)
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
    preview = commands.add_parser("render", help="Render the first saved slide to PNG")
    preview.add_argument("pptx_path")
    preview.add_argument("--out", required=True)
    preview.add_argument("--width", type=int, default=1920)
    for cmd in (clip, check, preview):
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
    else:
        result = render(**options)
    print(json.dumps(result, ensure_ascii=False, indent=None if compact else 2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
