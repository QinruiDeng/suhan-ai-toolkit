from __future__ import annotations

import base64
import contextlib
from email import policy
from email.parser import BytesParser
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import Mock, call, patch
from urllib.error import HTTPError, URLError
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import generate_figure as fig
sys.path.pop(0)


KEYS = set("ok mode model version image_path meta_path prompt_path archived_files "
           "elapsed_sec inspect models_found error".split())
SUN = "gpt-image-2.5-sunburst"
FLARE = "gpt-image-2.5-flare"


def png(width=40, height=30, color=b"\xff\xff\xff"):
    """Generate RGB fixtures without relying on Pillow."""
    def chunk(name, data):
        return (struct.pack(">I", len(data)) + name + data
                + struct.pack(">I", zlib.crc32(name + data)))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    pixels = (b"\0" + color * width) * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))


PNG = png()


def reply(payload):
    return io.BytesIO(json.dumps(payload).encode())


def generated(data=PNG, **extra):
    item = {"b64_json": base64.b64encode(data).decode(), **extra}
    return reply({"data": [item], "usage": {"total_tokens": 12}})


def failure(code, message="request failed"):
    return HTTPError("https://example.invalid", code, "error", {},
                     reply({"error": {"message": message}}))


class FigureCLI(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root / "out"
        self.archive = self.out / "tmp" / "fig-iterations"
        self.source = self.root / "input.png"
        self.source.write_bytes(PNG)
        self.key = "offline-credential-only"
        self.start(patch.dict(os.environ, {fig.KEY: self.key}, clear=True))
        self.start(patch.object(fig, "ROOT", self.root))
        self.http = self.start(patch("urllib.request.urlopen"))
        self.sleep = self.start(patch("time.sleep"))
        self.generate = ["generate", "--prompt", "结构图", "--out-dir", self.out]
        self.edit = ["edit", "--image", self.source, "--prompt", "改图",
                     "--out-dir", self.out]

    def start(self, patcher):
        self.addCleanup(patcher.stop)
        return patcher.start()

    def cli(self, *args, ok=True):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            rc = fig.main([str(a) for a in args] + ["--json"])
        self.assertFalse(self.key in stdout.getvalue() + stderr.getvalue())
        self.assertEqual(stderr.getvalue(), "")
        result = json.loads(stdout.getvalue())
        self.assertEqual(set(result), KEYS)
        self.assertEqual(result["ok"], ok, result["error"])
        self.assertEqual(rc == 0, ok)
        self.assertEqual(result["mode"], args[0])
        self.assertGreaterEqual(result["elapsed_sec"], 0)
        self.assertEqual(result["error"] is None, ok)
        return result

    def test_check_found(self):
        self.http.return_value = reply({"data": [{"id": x} for x in (SUN, "other", FLARE)]})
        result = self.cli("check")
        self.assertEqual(result["model"], SUN)
        self.assertEqual(result["models_found"], [SUN, FLARE])
        req = self.http.call_args.args[0]
        self.assertEqual(req.full_url, "https://spacetimeai.cc/v1/models")
        self.assertEqual(req.get_method(), "GET")
        self.assertTrue(req.get_header("Authorization") == "Bearer " + self.key)
        self.assertEqual(self.http.call_args.kwargs["timeout"], 30)

    def test_check_missing(self):
        self.http.return_value = reply({"data": [{"id": SUN}]})
        result = self.cli("check", "--model", "flare", ok=False)
        self.assertEqual(result["models_found"], [SUN])
        self.assertIn(FLARE, result["error"])

    def test_config_priority_quotes_comments_and_alias(self):
        lines = ('# ignored\nSPACETIMEAI_BASE_URL="https://mock.invalid/v1///" # note\n'
                 "SPACETIMEAI_DEFAULT_MODEL='image2'\nSPACETIMEAI_API_KEY=ignored # note")
        with patch.object(Path, "read_text", return_value=lines):
            self.http.return_value = reply({"data": [{"id": "gpt-image-2"}]})
            result = self.cli("check", "--timeout", "9")
            req = self.http.call_args.args[0]
            self.assertEqual(req.full_url, "https://mock.invalid/v1/models")
            self.assertEqual(self.http.call_args.kwargs["timeout"], 9)
            self.assertTrue(req.get_header("Authorization") == "Bearer " + self.key)
            self.assertEqual(result["model"], "gpt-image-2")
            self.assertEqual(result["models_found"], [])
            os.environ.clear()
            self.assertTrue(fig.configuration()[fig.KEY] == "ignored")
            self.assertNotIn(fig.KEY, os.environ)

    def test_missing_key_and_invalid_args(self):
        os.environ.clear()
        for args in (["check"], self.generate, self.edit):
            self.assertIn(fig.KEY, self.cli(*args, ok=False)["error"])
        self.cli(*self.generate, "--prompt-file", self.source, ok=False)
        self.cli("edit", "--out-dir", self.out, "--prompt", "p", ok=False)
        self.cli(*self.generate, "--quality", self.key, ok=False)
        self.http.assert_not_called()

    def test_generate_base64_and_metadata(self):
        self.http.return_value = generated(revised_prompt="revised")
        result = self.cli(*self.generate)
        req = self.http.call_args.args[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.full_url, fig.BASE_URL + "/images/generations")
        self.assertEqual(req.get_header("Content-type"), "application/json")
        self.assertEqual(self.http.call_args.kwargs["timeout"], 180)
        self.assertEqual(json.loads(req.data), dict(model=SUN, prompt="结构图",
                                                    size="2048x1024", quality="high"))
        self.assertEqual(result["version"], "v1.0001")
        self.assertEqual(Path(result["image_path"]), self.out / "figure_v1.0001.png")
        self.assertEqual(Path(result["image_path"]).read_bytes(), PNG)
        self.assertEqual(Path(result["prompt_path"]).read_text(), "结构图")
        meta = json.loads(Path(result["meta_path"]).read_text())
        self.assertEqual(meta["revised_prompt"], "revised")
        self.assertEqual(meta["usage"], {"total_tokens": 12})
        self.assertEqual(meta["inspect"], result["inspect"])
        self.assertEqual(result["inspect"]["width"], 40)

    def test_generate_url_prompt_file_and_options(self):
        prompt = self.root / "prompt.txt"
        prompt.write_text("line 1\n第二行")
        url = "https://cdn.invalid/example.png"
        self.http.side_effect = [reply({"data": [{"url": url}]}), io.BytesIO(PNG)]
        result = self.cli("generate", "--out-dir", self.out, "--prompt-file", prompt,
                          "--quality", "xhigh", "--size", "512x512", "--background",
                          "opaque", "--output-format", "png", "--model", "custom-id",
                          "--name", "../bad /name")
        post, get = [c.args[0] for c in self.http.call_args_list]
        self.assertEqual(json.loads(post.data), dict(prompt=prompt.read_text(),
                         model="custom-id", quality="xhigh", size="512x512",
                         background="opaque", output_format="png"))
        self.assertEqual(get.full_url, url)
        self.assertEqual(get.get_method(), "GET")
        self.assertFalse(get.has_header("Authorization"))
        path = Path(result["image_path"])
        self.assertEqual(path.parent, self.out)
        self.assertRegex(path.name, r"^[a-zA-Z0-9_-]+_v1\.0001\.png$")
        self.assertEqual(path.read_bytes(), PNG)

    def multipart(self):
        req = self.http.call_args.args[0]
        self.assertEqual(req.full_url, fig.BASE_URL + "/images/edits")
        self.assertEqual(req.get_method(), "POST")
        header = req.get_header("Content-type")
        self.assertTrue(header.startswith("multipart/form-data; boundary="))
        msg = BytesParser(policy=policy.default).parsebytes(
            f"Content-Type: {header}\r\n\r\n".encode() + req.data)
        self.assertFalse(msg.defects)
        fields = {}
        for part in msg.iter_parts():
            name = part.get_param("name", header="content-disposition")
            value = part.get_payload(decode=True)
            if part.get_filename():
                self.assertEqual(part.get_content_type(), "image/png")
            else:
                value = value.decode()
            fields.setdefault(name, []).append(value)
        return fields

    def test_edit_single(self):
        self.http.return_value = generated()
        result = self.cli(*self.edit)
        self.assertEqual(self.multipart(), {"image": [PNG], "prompt": ["改图"], "model": [SUN]})
        self.assertEqual(result["inspect"]["height"], 30)

    def test_edit_multiple_mask_markup(self):
        other = self.root / "ref.png"
        other.write_bytes(png(12, 13))
        self.http.return_value = generated()
        self.cli(*self.edit, "--image", other, "--mask", other, "--markup", self.source,
                 "--size", "768x768", "--model", "flare", "--quality", "max")
        self.assertEqual(self.multipart(), {
            "image[]": [PNG, other.read_bytes()], "model": [FLARE], "prompt": ["改图"],
            "mask": [other.read_bytes()], "markup": [PNG], "quality": ["max"],
            "size": ["768x768"]})

    def test_http_backoff(self):
        self.http.side_effect = [failure(429), failure(500), generated()]
        self.cli(*self.generate)
        self.assertEqual(self.http.call_count, 3)
        self.assertEqual(self.sleep.call_args_list, [call(2), call(4)])

    def test_network_error_download_retries_only_download(self):
        url = "https://cdn.invalid/image"
        self.http.side_effect = [reply({"data": [{"url": url}]}),
                                 URLError("timeout"), io.BytesIO(PNG)]
        self.cli(*self.generate)
        self.assertEqual([c.args[0].get_method() for c in self.http.call_args_list],
                         ["POST", "GET", "GET"])
        self.sleep.assert_called_once_with(2)

    def test_retry_limit(self):
        self.http.side_effect = [failure(503), failure(503)]
        result = self.cli(*self.generate, "--retries", "1", ok=False)
        self.assertIn("503", result["error"])
        self.assertEqual(self.http.call_count, 2)
        self.sleep.assert_called_once_with(2)

    def test_client_errors_immediate_and_redacted(self):
        for code in (400, 401, 403, 404):
            with self.subTest(code=code):
                self.http.reset_mock()
                self.http.side_effect = failure(code, "invalid " + self.key +
                                                " sk-12345678_ab Bearer opaque.token")
                result = self.cli(*self.generate, ok=False)
                self.assertIn(str(code), result["error"])
                self.assertIn("invalid", result["error"])
                self.assertNotIn("12345678", result["error"])
                self.assertNotIn("opaque.token", result["error"])
                self.assertEqual(self.http.call_count, 1)
                self.sleep.assert_not_called()

    def test_saved_secrets_redacted(self):
        sensitive = self.key + " Bearer private.token sk-0123456789"
        self.http.return_value = generated(revised_prompt=sensitive)
        result = self.cli("generate", "--prompt", sensitive, "--out-dir", self.out)
        for label in ("prompt_path", "meta_path"):
            text = Path(result[label]).read_text()
            self.assertFalse(any(v in text for v in (self.key, "private.token", "0123456789")))
            self.assertIn("[REDACTED]", text)

    def test_versions_archived_and_active(self):
        self.http.side_effect = [generated(), generated(), generated()]
        first = self.cli(*self.generate)
        self.archive.mkdir(parents=True)
        archived = self.archive / "figure_v1.0012.prompt.txt"
        archived.write_text("archived")
        others = ["figure_a_v1.0100.png", "figure_v1.0001.notes"]
        for name in others:
            (self.out / name).write_text("other")
        prev = {Path(first[key]): Path(first[key]).read_bytes()
                for key in ("image_path", "meta_path", "prompt_path")}
        second = self.cli(*self.edit)
        self.assertEqual(second["version"], "v1.0013")
        self.assertCountEqual(second["archived_files"], [str(self.archive / p.name) for p in prev])
        for path, data in prev.items():
            self.assertFalse(path.exists())
            self.assertEqual((self.archive / path.name).read_bytes(), data)
        self.assertEqual(archived.read_text(), "archived")
        for name in others:
            self.assertEqual((self.out / name).read_text(), "other")
        self.assertEqual(self.cli(*self.generate)["version"], "v1.0014")

    def test_archive_collision_and_rollover(self):
        self.archive.mkdir(parents=True)
        name = "figure_v2.9999.webp"
        (self.archive / name).write_bytes(b"retained")
        (self.out / name).write_bytes(b"newer")
        self.http.return_value = generated()
        result = self.cli(*self.generate)
        self.assertEqual(result["version"], "v3.0001")
        self.assertEqual((self.archive / name).read_bytes(), b"retained")
        self.assertEqual(Path(result["archived_files"][0]).read_bytes(), b"newer")

    def test_failed_response_preserves_prior_output(self):
        self.out.mkdir()
        old = self.out / "figure_v1.0001.png"
        old.write_bytes(PNG)
        for data in ([], [{}], [{"b64_json": "!!!"}], [{"url": "file:///invalid"}]):
            self.http.return_value = reply({"data": data})
            self.cli(*self.generate, ok=False)
            self.assertEqual(old.read_bytes(), PNG)
            self.assertFalse(self.archive.exists())

    def test_offline_png_fallback(self):
        os.environ.clear()
        with patch.object(fig, "Image", None), patch.object(fig, "configuration") as config:
            info = self.cli("inspect", self.source)["inspect"]
            self.assertFalse(info["pillow_available"])
            self.assertEqual((info["width"], info["height"]), (40, 30))
            self.assertEqual(info["aspect_ratio"], 1.333)
            self.assertIsNone(info["white_bg_ratio"])
            self.assertIsNone(info["edge_touch_risk"])
            config.assert_not_called()
            self.http.assert_not_called()

    @unittest.skipIf(fig.Image is None, "Pillow unavailable")
    def test_white_and_nonwhite(self):
        os.environ.clear()
        self.source.write_bytes(png(1024, 1024, b"\xf5\xf5\xf5"))
        info = self.cli("inspect", self.source)["inspect"]
        self.assertEqual(info["white_bg_ratio"], 1)
        self.assertEqual(info["warnings"], [])
        self.assertEqual(info["mode"], "RGB")
        self.assertEqual(info["format"], "PNG")
        self.assertEqual(info["file_size_bytes"], self.source.stat().st_size)
        self.source.write_bytes(png(color=b"\xff\xf4\xff"))
        info = self.cli("inspect", self.source)["inspect"]
        self.assertEqual(info["white_bg_ratio"], 0)
        self.assertTrue(any("background" in w for w in info["warnings"]))
        self.assertTrue(any("resolution" in w for w in info["warnings"]))
        self.http.assert_not_called()

    @unittest.skipIf(fig.Image is None, "Pillow unavailable")
    def test_four_pixel_edges_strict_threshold(self):
        image = fig.Image.new("RGB", (100, 100), "white")
        image.paste("black", (10, 3, 19, 4))   # 9/400 > 2%
        image.paste("black", (10, 96, 18, 97))  # 8/400 == 2%
        image.paste("black", (4, 10, 5, 80))    # outside left strip
        image.paste("black", (96, 10, 100, 20))
        image.save(self.source)
        info = self.cli("inspect", self.source)["inspect"]
        risk = info["edge_touch_risk"]
        self.assertTrue(risk["top"] and risk["right"])
        self.assertFalse(risk["left"] or risk["bottom"])
        self.assertEqual(risk["nonwhite_ratios"],
                         dict(top=0.0225, bottom=0.02, left=0, right=0.1))
        self.assertTrue(any("top" in w for w in info["warnings"]))
        self.http.assert_not_called()

    def test_request_headers_avoid_default_urllib_ua(self):
        self.http.side_effect = [
            reply({"data": [{"url": "https://cdn.example/out.png"}]}),
            io.BytesIO(PNG),
        ]
        res = self.cli("generate", "--prompt", "test", "--out-dir", self.out)
        self.assertTrue(res["ok"])
        api_req, dl_req = [c.args[0] for c in self.http.call_args_list]
        self.assertEqual(api_req.get_header("User-agent"), "suhan-cvpr-fig/1.0")
        self.assertEqual(api_req.get_header("Accept"), "application/json")
        self.assertEqual(dl_req.get_header("User-agent"), "suhan-cvpr-fig/1.0")
        self.assertEqual(dl_req.get_header("Accept"), "*/*")

    def test_paid_post_not_retried_on_incomplete_read_or_network_error(self):
        for exc in (http.client.IncompleteRead(b"partial"), URLError("reset")):
            with self.subTest(exc=type(exc).__name__):
                self.http.reset_mock()
                self.sleep.reset_mock()
                self.http.side_effect = exc
                res = self.cli(*self.generate, "--retries", "2", ok=False)
                self.assertIn("not auto-retried", res["error"])
                self.assertEqual(self.http.call_count, 1)
                self.sleep.assert_not_called()

    def test_academic_terms_and_paths_not_false_redacted(self):
        prompt = "Mask-Conditioning and Task-Attention with SK-Conv and sk-12345678_real"
        self.http.return_value = generated()
        res = self.cli("generate", "--prompt", prompt, "--out-dir", self.out,
                       "--name", "mask-attention")
        self.assertTrue(res["image_path"].endswith("mask-attention_v1.0001.png"))
        self.assertTrue(Path(res["image_path"]).exists())
        saved_prompt = Path(res["prompt_path"]).read_text()
        self.assertIn("Mask-Conditioning", saved_prompt)
        self.assertIn("Task-Attention", saved_prompt)
        self.assertIn("SK-Conv", saved_prompt)
        self.assertNotIn("sk-12345678_real", saved_prompt)
        self.assertIn("[REDACTED]", saved_prompt)

    def test_offline_png_rejects_truncated_and_corrupt_crc(self):
        os.environ.clear()
        self.out.mkdir(exist_ok=True)
        existing = self.out / "figure_v1.0001.png"
        existing.write_bytes(PNG)
        truncated = PNG[:33]
        corrupted = bytearray(PNG)
        corrupted[-20] ^= 0xFF
        with patch.object(fig, "Image", None):
            for bad in (truncated, bytes(corrupted)):
                self.source.write_bytes(bad)
                self.cli("inspect", self.source, ok=False)
                self.http.return_value = generated(data=bad)
                self.cli(*self.generate, ok=False)
                self.assertEqual(existing.read_bytes(), PNG)
                self.assertFalse(self.archive.exists())

    @unittest.skipIf(fig.Image is None, "Pillow unavailable")
    def test_transparent_png_composited_on_white_regardless_of_hidden_rgb(self):
        os.environ.clear()
        for color in ((255, 255, 255, 0), (0, 0, 0, 0)):
            with self.subTest(color=color):
                img = fig.Image.new("RGBA", (1024, 1024), color)
                img.save(self.source)
                info = self.cli("inspect", self.source)["inspect"]
                self.assertEqual(info["white_bg_ratio"], 1.0)
                risk = info["edge_touch_risk"]
                self.assertFalse(any(risk[s] for s in ("top", "bottom", "left", "right")))

    def test_edit_records_ordered_input_provenance_in_metadata(self):
        other = self.root / "ref2.png"
        mask = self.root / "mask.png"
        markup = self.root / "markup.png"
        other_bytes = png(12, 13)
        mask_bytes = png(14, 15)
        markup_bytes = png(16, 17)
        other.write_bytes(other_bytes)
        mask.write_bytes(mask_bytes)
        markup.write_bytes(markup_bytes)
        self.http.return_value = generated()
        res = self.cli(*self.edit, "--image", other, "--mask", mask, "--markup", markup)
        meta = json.loads(Path(res["meta_path"]).read_text())
        inputs = meta["inputs"]
        self.assertEqual([i["path"] for i in inputs["images"]],
                         [str(self.source.resolve()), str(other.resolve())])
        self.assertEqual([i["sha256"] for i in inputs["images"]],
                         [hashlib.sha256(PNG).hexdigest(),
                          hashlib.sha256(other_bytes).hexdigest()])
        self.assertEqual(inputs["mask"]["sha256"], hashlib.sha256(mask_bytes).hexdigest())
        self.assertEqual(inputs["markup"]["sha256"], hashlib.sha256(markup_bytes).hexdigest())

    def test_paid_post_not_retried_on_http_504(self):
        self.http.side_effect = [failure(504), generated()]
        res = self.cli(*self.generate, "--retries", "2", ok=False)
        self.assertIn("504", res["error"])
        self.assertIn("not auto-retried", res["error"])
        self.assertEqual(self.http.call_count, 1)
        self.sleep.assert_not_called()

    def test_offline_png_rejects_truncated_idat_zlib_and_bad_chunks(self):
        def chunk(name, payload):
            return (struct.pack(">I", len(payload)) + name + payload
                    + struct.pack(">I", zlib.crc32(name + payload) & 0xFFFFFFFF))

        ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", 40, 30, 8, 2, 0, 0, 0))
        truncated_zlib_png = b"\x89PNG\r\n\x1a\n" + ihdr + chunk(b"IDAT", b"\x78\x9c") + chunk(b"IEND", b"")
        dup_ihdr_png = b"\x89PNG\r\n\x1a\n" + ihdr + ihdr + chunk(b"IDAT", zlib.compress(b"\0" * 10)) + chunk(b"IEND", b"")
        nonempty_iend_png = b"\x89PNG\r\n\x1a\n" + ihdr + chunk(b"IDAT", zlib.compress(b"\0" * 10)) + chunk(b"IEND", b"x")
        os.environ.clear()
        with patch.object(fig, "Image", None):
            for bad in (truncated_zlib_png, dup_ihdr_png, nonempty_iend_png):
                self.source.write_bytes(bad)
                self.cli("inspect", self.source, ok=False)

    def test_structured_paths_preserve_sk_conv2d_slug_and_edit_provenance(self):
        self.http.side_effect = [generated(), generated()]
        first = self.cli("generate", "--prompt", "SK-Conv2d diagram", "--out-dir", self.out,
                         "--name", "sk-conv2d")
        self.assertTrue(first["image_path"].endswith("sk-conv2d_v1.0001.png"))
        self.assertTrue(Path(first["image_path"]).exists())
        second = self.cli("edit", "--image", first["image_path"], "--prompt", "refine",
                          "--out-dir", self.out, "--name", "sk-conv2d")
        self.assertTrue(second["image_path"].endswith("sk-conv2d_v1.0002.png"))
        self.assertTrue(Path(second["image_path"]).exists())
        self.assertTrue(any(p.endswith("sk-conv2d_v1.0001.png") for p in second["archived_files"]))
        meta = json.loads(Path(second["meta_path"]).read_text())
        self.assertTrue(meta["inputs"]["images"][0]["path"].endswith("sk-conv2d_v1.0001.png"))


if __name__ == "__main__":
    unittest.main()
