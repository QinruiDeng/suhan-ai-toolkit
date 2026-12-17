#!/usr/bin/env python3
"""Build native UESTC slides from the local deck-spec schema."""
import argparse
import json
import math
import re
from pathlib import Path
from uuid import uuid4

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE as Shape
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

ASSETS = Path(__file__).resolve().parents[1] / "assets"
BRAND = ASSETS / "uestc"
W, H = 40/3, 7.5
X, Y, WIDTH, HEIGHT = .45, 1.72, 12.43, 5.02
WHITE, INK, MUTED = "FFFFFF", "1F2937", "4B5563"
BLUE = "004098"
PALETTES = {
    "uestc-blue": (BLUE, "1D4E89", "0068B7", "EEF4FB", "BDD2EC"),
    "academic-red": ("A61C1C", "7F1D1D", "B91C1C", "FDF2F2", "B91C1C"),
    "uestc-ginkgo": ("0B2D5C", "163A6B", "C88A1E", "F4F6FA", "D6DDE8"),
}
GOLD_TINT = "FDF6E7"
TOKEN = re.compile(r"([A-Za-z0-9][A-Za-z0-9._%+/:\-]*)")
ALIGN = {"l": PP_ALIGN.LEFT, "c": PP_ALIGN.CENTER, "r": PP_ALIGN.RIGHT}


def write_text(frame, value, size, color=INK, bold=False, title=False, align="c"):
    """One explicit pair of fonts on every run, including punctuation."""
    frame.clear()
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
    for i, line in enumerate(str(value).split("\n")):
        p = frame.add_paragraph() if i else frame.paragraphs[0]
        p.alignment = ALIGN[align]
        p.space_before = p.space_after = Pt(0)
        p.line_spacing = 1.0
        for part in filter(None, TOKEN.split(line)):
            run = p.add_run()
            run.text = part
            run.font.size = Pt(size)
            run.font.bold = bool(bold)
            run.font.color.rgb = RGBColor.from_string(color)
            run.font.name = "Times New Roman"
            props = run._r.get_or_add_rPr()
            props.set("lang", "en-US" if TOKEN.fullmatch(part) else "zh-CN")
            ea = OxmlElement("a:ea")
            ea.set("typeface", "Microsoft YaHei")
            props.append(ea)


def split(box, n, vertical=False, gap=.18):
    x, y, w, h = box
    if n < 1:
        raise ValueError("布局所需的条目或面板为空")
    step = ((h if vertical else w) + gap) / n
    return [(x, y+i*step, w, step-gap) if vertical else (x+i*step, y, step-gap, h)
            for i in range(n)]


class Page:
    def __init__(self, slide, spec, data, number, base):
        self.s, self.d, self.base = slide, data, base
        self.s.name = layout = data["layout"]
        theme = spec.get("theme", "uestc-blue")
        self.red = theme == "academic-red"
        self.ginkgo = theme == "uestc-ginkgo"
        self.primary, self.deep, self.accent, self.tint, self.edge = PALETTES[theme]
        if layout in ("C01", "C02", "C03", "C04"):
            self.structure(spec)
        elif re.fullmatch(r"L(0[1-9]|1[0-7])", layout):
            self.header(spec, number)
            self.body(int(layout[1:]))
        else:
            raise ValueError(f"未知布局 {layout}")
        if data.get("notes"):
            write_text(slide.notes_slide.notes_text_frame, data["notes"], 16, align="l")

    def shape(self, box, fill=None, border=None, dash=False, kind=Shape.RECTANGLE, name=None):
        x, y, w, h = box
        if min(w, h) <= 0:
            raise ValueError(f"{self.s.name} 内容超出可用空间，请拆页")
        s = self.s.shapes.add_shape(kind, *map(Inches, box))
        if name:
            s.name = name
        if kind == Shape.ROUNDED_RECTANGLE:
            s.adjustments[0] = min(.18, .105/min(w, h))
        if fill:
            s.fill.solid()
            s.fill.fore_color.rgb = RGBColor.from_string(fill)
        else:
            s.fill.background()
        if border:
            s.line.color.rgb = RGBColor.from_string(border)
            s.line.width = Pt(1.15 if dash else .85)
            if dash:
                e = OxmlElement("a:prstDash")
                e.set("val", "dash")
                s._element.spPr.ln.append(e)
        else:
            s.line.fill.background()
        # Suppress theme effects on auto-shapes.
        style = s._element.find(qn("p:style"))
        if style is not None:
            s._element.remove(style)
        return s

    def text(self, box, value, size=16, color=INK, bold=False, title=False,
             align="c", name=None, fill=None, kind=Shape.RECTANGLE):
        if value is None or value == "":
            return
        if fill:
            s = self.shape(box, fill, kind=kind, name=name)
        else:
            s = self.s.shapes.add_textbox(*map(Inches, box))
            s.name = name or "Text"
        write_text(s.text_frame, value, size, color, bold, title, align)
        return s

    def picture(self, path, box):
        path = self.base / path
        with Image.open(path) as im:
            iw, ih = im.size
        x, y, w, h = box
        scale = min(w/iw, h/ih)
        pw, ph = iw*scale, ih*scale
        self.s.shapes.add_picture(str(path), *map(Inches, (x+(w-pw)/2, y+(h-ph)/2, pw, ph)))

    def structure(self, spec):
        d = self.d
        layout = d["layout"]
        primary = self.primary
        t = self.text
        if layout in ("C01", "C04"):
            meta = {**spec.get("meta", {}), **d}
            person = meta.get("presenter", "[汇报人]")
            school = meta.get("school", "电子科技大学 · [学院名称]")
            date = meta.get("date", "[YYYY 年 MM 月]")
            cover = layout == "C01"
            if self.ginkgo:
                self.picture(BRAND / ("cover_bg_ginkgo.jpg" if cover else "ending_bg_ginkgo.jpg"), (0, 0, W, H))
                self.picture(BRAND / "uestc_logo_horizontal.png", (.52, .36, 4.35, .94))
                if cover:
                    badge = d.get("badge", meta.get("report_type", "学术汇报"))
                    t((.58, 1.98, max(1.85, len(badge)*.25+.48), .44), badge, 15, self.primary, True, True,
                      fill=GOLD_TINT, kind=Shape.ROUNDED_RECTANGLE)
                    self.shape((.58, 1.98, .06, .44), self.accent)
                    t((.56, 2.68, 5.45, 1.38), d.get("title", spec.get("title", "[汇报主标题]")),
                      36, self.primary, True, True, "l", "Title")
                    self.shape((.58, 4.18, 1.15, .055), self.accent)
                    t((.58, 4.38, 5.45, .56), d.get("subtitle", spec.get("subtitle")), 19, self.deep, align="l", name="Subtitle")
                    advisor = meta.get("advisor", "[指导老师]")
                    self.shape((.58, 5.42, 5.20, .014), self.edge)
                    t((.58, 5.66, 5.45, .44), f"汇报人：{person}　　指导老师：{advisor}", 16, INK, align="l")
                    t((.58, 6.20, 5.45, .42), f"{school}　　{date}", 15, MUTED, align="l")
                else:
                    t((.5, 1.98, W-1, .88), d.get("title", "请各位老师批评指正"), 38, self.primary, True, True, name="Title")
                    t((.5, 2.94, W-1, .50), d.get("subtitle", "THANKS FOR LISTENING"), 19, self.accent, True, name="Subtitle")
                    self.shape(((W-1.15)/2, 3.74, 1.15, .048), self.accent)
                    t((.5, 4.46, W-1, .45), f"汇报人：{person}", 18, self.primary, True)
                    t((.5, 5.02, W-1, .42), f"{school}　　{date}", 16, MUTED)
                return
            self.picture(BRAND / ("cover_bg.jpg" if cover else "ending_bg.png"), (0, 0, W, H))
            self.picture(BRAND / "uestc_logo_horizontal.png", (.48, .32, 4.55, 1))
            if cover:
                badge = d.get("badge", meta.get("report_type", "学术汇报"))
                t((.67, 2.12, max(1.9, len(badge)*.26+.5), .49), badge, 17, WHITE, True, True,
                  fill=BLUE, kind=Shape.ROUNDED_RECTANGLE)
                t((.63, 2.87, 7.2, 1.35), d.get("title", spec.get("title", "[汇报主标题]")),
                  38, BLUE, True, True, "l", "Title")
                t((.69, 4.24, 7.1, .56), d.get("subtitle", spec.get("subtitle")), 20, "1D4E89", align="l", name="Subtitle")
                advisor = meta.get("advisor", "[指导老师]")
                t((.69, 5.73, 7.2, .45), f"汇报人：{person}　　指导老师：{advisor}", 17, align="l")
                t((.69, 6.32, 7.2, .45), f"{school}　　 {date}", 16, MUTED, align="l")
            else:
                t((.5, 1.98, W-1, .9), d.get("title", "请各位老师批评指正"), 38, BLUE, True, True, name="Title")
                t((.5, 2.97, W-1, .54), d.get("subtitle", "THANKS FOR LISTENING"), 20, "1D4E89", name="Subtitle")
                t((.5, 4.57, W-1, .45), f"汇报人：{person}", 18, BLUE, True)
                t((.5, 5.1, W-1, .44), f"{school}　　 {date}", 16, MUTED)
            return
        if self.ginkgo:
            self.shape((0, 0, W*.72, .07), self.primary)
            self.shape((W*.72, 0, W*.28, .07), self.accent)
            self.picture(BRAND / "uestc_emblem.png", (12.42, .32, .46, .46))
            if layout == "C02":
                self.shape((.72, 2.35, .07, 2.55), self.accent)
                t((1.05, 2.38, 3.1, .86), d.get("title", "目 录"), 38, self.primary, True, True, "l", "Title")
                t((1.07, 3.34, 3.1, .44), d.get("subtitle", "CONTENTS"), 17, self.accent, True, False, "l", "Subtitle")
                t((1.07, 4.02, 3.0, .68), "电子科技大学\n科研汇报大纲", 15, MUTED, align="l")
                self.shape((4.35, 1.15, .014, 5.20), self.edge)
                items = d["items"]
                if len(items) > 6:
                    raise ValueError("目录超过 6 项，请拆页")
                step = min(1.48, 5.8/len(items))
                for i, item in enumerate(items):
                    y = H/2 + (i-(len(items)-1)/2)*step
                    t((4.85, y-.36, .95, .72), item.get("num", f"{i+1:02}"), 30, self.accent, True)
                    t((6.02, y-.42, 6.65, .48), item["title"], 21, self.primary, True, True, "l")
                    t((6.04, y+.10, 6.6, .31), item.get("en"), 14, MUTED, align="l")
                    if i+1 < len(items):
                        self.shape((4.95, y+step/2, 7.65, .012), self.edge)
            else:
                self.shape((.92, 2.25, .10, 2.85), self.primary)
                self.shape((.92, 4.35, .10, .75), self.accent)
                t((1.35, 2.22, 2.8, .40), "SECTION", 15, self.accent, True, False, "l")
                t((1.30, 2.66, 2.8, 2.15), d["section_num"], 92, self.primary, True, False, "l")
                self.shape((4.35, 2.45, .016, 2.45), self.edge)
                t((4.85, 2.74, 7.8, .88), d["title"], 34, self.primary, True, True, "l", "Title")
                self.shape((4.88, 3.80, 1.35, .048), self.accent)
                t((4.88, 4.06, 7.8, .50), d.get("subtitle"), 17, MUTED, align="l", name="Subtitle")
            return
        self.shape((0, 0, W*.17, H), primary)
        self.shape((.96, 2.25, 3, 3), WHITE, self.edge)
        if layout == "C02":
            t((1, 2.95, 2.92, .84), d.get("title", "目 录"), 36, primary, True, True, name="Title")
            t((1, 3.98, 2.92, .44), d.get("subtitle", "CONTENTS"), 17, self.deep, name="Subtitle")
            items = d["items"]
            if len(items) > 6:
                raise ValueError("目录超过 6 项，请拆页")
            step = min(1.55, 6.25/len(items))
            for i, item in enumerate(items):
                y = H/2 + (i-(len(items)-1)/2)*step
                t((4.96, y-.35, .8, .7), item.get("num", f"{i+1:02}"), 28, primary, True)
                t((6.02, y-.43, 6.65, .48), item["title"], 21, self.deep, True, True, "l")
                t((6.04, y+.09, 6.6, .31), item.get("en"), 14, MUTED, align="l")
                if i+1 < len(items):
                    self.shape((4.98, y+step/2, 7.55, .01), "D0DCE8")
        else:
            t((1, 2.67, 2.92, 2.16), d["section_num"], 96, primary, True)
            t((4.68, 2.79, 8.2, .85), d["title"], 34, self.deep, True, True, "l", "Title")
            self.shape((4.72, 3.85, 7.65, .026), primary)
            t((4.75, 4.08, 8.1, .51), d.get("subtitle"), 18, primary, align="l", name="Subtitle")

    def header(self, spec, number):
        d = self.d
        if not d.get("claim", "").strip() or "\n" in d["claim"]:
            raise ValueError(f"第 {number} 页须提供单行 claim")
        if self.ginkgo:
            self.shape((0, 0, W*.72, .055), self.primary)
            self.shape((W*.72, 0, W*.28, .055), self.accent)
            self.text((X, .18, .72, .68), d.get("section_num", "01"), 29, self.accent, True, align="l", name="section")
            self.shape((1.16, .24, .028, .56), self.primary)
            self.text((1.34, .12, 10.9, .50), d["title"], 25, self.primary, True, True, "l", "Title")
            self.text((1.36, .63, 10.8, .25), d.get("en_kicker", "RESEARCH"), 12, MUTED, align="l", name="kicker")
            self.picture(BRAND / "uestc_emblem.png", (12.46, .29, .42, .42))
            self.shape((X, .99, 3.2, .028), self.accent, name="rule_accent")
            self.shape((X+3.2, .995, WIDTH-3.2, .014), self.edge, name="rule")
            self.shape((X, 1.18, .065, .28), self.accent, name="claim_mark")
            self.text((X+.16, 1.12, WIDTH-.16, .40), d["claim"], 20, self.primary, True, False, "l", "claim")
        else:
            self.text((X, .15, .77, .73), d.get("section_num", "01"), 25, WHITE, True,
                      fill=self.primary, kind=Shape.ROUNDED_RECTANGLE, name="section")
            self.text((1.4, .085, 10.83, .53), d["title"], 25, self.deep, True, True, "l", "Title")
            self.text((1.42, .62, 10.8, .26), d.get("en_kicker", "RESEARCH"), 12, MUTED, align="l", name="kicker")
            self.picture(BRAND / "uestc_emblem.png", (12.46, .29, .42, .42))
            self.shape((X, 1.0, WIDTH, .018), self.primary, name="rule")
            self.text((X, 1.12, WIDTH, .40), d["claim"], 20, self.primary, True, False, "l", "claim")
        source = d.get("source", spec.get("default_source", ""))
        if source:
            if not source.startswith("来源"):
                source = "来源：" + source
            self.text((X, 6.96, 11.65, .41), source, 12, "6B7280", align="l", name="source")
        if spec.get("include_page_numbers", True):
            s = self.text((12.28, 7, .6, .33), number, 12, MUTED, align="r", name="page")
            field = s.text_frame.paragraphs[0].runs[0]._r
            field.tag = qn("a:fld")
            field.set("type", "slidenum")
            field.set("id", "{"+str(uuid4()).upper()+"}")

    def table(self, box, data):
        rows = [data["headers"], *data["rows"]]
        cols = len(rows[0])
        if not cols or any(len(row) != cols for row in rows) or box[3]/len(rows) < .29:
            raise ValueError("请检查表格列数或拆分过长表格")
        table = self.s.shapes.add_table(len(rows), cols, *map(Inches, box)).table
        table.first_row = table.horz_banding = False
        for i, row in enumerate(rows):
            emph = i-1 in data.get("highlight_rows", [])
            for j, cell_text in enumerate(row):
                cell = table.cell(i, j)
                cell.margin_left = cell.margin_right = Inches(.04)
                cell.margin_top = cell.margin_bottom = 0
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                pr = cell._tc.get_or_add_tcPr()
                for side in ("L", "R", "T", "B"):
                    line = OxmlElement("a:ln"+side)
                    if self.ginkgo and side in ("L", "R"):
                        line.append(OxmlElement("a:noFill"))
                    else:
                        line.set("w", "14000" if (self.ginkgo and i in (0, len(rows)-1) and side == "B") else "10000")
                        solid = OxmlElement("a:solidFill")
                        clr = OxmlElement("a:srgbClr")
                        clr.set("val", self.accent if (self.ginkgo and i == 0 and side == "B") else ("D6DDE8" if i else WHITE))
                        solid.append(clr)
                        line.append(solid)
                    pr.append(line)
                cell.fill.solid()
                emph_fill = GOLD_TINT if self.ginkgo else self.tint
                cell.fill.fore_color.rgb = RGBColor.from_string(self.primary if not i else emph_fill if emph else WHITE)
                write_text(cell.text_frame, cell_text, 14, WHITE if not i else self.primary if emph else INK, not i or emph)

    def panel(self, box, obj, figure=False):
        x, y, w, h = box
        heading, lines = obj.get("heading"), obj.get("bullets", [])
        caption, img, table = obj.get("caption"), obj.get("image"), obj.get("table")
        media = bool(img or table or caption or figure)
        emphasis = obj.get("highlight", False)
        dashed = obj.get("dashed", self.red)
        if self.ginkgo:
            card_fill = GOLD_TINT if emphasis else self.tint
            if dashed:
                self.shape((x, y+.17, w, h-.17), GOLD_TINT if emphasis else WHITE, self.edge, False, Shape.ROUNDED_RECTANGLE)
                self.shape((x+.06, y+.17, w-.12, .032), self.accent)
            elif not media:
                self.shape(box, card_fill)
                self.shape((x, y, w, .036), self.accent if emphasis else self.primary)
            if heading:
                if dashed:
                    tw = min(w-.22, max(1.25, len(heading)*.25+.46))
                    self.text((x+(w-tw)/2, y, tw, .40), heading, 16, WHITE, True, True,
                              name="Panel heading", fill=self.primary, kind=Shape.ROUNDED_RECTANGLE)
                else:
                    self.text((x, y+.036, w, .44), heading, 17, WHITE if emphasis else self.primary, True, True,
                              name="Panel heading", fill=self.primary if emphasis else card_fill)
                    if not emphasis:
                        self.shape((x+.12, y+.46, w-.24, .012), self.edge)
        else:
            if dashed:
                self.shape((x, y+.17, w, h-.17), self.tint if emphasis else WHITE, self.accent, True, Shape.ROUNDED_RECTANGLE)
            elif not media:
                self.shape(box, self.tint)
            if heading:
                if dashed:
                    tw = min(w-.22, max(1.25, len(heading)*.25+.46))
                    self.text((x+(w-tw)/2, y, tw, .42), heading, 16, WHITE, True, True,
                              name="Panel heading", fill=self.primary, kind=Shape.ROUNDED_RECTANGLE)
                else:
                    self.text((x, y, w, .46), heading, 17, WHITE if emphasis else self.deep, True, True,
                              name="Panel heading", fill=self.primary if emphasis else self.tint)
                    self.shape((x, y, .047, .46), self.accent)
        top = y + (.56 if heading else .27 if dashed else .06)
        pad = .14 if dashed or not media else .02
        bottom = y+h-(.13 if dashed else .04)
        if lines:
            text_height = min(bottom-top, .34*len(lines)+.14) if media else bottom-top
            if media and text_height + .39 > bottom-top:
                raise ValueError(f"{heading} 图文过多，请拆页")
            for line, slot in zip(lines, split((x+.12, bottom-text_height, w-.24, text_height), len(lines), True, 0)):
                self.text(slot, line, 16, self.deep if emphasis else INK, emphasis)
            bottom -= text_height
        if not media:
            return
        area = (x+pad, top, w-2*pad, bottom-top)
        if img or table:
            if caption:
                self.text((x+pad, bottom-.34, w-2*pad, .34), caption, 13, MUTED)
                area = (*area[:3], area[3]-.36)
            if area[3] <= 0:
                raise ValueError("图片区域不足，请拆页")
            if table:
                self.table(area, table)
            else:
                self.picture(img, area)
        else:
            slot_fill = "FAFBFD" if self.ginkgo else (self.tint if not dashed else "F8FAFC")
            slot_border = self.edge if self.ginkgo else self.accent
            slot = self.shape(area, slot_fill, slot_border, True, Shape.ROUNDED_RECTANGLE, "figure")
            write_text(slot.text_frame, caption or "[研究图示]", 16, self.deep)

    def grid(self, box, items, cols=1, figure=False):
        rows = math.ceil(len(items)/cols)
        for r, row in enumerate(split(box, rows, True)):
            group = items[r*cols:(r+1)*cols]
            for b, obj in zip(split(row, len(group)), group):
                self.panel(b, obj, figure)

    def banner(self, y, value):
        if self.ginkgo:
            self.text((X, y, WIDTH, .55), value, 17, self.primary, True, fill=GOLD_TINT)
            self.shape((X, y, .08, .55), self.accent)
            self.shape((X, y+.535, WIDTH, .015), self.accent)
        else:
            self.text((X, y, WIDTH, .55), value, 17, WHITE, True, fill=self.deep)

    def arrow(self, x, cy, w=.34):
        self.shape((x, cy-.12, w, .24), self.accent, kind=Shape.RIGHT_ARROW)

    def body(self, layout):
        d = self.d
        area = (X, Y, WIDTH, HEIGHT)
        panels = d.get("panels", [])
        images = [img if isinstance(img, dict) else {"image": img} for img in d.get("images", [])]
        if not panels:
            panels = images
        left = d.get("left_panel", {"bullets": d.get("bullets", [])})
        right = d.get("right_panels", [])
        main = dict(d.get("main_panel") or d.get("center_panel") or (images or [{}])[0])
        if d.get("table"):
            main["table"] = d["table"]
        if layout == 1:
            items = d["items"]
            if len(items) > 6:
                raise ValueError("L01 超过 6 项，请拆页")
            self.shape((X, Y, 3.43, HEIGHT), self.primary)
            self.text((X+.1, 3.42, 3.23, .68), d["left_title"], 25, WHITE, True, True)
            self.text((X+.1, 4.22, 3.23, .45), d.get("left_subtitle"), 14, WHITE)
            for i, (_, y, _, h) in enumerate(split((4.3, Y, 8.58, HEIGHT), len(items), True, 0)):
                item = items[i]
                self.text((4.28, y, .8, h), item.get("num", f"{i+1:02}"), 23, self.primary, True)
                self.text((5.35, y+h/2-.39, 7.45, .39), item["title"], 17, self.deep, True, True, "l")
                self.text((5.35, y+h/2+.035, 7.45, .39), item.get("desc"), 16, align="l")
                if i:
                    self.shape((4.35, y, 8.5, .01), "D0DCE8")
        elif layout in (2, 3, 5):
            top, bottom = Y, Y+HEIGHT
            if layout == 5 and d.get("top_banner"):
                self.banner(top, d["top_banner"])
                top += .75
            if d.get("footer_banner"):
                self.banner(bottom-.55, d["footer_banner"])
                bottom -= .75
            self.grid((X, top, WIDTH, bottom-top), panels, 2 if layout == 3 else 3, layout != 5)
        elif layout == 4:
            self.panel((X, 2.52, 2.72, 3.42), panels[0])
            self.panel((3.46, Y, 6.41, HEIGHT), main, True)
            self.panel((10.16, 2.52, 2.72, 3.42), panels[1])
        elif layout == 6:
            self.grid((X, Y, 2.79, HEIGHT), d["left_panels"])
            self.panel((3.79, Y, 5.75, HEIGHT), main, True)
            self.grid((10.09, Y, 2.79, HEIGHT), right)
            for y in (2.92, 5.52):
                self.arrow(3.34, y)
            self.arrow(9.64, 4.23)
        elif layout == 7:
            self.grid((X, Y, WIDTH, 1.19), d["top_panels"], 2)
            self.panel((X, 3.12, 8.55, 3.62), main, True)
            self.grid((9.25, 3.12, 3.63, 3.62), right)
        elif layout == 8:
            self.panel((X, Y, 2.72, HEIGHT), left)
            group = d["center_panels"]
            self.grid((3.39, Y, 6.55, HEIGHT), group, 1 if len(group)==2 else 2, True)
            self.grid((10.16, Y, 2.72, HEIGHT), right)
        elif layout == 9:
            for i, obj in enumerate(panels):
                if i >= 4:
                    raise ValueError("L09 最多 4 个模块")
                self.panel((X+8.08*(i%2), Y+2.64*(i//2), 4.35, 2.38), obj)
            self.text((5.36, 2.92, 2.61, 2.61), d["center_title"], 19, WHITE,
                      True, True, fill=self.primary, kind=Shape.OVAL)
            for y in (3.22, 5.22):
                self.arrow(4.87, y, .39)
                self.shape((8.08, y-.12, .39, .24), self.accent, kind=Shape.LEFT_ARROW)
        elif layout == 10:
            self.panel((X, Y, 3.22, HEIGHT), left)
            self.panel((3.96, Y, 8.92, HEIGHT), main, True)
        elif layout == 11:
            steps = d["flow_steps"]
            if not 3 <= len(steps) <= 5:
                raise ValueError("L11 需要 3 至 5 步")
            for i, (x, _, w, _) in enumerate(split(area, len(steps), gap=.42)):
                step = steps[i]
                upper = i%2 == 0
                self.text((x, 3.76, w, .92), step["title"], 17, WHITE, True, True,
                          fill=self.primary, kind=Shape.ROUNDED_RECTANGLE)
                if i < len(steps)-1:
                    self.arrow(x+w+.045, 4.22, .33)
                self.shape((x+w/2-.009, 3.31 if upper else 4.68, .018, .45), self.primary)
                block = dict(step, heading=step["step"], bullets=[step["desc"]] if step.get("desc") else [])
                if i < len(images):
                    block.update(images[i])
                height = 1.59 if upper else 1.61
                if block.get("image") or block.get("caption"):
                    height = 1.65
                self.panel((x, Y if upper else round(Y+HEIGHT-height, 2), w, height), block)
        elif layout == 12:
            self.grid((X, Y, 4, HEIGHT), d["left_panels"])
            self.grid((5.05, Y, 7.83, HEIGHT), right, 1, True)
            for y in (2.92, 5.52):
                self.arrow(4.57, y)
        elif layout == 13:
            self.panel((X, Y, 4.41, HEIGHT), left, True)
            self.grid((5.12, Y, 7.76, HEIGHT), right, 2 if len(right)<=4 else 3, True)
        elif layout == 14:
            self.banner(Y, d.get("top_banner"))
            group = [main] if d.get("main_panel") or d.get("table") or not panels else panels
            self.grid((X, 2.47, WIDTH, 4.27), group, 2 if len(group)==4 else 3, True)
        elif layout == 15:
            self.grid((X, Y, WIDTH, 1.57), d["top_panels"], len(d["top_panels"]), True)
            self.panel((X, 3.51, 6.09, 2.46), left, True)
            self.grid((6.8, 3.51, 6.08, 2.46), right)
            self.banner(6.19, d.get("footer_banner"))
        elif layout == 16:
            if len(panels) > 4:
                raise ValueError("L16 最多 4 条论证")
            for obj, (x, y, w, h) in zip(panels, split(area, len(panels), True, .24)):
                self.shape((x, y, w, h), self.tint, self.edge, self.red, Shape.ROUNDED_RECTANGLE)
                self.text((x, y, 2.18, h), obj["heading"], 17, WHITE, True, True, fill=self.primary)
                self.text((x+2.51, y, 7.1, h), "\n".join(obj["bullets"]), 17, align="l")
                self.text((10.32, y, 2.39, h), obj.get("tag"), 16, self.deep, True)
        elif layout == 17:
            timeline = d["timeline"]
            tasks, months = timeline["tasks"], timeline["months"]
            if not months or not 1 <= len(tasks) <= 8:
                raise ValueError("请检查月份与任务数，L17 最多 8 个任务")
            mw = (WIDTH-3.38)/len(months)
            rh = (HEIGHT-.62)/len(tasks)
            self.text((X, Y, 3.38, .62), "研究任务", 16, WHITE, True, True, fill=self.deep)
            for j, month in enumerate(months):
                self.text((3.83+j*mw, Y, mw, .62), month, 16, WHITE, True, fill=self.primary)
            for i, task in enumerate(tasks):
                start, span = task["start"], task["span"]
                if start < 0 or span <= 0 or start+span > len(months):
                    raise ValueError("任务超出甘特时间轴")
                y = Y+.62+i*rh
                self.shape((X, y, WIDTH, rh), self.tint if i%2==0 else WHITE)
                self.text((X+.15, y, 3.18, rh), task["name"], 16, align="l")
                for j in range(len(months)):
                    self.shape((3.83+j*mw, y, .009, rh), "D0DCE8")
                self.shape((3.83+start*mw+.065, y+rh*.31, span*mw-.13, rh*.38),
                           self.accent if i%2==0 else self.deep, kind=Shape.ROUNDED_RECTANGLE)


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


def build(spec, out, base, role_path):
    deck = Presentation()
    deck.core_properties.last_modified_by = ""
    deck.core_properties.author = ""
    deck.slide_width, deck.slide_height = Inches(W), Inches(H)
    deck._element.sldSz.set("type", "screen16x9")
    theme = spec.get("theme", "uestc-blue")
    if spec.get("schema_version", 1) != 1 or theme not in PALETTES or not spec.get("slides"):
        raise ValueError("请检查 schema_version、theme 和 slides")
    contract = {"theme": theme, "body_slides": [], "roles": []}
    layouts = [s["layout"] for s in spec["slides"]]
    for i, data in enumerate(spec["slides"], 1):
        if i >= 3 and data["layout"].startswith("L") and len(set(layouts[i-3:i])) == 1:
            raise ValueError("不能连续使用三次相同正文布局")
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        page = Page(slide, spec, data, i, base)
        if data["layout"].startswith("L"):
            contract["body_slides"].append(i)
            contract["roles"].append(dict(slide=i, role="claim", text=data["claim"], bold=True, color=page.primary))
    out.parent.mkdir(parents=True, exist_ok=True)
    deck.save(out)
    if role_path:
        dump(role_path, contract)
    print(f"{out}  {len(deck.slides)} slides  {out.stat().st_size} bytes")


def panel(heading, *lines, caption=None, **kwargs):
    return dict(heading=heading, bullets=list(lines), caption=caption, **kwargs)


def builtin(theme, starter):
    """A fillable research design, with no invented measurements or paper titles."""
    sections = [("研究问题与对照方案", "Research Questions and Comparisons"),
                ("方法设计与验证", "Methods and Validation"),
                ("结果分析与适用边界", "Results and Limitations"),
                ("后续计划", "Research Plan")]
    if starter:
        sections = [("方案比较与方法设计", "Comparison and Method Design"),
                    ("方案比较", "Comparison"), ("方法设计", "Method Design")]
    items = [dict(num=f"{i:02}", title=title, en=en) for i, (title, en) in enumerate(sections, 1)]
    slides = [dict(layout="C01"), dict(layout="C02", items=items),
              dict(layout="C03", section_num="01", title=items[0]["title"], subtitle=items[0]["en"].upper())]

    def add(n, title, claim, **fields):
        if starter and n not in (3, 6):
            return
        idx = (2 if n==3 else 3) if starter else (1 if n<=4 else 2 if n<=12 else 3 if n<=16 else 4)
        slides.append(dict(layout=f"L{n:02}", section_num=f"{idx:02}", title=title,
                           en_kicker=sections[idx-1][1].upper(), claim=claim, **fields))

    source = "来源：[论文完整名称]"
    add(1, "研究问题", "本研究考察[实验因素]如何影响[目标指标]，并检验这一影响能否跨场景复现。",
        left_title="研究问题", left_subtitle="RESEARCH QUESTIONS",
        items=[dict(num=f"{i:02}", title=a, desc=b) for i,(a,b) in enumerate([
            ("研究对象", "哪些[样本特征]可能影响测量结果？"),
            ("对照条件", "如何在[固定条件]下单独改变[实验因素]？"),
            ("评价标准", "多大的[指标差值]具有实际意义？"),
            ("适用范围", "换用[新场景]后，差异是否仍然存在？")], 1)])
    add(2, "样本分布与研究缺口", "现有样本集中在[常见条件]，对[目标场景]的覆盖仍需核实。",
        panels=[panel("实际需求", "目标场景中的[关键特征]", caption="[目标场景示例]"),
                panel("已有数据", "已有样本的[覆盖范围]", caption="[样本分布图]"),
                panel("证据缺口", "缺少对照的[样本类型]", caption="[未覆盖条件示例]")],
        footer_banner="优先补充[缺失样本]，再比较两种方案在目标场景中的表现。", source=source)
    add(3, "基线方案与改进方案", "两组采用相同的[测试样本]和[评价指标]，仅改变[关键模块]。",
        panels=[panel("基线方案", "原始设置采用[基线模块]。", caption="[基线方案示意图]"),
                panel("改进方案", "用[新模块]替换原模块，其余设置保持不变。", caption="[改进方案示意图]", highlight=True)], source=source)
    add(4, "误差来源与影响", "当[输入条件]发生变化时，[中间变量]可能改变最终的测量误差。",
        center_panel=panel("待检验的作用机制", caption="[输入条件与误差的关系图]"),
        panels=[panel("应用影响", "[受影响的场景]", "[允许的误差范围]"),
                panel("验证依据", "[可观察的变量]", "[区分机制的实验]")])
    add(5, "研究目标与任务分解", "要判断[方法]能否降低误差，需要先建立可复现的基线。",
        top_banner="研究目标是在[资源约束]下将[误差指标]控制在[目标范围]内。",
        panels=[panel("任务一　复现基线", "固定[测试条件]", "记录[基线误差]"),
                panel("任务二　隔离变量", "替换[目标模块]", "测量[误差变化]"),
                panel("任务三　验证边界", "引入[新条件]", "比较[分组结果]")],
        footer_banner="基线是否稳定？哪个模块带来变化？在哪些条件下可以复现？")
    add(6, "双输入方法框架", "将[输入 A]与[输入 B]按[对应关系]配对后，可在同一样本上检验两者的贡献。",
        left_panels=[panel("输入 A", "[观测数据]", "[采集条件]"), panel("输入 B", "[辅助信息]", "[匹配条件]")],
        center_panel=panel("核心方法", "按[配对规则]合并两路输入。", caption="[双输入处理流程图]", dashed=True),
        right_panels=[panel("模型输出", "[预测结果]"), panel("配对比较", "[指标差值]"), panel("结果解释", "[适用条件]", highlight=True)])
    add(7, "实验条件与主要结果", "在[固定预算]下，两组的[主要指标]相差[差值]。",
        top_panels=[panel("数据划分", "[独立测试集及样本量]"), panel("资源约束", "[硬件环境与运行预算]")],
        main_panel=panel("配对实验结果", caption="[相同预算下的指标对比图]"),
        right_panels=[panel("主要结果", "[组间差值及单位]"), panel("不确定性", "[区间估计与重复次数]")], source=source)
    add(8, "分组结果与差异", "按[分组变量]拆分后，两种方案的差异主要出现在[目标组]。",
        left_panel=panel("分组策略", "[分组依据]", "[分组阈值]", "[各组样本量]"),
        center_panels=[panel(f"条件 {c}", caption=f"[{c} 组结果图]") for c in "ABCD"],
        right_panels=[panel("组间差异", "[差异最大的组别]"), panel("可能解释", "[组别特有的条件]")], source=source)
    add(9, "误差控制方法", "分别控制采样、标注、训练和评估环节的误差，有助于定位[波动来源]。",
        center_title="误差控制", panels=[panel("采样", "按[样本特征]分层抽取样本。"), panel("标注", "复核[分歧样本]的标注。"),
                                      panel("训练", "在[相同设置]下重复训练。"), panel("评估", "用[统一规则]计算误差。")])
    add(10, "相同预算下的性能比较", "在相同的[运行预算]下，[方案名称]的[指标]与基线相差[差值]。",
        left_panel=panel("比较条件", "固定[测试集]", "统一[计算预算]", "报告[重复次数]"),
        main_panel=panel("方法对照表", caption="[指标定义与统计口径]"),
        table=dict(headers=["方法", "主要指标", "耗时（ms）", "内存（MB）"],
                   rows=[
                       ["基线方案", "[基线指标]", "[基线耗时]", "[基线峰值]"],
                       ["仅用输入 A", "[A指标]", "[A耗时]", "[A峰值]"],
                       ["仅用输入 B", "[B指标]", "[B耗时]", "[B峰值]"],
                       ["双输入方案", "[双输入指标]", "[双输入耗时]", "[双输入峰值]"],
                   ],
                   highlight_rows=[3]), source=source)
    add(11, "实验实施流程", "先固定测试集和评价标准，再用同一批样本比较各方案。",
        flow_steps=[dict(step=f"STEP {i}", title=a, desc=b) for i,(a,b) in enumerate([
            ("划分样本", "保留[独立测试集]"), ("复现基线", "记录[基线结果]"),
            ("替换模块", "仅改变[实验因素]"), ("配对评估", "计算[组间差值]")], 1)])
    add(12, "技术改动与验证依据", "分别移除[模块 A]和[模块 B]，可以检验各自对[指标]的影响。",
        left_panels=[panel("模块 A", "[改动的处理步骤]", "[模块 A 控制变量]"), panel("模块 B", "[改动的计算方式]", "[模块 B 控制变量]")],
        right_panels=[panel("移除模块 A", caption="[模块 A 消融对照图]"), panel("移除模块 B", caption="[模块 B 消融对照图]")])
    add(13, "模块交互与消融实验", "比较四种模块组合，可以检验[模块 A]的作用是否依赖[模块 B]。",
        left_panel=panel("模块连接方式", caption="[模块 A 与 B 的连接图]"),
        right_panels=[panel(a, caption=f"[{b} 组结果]") for a,b in zip(("均不使用", "仅用 A", "仅用 B", "同时使用"), "1234")], source=source)
    add(14, "参数敏感性", "在[参数区间]内，[目标指标]的波动幅度为[幅度]。",
        top_banner="各组使用相同的横轴范围与评价尺度。",
        panels=[panel(a, caption=b) for a,b in [("低负载", "[低负载响应曲线]"), ("中负载", "[中负载响应曲线]"), ("高负载", "[高负载响应曲线]")]], source=source)
    add(15, "性能收益与运行成本", "能否采用[方案]，取决于指标改善能否抵消新增的运行成本。",
        top_panels=[panel("性能", caption="[指标变化]"), panel("时间", caption="[耗时分布]"), panel("资源", caption="[内存占用]")],
        left_panel=panel("收益与成本的关系", caption="[不同运行预算下的性能曲线]"),
        right_panels=[panel("可接受的成本", "[资源预算上限]"), panel("最低收益要求", "[指标改善下限]")],
        footer_banner="当[成本条件]与[性能条件]同时满足时，采用[候选方案]。", source=source)
    add(16, "证据缺口与结论边界", "现有实验只覆盖[已测条件]，尚不能判断结果能否推广到[新条件]。",
        panels=[panel("实验依据", "研究在[设备与数据集]上测得[指标结果]。", tag="已验证"),
                panel("证据缺口", "实验未在[新设备]上复测，无法排除[设备差异]的影响。", tag="尚未验证"),
                panel("结论边界", "当前判断限于[已测设备]，跨设备表现仍需独立验证。", tag="适用范围")], source=source)
    add(17, "研究计划与里程碑", "完成[基线复现]后再开展对照实验，预计在[目标月份]完成独立验证。",
        timeline=dict(months=[f"[第{i}月]" for i in range(1,7)],
                      tasks=[dict(name=a, start=b, span=c) for a,b,c in [
                          ("文献与样本整理", 0, 2), ("基线复现", 1, 1), ("对照实验", 2, 2),
                          ("独立验证", 4, 1), ("论文整理与汇报", 4, 2)]]))
    slides.append(dict(layout="C04"))
    return dict(schema_version=1, theme=theme, title="[科研汇报题目]", subtitle="[Research Presentation Title]",
                meta=dict(report_type="学术汇报", presenter="[汇报人]", advisor="[指导老师]",
                          school="电子科技大学 · [学院名称]", date="[YYYY 年 MM 月]"),
                default_source="", include_page_numbers=True, slides=slides)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", nargs="?", type=Path)
    parser.add_argument("-o", type=Path)
    parser.add_argument("--role-contract", type=Path)
    parser.add_argument("--emit-builtin-templates", action="store_true")
    args = parser.parse_args()
    if args.emit_builtin_templates:
        for theme, starter in [("uestc-blue", True), ("uestc-blue", False), ("academic-red", False), ("uestc-ginkgo", False)]:
            spec = builtin(theme, starter)
            stem = ASSETS / "templates" / (theme+("-starter" if starter else "-layouts"))
            dump(stem.with_suffix(".spec.json"), spec)
            build(spec, stem.with_suffix(".pptx"), stem.parent, stem.with_suffix(".role-contract.json"))
    elif args.spec and args.o:
        build(json.loads(args.spec.read_text(encoding="utf-8")), args.o, args.spec.resolve().parent, args.role_contract)
    else:
        parser.error("请指定 spec.json -o deck.pptx 或 --emit-builtin-templates")


if __name__ == "__main__":
    main()
