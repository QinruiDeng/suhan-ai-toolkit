from __future__ import annotations

import contextlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile

from PIL import Image, ImageDraw

SCRIPT = Path(__file__).resolve().parents[1] / "pptx_toolkit.py"
sys.path.insert(0, str(SCRIPT.parent))
import pptx_toolkit as kit
sys.path.pop(0)

AUDIT_KEYS = set("ok mode pptx_path slide_count width_in height_in aspect_ratio sp_count "
                 "cxn_count pic_count text_run_count max_pic_area_ratio fonts_found errors warnings".split())
RENDER_KEYS = set("ok mode pptx_path preview_path renderer width height error".split())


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


class AuditTests(Files):
    """Independent XML fixtures, including when python-pptx is absent."""
    def fixture(self, contents):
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
                              f'<p:sld {ns}><p:cSld><p:spTree>{body}</p:spTree></p:cSld></p:sld>')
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
        kit.add_badge_circle(slide, 7.1, 3, 0.4, "⊕")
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

    def test_real_chrome_preview_from_saved_first_slide(self):
        deck, _ = self.build()
        deck.slides.add_slide(deck.slide_layouts[6])
        deck.save(self.deck)
        result = self.cli("render", self.deck, "--out", self.out, "--width", 1000)
        self.assertEqual(set(result), RENDER_KEYS)
        self.assertEqual(result["renderer"], "chrome")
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
