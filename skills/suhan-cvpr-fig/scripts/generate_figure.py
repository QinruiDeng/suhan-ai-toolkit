#!/usr/bin/env python3
from __future__ import annotations

import argparse
import base64
import hashlib
import http.client
import io
import json
import mimetypes
import os
from pathlib import Path
import re
import struct
import sys
import time
import urllib.error
import urllib.request
import uuid
import zlib

try:
    from PIL import Image, ImageChops
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "https://spacetimeai.cc/v1"
MODELS = {
    "sunburst": "gpt-image-2.5-sunburst",
    "flare": "gpt-image-2.5-flare",
    "image2": "gpt-image-2",
}
KEY = "SPACETIMEAI_API_KEY"
QUALITIES = ("high", "xhigh", "max", "medium", "low", "auto")
SECRETS = re.compile(
    r"(?i:\bBearer\s+[^\s,;\"'<>]+)|(?<![A-Za-z0-9_-])sk-(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{8,}"
)


PATH_KEYS = frozenset({"image_path", "meta_path", "prompt_path", "archived_files", "path"})


def redact(value, key, *, path_mode=False):
    """Clean strings before serialization, preserving structured path fields from regex false positives."""
    if isinstance(value, str):
        value = value.replace(key, "[REDACTED]") if key else value
        return value if path_mode else SECRETS.sub("[REDACTED]", value)
    if isinstance(value, dict):
        return {
            redact(k, key): redact(v, key, path_mode=(k in PATH_KEYS))
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [redact(v, key, path_mode=path_mode) for v in value]
    return value


def configuration():
    env = dict(os.environ)
    try:
        lines = (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return env
    for line in lines:
        name, sep, value = line.strip().partition("=")
        name = name.strip().removeprefix("export ").strip()
        if not sep or not name.startswith("SPACETIMEAI_") or name in env:
            continue
        value = value.strip()
        if value.startswith(("'", '"')):
            quote = value[0]
            end = value.find(quote, 1)
            if end < 0:
                raise ValueError("Unclosed quote in .env")
            value = value[1:end]
        else:
            value = re.split(r"(?:^|\s)#", value, maxsplit=1)[0].strip()
        env[name] = value
    return env


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse diagnostics can echo arbitrary command-line values.
        raise ValueError("Invalid arguments. See --help for accepted options.")


def parser():
    root = Parser(description="Generate, edit and inspect versioned figures.",
                  allow_abbrev=False)
    commands = root.add_subparsers(dest="mode", required=True)
    for mode, description in (
        ("check", "Check model availability"),
        ("generate", "Generate a new image"),
        ("edit", "Edit one or more input images"),
        ("inspect", "Inspect a local image offline"),
    ):
        cmd = commands.add_parser(mode, help=description, description=description,
                                  allow_abbrev=False)
        cmd.add_argument("--json", action="store_true", help="Print compact JSON")
        if mode == "inspect":
            cmd.add_argument("image_path", type=Path)
            continue
        cmd.add_argument("--model", help="sunburst, flare, image2 or model ID")
        cmd.add_argument("--timeout", type=int, default=30 if mode == "check" else 180,
                         help="Request timeout in seconds (default %(default)s)")
        if mode == "check":
            continue
        prompt = cmd.add_mutually_exclusive_group(required=True)
        prompt.add_argument("--prompt")
        prompt.add_argument("--prompt-file", type=Path)
        cmd.add_argument("--out-dir", required=True, type=Path)
        cmd.add_argument("--name", default="figure")
        cmd.add_argument("--size", default="2048x1024" if mode == "generate" else None)
        cmd.add_argument("--quality", choices=QUALITIES,
                         default="high" if mode == "generate" else None)
        cmd.add_argument("--retries", type=int, default=2)
        if mode == "generate":
            cmd.add_argument("--background", choices=("opaque", "transparent", "auto"))
            cmd.add_argument("--output-format", choices=("png", "jpeg", "webp"))
        else:
            cmd.add_argument("--image", action="append", type=Path, required=True)
            cmd.add_argument("--mask", type=Path)
            cmd.add_argument("--markup", type=Path)
    return root


def file_fingerprint(path, raw):
    return {
        "path": str(path.resolve()),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "size_bytes": len(raw),
    }


def multipart(fields, args):
    boundary = uuid.uuid4().hex
    parts = []
    provenance = {"images": [], "mask": None, "markup": None}

    def add(name, data, path=None):
        header = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"'
        if path is not None:
            filename = re.sub(r'["\\\r\n]', "_", path.name)
            mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
            header += f'; filename="{filename}"\r\nContent-Type: {mime}'
        parts.extend([(header + "\r\n\r\n").encode(), data, b"\r\n"])

    for name, value in fields.items():
        add(name, value.encode())
    for path in args.image:
        raw = path.read_bytes()
        provenance["images"].append(file_fingerprint(path, raw))
        add("image" if len(args.image) == 1 else "image[]", raw, path)
    for name in ("mask", "markup"):
        path = getattr(args, name)
        if path:
            raw = path.read_bytes()
            provenance[name] = file_fingerprint(path, raw)
            add(name, raw, path)
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}", provenance


def request(url, args, key=None, body=None, content_type=None):
    if not url.lower().startswith(("https://", "http://")):
        raise ValueError("Expected an HTTP(S) URL")
    req = urllib.request.Request(url, data=body)
    req.add_header("User-Agent", "suhan-cvpr-fig/1.0")
    req.add_header("Accept", "application/json" if key else "*/*")
    if key:
        # Do not forward the credential on redirects or image downloads.
        req.add_unredirected_header("Authorization", f"Bearer {key}")
    if content_type:
        req.add_header("Content-Type", content_type)
    retries = getattr(args, "retries", 2)
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=args.timeout) as response:
                return response.read()
        except urllib.error.HTTPError as exc:
            with exc:
                detail = exc.read(4096).decode("utf-8", "replace")
            retryable = (
                exc.code in (429, 500, 502, 503)
                if body is not None
                else (exc.code == 429 or 500 <= exc.code < 600)
            )
            if attempt == retries or not retryable:
                try:
                    error = json.loads(detail).get("error")
                    if isinstance(error, dict):
                        detail = error.get("message") or detail
                    elif isinstance(error, str):
                        detail = error
                except (ValueError, AttributeError):
                    pass
                note = " (not auto-retried on paid POST)" if (body is not None and exc.code == 504) else ""
                raise RuntimeError(f"HTTP {exc.code} {exc.reason}{note}: {detail}") from None
        except (OSError, http.client.IncompleteRead) as exc:
            if body is not None:
                raise RuntimeError(
                    f"Network error during paid POST (not auto-retried to avoid duplicate billing): {exc}"
                ) from None
            if attempt == retries:
                raise RuntimeError(f"Network error: {exc}") from None
        time.sleep(2 ** (attempt + 1))


def _validate_png_chunks(data):
    if len(data) < 33 or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Pillow is required to inspect non-PNG images")
    pos = 8
    width = height = 0
    seen_ihdr = False
    seen_iend = False
    idat_parts = []
    while pos < len(data):
        if pos + 12 > len(data):
            raise ValueError("Truncated PNG chunk header")
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        chunk_type = data[pos + 4:pos + 8]
        data_start = pos + 8
        data_end = data_start + length
        crc_end = data_end + 4
        if crc_end > len(data):
            raise ValueError(f"Truncated PNG chunk: {chunk_type!r}")
        expected_crc = struct.unpack(">I", data[data_end:crc_end])[0]
        actual_crc = zlib.crc32(data[pos + 4:data_end]) & 0xFFFFFFFF
        if actual_crc != expected_crc:
            raise ValueError(f"Corrupted PNG CRC in {chunk_type!r}")
        if not seen_ihdr:
            if chunk_type != b"IHDR" or length != 13:
                raise ValueError("Invalid PNG: missing IHDR")
            width, height = struct.unpack(">II", data[data_start:data_start + 8])
            if not width or not height:
                raise ValueError("Invalid PNG dimensions")
            seen_ihdr = True
        elif chunk_type == b"IHDR":
            raise ValueError("Invalid PNG: duplicate IHDR")
        elif chunk_type == b"IDAT":
            if length > 0:
                idat_parts.append(data[data_start:data_end])
        elif chunk_type == b"IEND":
            if length != 0:
                raise ValueError("Invalid PNG: non-empty IEND")
            seen_iend = True
            pos = crc_end
            break
        pos = crc_end
    if not (seen_ihdr and idat_parts and seen_iend):
        raise ValueError("Incomplete PNG image (missing IDAT or IEND)")
    try:
        decompressor = zlib.decompressobj()
        raw_scanlines = decompressor.decompress(b"".join(idat_parts)) + decompressor.flush()
    except zlib.error as exc:
        raise ValueError(f"Corrupted PNG IDAT stream: {exc}") from None
    if not decompressor.eof or not raw_scanlines:
        raise ValueError("Truncated PNG IDAT zlib stream")
    return width, height


def inspect_image(data):
    info = dict(pillow_available=Image is not None, file_size_bytes=len(data),
                mode=None, white_bg_ratio=None, edge_touch_risk=None, warnings=[])
    warnings = info["warnings"]
    if Image is None:
        width, height = _validate_png_chunks(data)
        info["format"] = "PNG"
        warnings.append("Pillow unavailable: pixel checks skipped")
    else:
        with Image.open(io.BytesIO(data)) as image:
            width, height = image.size
            info.update(format=image.format, mode=image.mode)
            if image.mode in ("RGBA", "LA") or (
                image.mode == "P" and "transparency" in image.info
            ):
                rgba = image.convert("RGBA")
                canvas = Image.new("RGBA", image.size, (255, 255, 255, 255))
                rgb = Image.alpha_composite(canvas, rgba).convert("RGB")
            else:
                rgb = image.convert("RGB")
            r, g, b = rgb.split()
            # min(R,G,B) >= 245 iff all three channels meet the threshold.
            minimum = ImageChops.darker(ImageChops.darker(r, g), b)
        white = sum(minimum.histogram()[245:]) / (width * height)
        info["white_bg_ratio"] = white
        if white < 0.35:
            warnings.append("Low white background ratio (<0.35)")
        dx, dy = min(width, 4), min(height, 4)
        boxes = {
            "top": (0, 0, width, dy), "bottom": (0, height - dy, width, height),
            "left": (0, 0, dx, height), "right": (width - dx, 0, width, height),
        }
        ratios = {}
        risk = {}
        for side, box in boxes.items():
            edge = minimum.crop(box)
            ratios[side] = sum(edge.histogram()[:245]) / (edge.width * edge.height)
            risk[side] = ratios[side] > 0.02
            if risk[side]:
                warnings.append(f"Edge touch: possible cropping at {side}")
        risk["nonwhite_ratios"] = ratios
        info["edge_touch_risk"] = risk
    info.update(width=width, height=height, aspect_ratio=round(width / height, 3))
    if min(width, height) < 1024:
        warnings.append("Low resolution (short side <1024 px)")
    return info


def next_version(directory, archive, slug):
    pattern = re.compile(rf"{re.escape(slug)}_v(\d+)\.(\d{{4}})\.(.*)")
    latest = (1, 0)
    old = []
    for folder in (directory, archive):
        if not folder.exists():
            continue
        for path in folder.iterdir():
            match = pattern.fullmatch(path.name)
            if not match or not path.is_file():
                continue
            latest = max(latest, (int(match[1]), int(match[2])))
            if folder == directory and match[3].lower() in (
                "png", "jpg", "jpeg", "webp", "meta.json", "prompt.txt"
            ):
                old.append(path)
    major, minor = latest
    if minor == 9999:
        major, minor = major + 1, 0
    return f"v{major}.{minor + 1:04d}", sorted(old)


def archive_file(path, archive):
    # Reserve the destination without overwriting a previous archived copy.
    target = archive / path.name
    index = 0
    while True:
        try:
            os.link(path, target, follow_symlinks=False)
            break
        except FileExistsError:
            index += 1
            target = archive / f"{path.name}.{index}"
    path.unlink()  # The same file is now linked in the archive.
    return str(target)


def save(args, result, data, prompt, fields, response, item, key, provenance=None):
    info = inspect_image(data)
    directory = args.out_dir.resolve()
    directory.mkdir(parents=True, exist_ok=True)
    archive = directory / "tmp" / "fig-iterations"
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", args.name) or "figure"
    version, old = next_version(directory, archive, slug)
    stem = f"{slug}_{version}"
    image = directory / f"{stem}.{(info.get('format') or 'png').lower()}"
    meta = directory / f"{stem}.meta.json"
    prompt_path = directory / f"{stem}.prompt.txt"
    metadata = dict(fields, version=version, mode=args.mode, inspect=info,
                    image_path=str(image), prompt_path=str(prompt_path))
    if provenance is not None:
        metadata["inputs"] = provenance
    for name in ("usage", "revised_prompt"):
        if name in item or name in response:
            metadata[name] = item.get(name, response.get(name))
    serialized = json.dumps(redact(metadata, key), ensure_ascii=False, indent=2)
    with image.open("xb") as handle:
        handle.write(data)
    with prompt_path.open("x", encoding="utf-8") as handle:
        handle.write(redact(prompt, key))
    with meta.open("x", encoding="utf-8") as handle:
        handle.write(serialized + "\n")
    result.update(version=version, image_path=str(image), meta_path=str(meta),
                  prompt_path=str(prompt_path), inspect=info)
    if old:
        archive.mkdir(parents=True, exist_ok=True)
        for path in old:
            result["archived_files"].append(archive_file(path, archive))


def run_api(args, result, env, key):
    model = args.model or env.get("SPACETIMEAI_DEFAULT_MODEL") or "sunburst"
    result["model"] = MODELS.get(model, model)
    if not key:
        raise ValueError(f"Missing {KEY}")
    base = (env.get("SPACETIMEAI_BASE_URL") or BASE_URL).rstrip("/")
    if args.timeout <= 0 or getattr(args, "retries", 0) < 0:
        raise ValueError("Timeout must be positive and retries non-negative")
    if args.mode == "check":
        response = json.loads(request(base + "/models", args, key))
        ids = [entry["id"] for entry in response["data"]]
        result["models_found"] = [name for name in ids if name.startswith("gpt-image-2.5-")]
        if result["model"] not in ids:
            raise ValueError(f"Model not listed: {result['model']}")
        return

    prompt = args.prompt if args.prompt is not None else args.prompt_file.read_text("utf-8")
    if not prompt.strip():
        raise ValueError("Empty prompt")
    fields = dict(model=result["model"], prompt=prompt)
    for name in ("size", "quality", "background", "output_format"):
        value = getattr(args, name, None)
        if value is not None:
            fields[name] = value
    provenance = None
    if args.mode == "generate":
        endpoint = "/images/generations"
        body, content_type = json.dumps(fields, ensure_ascii=False).encode(), "application/json"
    else:
        endpoint = "/images/edits"
        body, content_type, provenance = multipart(fields, args)
    response = json.loads(request(base + endpoint, args, key, body, content_type))
    items = response.get("data")
    if not items or not isinstance(items[0], dict):
        raise ValueError("No image in API response")
    item = items[0]
    if item.get("b64_json"):
        data = base64.b64decode(item["b64_json"], validate=True)
    elif item.get("url"):
        data = request(item["url"], args)
    else:
        raise ValueError("Missing b64_json or url in API response")
    save(args, result, data, prompt, fields, response, item, key, provenance=provenance)


def main(argv=None):
    start = time.monotonic()
    argv = sys.argv[1:] if argv is None else argv
    mode = argv[0] if argv and argv[0] in ("generate", "edit", "inspect", "check") else None
    result = dict(ok=False, mode=mode, model=None, version=None, image_path=None,
                  meta_path=None, prompt_path=None, archived_files=[], elapsed_sec=None,
                  inspect=None, models_found=[], error=None)
    key = os.environ.get(KEY, "")
    try:
        args = parser().parse_args(argv)
        if args.mode == "inspect":
            result["image_path"] = str(args.image_path.resolve())
            result["inspect"] = inspect_image(args.image_path.read_bytes())
        else:
            env = configuration()
            key = env.get(KEY, "").strip()
            run_api(args, result, env, key)
        result["ok"] = True
    except Exception as exc:
        result["error"] = str(exc) or type(exc).__name__
    result["elapsed_sec"] = round(time.monotonic() - start, 3)
    print(json.dumps(redact(result, key), ensure_ascii=False,
                     indent=None if "--json" in argv else 2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
