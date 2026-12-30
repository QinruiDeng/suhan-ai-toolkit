from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image, ImageDraw

SCRIPT = Path(__file__).resolve().parents[1] / "pptx_toolkit.py"
sys.path.insert(0, str(SCRIPT.parent))
import pptx_toolkit as kit
sys.path.pop(0)

AUDIT_KEYS = set("ok mode pptx_path slide_count width_in height_in aspect_ratio sp_count "
                 "cxn_count pic_count text_run_count max_pic_area_ratio fonts_found errors warnings "
                 "grad_fill_count round_cap_arrow_count forbidden_missing_glyphs".split())
RENDER_KEYS = set("ok mode pptx_path preview_path preview_paths renderer width height error".split())


class Files(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name)
        self.deck = self.folder / "architecture.pptx"
        self.src = self.folder / "input.png"
        self.out = self.folder / "previews" / "first.png"

    def cli(self, *args, ok=True):
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            code = kit.main([str(a) for a in args] + ["--json"])
        result = json.loads(stream.getvalue())
        self.assertEqual(code, 0 if ok else 1, result)
        self.assertEqual(result["ok"], ok, result)
        self.assertEqual(result["mode"], args[0])
        return result

    def source(self):
        image = Image.new("RGB", (200, 100), "#0066CC")
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 49, 99), fill="#EE3311")
        draw.rectangle((150, 0, 199, 99), fill="#22AA44")
        image.save(self.src)


class SlideFiles(Files):
    """Independent XML fixtures, including when python-pptx is absent."""
    def fixture(self, contents, background=""):
        ns = " ".join(f'xmlns:{k}="{v}"' for k, v in kit.NS.items())
        relns = "http://schemas.openxmlformats.org/package/2006/relationships"
        with zipfile.ZipFile(self.deck, "w") as deck:
            deck.writestr("[Content_Types].xml",
                          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                          '<Override PartName="/ppt/presentation.xml" ContentType="application/'
                          'vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
                          '</Types>')
            deck.writestr("_rels/.rels", f'<Relationships xmlns="{relns}">'
                          f'<Relationship Id="rId1" Type="{kit.NS["r"]}/officeDocument" '
                          'Target="ppt/presentation.xml"/></Relationships>')
            ids, relations = [], []
            for n, body in enumerate(contents, start=1):
                ids.append(f'<p:sldId id="{255+n}" r:id="id{n}"/>')
                relations.append(f'<Relationship Id="id{n}" Type="{kit.NS["r"]}/slide" '
                                 f'Target="slides/slide{n}.xml"/>')
                deck.writestr(f"ppt/slides/slide{n}.xml",
                              f'<p:sld {ns}><p:cSld>{background}<p:spTree>{body}</p:spTree></p:cSld></p:sld>')
            deck.writestr("ppt/presentation.xml",
                          f'<p:presentation {ns}><p:sldIdLst>{"".join(ids)}</p:sldIdLst>'
                          '<p:sldSz cx="9144000" cy="5715000"/></p:presentation>')
            deck.writestr("ppt/_rels/presentation.xml.rels",
                          f'<Relationships xmlns="{relns}">{"".join(relations)}</Relationships>')

    @staticmethod
    def editable():
        runs = ('<a:r><a:rPr><a:latin typeface="Times New Roman"/></a:rPr><a:t>label</a:t></a:r>' * 2
                + '<a:r><a:t> </a:t></a:r>')
        return f'<p:sp><p:spPr/><p:txBody><a:p>{runs}</a:p></p:txBody></p:sp>' * 8


class AuditTests(SlideFiles):
    def test_audit_without_site_packages(self):
        self.fixture([self.editable() + "<p:cxnSp/>"])
        proc = subprocess.run([sys.executable, "-S", str(SCRIPT), "audit", str(self.deck),
                               "--json"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        report = json.loads(proc.stdout)
        self.assertEqual(set(report), AUDIT_KEYS)
        self.assertTrue(report["ok"])
        self.assertEqual((report["sp_count"], report["text_run_count"], report["cxn_count"]),
                         (8, 16, 1))
        self.assertEqual((report["width_in"], report["height_in"]), (10, 6.25))

    def test_aspect_boundary(self):
        self.fixture([self.editable()])
        self.cli("audit", self.deck, "--expected-aspect", 1.52)
        result = self.cli("audit", self.deck, "--expected-aspect", 1.519, ok=False)
        self.assertIn("aspect_ratio", result["errors"][0])

    def test_gradient_and_glyph_gates_and_independent_waivers(self):
        symbols = "∈⊕⊙∇⌊⌋✓ℝ∅⊥"
        self.fixture([self.editable(), f'''<p:sp><p:spPr><a:gradFill/></p:spPr>
            <p:txBody><a:p><a:r><a:rPr><a:latin typeface="Times New Roman"/></a:rPr>
            <a:t>{symbols[:-1]}</a:t></a:r><a:r><a:t>⊥⊥</a:t></a:r>
            </a:p></p:txBody></p:sp>'''])
        args = ("audit", self.deck, "--allowed-fonts", "*")
        report = self.cli(*args, ok=False)
        self.assertEqual(report["grad_fill_count"], 1)
        self.assertEqual(report["forbidden_missing_glyphs"], sorted(symbols))
        self.assertEqual(len(report["errors"]), 2)
        for flag, expected in [("--allow-grad-fill", "add_vector_op_circle"),
                               ("--allow-missing-glyphs", "gradFill")]:
            errors = self.cli(*args, flag, ok=False)["errors"]
            self.assertEqual(len(errors), 1)
            self.assertIn(expected, errors[0])
        waived = self.cli(*args, "--allow-grad-fill", "--allow-missing-glyphs")
        self.assertEqual(waived["forbidden_missing_glyphs"], sorted(symbols))

    def test_gradient_background_shape_and_line_counted_once(self):
        background = "<p:bg><p:bgPr><a:gradFill/></p:bgPr></p:bg>"
        shape = "<p:sp><p:spPr><a:gradFill/><a:ln><a:gradFill/></a:ln></p:spPr></p:sp>"
        self.fixture([self.editable(), shape], background)
        report = self.cli("audit", self.deck, ok=False)
        self.assertEqual(report["grad_fill_count"], 4)
        self.assertEqual(len(report["errors"]), 2)
        self.assertIn("Slide 1: 1 a:gradFill", report["errors"][0])
        self.assertIn("Slide 2: 3 a:gradFill", report["errors"][1])
        self.assertEqual(self.cli("audit", self.deck, "--allow-grad-fill")["grad_fill_count"], 4)

    def test_arrow_cap_severity(self):
        arrow = '<p:cxnSp><p:spPr><a:ln {}><a:headEnd type="triangle"/></a:ln></p:spPr></p:cxnSp>'
        self.fixture([self.editable() + arrow.format('cap="rnd"') + arrow.format("") +
                      arrow.format('cap="flat"') + arrow.format('cap="rnd"').replace("triangle", "none")])
        report = self.cli("audit", self.deck, ok=False)
        self.assertEqual(report["round_cap_arrow_count"], 1)
        self.assertIn('cap="rnd"', report["errors"][0])
        self.assertEqual(len(report["warnings"]), 1)
        self.assertIn('cap="flat"', report["warnings"][0])

    def test_title_warning_boundaries(self):
        title = '''<p:sp><p:spPr><a:xfrm><a:off y="{}"/><a:ext cx="{}"/></a:xfrm></p:spPr>
            <p:txBody><a:p><a:r><a:rPr sz="{}"><a:latin typeface="Times New Roman"/></a:rPr>
            <a:t>Title</a:t></a:r></a:p></p:txBody></p:sp>'''
        self.fixture([self.editable() + title.format(0, 4572001, 1600) +
                      title.format(0, 4572000, 1600) + title.format(685800, 4572001, 1600) +
                      title.format(0, 4572001, 1599)])
        warnings = self.cli("audit", self.deck)["warnings"]
        self.assertEqual(len(warnings), 1)
        self.assertIn(r"\caption{}", warnings[0])

    def test_palette_all_slides_standard_library(self):
        shape = '''<p:sp><p:spPr><a:solidFill><a:srgbClr val="dfd1f2"/></a:solidFill>
            <a:ln><a:solidFill><a:srgbClr val="223344"/></a:solidFill></a:ln></p:spPr>
            <p:txBody><a:p><a:r><a:rPr><a:solidFill><a:srgbClr val="111111"/></a:solidFill>
            </a:rPr><a:t>text</a:t></a:r></a:p></p:txBody></p:sp>'''
        self.fixture([shape, "<p:grpSp>" + shape + shape.replace("dfd1f2", "FF0000") + "</p:grpSp>"])
        proc = subprocess.run([sys.executable, "-S", str(SCRIPT), "extract-palette", str(self.deck),
                               "--json"], capture_output=True, text=True, check=True)
        report = json.loads(proc.stdout)
        self.assertEqual(report["slide_count"], 2)
        self.assertEqual(report["fills"], {"#DFD1F2": 2, "#FF0000": 1})
        self.assertEqual(report["strokes"], {"#223344": 3})
        self.assertEqual(report["texts"], {"#111111": 3})
        self.assertEqual(report["recommended"], dict(pastels=["#DFD1F2"], strokes=["#223344"],
                                                     texts=["#111111"]))

    def test_minimums_independent(self):
        self.fixture([self.editable()])
        for flag, expected in (("--min-shapes", "sp_count"), ("--min-text-runs", "text_run_count")):
            with self.subTest(flag=flag):
                result = self.cli("audit", self.deck, flag, 20, ok=False)
                self.assertEqual(len(result["errors"]), 1)
                self.assertIn(expected, result["errors"][0])

    def test_grouped_picture_on_second_slide(self):
        self.fixture([self.editable(), '''
            <p:grpSp><p:grpSpPr><a:xfrm><a:ext cx="9144000" cy="5715000"/>
            <a:chExt cx="1000" cy="1000"/></a:xfrm></p:grpSpPr>
            <p:pic><p:spPr><a:xfrm><a:ext cx="500" cy="1000"/></a:xfrm></p:spPr></p:pic>
            </p:grpSp>'''])
        result = self.cli("audit", self.deck, ok=False)
        self.assertEqual(result["slide_count"], 2)
        self.assertEqual(result["max_pic_area_ratio"], 0.5)
        self.assertIn("Slide 2", result["errors"][0])
        self.cli("audit", self.deck, "--max-image-area-ratio", 0.5)

    def test_invalid_package_no_slides_malformed_xml(self):
        self.deck.write_bytes(b"not a presentation")
        self.assertTrue(self.cli("audit", self.deck, ok=False)["errors"])
        self.fixture([])
        self.assertIn("no slides", self.cli("audit", self.deck, ok=False)["errors"][0])
        self.fixture(["<p:sp>"])
        self.assertTrue(self.cli("audit", self.deck, ok=False)["errors"])
        result = self.cli("render", self.deck, "--out", self.out, ok=False)
        self.assertEqual(set(result), RENDER_KEYS)
        self.assertFalse(self.out.exists())



class OutputTests(SlideFiles):
    def two_slides(self):
        shape = '''<p:sp><p:spPr><a:xfrm><a:off x="914400" y="1828800"/>
            <a:ext cx="2743200" cy="914400"/></a:xfrm></p:spPr>
            <p:txBody><a:p><a:r><a:t>{}</a:t></a:r></a:p></p:txBody></p:sp>'''
        self.fixture([shape.format("First"), shape.format("Second")])
        self.pages = []

    def chrome(self, tmp, page, *flags):
        self.pages.append(page.read_text(encoding="utf-8"))
        if "--no-pdf-header-footer" in flags:
            self.assertTrue(flags[-1].startswith("--print-to-pdf="))
            Path(flags[-1].split("=", 1)[1]).write_bytes(b"%PDF-1.7\n%%EOF\n")
        else:
            size = tuple(map(int, flags[0].split("=")[1].split(",")))
            Image.new("RGB", size).save(flags[1].split("=", 1)[1])

    @patch.object(kit, "_office", return_value=None)
    def test_render_slide_directory_and_prefix(self, _):
        self.two_slides()
        with patch.object(kit, "_chrome", self.chrome):
            args = ("render", self.deck, "--width", 320, "--out")
            one = self.cli(*args, self.out, "--slide", 2)
            self.assertEqual(one["preview_paths"], [str(self.out)])
            self.assertIn("Second", self.pages[0])
            self.assertNotIn("First", self.pages[0])
            for path, pattern in [(self.out, "first_slide{}.png"), (self.out.parent, "slide_{}.png")]:
                report = self.cli(*args, path, "--all-slides")
                paths = [str(self.out.parent / pattern.format(n)) for n in (1, 2)]
                self.assertEqual(report["preview_paths"], paths)
                self.assertEqual(report["preview_path"], paths[0])
                for name, label, html in zip(paths, ("First", "Second"), self.pages[-2:]):
                    self.assertIn(label, html)
                    with Image.open(name) as image:
                        self.assertEqual(image.size, (320, 200))
            for n in (0, 3):
                self.cli(*args, self.out, "--slide", n, ok=False)

    def test_office_render_page_range(self):
        self.two_slides()

        def command(args):
            if args[0] == "pdftoppm":
                self.assertEqual(args[1:5], ["-f", "2", "-l", "2"])
                Image.new("RGB", (320, 200)).save(args[-1].with_suffix(".png"))
        with patch.object(kit.shutil, "which", side_effect=lambda name: name), \
                patch.object(kit, "_command", side_effect=command):
            result = self.cli("render", self.deck, "--slide", 2, "--width", 320, "--out", self.out)
        self.assertEqual(result["renderer"], "libreoffice")

    def test_bad_second_png_is_rejected(self):
        self.two_slides()

        def preview(tmp, page, width, height):
            shot = page.with_suffix(".png")
            Image.new("RGB", (width, height if "First" in page.read_text() else 10)).save(shot)
            return shot
        with patch.object(kit, "_office", return_value=None), patch.object(kit, "_chrome_preview", preview):
            result = self.cli("render", self.deck, "--out", self.out, "--all-slides", ok=False)
        self.assertIn("Slide 2", result["error"])
        self.assertEqual(len(result["preview_paths"]), 1)
        self.assertFalse(self.out.with_name("first_slide2.png").exists())

    def test_export_tight_slide_print_and_sidecars(self):
        self.two_slides()
        pdf = self.out.with_suffix(".pdf")
        with patch.object(kit, "_chrome", self.chrome):
            result = self.cli("export-pdf", self.deck, "--out", pdf, "--slide", 2,
                              "--tight", "--pad-pt", 9, "--svg", "--png")
        self.assertEqual(result["pdf_paths"], [str(pdf)])
        self.assertEqual(result["renderer"], "chrome")
        html, preview = self.pages
        self.assertIn("@page { size: 3.250000in 1.250000in; margin: 0;", html)
        self.assertIn("Second", html)
        self.assertNotIn("First", html)
        self.assertIn("Times New Roman", html)
        self.assertIn("<foreignObject", html)
        self.assertIn('width="468" height="180"', preview)
        svg = Path(result["svg_paths"][0]).read_text()
        self.assertIn(svg, html)
        self.assertEqual(list(map(float, ET.fromstring(svg).get("viewBox").split())), [84, 180, 312, 120])
        with Image.open(result["png_paths"][0]) as image:
            self.assertEqual(image.size, (468, 180))

    @unittest.skipUnless(importlib.util.find_spec("pptx"), "requires python-pptx for construction")
    def test_native_table_and_right_arrow_survive_html_svg_and_tight_crop(self):
        from pptx.enum.shapes import MSO_SHAPE
        from pptx.oxml import parse_xml
        from pptx.util import Inches

        deck, slide = kit.create_canvas(10, 6)
        slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, *map(Inches, (1, 1, 2, 1)))
        table = slide.shapes.add_table(2, 2, *map(Inches, (4, 2, 4, 2))).table
        table.columns[0].width, table.columns[1].width = Inches(3), Inches(1)
        table.rows[0].height, table.rows[1].height = Inches(0.75), Inches(1.25)
        header = table.cell(0, 0)
        header.merge(table.cell(0, 1))
        header.fill.solid()
        header.fill.fore_color.rgb = kit._rgb("#114477")
        header._tc.get_or_add_tcPr().insert(0, parse_xml(
            f'<a:lnB xmlns:a="{kit.NS["a"]}" w="19050"><a:solidFill>'
            '<a:srgbClr val="AA2233"/></a:solidFill></a:lnB>'))
        kit.add_rich_text(header, [dict(text="A & B", font="Arial", size_pt=15,
                                        bold=True, color_hex="#FFFFFF")])
        table.cell(1, 0).text = "Accuracy"
        kit.add_rich_text(table.cell(1, 1), [dict(text="97.85", size_pt=12)])
        deck.save(self.deck)
        self.pages = []
        pdf = self.out.with_suffix(".pdf")
        with patch.object(kit, "_chrome", self.chrome), patch.object(kit, "_office", return_value=None):
            self.cli("render", self.deck, "--out", self.out, "--width", 960)
            report = self.cli("export-pdf", self.deck, "--out", pdf, "--tight", "--pad-pt", 0, "--svg")
        self.assertEqual(report["renderer"], "chrome")
        for page in self.pages:
            self.assertIn("97.85", page)
            self.assertIn("Accuracy", page)
            self.assertIn("A &amp; B", page)
            self.assertIn("<polygon ", page)
        root = ET.parse(pdf.with_suffix(".svg")).getroot()
        self.assertEqual(list(map(float, root.get("viewBox").split())), [96, 96, 672, 288])
        arrow, frame = root
        self.assertNotEqual(arrow.find("{*}polygon").get("fill"), "none")
        self.assertIn("translate(384.0 192.0)", frame.get("transform"))
        cells = frame.findall("{*}rect")
        self.assertEqual(len(cells), 3)
        self.assertEqual(cells[0].get("fill"), "#114477")
        self.assertEqual(float(cells[0].get("width")), 384)
        self.assertEqual([float(cells[-1].get(k)) for k in ("x", "y", "width", "height")],
                         [288, 72, 96, 120])
        border = frame.find('{*}line[@stroke="#AA2233"]')
        self.assertEqual(float(border.get("stroke-width")), 2)
        spans = {span.text: span.get("style") for span in frame.findall(".//{*}span")}
        for style in ("font-family:'Arial'", "font-size:20.0px", "font-weight:700", "color:#FFFFFF"):
            self.assertIn(style, spans["A & B"])
        self.assertIn("font-size:16.0px", spans["97.85"])
        self.assertEqual(kit.audit(self.deck)["cxn_count"], 0)

    def test_preset_polygons_have_direction_and_vertices(self):
        right = [(0, 10), (60, 10), (60, 0), (80, 20), (60, 40), (60, 30), (0, 30)]
        cases = {
            "rightArrow": right, "leftArrow": [(80-x, y) for x, y in right],
            "upArrow": [(20, 40), (20, 20), (0, 20), (40, 0), (80, 20), (60, 20), (60, 40)],
            "downArrow": [(20, 0), (20, 20), (0, 20), (40, 40), (80, 20), (60, 20), (60, 0)],
            "notchedRightArrow": right + [(10, 20)],
            "chevron": [(0, 0), (60, 0), (80, 20), (60, 40), (0, 40), (20, 20)],
            "trapezoid": [(0, 40), (10, 0), (70, 0), (80, 40)],
            "parallelogram": [(0, 40), (10, 0), (80, 0), (70, 40)],
            "diamond": [(0, 20), (40, 0), (80, 20), (40, 40)],
            "hexagon": [(0, 20), (10, 0), (70, 0), (80, 20), (70, 40), (10, 40)],
            "triangle": [(0, 40), (40, 0), (80, 40)],
        }
        for name, vertices in cases.items():
            with self.subTest(name=name):
                shape = ET.fromstring(f'<p:sp xmlns:p="{kit.NS["p"]}" xmlns:a="{kit.NS["a"]}">'
                                      f'<p:spPr><a:prstGeom prst="{name}"/><a:solidFill>'
                                      '<a:srgbClr val="118844"/></a:solidFill></p:spPr></p:sp>')
                item = ("sp", shape, (0, 0, 80, 40))
                polygon = ET.fromstring(kit._shape_svg(None, {}, 0, item, 1)).find("polygon")
                self.assertEqual(polygon.get("fill"), "#118844")
                self.assertEqual([tuple(map(float, p.split(","))) for p in polygon.get("points").split()],
                                 vertices)

    def test_unsupported_frames_and_presets_fail_clearly_without_office(self):
        chart = ('<p:graphicFrame><p:xfrm><a:off x="100" y="200"/><a:ext cx="300" cy="400"/>'
                 '</p:xfrm><a:graphic><a:graphicData uri="chart"/></a:graphic></p:graphicFrame>')
        preset = '<p:sp><p:spPr><a:prstGeom prst="cloudCallout"/></p:spPr></p:sp>'
        self.fixture([chart, preset])
        with patch.object(kit, "_office", return_value=None), patch.object(kit, "_chrome") as chrome:
            for n, name in enumerate(("graphicFrame", "cloudCallout"), 1):
                for mode, path in (("render", self.out), ("export-pdf", self.out.with_suffix(".pdf"))):
                    result = self.cli(mode, self.deck, "--slide", n, "--out", path, ok=False)
                    self.assertIn(name, result["error"])
                    self.assertFalse(path.exists())
            chrome.assert_not_called()

    def test_grouped_chart_uses_office_with_tight_bounds_and_svg(self):
        self.fixture(['''<p:grpSp><p:grpSpPr><a:xfrm><a:off x="100" y="200"/>
            <a:ext cx="200000" cy="300000"/><a:chExt cx="200" cy="100"/></a:xfrm></p:grpSpPr>
            <p:graphicFrame><p:xfrm><a:off x="10" y="5"/><a:ext cx="150" cy="80"/></p:xfrm>
            <a:graphic><a:graphicData uri="chart"/></a:graphic></p:graphicFrame></p:grpSp>'''])

        def office(office, deck, tmp, n, bounds):
            self.assertEqual(bounds, (10100, 15200, 150000, 240000))
            pdf = tmp / "office.pdf"
            pdf.write_bytes(b"%PDF-1.7\n%%EOF\n")
            return pdf

        def convert(args):
            self.assertEqual(args[:2], ["pdftocairo", "-svg"])
            self.assertEqual(args[2].name, "office.pdf")
            args[-1].write_text("<svg><text>Chart</text></svg>")

        with patch.object(kit, "_office", return_value="soffice"), patch.object(kit, "_chrome") as chrome, \
                patch.object(kit, "_office_pdf", office), patch.object(kit, "_command", convert), \
                patch.object(kit.shutil, "which", side_effect=lambda name: name):
            report = self.cli("export-pdf", self.deck, "--out", self.out.with_suffix(".pdf"),
                              "--tight", "--pad-pt", 0, "--svg")
            chrome.assert_not_called()
        self.assertEqual(report["renderer"], "libreoffice")
        self.assertIn("Chart", Path(report["svg_paths"][0]).read_text())

    def test_tight_arrow_extents_and_group_scaling(self):
        self.fixture(['''<p:grpSp><p:grpSpPr><a:xfrm><a:off x="914400" y="914400"/>
            <a:ext cx="1828800" cy="914400"/><a:chExt cx="200" cy="100"/></a:xfrm></p:grpSpPr>
            <p:cxnSp><p:spPr><a:xfrm flipH="1"><a:off x="0" y="50"/><a:ext cx="200" cy="0"/></a:xfrm>
            <a:ln w="25400"><a:solidFill><a:srgbClr val="111111"/></a:solidFill>
            <a:tailEnd type="triangle"/></a:ln></p:spPr></p:cxnSp></p:grpSp>'''])
        self.pages = []
        pdf = self.out.with_suffix(".pdf")
        with patch.object(kit, "_chrome", self.chrome):
            self.cli("export-pdf", self.deck, "--out", pdf, "--tight", "--svg")
        root = ET.parse(pdf.with_suffix(".svg")).getroot()
        for value, pt in zip(root.get("viewBox").split(), (68, 101.2, 152, 13.6)):
            self.assertAlmostEqual(float(value) * 0.75, pt)
        self.assertIn('refX="1.000"', self.pages[0])
        self.assertIn('stroke-linecap="butt"', self.pages[0])

    def test_export_directory_alone_and_missing_destination(self):
        self.two_slides()
        args = ("export-pdf", self.deck)
        with patch.object(kit, "_chrome", self.chrome):
            for flag in ("--out-dir", "--out"):
                folder = self.folder / flag.lstrip("-")
                batch = self.cli(*args, "--all-slides", flag, folder)
                self.assertEqual(batch["pdf_paths"], [str(folder / f"fig{n}.pdf") for n in (1, 2)])
                self.assertTrue(all(Path(path).is_file() for path in batch["pdf_paths"]))
            single = self.cli(*args, "--slide", 2, "--out-dir", self.out.parent)
            self.assertEqual(single["pdf_paths"], [str(self.out.parent / "fig2.pdf")])
            self.assertIn("Second", self.pages[-1])
        for flags in ([], ["--all-slides"]):
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as error:
                kit.main(["export-pdf", str(self.deck), *flags])
            self.assertEqual(error.exception.code, 2)
            self.assertIn("--out or --out-dir", stderr.getvalue())

    def test_marker_width_length_and_tight_bounds(self):
        for start, end, expected in (
                ("", "", [(3.8, 2.8), (3.8, 2.8)]),
                ('w="sm" len="lg"', 'w="lg" len="sm"', [(3.8*5/3, 2.8*2/3), (3.8*2/3, 2.8*5/3)])):
            self.fixture([f'''<p:cxnSp><p:spPr><a:xfrm><a:ext cx="914400" cy="0"/></a:xfrm>
                <a:ln w="25400"><a:headEnd type="triangle" {start}/><a:tailEnd type="triangle" {end}/>
                </a:ln></p:spPr></p:cxnSp>'''])
            with zipfile.ZipFile(self.deck) as package:
                tree = kit._slide(package, "ppt/slides/slide1.xml").find("p:cSld/p:spTree", kit.NS)
            item = next(kit._items(tree))
            root = ET.fromstring(kit._shape_svg(None, {}, 0, item, 1 / 12700))
            for side, (mw, mh) in zip(("start", "end"), expected):
                marker = root.find(f'defs/marker[@id="arrow0{side}"]')
                self.assertAlmostEqual(float(marker.get("markerWidth")), mw, delta=0.0005)
                self.assertAlmostEqual(float(marker.get("markerHeight")), mh, delta=0.0005)
            self.assertAlmostEqual(kit._tight_bounds(tree, 0)[3] / 12700, 2 * max(h for _, h in expected))

    def test_short_arrow_tails_stay_inside_four_point_segment(self):
        for double in (False, True):
            head = '<a:headEnd type="triangle"/>' if double else ""
            self.fixture([f'''<p:cxnSp><p:spPr><a:xfrm><a:ext cx="50800" cy="0"/></a:xfrm>
                <a:ln w="25400">{head}<a:tailEnd type="triangle"/></a:ln></p:spPr></p:cxnSp>'''])
            with zipfile.ZipFile(self.deck) as package:
                tree = kit._slide(package, "ppt/slides/slide1.xml").find("p:cSld/p:spTree", kit.NS)
            item = next(kit._items(tree))
            root = ET.fromstring(kit._shape_svg(None, {}, 0, item, 1 / 12700))
            xs = [float(p.split(",")[0]) for p in root.find("polyline").get("points").split()]
            self.assertLess(xs[0], xs[1])
            self.assertEqual(kit._tight_bounds(tree, 0)[::2], (0, 50800))
            for i in ([0, 1] if double else [1]):
                marker = root.find('defs/marker[@id="arrow0%s"]' % ("start", "end")[i])
                depth = 2 * float(marker.get("markerWidth"))
                self.assertLessEqual(depth, 4 * (0.45 if double else 0.90))
                self.assertAlmostEqual(2 * float(marker.get("markerHeight")), depth * 2.8/3.8, delta=0.001)
                tail = xs[i] + (1 if i == 0 else -1) * 2 * float(marker.get("refX"))
                self.assertTrue(0 <= tail <= 4)

    def test_export_batch_paths_and_errors(self):
        self.two_slides()
        args = ("export-pdf", self.deck, "--out", self.out.with_suffix(".pdf"))
        with patch.object(kit, "_chrome", self.chrome):
            for opts, pattern in [((), "first_slide{}.pdf"), (("--out-dir", self.out.parent), "fig{}.pdf")]:
                result = self.cli(*args, "--all-slides", *opts)
                self.assertEqual([Path(p).name for p in result["pdf_paths"]],
                                 [pattern.format(n) for n in (1, 2)])
                self.assertIn("First", self.pages[-2])
                self.assertIn("Second", self.pages[-1])
                self.assertIn("10.000000in 6.250000in", self.pages[-1])
            self.cli(*args, "--slide", 0, ok=False)
            self.cli(*args, "--tight", "--pad-pt", -1, ok=False)
        with patch.object(kit, "_chrome", side_effect=RuntimeError("Chrome blocked")), \
                patch.object(kit, "_office", return_value=None):
            self.assertIn("Chrome blocked", self.cli(*args, ok=False)["error"])


class CropTests(Files):
    def test_pixel_and_normalized(self):
        self.source()
        for box, flags in (("0,10,50,90", []), ("0,0.1,0.25,0.9", ["--normalized"])):
            result = self.cli("crop", "--image", self.src, "--box", box, "--out", self.out, *flags)
            self.assertEqual((result["width"], result["height"]), (50, 80))
            with Image.open(self.out) as image:
                self.assertEqual(image.size, (50, 80))
                self.assertEqual(image.getpixel((49, 79)), (238, 51, 17))

    def test_bad_coordinates(self):
        self.source()
        for box, flags in (("1,0,201,20", []), ("1,1,1,2", []), ("9,0,4,2", []),
                           ("0,0,1.1,1", ["--normalized"]), ("0,0,0.001,1", ["--normalized"])):
            with self.subTest(box=box):
                self.cli("crop", "--image", self.src, "--box", box, "--out", self.out,
                         *flags, ok=False)
                self.assertFalse(self.out.exists())


@unittest.skipUnless(importlib.util.find_spec("pptx"), "requires python-pptx for construction")
class EditableFigureTests(Files):
    def build(self):
        self.source()
        deck, slide = kit.create_canvas(10, 6.25)
        kit.add_rounded_box(slide, 0.25, 0.75, 9.5, 5.1, "#F2F6FA", dash="dash")
        kit.add_rich_text(slide, [dict(text="Feature fusion", size_pt=22, bold=True)],
                          x=1, y=0.05, w=8, h=0.6)
        kit.add_cropped_image(slide, self.src, 0.5, 1.25, 1, 1, border_hex="#003366")
        for index, (label, x, y) in enumerate([
                ("Encoder", 2, 1.25), ("Projection", 5, 1.25), ("Tokens", 2, 4),
                ("Attention", 5, 4), ("Output", 7.5, 2.5)]):
            node = kit.add_rounded_box(slide, x, y, 1.75, 1, "#FFEDCC",
                                       dash="dot" if index == 0 else None)
            kit.add_rich_text(node, [
                dict(text=label, font="Times New Roman", size_pt=13, bold=True, color_hex="#802010"),
                dict(text="X", italic=True, newline=True),
                dict(text=str(index), sub=True), dict(text="2", sup=True)])
        kit.add_badge_circle(slide, 7.1, 3, 0.4, "+")
        kit.add_arrow(slide, [(1.5, 1.75), (2, 1.75)])
        kit.add_arrow(slide, [(3.75, 1.75), (4.3, 1.75), (4.3, 4.5), (5, 4.5)],
                      width_pt=2, head_start=True)
        kit.add_arrow(slide, [(6.75, 4.5), (7.1, 4.5), (7.1, 3.2)], dash="dash")
        return deck, slide

    def test_saved_architecture_native_xml(self):
        deck, _ = self.build()
        deck.save(self.deck)
        report = self.cli("audit", self.deck, "--expected-aspect", "1.6")
        self.assertEqual((report["sp_count"], report["cxn_count"], report["pic_count"],
                          report["text_run_count"]), (8, 6, 1, 22))
        self.assertAlmostEqual(report["max_pic_area_ratio"], 0.016)
        with zipfile.ZipFile(self.deck) as package:
            slide = ET.fromstring(package.read("ppt/slides/slide1.xml"))
        ns = kit.NS
        self.assertEqual(len(slide.findall(".//a:prstGeom[@prst='roundRect']", ns)), 6)
        self.assertEqual(len(slide.findall(".//p:sp/p:spPr/a:effectLst", ns)), 8)
        self.assertEqual(len(slide.findall(".//a:tailEnd[@type='triangle']", ns)), 3)
        self.assertEqual(len(slide.findall(".//a:headEnd[@type='triangle']", ns)), 1)
        for line in slide.findall(".//p:cxnSp/p:spPr/a:ln", ns):
            self.assertEqual(line.get("cap"), "flat")
            for end in line.findall("a:headEnd", ns) + line.findall("a:tailEnd", ns):
                self.assertEqual((end.get("w"), end.get("len")), ("med", "med"))
        for dash in ("dot", "dash"):
            self.assertIsNotNone(slide.find(f".//a:prstDash[@val='{dash}']", ns))
        for baseline in ("-25000", "30000"):
            self.assertEqual(len(slide.findall(f".//a:rPr[@baseline='{baseline}']", ns)), 5)
        rect = slide.find(".//a:srcRect", ns)
        self.assertEqual((rect.get("l"), rect.get("r")), ("25000", "25000"))

    def test_full_image_rejected_despite_editable_objects(self):
        deck, slide = self.build()
        kit.add_cropped_image(slide, self.src, 0, 0, 10, 6.25)
        deck.save(self.deck)
        result = self.cli("audit", self.deck, ok=False)
        self.assertEqual(result["max_pic_area_ratio"], 1)
        self.assertEqual(len(result["errors"]), 1)
        self.assertIn("max_pic_area_ratio", result["errors"][0])

    def test_defaults_and_sparse_deck(self):
        deck, slide = kit.create_canvas()
        kit.add_badge_circle(slide, 1, 1, 0.4, "+")
        deck.save(self.deck)
        result = self.cli("audit", self.deck, ok=False)
        self.assertAlmostEqual(result["width_in"], 13.333, places=5)
        self.assertAlmostEqual(result["height_in"], 8.333, places=5)
        self.assertEqual(len(result["errors"]), 2)

    def test_saved_slide_html_rich_text_arrows_and_crop(self):
        deck, slide = self.build()
        kit.add_rich_text(slide, [dict(text="A < B & C")], x=1, y=5, w=2, h=0.5)
        deck.save(self.deck)
        with zipfile.ZipFile(self.deck) as package:
            page = kit._html(package, "ppt/slides/slide1.xml", 1000, 625, 100 / kit.EMU)
        self.assertIn("A &lt; B &amp; C", page)
        self.assertIn("vertical-align:-", page)
        self.assertRegex(page, r"vertical-align:[1-9]")
        self.assertEqual(page.count("<polyline "), 6)
        self.assertEqual(page.count("marker-end="), 3)
        self.assertEqual(page.count("marker-start="), 1)
        self.assertIn("stroke-dasharray", page)
        self.assertIn('background:#FFFFFF', page)
        self.assertIn("data:image/png;base64,", page)
        self.assertIn('x="-50.0"', page)

    def test_real_preview_from_saved_first_slide(self):
        deck, _ = self.build()
        deck.slides.add_slide(deck.slide_layouts[6])
        deck.save(self.deck)
        result = kit.render(self.deck, self.out, width=1000)
        if not result["ok"] and result["error"] in (
                "Slide 1: chrome: Google Chrome failed (-6): SIGABRT",
                "Slide 1: chrome: Google Chrome not found"):
            self.skipTest(result["error"])
        self.assertTrue(result["ok"], result)
        self.assertEqual(set(result), RENDER_KEYS)
        self.assertIn(result["renderer"], ("chrome", "libreoffice"))
        self.assertEqual((result["width"], result["height"]), (1000, 625))
        with Image.open(self.out) as shot:
            self.assertEqual(shot.format, "PNG")
            self.assertEqual(shot.size, (1000, 625))
            rgb = shot.convert("RGB")
        self.assertGreater(self.out.stat().st_size, 1000)
        self.assertEqual(rgb.getpixel((5, 5)), (255, 255, 255))
        self.assertEqual(rgb.getpixel((60, 170)), (0, 102, 204))
        self.assertEqual(rgb.getpixel((140, 170)), (0, 102, 204))
        self.assertEqual(rgb.getpixel((220, 140)), (255, 237, 204))
        self.assertLess(rgb.crop((425, 250, 435, 350)).convert("L").getextrema()[0], 100)
        self.assertLess(rgb.crop((100, 5, 900, 65)).convert("L").getextrema()[0], 80)
        self.assertLess(rgb.crop((210, 175, 365, 215)).convert("L").getextrema()[0], 100)

    def test_audit_enforces_times_new_roman(self):
        deck, slide = self.build()
        deck.save(self.deck)
        ok_res = self.cli("audit", self.deck)
        self.assertEqual(ok_res["fonts_found"], ["Times New Roman"])
        kit.add_rich_text(slide, [dict(text="bad font", font="Arial", size_pt=11)],
                          x=0.5, y=0.5, w=2.0, h=0.4)
        deck.save(self.deck)
        bad_res = self.cli("audit", self.deck, ok=False)
        self.assertTrue(any("Arial" in e for e in bad_res["errors"]))
        override_res = self.cli("audit", self.deck, "--allowed-fonts", "Times New Roman,Arial")
        self.assertTrue(override_res["ok"])

    def test_arrow_shaft_and_tip_geometry(self):
        deck, slide = kit.create_canvas(10, 6)
        # Coordinates in points, including a flipped diagonal and short double-headed edge.
        cases = [(72, 0, False, True), (0, -50, True, False), (-60, 80, True, True),
                 (4, 0, False, True), (0, 5, True, True), (0, 0, False, True)]
        for dx, dy, start, end in cases:
            kit.add_arrow(slide, [(2, 2), (2 + dx/72, 2 + dy/72)], width_pt=2,
                          dash="dash", head_start=start, head_end=end, arrow_w="sm", arrow_len="lg")
        deck.save(self.deck)
        with zipfile.ZipFile(self.deck) as package:
            tree = kit._slide(package, "ppt/slides/slide1.xml").find("p:cSld/p:spTree", kit.NS)
        for index, item in enumerate(kit._items(tree)):
            dx, dy, start, end = cases[index]
            group = ET.fromstring(kit._shape_svg(None, {}, index, item, 1 / 12700))
            line = group.find("polyline")
            self.assertEqual(line.get("stroke-linecap"), "butt")
            self.assertIn("stroke-dasharray", line.attrib)
            points = [tuple(map(float, p.split(","))) for p in line.get("points").split()]
            length = math.hypot(dx, dy)
            if not length:
                self.assertEqual(points[0], points[1])
                self.assertIsNone(group.find("defs"))
                continue
            unit = dx / length, dy / length
            left = max(0, -dx), max(0, -dy)
            right = max(0, dx), max(0, dy)
            remaining = length
            for i, side, enabled, target, sign in [(1, "end", end, right, 1),
                                                    (0, "start", start, left, -1)]:
                if not enabled:
                    self.assertNotIn("marker-" + side, line.attrib)
                    self.assertEqual(points[i], target)
                    continue
                name = f"arrow{index}{side}"
                marker = group.find(f"defs/marker[@id='{name}']")
                self.assertEqual(line.get("marker-" + side), f"url(#{name})")
                self.assertEqual(marker.get("markerUnits"), "strokeWidth")
                self.assertEqual(marker.get("orient"), "auto-start-reverse")
                depth = min(2 * 3.8 * 5/3, length * (0.45 if start and end else 0.90))
                mw = depth / 2
                mh = mw * (2.8 * 2) / (3.8 * 5)
                self.assertAlmostEqual(float(marker.get("markerWidth")), mw)
                self.assertAlmostEqual(float(marker.get("markerHeight")), mh)
                path = marker.find("path").get("d").split()
                self.assertEqual((path[0], path[-1]), ("M0,0", "Z"))
                self.assertEqual(len(path), 5)
                for point, (x, y) in zip(path[1:4], [(mw, mh/2), (0, mh), (0.65*mw/3.8, mh/2)]):
                    self.assertEqual(point[0], "L")
                    px, py = map(float, point[1:].split(","))
                    self.assertAlmostEqual(px, x)
                    self.assertAlmostEqual(py, y)
                trim = depth * 2.8 / 3.8
                remaining -= trim
                self.assertAlmostEqual(math.dist(points[i], target), trim)
                self.assertAlmostEqual(float(marker.get("refX")), mw/3.8)
                reach = (float(marker.get("markerWidth")) - float(marker.get("refX"))) * 2
                for p, u, tip in zip(points[i], unit, target):
                    self.assertAlmostEqual(p + sign * reach * u, tip, delta=0.001)
            self.assertAlmostEqual(math.dist(*points), remaining)
        for tag in ("headEnd", "tailEnd"):
            for node in tree.findall(".//a:" + tag, kit.NS):
                self.assertEqual((node.get("w"), node.get("len")), ("sm", "lg"))

    def test_demo_self_audit(self):
        script = SCRIPT.with_name("build_t6_demo_template.py")
        subprocess.run([sys.executable, str(script), "--out", str(self.deck)], check=True,
                       capture_output=True)
        report = self.cli("audit", self.deck)
        for name in ("errors", "warnings", "forbidden_missing_glyphs"):
            self.assertEqual(report[name], [])
        for name in ("pic_count", "grad_fill_count", "round_cap_arrow_count"):
            self.assertEqual(report[name], 0)
        with zipfile.ZipFile(self.deck) as package:
            slide = kit._slide(package, "ppt/slides/slide1.xml")
            self.assertEqual(len(slide.findall(".//p:cxnSp/p:spPr/a:ln[@cap='flat']", kit.NS)),
                             report["cxn_count"])
            self.assertIsNone(slide.find(".//a:effectRef[@idx='2']", kit.NS))
            labels = slide.findall(".//a:bodyPr[@rot='-5400000']", kit.NS)
            self.assertTrue(labels)
            self.assertTrue(all(label.get("wrap") == "none" for label in labels))

    def test_export_office_fallback_tight_keeps_original(self):
        deck, first = kit.create_canvas(10, 6)
        kit.add_rounded_box(first, 1, 1, 5, 3, "#FFFFFF")
        second = deck.slides.add_slide(deck.slide_layouts[6])
        kit.add_rounded_box(second, 2, 2, 3, 1, "#FFFFFF", border_pt=2)
        deck.save(self.deck)
        original = self.deck.read_bytes()

        def office(args):
            target = args[args.index("--convert-to") + 1]
            self.assertEqual(json.loads(target.split(":", 2)[2])["PageRange"]["value"], "2")
            with zipfile.ZipFile(args[-1]) as cropped:
                w, h, slides = kit._presentation(cropped)
                self.assertEqual((w, h), (226 * 12700, 82 * 12700))
                tree = kit._slide(cropped, slides[1]).find("p:cSld/p:spTree", kit.NS)
                self.assertEqual(next(kit._items(tree))[2][:2], (5 * 12700, 5 * 12700))
            args[-1].with_suffix(".pdf").write_bytes(b"%PDF-1.7\n%%EOF\n")

        with patch.object(kit, "_chrome", side_effect=RuntimeError("Chrome blocked")), \
                patch.object(kit, "_office", return_value="soffice"), patch.object(kit, "_command", office):
            report = self.cli("export-pdf", self.deck, "--out", self.out.with_suffix(".pdf"),
                              "--slide", 2, "--tight")
        self.assertEqual(report["renderer"], "libreoffice")
        self.assertEqual(self.deck.read_bytes(), original)

    def test_t6_primitives_and_merge(self):
        d1, s1 = kit.create_canvas(13.333, 8.0)
        kit.add_trapezoid(s1, 0.5, 0.5, 1.0, 0.8, kit.T6_PALETTE["lavender"])
        kit.add_trapezoid(s1, 1.8, 0.5, 1.0, 0.8, kit.T6_PALETTE["mint"], taper="left")
        kit.add_vertical_pill(s1, 3.0, 0.5, 0.35, 1.6, "Norm + Patch")
        kit.add_zero_init_badge(s1, 4.0, 0.9)
        kit.add_stop_grad_badge(s1, 4.5, 0.9)
        kit.add_pastel_matrix(s1, 5.0, 0.5, rows=4, cols=4, mask_diag=True)
        kit.add_isometric_slabs(s1, 6.2, 0.5, count=2)
        kit.add_vector_op_circle(s1, 7.3, 0.8, op="add")
        kit.add_vector_op_circle(s1, 7.7, 0.8, op="mul")
        kit.add_flame_icon(s1, 8.2, 0.8)
        kit.add_snowflake_icon(s1, 8.6, 0.8)
        kit.add_lock_icon(s1, 9.0, 0.8)
        kit.add_rich_text(s1, [dict(text="Module A", bold=True, size_pt=12)],
                          x=0.5, y=2.0, w=2.0, h=0.4)
        for i in range(6):
            kit.add_rich_text(s1, [dict(text=f"Item {i}", size_pt=10)],
                              x=0.5 + i * 0.9, y=2.6, w=0.8, h=0.3)
        p1 = self.folder / "fig1.pptx"
        d1.save(p1)

        d2, s2 = kit.create_canvas(12.0, 8.0)
        for i in range(8):
            b = kit.add_rounded_box(s2, 0.5 + i * 1.1, 1.0, 0.9, 0.6, kit.T6_PALETTE["aqua"])
            kit.add_rich_text(b, [dict(text=f"Block {i}", size_pt=10)])
        p2 = self.folder / "fig2.pptx"
        d2.save(p2)

        merged = self.folder / "merged.pptx"
        res = self.cli("merge", p1, p2, "--out", merged)
        self.assertEqual(res["slide_count"], 2)
        self.assertAlmostEqual(res["width_in"], 13.333, places=2)
        self.assertAlmostEqual(res["height_in"], 8.0, places=2)
        audit_res = self.cli("audit", merged)
        self.assertEqual(audit_res["pic_count"], 0)
        self.assertEqual(audit_res["fonts_found"], ["Times New Roman"])
        self.assertEqual(audit_res["slide_count"], 2)


if __name__ == "__main__":
    unittest.main()
