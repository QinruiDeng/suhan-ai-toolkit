#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-dependency writing-handoff compiler, booktabs renderer, auditor, and tmp/ archiver.

Standalone Wave B CLI for suhan-paper-experiment (v1.4). Pure Python 3.9+ stdlib only.
Exit codes: 0 = pass, 1 = gate/audit fail, 2 = invalid input / schema error.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from typing import Any

VALID_SCHEMA_VERSIONS = ("1.0", "1.1", "1.2", "1.3", "1.4")
STAGES = (
    "S0_baseline",
    "S1_sanity",
    "S2_full_ablation",
    "S2_falsify",
    "S3_compat",
    "S4_full_multiseed",
    "S5_ablation_stress",
)
DEFAULT_EXPERIMENT_MODE = "full_train_first"
FULL_TRAINING_REQUIRED_STAGES = frozenset({
    "S2_full_ablation",
    "S3_compat",
    "S4_full_multiseed",
    "S5_ablation_stress",
})
STRICT_CLEAN_STAGES = frozenset({"S4_full_multiseed", "S5_ablation_stress"})
TRIAL_ROLES = (
    "baseline",
    "placebo",
    "candidate",
    "scramble",
    "bypass",
    "ablation",
    "stress",
    "tune",
    "redesign",
)
STATUSES = ("ok", "oom", "nan_diverged", "timeout", "failed", "aborted")
VENUES = (
    "cvpr",
    "iccv",
    "eccv",
    "neurips",
    "iclr",
    "icml",
    "acl",
    "emnlp",
    "ieee",
    "acmmm",
    "tpami",
    "ijcv",
    "jmlr",
    "tro",
    "ral",
    "tip",
    "tnnls",
    "tmm",
    "top_journal",
)
BELOW_CAPTION_VENUES = frozenset({"acl", "emnlp"})
VERSION_RE = re.compile(r"^v([1-9]\d*)\.(\d{4})$")
VERSIONED_FILE_RE = re.compile(r"^(?P<stem>.+?)_(?P<ver>v[1-9]\d*\.\d{4})(?P<ext>\.[^./]+)?$")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")

MACOS_TNR_MISSING_GLYPHS = ("∈", "⊕", "⊙", "∇", "⌊", "⌋", "✓", "ℝ", "∅", "⊥")
GLYPH_SAFE_MAP = {
    "∈": "in",
    "⊕": "(+)",
    "⊙": "(x)",
    "∇": "grad",
    "⌊": "floor(",
    "⌋": ")",
    "✓": "Yes",
    "ℝ": "R",
    "∅": "empty",
    "⊥": "perp",
}

SNAKE_CASE_RE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]{2,})+\b")
FORBIDDEN_TEX_RE = re.compile(r"\\(?:texttt|textsc|resizebox)\b")
TABULAR_SPEC_RE = re.compile(r"\\begin\{tabular\*?\}(?:\{[^}]*\})?(?:\[[^\]]*\])?\{([^}]*)\}")
REPR_TAG_RE = re.compile(r"\(\s*(?:repr\.?|reproduced|local)\s*\)", re.I)
PREPRINT_TAG_RE = re.compile(r"\(\s*(?:preprint|arxiv|paper|orig\.?|reported)\s*\)", re.I)
SUBMODULE_NAME_RE = re.compile(
    r"(?:^|\s)(?:w/o\b|without\b|\+\s*[A-Z][A-Za-z0-9_-]*|ours\s*[-+]\s*[A-Za-z0-9])",
    re.I,
)
BLANK_CELL_TOKENS = frozenset({"", "--", "-", "—", "–", "n/a", "na", "tbd", "todo", "none", "null"})
REQUIRED_FACT_SHEET_SECTIONS = (
    "图类型",
    "精确模块清单",
    "数据流向与拓扑",
    "关键数学符号与张量形状",
    "具象视觉锚点",
)


class InputError(ValueError):
    """Raised on invalid CLI arguments, missing required inputs, or malformed schema (exit 2)."""


def canonical_json_bytes(obj: Any) -> bytes:
    return json.dumps(
        obj,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def dump_json(obj: Any, indent: int | None = 2) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=indent, allow_nan=False)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def is_finite_number(val: Any) -> bool:
    return isinstance(val, (int, float)) and not isinstance(val, bool) and math.isfinite(val)


def load_json_file(path: Path, label: str = "JSON file") -> Any:
    if not path.is_file():
        raise InputError(f"{label} not found: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError(f"Failed to read/parse {label} ({path}): {exc}") from exc


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_", suffix=path.suffix or ".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


def sanitize_tnr_text(text: str) -> str:
    out = text
    for bad, rep in GLYPH_SAFE_MAP.items():
        out = out.replace(bad, rep)
    return out


def sanitize_latex_label(text: str) -> str:
    cleaned = text.replace("?", "").replace("？", "")
    cleaned = re.sub(r"\\(?:texttt|textsc)\{([^}]*)\}", r"\1", cleaned)
    return cleaned


def resolve_artifact_path(hub_dir: Path, raw_path: str, repo_root: Path | None = None) -> Path | None:
    if not isinstance(raw_path, str) or not raw_path.strip():
        return None
    p = Path(raw_path)
    candidates: list[Path] = []
    if p.is_absolute():
        candidates.append(p)
    else:
        candidates.extend([hub_dir.parent / p, hub_dir / p])
        if repo_root is not None:
            candidates.append(repo_root / p)
    for cand in candidates:
        if cand.is_file():
            return cand
    return None


def verify_ledger(hub_dir: Path) -> dict[str, Any]:
    """Standalone Frozen v1.0 Contract hash-chain & provenance verifier."""
    if not hub_dir.is_dir():
        raise InputError(f"Experiment hub directory not found: {hub_dir}")
    ledger_path = hub_dir / "experiment_ledger.jsonl"
    if not ledger_path.is_file():
        raise InputError(f"Ledger file not found: {ledger_path}")

    charter: dict[str, Any] = {}
    charter_path = hub_dir / "experiment_charter.json"
    if charter_path.is_file():
        raw = load_json_file(charter_path, "experiment_charter.json")
        if not isinstance(raw, dict):
            raise InputError("experiment_charter.json must be a JSON object")
        charter = raw

    repo_root_raw = charter.get("repo_root")
    repo_root = Path(repo_root_raw) if isinstance(repo_root_raw, str) and repo_root_raw else None
    charter_manifest = (
        (charter.get("evaluation_protocol") or {}).get("eval_manifest_sha256")
        if isinstance(charter.get("evaluation_protocol"), dict)
        else None
    )

    errors: list[str] = []
    if charter.get("schema_version") is not None and charter["schema_version"] not in VALID_SCHEMA_VERSIONS:
        errors.append(
            f"charter: unsupported schema_version {charter['schema_version']!r} (expected one of {VALID_SCHEMA_VERSIONS})"
        )
    entries: list[dict[str, Any]] = []
    by_id: dict[str, dict[str, Any]] = {}
    prev_hash = "0" * 64
    lines = ledger_path.read_text(encoding="utf-8").splitlines()
    if not any(line.strip() for line in lines):
        errors.append("experiment_ledger.jsonl is empty")
        return {
            "ok": False,
            "errors": errors,
            "entries": entries,
            "by_id": by_id,
            "head_seq": 0,
            "head_sha256": prev_hash,
            "charter": charter,
        }

    seq_expected = 0
    for line_no, raw_line in enumerate(lines, 1):
        if not raw_line.strip():
            continue
        seq_expected += 1
        try:
            entry = json.loads(raw_line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {line_no}: invalid JSON ({exc})")
            continue
        if not isinstance(entry, dict):
            errors.append(f"line {line_no}: ledger entry must be a JSON object")
            continue

        trial_id = entry.get("trial_id")
        if not isinstance(trial_id, str) or not trial_id.strip():
            errors.append(f"line {line_no}: missing/invalid trial_id")
            trial_id = f"<line-{line_no}>"
        elif trial_id in by_id:
            errors.append(f"line {line_no}: duplicate trial_id '{trial_id}'")

        if entry.get("seq") != seq_expected or isinstance(entry.get("seq"), bool):
            errors.append(f"{trial_id}: seq={entry.get('seq')!r} != expected {seq_expected}")
        if entry.get("prev_entry_sha256") != prev_hash:
            errors.append(f"{trial_id}: prev_entry_sha256 chain broken")

        recorded_sha = entry.get("entry_sha256")
        payload_wo = {k: v for k, v in entry.items() if k != "entry_sha256"}
        try:
            computed_sha = sha256_bytes(canonical_json_bytes(payload_wo))
        except ValueError as exc:
            errors.append(f"{trial_id}: non-finite number in canonical JSON ({exc})")
            computed_sha = ""
        if not isinstance(recorded_sha, str) or not HEX64_RE.fullmatch(recorded_sha):
            errors.append(f"{trial_id}: invalid entry_sha256")
        elif computed_sha and recorded_sha != computed_sha:
            errors.append(f"{trial_id}: entry_sha256 tamper detected")
        prev_hash = recorded_sha if isinstance(recorded_sha, str) else ""

        if entry.get("schema_version") is not None and entry["schema_version"] not in VALID_SCHEMA_VERSIONS:
            errors.append(f"{trial_id}: unsupported schema_version {entry['schema_version']!r}")

        stage = entry.get("stage")
        if stage not in STAGES:
            errors.append(f"{trial_id}: invalid stage {stage!r}")
        if entry.get("trial_role") not in TRIAL_ROLES:
            errors.append(f"{trial_id}: invalid trial_role {entry.get('trial_role')!r}")
        if entry.get("status") not in STATUSES:
            errors.append(f"{trial_id}: invalid status {entry.get('status')!r}")

        if "full_training" in entry and entry["full_training"] is not None:
            if not isinstance(entry["full_training"], bool):
                errors.append(f"{trial_id}: full_training must be a boolean")
            elif entry["full_training"] is False and stage in FULL_TRAINING_REQUIRED_STAGES:
                exp_mode = charter.get("experiment_mode") or DEFAULT_EXPERIMENT_MODE
                if exp_mode == "full_train_first" or stage == "S2_full_ablation":
                    errors.append(
                        f"{trial_id}: FULL_TRAINING_REQUIRED: full_training=false is forbidden for {stage} in {exp_mode} mode"
                    )

        git_info = entry.get("git")
        if not isinstance(git_info, dict) or not isinstance(git_info.get("sha"), str):
            errors.append(f"{trial_id}: missing git metadata")
        elif stage in STRICT_CLEAN_STAGES and git_info.get("dirty") is not False:
            errors.append(f"{trial_id}: git.dirty must be false in {stage}")

        manifest_sha = entry.get("eval_manifest_sha256")
        if not isinstance(manifest_sha, str) or not HEX64_RE.fullmatch(manifest_sha):
            errors.append(f"{trial_id}: invalid eval_manifest_sha256")
        elif charter_manifest and manifest_sha != charter_manifest:
            errors.append(f"{trial_id}: eval_manifest_sha256 mismatch with charter")

        log_path_str = entry.get("log_path")
        log_sha = entry.get("log_sha256")
        resolved_log = resolve_artifact_path(hub_dir, log_path_str or "", repo_root)
        if resolved_log is None:
            errors.append(f"{trial_id}: log_path missing ({log_path_str!r})")
        elif not isinstance(log_sha, str) or not HEX64_RE.fullmatch(log_sha):
            errors.append(f"{trial_id}: invalid log_sha256")
        elif sha256_file(resolved_log) != log_sha:
            errors.append(f"{trial_id}: log_sha256 mismatch for {log_path_str}")

        metrics = entry.get("metrics")
        if not isinstance(metrics, dict):
            errors.append(f"{trial_id}: metrics must be a dict")
        else:
            for mk, mv in metrics.items():
                if not is_finite_number(mv):
                    errors.append(f"{trial_id}: metric '{mk}' not finite ({mv!r})")

        entries.append(entry)
        by_id[trial_id] = entry

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "entries": entries,
        "by_id": by_id,
        "head_seq": seq_expected,
        "head_sha256": prev_hash,
        "charter": charter,
    }


def parse_version_tuple(version: str) -> tuple[int, int]:
    m = VERSION_RE.fullmatch(version)
    if not m:
        raise InputError(f"Invalid version '{version}' (expected v1.0001 format)")
    return int(m.group(1)), int(m.group(2))


def next_version(history: list[str], bump: str) -> str:
    if not history:
        return "v1.0001" if bump == "minor" else "v2.0000"
    latest = sorted(history, key=parse_version_tuple)[-1]
    major, minor = parse_version_tuple(latest)
    if bump == "major" or minor >= 9999:
        return f"v{major + 1}.0000"
    return f"v{major}.{minor + 1:04d}"


def load_version_history(hub_dir: Path, tmp_dir: Path | None = None) -> list[str]:
    """Read handoff export version history from versions.json (and archived writing_handoff dirs only)."""
    found: set[str] = set()
    vfile = hub_dir / "versions.json"
    if vfile.is_file():
        data = load_json_file(vfile, "versions.json")
        if isinstance(data, dict):
            for v in data.get("versions") or []:
                if isinstance(v, str) and VERSION_RE.fullmatch(v):
                    found.add(v)
            if isinstance(data.get("latest"), str) and VERSION_RE.fullmatch(data["latest"]):
                found.add(data["latest"])
    # Also check current writing_handoff/experiment_handoff.json if present
    cur_eh = hub_dir / "writing_handoff" / "experiment_handoff.json"
    if cur_eh.is_file():
        try:
            eh_data = json.loads(cur_eh.read_text(encoding="utf-8"))
            hv = eh_data.get("handoff_version") if isinstance(eh_data, dict) else None
            if isinstance(hv, str) and VERSION_RE.fullmatch(hv):
                found.add(hv)
        except Exception:
            pass
    # Never conflate review_verdict_v1.xxxx / compatibility_report_v1.xxxx with handoff export version
    return sorted(found, key=parse_version_tuple)


def default_tmp_dir(hub_dir: Path) -> Path:
    return (hub_dir.parent / "tmp" / "suhan-paper-experiment").resolve()


def _collision_safe_batch_dir(tmp_dir: Path, label: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    base = tmp_dir / f"{label}_{stamp}"
    if not base.exists():
        return base
    idx = 1
    while True:
        cand = tmp_dir / f"{label}_{stamp}_{idx:02d}"
        if not cand.exists():
            return cand
        idx += 1


def _write_sha256sums(batch_dir: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    lines: list[str] = []
    for p in sorted(batch_dir.rglob("*")):
        if p.is_file() and p.name != "SHA256SUMS.txt":
            rel = p.relative_to(batch_dir).as_posix()
            digest = sha256_file(p)
            size = p.stat().st_size
            lines.append(f"{digest}  {rel}")
            records.append({"rel_path": rel, "sha256": digest, "bytes": size})
    if lines:
        atomic_write_text(batch_dir / "SHA256SUMS.txt", "\n".join(lines) + "\n")
    return records


def archive_superseded(
    hub_dir: Path,
    keep_version: str,
    tmp_dir: Path | None = None,
    include_handoff_dir: bool = False,
    per_stem_older_only: bool = False,
) -> dict[str, Any]:
    """Non-destructively move older v1.xxxx artifacts into <workspace>/tmp/suhan-paper-experiment/."""
    parse_version_tuple(keep_version)
    if not hub_dir.is_dir():
        raise InputError(f"Experiment hub directory not found: {hub_dir}")
    target_tmp = (tmp_dir.expanduser().resolve() if tmp_dir else default_tmp_dir(hub_dir))

    candidates: list[tuple[Path, str]] = []
    if per_stem_older_only:
        # Keep the latest active version of every independent stem (e.g. review_verdict, compatibility_report)
        by_stem: dict[tuple[str, str], list[tuple[tuple[int, int], Path, str]]] = {}
        for item in sorted(hub_dir.iterdir()):
            if not item.is_file():
                continue
            m = VERSIONED_FILE_RE.match(item.name)
            if m:
                key = (m.group("stem"), m.group("ext") or "")
                ver = m.group("ver")
                by_stem.setdefault(key, []).append((parse_version_tuple(ver), item, ver))
        for entries_list in by_stem.values():
            if len(entries_list) > 1:
                entries_list.sort()
                for _, src, ver in entries_list[:-1]:
                    candidates.append((src, ver))
    else:
        for item in sorted(hub_dir.iterdir()):
            if not item.is_file():
                continue
            m = VERSIONED_FILE_RE.match(item.name)
            if m and m.group("ver") != keep_version:
                candidates.append((item, m.group("ver")))

    handoff_dir = hub_dir / "writing_handoff"
    archive_handoff = include_handoff_dir and handoff_dir.is_dir() and any(handoff_dir.iterdir())

    if not candidates and not archive_handoff:
        return {
            "schema_version": "1.0",
            "ok": True,
            "keep_version": keep_version,
            "tmp_dir": str(target_tmp),
            "batch_dir": None,
            "archived_files": [],
            "sha256sums_path": None,
        }

    target_tmp.mkdir(parents=True, exist_ok=True)
    batch_dir = _collision_safe_batch_dir(target_tmp, f"superseded-before-{keep_version}")
    batch_dir.mkdir(parents=True, exist_ok=True)

    archived: list[dict[str, Any]] = []
    for src, ver in candidates:
        dst = batch_dir / ver / src.name
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
        archived.append({"from": str(src), "to": str(dst), "version": ver})

    if archive_handoff:
        prev_ver = "previous"
        prev_json = handoff_dir / "experiment_handoff.json"
        if prev_json.is_file():
            try:
                old_obj = json.loads(prev_json.read_text(encoding="utf-8"))
                if isinstance(old_obj, dict) and isinstance(old_obj.get("handoff_version"), str):
                    prev_ver = old_obj["handoff_version"]
            except Exception:
                pass
        dst_handoff = batch_dir / prev_ver / "writing_handoff"
        dst_handoff.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(handoff_dir), str(dst_handoff))
        archived.append({"from": str(handoff_dir), "to": str(dst_handoff), "version": prev_ver})

    checksum_records = _write_sha256sums(batch_dir)
    manifest_entry = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "keep_version": keep_version,
        "batch_dir": str(batch_dir),
        "archived_count": len(checksum_records),
        "sha256sums": str(batch_dir / "SHA256SUMS.txt"),
    }
    manifest_path = target_tmp / "archive_manifest.jsonl"
    with manifest_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(manifest_entry, ensure_ascii=False, allow_nan=False) + "\n")

    return {
        "schema_version": "1.0",
        "ok": True,
        "keep_version": keep_version,
        "tmp_dir": str(target_tmp),
        "batch_dir": str(batch_dir),
        "archived_files": archived,
        "checksum_files": checksum_records,
        "sha256sums_path": str(batch_dir / "SHA256SUMS.txt"),
    }


def _quantize_decimal(val: Any, decimals: int) -> Decimal:
    if not is_finite_number(val):
        raise InputError(f"Non-finite numeric value in table cell: {val!r}")
    q = Decimal(10) ** (-decimals)
    return Decimal(str(val)).quantize(q, rounding=ROUND_HALF_UP)


def _format_cell_decimal(dec: Decimal, decimals: int) -> str:
    return f"{dec:.{decimals}f}"


def _escape_latex_text(text: str) -> str:
    # Preserve explicit math spans $...$ and citations \cite{...} while escaping bare % and &
    parts = re.split(r"(\$[^$]*\$|\\cite\w*\{[^}]*\})", text)
    out: list[str] = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            out.append(part)
        else:
            p = part.replace("&", r"\&").replace("%", r"\%")
            out.append(p)
    return "".join(out)


def _infer_col_role(col: dict[str, Any], c_idx: int) -> str:
    if isinstance(col.get("role"), str):
        return col["role"]
    hdr = str(col.get("header") or col.get("label") or col.get("key") or "").strip().lower()
    cdir = col.get("direction")
    if c_idx == 0 and cdir in (None, "none") and not col.get("metric_name"):
        return "method"
    if hdr == "year" and cdir in (None, "none"):
        return "year"
    if cdir in ("higher", "lower") or col.get("metric_name"):
        return "metric"
    return "text"


def _col_lookup_key(col: dict[str, Any], c_idx: int) -> str:
    return str(col.get("key") or col.get("metric_name") or col.get("header") or col.get("label") or f"col_{c_idx}")


def _extract_row_cell(row: dict[str, Any], c_idx: int, col: dict[str, Any], num_cols: int) -> Any:
    cells = row.get("cells")
    if isinstance(cells, dict):
        for candidate_key in (col.get("key"), col.get("metric_name"), col.get("header"), col.get("label")):
            if isinstance(candidate_key, str) and candidate_key in cells:
                return cells[candidate_key]
        return None
    if isinstance(cells, list):
        offset = 1 if (num_cols > 0 and len(cells) == num_cols - 1) else 0
        list_idx = c_idx - offset
        if 0 <= list_idx < len(cells):
            return cells[list_idx]
    return None


def _render_tabular_block(blk: dict[str, Any], errors: list[str], table_id: str) -> str:
    columns = blk.get("columns") if isinstance(blk.get("columns"), list) else []
    rows = blk.get("rows") if isinstance(blk.get("rows"), list) else []
    if not columns:
        raise InputError(f"{table_id}: block missing columns")

    col_specs: list[str] = []
    headers: list[str] = []
    col_roles: list[str] = []
    for c_idx, col in enumerate(columns):
        role = _infer_col_role(col, c_idx)
        col_roles.append(role)
        align = col.get("align")
        if align not in ("l", "c", "r"):
            align = "l" if role == "method" else "c"
        col_specs.append(align)
        lbl = str(col.get("label") or col.get("header") or col.get("key") or col.get("metric_name") or "")
        if role == "metric":
            direction = col.get("direction")
            if direction == "higher" and "↑" not in lbl and r"\uparrow" not in lbl:
                lbl = f"{lbl} ($\\uparrow$)"
            elif direction == "lower" and "↓" not in lbl and r"\downarrow" not in lbl:
                lbl = f"{lbl} ($\\downarrow$)"
        headers.append(_escape_latex_text(sanitize_latex_label(lbl)))

    # Pre-compute per-column rank 1 & rank 2 from raw values (handling ties)
    col_ranks: dict[int, tuple[Decimal | None, Decimal | None]] = {}
    num_cols = len(columns)
    for c_idx, col in enumerate(columns):
        if col_roles[c_idx] != "metric":
            continue
        direction = col.get("direction")
        if direction not in ("higher", "lower"):
            continue
        raw_vals: list[Decimal] = []
        for row in rows:
            if not isinstance(row, dict) or row.get("is_summary_row") or str(row.get("source_type") or "").lower() == "summary_row":
                continue
            cell = _extract_row_cell(row, c_idx, col, num_cols)
            val = cell.get("value") if isinstance(cell, dict) else cell
            if is_finite_number(val):
                raw_vals.append(Decimal(str(val)))
        if len(raw_vals) >= 2:
            ordered = sorted(set(raw_vals), reverse=(direction == "higher"))
            best = ordered[0]
            second = ordered[1] if len(ordered) >= 2 else None
            col_ranks[c_idx] = (best, second)

    lines: list[str] = []
    lines.append(f"\\begin{{tabular}}{{{''.join(col_specs)}}}")
    lines.append(r"\toprule")
    lines.append(" & ".join(headers) + r" \\")
    lines.append(r"\midrule")

    for r_idx, row in enumerate(rows):
        if not isinstance(row, dict):
            continue
        is_ours = bool(row.get("is_ours"))
        is_summary = bool(row.get("is_summary_row")) or str(row.get("source_type") or "").lower() == "summary_row"
        row_cells: list[str] = []
        for c_idx, col in enumerate(columns):
            role = col_roles[c_idx]
            ckey = _col_lookup_key(col, c_idx)
            if role == "method":
                raw_name = row.get("method") or row.get("name") or row.get("label")
                if raw_name is None:
                    raw_name = _extract_row_cell(row, c_idx, col, num_cols) or ""
                mname = _escape_latex_text(sanitize_latex_label(str(raw_name)))
                bib_key = row.get("bib_key")
                if isinstance(bib_key, str) and bib_key.strip() and not is_ours:
                    mname = f"{mname}~\\cite{{{bib_key.strip()}}}"
                if is_ours:
                    mname = f"\\textbf{{{mname}}}"
                row_cells.append(mname)
            elif role == "year":
                yr = row.get("year")
                if yr is None:
                    yr = _extract_row_cell(row, c_idx, col, num_cols)
                row_cells.append("--" if yr is None else str(yr))
            elif role == "toggle":
                raw_t = _extract_row_cell(row, c_idx, col, num_cols)
                if isinstance(raw_t, dict):
                    raw_t = raw_t.get("value")
                if raw_t is True or str(raw_t).strip().lower() in ("true", "yes", "1", "on", "✓", r"\checkmark"):
                    row_cells.append(r"$\checkmark$")
                else:
                    row_cells.append("--")
            elif role == "text":
                raw_v = _extract_row_cell(row, c_idx, col, num_cols)
                if isinstance(raw_v, dict):
                    raw_v = raw_v.get("value")
                if isinstance(raw_v, bool):
                    row_cells.append(r"$\checkmark$" if raw_v else "--")
                else:
                    row_cells.append(_escape_latex_text(sanitize_latex_label(str(raw_v if raw_v is not None else "--"))))
            else:
                decimals = int(col.get("decimals") if col.get("decimals") is not None else 2)
                cell = _extract_row_cell(row, c_idx, col, num_cols)
                val = cell.get("value") if isinstance(cell, dict) else cell
                if val is None:
                    errors.append(f"{table_id}: missing numeric value for row {r_idx}, column '{ckey}'")
                    row_cells.append("0." + "0" * decimals)
                    continue
                if not is_finite_number(val):
                    if isinstance(val, str):
                        row_cells.append(_escape_latex_text(sanitize_latex_label(val)))
                    else:
                        errors.append(f"{table_id}: non-finite value {val!r} at row {r_idx}, column '{ckey}'")
                    continue
                raw_dec = Decimal(str(val))
                q_dec = _quantize_decimal(val, decimals)
                fmt = _format_cell_decimal(q_dec, decimals)
                rank_pair = col_ranks.get(c_idx)
                if rank_pair and not is_summary:
                    best, second = rank_pair
                    if best is not None and raw_dec == best:
                        fmt = f"\\textbf{{{fmt}}}"
                    elif second is not None and raw_dec == second:
                        fmt = f"\\underline{{{fmt}}}"
                row_cells.append(fmt)
        lines.append(" & ".join(row_cells) + r" \\")
    lines.append(r"\bottomrule")
    lines.append(r"\end{tabular}")
    return "\n".join(lines)


def _check_tex_snippet_hygiene(tex: str, filename: str) -> list[str]:
    errs: list[str] = []
    if "?" in tex or "？" in tex:
        errs.append(f"{filename}: contains forbidden question mark (? / ？)")
    if FORBIDDEN_TEX_RE.search(tex):
        errs.append(f"{filename}: contains forbidden \\texttt / \\textsc / \\resizebox")
    for m in TABULAR_SPEC_RE.finditer(tex):
        if "|" in m.group(1):
            errs.append(f"{filename}: tabular column spec '{m.group(1)}' contains forbidden vertical rule '|'")
    # Check visible prose/headers for snake_case outside TeX commands
    stripped = re.sub(r"\\(?:label|ref|eqref|cite\w*|begin|end|includegraphics)\{[^}]*\}", "", tex)
    stripped = re.sub(r"\$[^$]*\$", "", stripped)
    stripped = re.sub(r"\\[A-Za-z]+\*?", "", stripped)
    hit = SNAKE_CASE_RE.search(stripped)
    if hit:
        errs.append(f"{filename}: contains forbidden snake_case identifier '{hit.group(0)}'")
    return errs


def render_tables(tables_payload: dict[str, Any], venue: str, out_dir: Path) -> dict[str, Any]:
    """Render verified pure-booktabs LaTeX table snippets adhering to venue & writing v3.4 rules."""
    if venue not in VENUES:
        raise InputError(f"Unsupported venue '{venue}' (expected one of {VENUES})")
    if not isinstance(tables_payload, dict) or not isinstance(tables_payload.get("tables"), list):
        raise InputError("table_blueprints JSON must be an object with a 'tables' list")

    out_dir.mkdir(parents=True, exist_ok=True)
    caption_below = venue in BELOW_CAPTION_VENUES
    rendered_files: list[str] = []
    inline_prose_notes: list[dict[str, str]] = []
    errors: list[str] = []

    for idx, tbl in enumerate(tables_payload["tables"]):
        if not isinstance(tbl, dict):
            raise InputError(f"tables[{idx}] must be an object")
        tid = str(tbl.get("table_id") or f"tab:table{idx + 1}")
        kind = str(tbl.get("kind") or tbl.get("table_kind") or tbl.get("table_type") or "other").lower()
        slug = re.sub(r"[^A-Za-z0-9]+", "_", tid.replace("tab:", "")).strip("_") or f"table_{idx + 1}"
        filename = f"tab_{slug}.tex"

        if kind == "efficiency" and bool(tbl.get("inline_in_prose")):
            inline_prose_notes.append({
                "table_id": tid,
                "reason": "Rule 6: <=3 efficiency rows should be reported inline in prose",
                "summary": str(tbl.get("prose_summary") or tbl.get("caption") or ""),
            })
            continue

        caption_text = _escape_latex_text(sanitize_latex_label(str(tbl.get("caption") or tbl.get("title") or tid)))
        caption_block = f"\\caption{{{caption_text}}}\n\\label{{{tid}}}"
        panels = tbl.get("panels") if isinstance(tbl.get("panels"), list) and tbl["panels"] else None
        pblocks = tbl.get("protocol_blocks") if isinstance(tbl.get("protocol_blocks"), list) and tbl["protocol_blocks"] else None

        wide = bool(tbl.get("wide")) or (panels is not None and len(panels) >= 2)
        if not wide and pblocks:
            wide = any(len(b.get("columns") or []) > 5 for b in pblocks if isinstance(b, dict))
        if not wide and panels:
            wide = any(len(p.get("columns") or []) > 5 for p in panels if isinstance(p, dict))
        env = "table*" if wide else "table"

        body_parts: list[str] = []
        if panels is not None and len(panels) >= 2:
            width_frac = f"{min(0.48, round(0.96 / max(1, len(panels)), 2)):.2f}"
            for p_idx, panel in enumerate(panels):
                if not isinstance(panel, dict):
                    continue
                ptitle = _escape_latex_text(sanitize_latex_label(str(panel.get("panel_title") or panel.get("title") or panel.get("panel_id") or f"({chr(97 + p_idx)})")))
                sub_tex = _render_tabular_block(panel, errors, f"{tid}[{ptitle}]")
                body_parts.append(
                    f"\\begin{{minipage}}{{{width_frac}\\linewidth}}\n"
                    f"\\centering\n"
                    f"\\textbf{{{ptitle}}}\\\\[2pt]\n"
                    f"{sub_tex}\n"
                    f"\\end{{minipage}}"
                )
            body_tex = "\n\\hfill\n".join(body_parts)
        elif panels is not None and len(panels) == 1:
            body_tex = _render_tabular_block(panels[0], errors, tid)
        elif pblocks is not None and len(pblocks) > 1:
            first_keys = [_col_lookup_key(c, i) for i, c in enumerate(pblocks[0].get("columns") or []) if isinstance(c, dict)]
            same_cols = all(
                [_col_lookup_key(c, i) for i, c in enumerate(b.get("columns") or []) if isinstance(c, dict)] == first_keys
                for b in pblocks[1:]
                if isinstance(b, dict)
            )
            if same_cols:
                block_snippets = []
                for b_idx, blk in enumerate(pblocks):
                    sub = _render_tabular_block(blk, errors, f"{tid}[{blk.get('protocol_id', b_idx)}]")
                    if b_idx == 0:
                        block_snippets.append(sub.rsplit(r"\bottomrule", 1)[0].rstrip())
                    else:
                        inner = sub.split(r"\midrule", 1)[1]
                        inner = inner.rsplit(r"\bottomrule", 1)[0].strip()
                        block_snippets.append(r"\midrule" + "\n" + inner)
                body_tex = "\n".join(block_snippets) + "\n\\bottomrule\n\\end{tabular}"
            else:
                for b_idx, blk in enumerate(pblocks):
                    ptitle = _escape_latex_text(sanitize_latex_label(str(blk.get("protocol_id") or f"Protocol {b_idx + 1}")))
                    body_parts.append(f"\\textbf{{{ptitle}}}\\\\[2pt]\n" + _render_tabular_block(blk, errors, f"{tid}[{ptitle}]"))
                body_tex = "\n\\vspace{4pt}\n".join(body_parts)
        else:
            blk = pblocks[0] if pblocks else tbl
            body_tex = _render_tabular_block(blk, errors, tid)

        lines = [f"\\begin{{{env}}}[t]", r"\centering", r"\footnotesize"]
        if not caption_below:
            lines.append(caption_block)
        lines.append(body_tex)
        if caption_below:
            lines.append(caption_block)
        lines.append(f"\\end{{{env}}}")
        tex_content = "\n".join(lines) + "\n"

        errors.extend(_check_tex_snippet_hygiene(tex_content, filename))
        dest = out_dir / filename
        atomic_write_text(dest, tex_content)
        rendered_files.append(str(dest))

    return {
        "schema_version": "1.0",
        "ok": len(errors) == 0,
        "venue": venue,
        "caption_position": "below" if caption_below else "above",
        "rendered_files": rendered_files,
        "inline_prose_notes": inline_prose_notes,
        "errors": errors,
    }


def _run_six_table_rules_internal(tables_payload: dict[str, Any]) -> list[str]:
    """Self-contained 6 red-team table rules check used by export() and audit()."""
    errs: list[str] = []
    tables = tables_payload.get("tables") if isinstance(tables_payload, dict) else None
    if not isinstance(tables, list):
        return ["table_blueprints.json missing 'tables' list"]

    for idx, tbl in enumerate(tables):
        if not isinstance(tbl, dict):
            errs.append(f"tables[{idx}] is not an object")
            continue
        tid = str(tbl.get("table_id") or f"table_{idx + 1}")
        kind = str(tbl.get("kind") or tbl.get("table_kind") or tbl.get("table_type") or "other").lower()
        blocks: list[tuple[str, dict[str, Any]]] = []
        if isinstance(tbl.get("panels"), list) and tbl["panels"]:
            for p_idx, p in enumerate(tbl["panels"]):
                if isinstance(p, dict):
                    blocks.append((str(p.get("panel_id") or f"panel_{p_idx + 1}"), p))
        elif isinstance(tbl.get("protocol_blocks"), list) and tbl["protocol_blocks"]:
            for b_idx, b in enumerate(tbl["protocol_blocks"]):
                if isinstance(b, dict):
                    blocks.append((str(b.get("protocol_id") or f"block_{b_idx + 1}"), b))
        else:
            blocks.append(("default", tbl))

        total_rows = 0
        for plabel, blk in blocks:
            cols = blk.get("columns") if isinstance(blk.get("columns"), list) else []
            rows = blk.get("rows") if isinstance(blk.get("rows"), list) else []
            total_rows += len(rows)
            metric_keys = [
                c["key"] for c in cols if isinstance(c, dict) and c.get("role", "metric") == "metric" and isinstance(c.get("key"), str)
            ]

            if kind in ("main_overall", "main_summary", "main_detail"):
                prev_yr: int | None = None
                ext_cnt = 0
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    mname = str(row.get("method") or row.get("name") or row.get("label") or "")
                    if bool(row.get("is_ours")) or mname.strip().lower().startswith("ours") or bool(row.get("is_summary_row")) or str(row.get("source_type") or "").lower() == "summary_row":
                        continue
                    ext_cnt += 1
                    yr = row.get("year")
                    if not isinstance(yr, int) or isinstance(yr, bool):
                        errs.append(f"Rule 1 ({tid}[{plabel}]): '{mname}' missing integer year")
                    else:
                        if prev_yr is not None and yr < prev_yr:
                            errs.append(f"Rule 1 ({tid}[{plabel}]): '{mname}' ({yr}) violates ascending Year order")
                        prev_yr = yr
                if ext_cnt < 6:
                    errs.append(f"Rule 3 ({tid}[{plabel}]): only {ext_cnt} baselines (< 6 required)")

            stems: dict[str, set[str]] = {}
            for row in rows:
                if not isinstance(row, dict):
                    continue
                mname = str(row.get("method") or row.get("name") or "")
                stem = str(row.get("base_method_id") or re.sub(r"\s+", " ", PREPRINT_TAG_RE.sub("", REPR_TAG_RE.sub("", mname))).strip().lower()).lower()
                st = str(row.get("source_type") or "").lower()
                if REPR_TAG_RE.search(mname) or st in ("local_repro", "repro", "reproduced"):
                    stems.setdefault(stem, set()).add("repr")
                if PREPRINT_TAG_RE.search(mname) or st in ("preprint", "arxiv"):
                    stems.setdefault(stem, set()).add("preprint")
            for stem, tags in stems.items():
                if "repr" in tags and "preprint" in tags:
                    errs.append(f"Rule 2 ({tid}[{plabel}]): duplicate (Repr.)+(Preprint) baseline '{stem}'")

            if kind in ("stress_robustness", "stress_ood", "stress", "robustness", "ood", "noise"):
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    mname = str(row.get("method") or row.get("name") or row.get("label") or "")
                    vtype = str(row.get("variant_type") or "").lower()
                    if row.get("is_submodule") is True or row.get("is_intermediate_submodule") is True or vtype in ("ablation", "submodule", "wo", "plus_module") or SUBMODULE_NAME_RE.search(mname):
                        errs.append(f"Rule 4 ({tid}[{plabel}]): stress table contains submodule '{mname}'")

            if kind == "ablation":
                metric_indices = [
                    (c_idx, _col_lookup_key(c, c_idx))
                    for c_idx, c in enumerate(cols)
                    if isinstance(c, dict) and _infer_col_role(c, c_idx) == "metric"
                ]
                for row in rows:
                    if not isinstance(row, dict):
                        continue
                    mname = str(row.get("method") or row.get("name") or row.get("label") or "")
                    cells = row.get("cells")
                    if isinstance(cells, dict):
                        for mk in (metric_keys or list(cells.keys())):
                            cv = cells.get(mk)
                            val = cv.get("value") if isinstance(cv, dict) else cv
                            if val is None or (isinstance(val, str) and val.strip().lower() in BLANK_CELL_TOKENS) or (isinstance(val, (int, float)) and not isinstance(val, bool) and not math.isfinite(val)):
                                errs.append(f"Rule 5 ({tid}[{plabel}]): ablation row '{mname}' metric '{mk}' has blank/'--' cell")
                    elif isinstance(cells, list):
                        offset = 1 if (len(cols) > 0 and len(cells) == len(cols) - 1) else 0
                        for c_idx, mk in metric_indices:
                            li = c_idx - offset
                            val = cells[li] if 0 <= li < len(cells) else None
                            if val is None or (isinstance(val, str) and val.strip().lower() in BLANK_CELL_TOKENS) or (isinstance(val, (int, float)) and not isinstance(val, bool) and not math.isfinite(val)):
                                errs.append(f"Rule 5 ({tid}[{plabel}]): ablation row '{mname}' metric '{mk}' has blank/'--' cell")

            has_mean = bool(tbl.get("has_mean_or_overall_row")) or any(
                re.search(r"\b(?:mean|avg|average|overall)\b", str(c.get("label") or c.get("header") or ""), re.I) for c in cols if isinstance(c, dict)
            )
            has_first = bool(tbl.get("has_first_count_row")) or any(
                re.search(r"\b(?:1st\s*count|first\s*count|win\s*count)\b", str(r.get("method") or r.get("name") or r.get("label") or ""), re.I) for r in rows if isinstance(r, dict)
            )
            if has_mean and has_first:
                errs.append(f"Rule 6 ({tid}[{plabel}]): redundant 1st Count row alongside Mean/Overall")

        if kind == "efficiency" and total_rows <= 3 and not bool(tbl.get("inline_in_prose")):
            errs.append(f"Rule 6 ({tid}): efficiency table has <=3 rows; mark inline_in_prose=true")
    return errs


def _find_latest_pass_verdict(hub_dir: Path, explicit_verdict: Path | None = None) -> tuple[Path | None, dict[str, Any] | None]:
    if explicit_verdict is not None:
        data = load_json_file(explicit_verdict, "review verdict")
        return explicit_verdict, data if isinstance(data, dict) else None
    candidates: list[tuple[tuple[int, int], Path]] = []
    for p in hub_dir.iterdir():
        if not p.is_file():
            continue
        m = VERSIONED_FILE_RE.match(p.name)
        if m and m.group("stem") == "review_verdict" and m.group("ext") == ".json":
            candidates.append((parse_version_tuple(m.group("ver")), p))
    if not candidates:
        fallback = hub_dir / "review_verdict.json"
        if fallback.is_file():
            data = load_json_file(fallback, "review_verdict.json")
            return fallback, data if isinstance(data, dict) else None
        return None, None
    candidates.sort(reverse=True)
    # Prefer the latest post-experiment verdict if both pre_experiment and post_experiment files exist
    first_loaded: tuple[Path, dict[str, Any] | None] | None = None
    for _, cand_path in candidates:
        data = load_json_file(cand_path, cand_path.name)
        obj = data if isinstance(data, dict) else None
        if first_loaded is None:
            first_loaded = (cand_path, obj)
        if obj is not None and obj.get("review_phase") != "pre_experiment":
            return cand_path, obj
    return first_loaded if first_loaded is not None else (None, None)


def _extract_backbones(charter: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return (primary_backbone_dict, normalized_backbones_list) supporting v1.0 backbone and v1.1 backbones[]."""
    raw_list = charter.get("backbones")
    bb_list = [b for b in raw_list if isinstance(b, dict)] if isinstance(raw_list, list) else []
    raw_primary = charter.get("backbone") if isinstance(charter.get("backbone"), dict) else {}
    if bb_list:
        primary = next((b for b in bb_list if b.get("role") == "primary"), bb_list[0])
        merged_primary = dict(primary)
        merged_primary.update({k: v for k, v in raw_primary.items() if v is not None})
        return merged_primary, bb_list
    if raw_primary:
        return raw_primary, [dict(raw_primary, role=raw_primary.get("role", "primary"))]
    return {}, []


def _build_module_registry(charter: dict[str, Any], winner_candidate: dict[str, Any] | None, ok_trials: list[dict[str, Any]]) -> list[dict[str, Any]]:
    allowed_status = {"trainable", "frozen", "parameter_free", "mixed"}

    def _norm_status(val: Any) -> str:
        s = str(val or "trainable").strip().lower()
        if s == "non_parametric":
            return "parameter_free"
        return s if s in allowed_status else "trainable"

    def _clean_academic(text: str, fallback: str) -> str:
        s = sanitize_tnr_text(text).replace("?", "").replace("？", "").strip()
        if SNAKE_CASE_RE.search(s):
            s = re.sub(r"_+", " ", s).title()
        return s or fallback

    if isinstance(charter.get("module_registry"), list) and charter["module_registry"]:
        out = []
        for item in charter["module_registry"]:
            if not isinstance(item, dict):
                continue
            full_name = _clean_academic(str(item.get("full_name") or item.get("name") or "Proposed Module"), "Proposed Module")
            acronym = _clean_academic(str(item.get("acronym") or "PM"), "PM")
            aliases = list(dict.fromkeys(str(a) for a in (item.get("forbidden_aliases") or []) if isinstance(a, str) and a.strip()))
            sfiles = [str(x) for x in (item.get("source_files") or []) if isinstance(x, str) and x.strip()] or ["src/model.py"]
            hook = str(item.get("backbone_hook") or "").strip() or "backbone_output"
            out.append({
                "full_name": full_name,
                "acronym": acronym,
                "forbidden_aliases": aliases,
                "trainable_status": _norm_status(item.get("trainable_status")),
                "source_files": sfiles,
                "backbone_hook": hook,
            })
        return out

    modules: list[dict[str, Any]] = []
    if winner_candidate:
        acronym = _clean_academic(str(winner_candidate.get("module_acronym") or winner_candidate.get("candidate_id") or "Mod"), "Mod")
        full_name = _clean_academic(str(winner_candidate.get("name") or acronym), acronym)
        aliases: list[str] = []
        snake = re.sub(r"[^a-z0-9]+", "_", full_name.lower()).strip("_")
        if "_" in snake:
            aliases.append(snake)
        for extra in winner_candidate.get("forbidden_aliases") or []:
            if isinstance(extra, str) and extra.strip() and extra not in aliases:
                aliases.append(extra.strip())
        sfiles = [str(x) for x in (winner_candidate.get("source_repo_files") or []) if isinstance(x, str) and x.strip()] or ["src/model.py"]
        hook = str(winner_candidate.get("integration_hook") or "").strip() or "backbone_output"
        modules.append({
            "full_name": full_name,
            "acronym": acronym,
            "forbidden_aliases": aliases,
            "trainable_status": _norm_status(winner_candidate.get("trainable_status")),
            "source_files": sfiles,
            "backbone_hook": hook,
        })
    else:
        seen: set[str] = set()
        for t in ok_trials:
            for mod in t.get("active_modules") or []:
                mstr = str(mod)
                if mstr not in seen:
                    seen.add(mstr)
                    modules.append({
                        "full_name": _clean_academic(mstr, "Module"),
                        "acronym": _clean_academic(mstr, "Mod"),
                        "forbidden_aliases": [mstr.lower()] if "_" in mstr else [],
                        "trainable_status": "trainable",
                        "source_files": ["src/model.py"],
                        "backbone_hook": "backbone_output",
                    })
    if not modules:
        modules.append({
            "full_name": "Proposed Module",
            "acronym": "PM",
            "forbidden_aliases": [],
            "trainable_status": "trainable",
            "source_files": ["src/model.py"],
            "backbone_hook": "backbone_output",
        })
    return modules


def _synthesize_default_tables(
    charter: dict[str, Any],
    entries: list[dict[str, Any]],
    candidate_id: str,
    method_name: str,
    venue: str = "cvpr",
) -> dict[str, Any]:
    ms = charter.get("metrics_spec") if isinstance(charter.get("metrics_spec"), dict) else {}
    primary = ms.get("primary") if isinstance(ms.get("primary"), dict) else {}
    pm_name = str(primary.get("name") or "score")
    pm_dir = str(primary.get("direction") or "higher")
    pm_dec = int(primary.get("decimals", 2))
    pm_unit = str(primary.get("unit") or "")
    cap_pos = "below" if venue in BELOW_CAPTION_VENUES else "above"

    proto = charter.get("evaluation_protocol") if isinstance(charter.get("evaluation_protocol"), dict) else {}
    ext_baselines = proto.get("external_sota_baselines") if isinstance(proto.get("external_sota_baselines"), list) else []

    eval_entries = [
        e for e in entries
        if e.get("status") == "ok" and e.get("stage") != "S1_sanity" and e.get("split") != "train"
    ]
    base_trials = [e for e in eval_entries if e.get("trial_role") == "baseline" and pm_name in (e.get("metrics") or {})]
    full_trials = [
        e for e in eval_entries
        if e.get("candidate_id") == candidate_id
        and e.get("trial_role") in ("candidate", "tune", "redesign")
        and pm_name in (e.get("metrics") or {})
    ]
    # Prefer S4/S5 full trials if present so S2/S3 proxy trials don't skew final table mean
    s45_full = [e for e in full_trials if e.get("stage") in ("S4_full_multiseed", "S5_ablation_stress")]
    if s45_full:
        full_trials = s45_full
    ablation_trials = [
        e for e in eval_entries
        if e.get("candidate_id") == candidate_id
        and e.get("trial_role") == "ablation"
        and pm_name in (e.get("metrics") or {})
    ]

    def avg_of(tlist: list[dict[str, Any]]) -> float:
        return sum(float(t["metrics"][pm_name]) for t in tlist) / len(tlist)

    all_rules_ok = {
        "rule1_year_asc_ok": True,
        "rule2_no_dup_repr_preprint_ok": True,
        "rule3_min_6_sota_ok": True,
        "rule4_stress_no_submodules_ok": True,
        "rule5_ablation_zero_dash_ok": True,
        "rule6_no_1st_count_or_tail_mini_ok": True,
        "booktabs_pure_ok": True,
    }

    tables: list[dict[str, Any]] = []
    # Main Table I (writing-handoff.schema.json compliant)
    main_rows: list[dict[str, Any]] = []
    for eb in sorted(
        [b for b in ext_baselines if isinstance(b, dict)],
        key=lambda b: (int(b.get("year", 9999)), str(b.get("name", ""))),
    ):
        val = (eb.get("metrics") or {}).get(pm_name)
        if not is_finite_number(val):
            continue
        yr_val = int(eb.get("year", 2024))
        src_t = str(eb.get("source_type") or "paper_reported")
        if src_t == "local_repro":
            src_t = "local_verified"
        main_rows.append({
            "label": str(eb.get("name") or "Baseline"),
            "year": yr_val,
            "venue": str(eb.get("venue") or "") or None,
            "bib_key": str(eb.get("bib_key") or "") or None,
            "source_type": src_t if src_t in ("local_verified", "paper_reported", "summary_row") else "paper_reported",
            "is_ours": False,
            "is_intermediate_submodule": False,
            "protocol_id": "default",
            "trial_ids": list(eb.get("trial_ids") or []),
            "cells": [str(eb.get("name") or "Baseline"), yr_val, float(val)],
        })
    if full_trials:
        ours_yr = datetime.now(timezone.utc).year
        ours_val = round(avg_of(full_trials), 6)
        main_rows.append({
            "label": method_name,
            "year": ours_yr,
            "venue": None,
            "bib_key": None,
            "source_type": "local_verified",
            "is_ours": True,
            "is_intermediate_submodule": False,
            "protocol_id": "default",
            "trial_ids": [t["trial_id"] for t in full_trials],
            "cells": [method_name, ours_yr, ours_val],
        })

    if main_rows:
        tables.append({
            "table_id": "tab:main_overall",
            "table_kind": "main_summary",
            "caption": f"Main benchmark comparison on {charter.get('project_name') or 'target benchmark'}.",
            "caption_position": cap_pos,
            "inline_in_prose": False,
            "panels": [
                {
                    "panel_id": "(a)",
                    "panel_title": "Main Benchmark",
                    "protocol_id": "default",
                    "columns": [
                        {"header": "Method", "metric_name": None, "direction": "none", "decimals": None, "unit": ""},
                        {"header": "Year", "metric_name": None, "direction": "none", "decimals": None, "unit": ""},
                        {"header": pm_name.upper(), "metric_name": pm_name, "direction": pm_dir, "decimals": pm_dec, "unit": pm_unit},
                    ],
                    "rows": main_rows,
                }
            ],
            "tex_path": "tables/tab_main_overall.tex",
            "redteam_audit": dict(all_rules_ok),
        })

    # Ablation Table (writing-handoff.schema.json compliant)
    abl_rows: list[dict[str, Any]] = []
    if base_trials:
        bval = round(avg_of(base_trials), 6)
        abl_rows.append({
            "label": "Backbone",
            "year": None,
            "venue": None,
            "bib_key": None,
            "source_type": "local_verified",
            "is_ours": False,
            "is_intermediate_submodule": False,
            "protocol_id": "default",
            "trial_ids": [t["trial_id"] for t in base_trials],
            "cells": ["Backbone", bval],
        })
    grouped_abl: dict[tuple[str, ...], list[dict[str, Any]]] = {}
    for t in ablation_trials:
        key = tuple(str(m) for m in (t.get("active_modules") or []))
        grouped_abl.setdefault(key, []).append(t)
    for mods_key, tlist in sorted(grouped_abl.items(), key=lambda kv: (len(kv[0]), kv[0])):
        label = "+ " + " + ".join(mods_key) if mods_key else "Variant"
        aval = round(avg_of(tlist), 6)
        abl_rows.append({
            "label": label,
            "year": None,
            "venue": None,
            "bib_key": None,
            "source_type": "local_verified",
            "is_ours": False,
            "is_intermediate_submodule": True,
            "protocol_id": "default",
            "trial_ids": [t["trial_id"] for t in tlist],
            "cells": [label, aval],
        })
    if full_trials:
        fval = round(avg_of(full_trials), 6)
        flabel = f"{method_name} (Full)"
        abl_rows.append({
            "label": flabel,
            "year": None,
            "venue": None,
            "bib_key": None,
            "source_type": "local_verified",
            "is_ours": True,
            "is_intermediate_submodule": False,
            "protocol_id": "default",
            "trial_ids": [t["trial_id"] for t in full_trials],
            "cells": [flabel, fval],
        })

    if abl_rows:
        tables.append({
            "table_id": "tab:ablation",
            "table_kind": "ablation",
            "caption": f"Component ablation study for {method_name}.",
            "caption_position": cap_pos,
            "inline_in_prose": False,
            "panels": [
                {
                    "panel_id": "(a)",
                    "panel_title": "Ablation",
                    "protocol_id": "default",
                    "columns": [
                        {"header": "Variant", "metric_name": None, "direction": "none", "decimals": None, "unit": ""},
                        {"header": pm_name.upper(), "metric_name": pm_name, "direction": pm_dir, "decimals": pm_dec, "unit": pm_unit},
                    ],
                    "rows": abl_rows,
                }
            ],
            "tex_path": "tables/tab_ablation.tex",
            "redteam_audit": dict(all_rules_ok),
        })

    return {"schema_version": "1.0", "tables": tables}


def _validate_table_provenance(tables_payload: dict[str, Any], by_id: dict[str, dict[str, Any]]) -> list[str]:
    """Ensure zero fabricated numbers across both dict-cell and schema list-cell table formats."""
    errs: list[str] = []
    for idx, tbl in enumerate(tables_payload.get("tables") or []):
        if not isinstance(tbl, dict):
            continue
        tid = str(tbl.get("table_id") or f"table_{idx + 1}")
        blocks: list[dict[str, Any]] = []
        if isinstance(tbl.get("panels"), list) and tbl["panels"]:
            blocks.extend(p for p in tbl["panels"] if isinstance(p, dict))
        elif isinstance(tbl.get("protocol_blocks"), list) and tbl["protocol_blocks"]:
            blocks.extend(b for b in tbl["protocol_blocks"] if isinstance(b, dict))
        else:
            blocks.append(tbl)
        for blk in blocks:
            col_list = blk.get("columns") if isinstance(blk.get("columns"), list) else []
            cols_by_key = {
                _col_lookup_key(c, i): (i, c)
                for i, c in enumerate(col_list)
                if isinstance(c, dict)
            }
            for r_idx, row in enumerate(blk.get("rows") or []):
                if not isinstance(row, dict):
                    continue
                mname = str(row.get("method") or row.get("name") or row.get("label") or f"row_{r_idx}")
                row_source = str(row.get("source_type") or "").lower()
                raw_cells = row.get("cells")

                if isinstance(raw_cells, list):
                    offset = 1 if (len(col_list) > 0 and len(raw_cells) == len(col_list) - 1) else 0
                    row_tids = row.get("trial_ids") if isinstance(row.get("trial_ids"), list) else []
                    bib_key = row.get("bib_key")
                    for c_idx, col in enumerate(col_list):
                        if not isinstance(col, dict) or _infer_col_role(col, c_idx) != "metric":
                            continue
                        ck = str(col.get("metric_name") or col.get("key") or col.get("header") or f"col_{c_idx}")
                        li = c_idx - offset
                        val = raw_cells[li] if 0 <= li < len(raw_cells) else None
                        if val is None:
                            continue
                        if not is_finite_number(val):
                            errs.append(f"{tid}/{mname}/{ck}: non-finite measured value {val!r}")
                            continue
                        if row_source == "paper_reported":
                            if not isinstance(bib_key, str) or not bib_key.strip():
                                errs.append(f"{tid}/{mname}/{ck}: paper_reported value missing bib_key")
                            continue
                        if row_source == "summary_row":
                            continue
                        if not row_tids:
                            errs.append(f"{tid}/{mname}/{ck}: local measured row missing trial_ids provenance")
                            continue
                        ledger_vals: list[float] = []
                        for tr_id in row_tids:
                            if tr_id not in by_id:
                                errs.append(f"{tid}/{mname}/{ck}: cites unknown trial_id '{tr_id}'")
                            else:
                                entry = by_id[tr_id]
                                if entry.get("status") != "ok":
                                    errs.append(f"{tid}/{mname}/{ck}: cites non-ok trial_id '{tr_id}' (status={entry.get('status')})")
                                if ck in (entry.get("metrics") or {}):
                                    ledger_vals.append(float(entry["metrics"][ck]))
                        if ledger_vals:
                            expected_mean = sum(ledger_vals) / len(ledger_vals)
                            if abs(float(val) - expected_mean) > 1e-3:
                                errs.append(
                                    f"{tid}/{mname}/{ck}: value {val} diverges from verified ledger mean {expected_mean:.6f} (tol=0.001)"
                                )
                    continue

                if not isinstance(raw_cells, dict):
                    continue
                for ck, cell in raw_cells.items():
                    cinfo = cols_by_key.get(ck)
                    if cinfo is not None and _infer_col_role(cinfo[1], cinfo[0]) != "metric":
                        continue
                    if not isinstance(cell, dict):
                        if row_source == "paper_reported" and row.get("bib_key"):
                            if not is_finite_number(cell):
                                errs.append(f"{tid}/{mname}/{ck}: non-finite value {cell!r}")
                            continue
                        errs.append(f"{tid}/{mname}/{ck}: unverified raw cell lacks trial_ids provenance")
                        continue
                    state = str(cell.get("evidence_state") or "measured").lower()
                    val = cell.get("value")
                    if state in ("code_only_unrun", "missing"):
                        if val is not None:
                            errs.append(
                                f"{tid}/{mname}/{ck}: unverified promotion blocked (evidence_state='{state}' cannot carry numeric value {val!r})"
                            )
                        continue
                    if not is_finite_number(val):
                        errs.append(f"{tid}/{mname}/{ck}: non-finite measured value {val!r}")
                        continue
                    cell_src = str(cell.get("source_type") or row_source).lower()
                    bib_key = cell.get("bib_key") or row.get("bib_key")
                    tids = cell.get("trial_ids")
                    if cell_src == "paper_reported":
                        if not isinstance(bib_key, str) or not bib_key.strip():
                            errs.append(f"{tid}/{mname}/{ck}: paper_reported value missing bib_key")
                        continue
                    if not isinstance(tids, list) or not tids:
                        errs.append(f"{tid}/{mname}/{ck}: local measured cell missing trial_ids provenance")
                        continue
                    ledger_vals = []
                    for tr_id in tids:
                        if tr_id not in by_id:
                            errs.append(f"{tid}/{mname}/{ck}: cites unknown trial_id '{tr_id}'")
                        else:
                            entry = by_id[tr_id]
                            if entry.get("status") != "ok":
                                errs.append(f"{tid}/{mname}/{ck}: cites non-ok trial_id '{tr_id}' (status={entry.get('status')})")
                            mk = str(cell.get("ledger_metric_key") or ck)
                            if mk in (entry.get("metrics") or {}):
                                ledger_vals.append(float(entry["metrics"][mk]))
                    if ledger_vals:
                        expected_mean = sum(ledger_vals) / len(ledger_vals)
                        tol = float(cell.get("tolerance", 1e-3))
                        if abs(float(val) - expected_mean) > tol:
                            errs.append(
                                f"{tid}/{mname}/{ck}: value {val} diverges from verified ledger mean {expected_mean:.6f} (tol={tol})"
                            )
    return errs


def _build_cvpr_fig_fact_sheet(
    method_name: str,
    charter: dict[str, Any],
    module_registry: list[dict[str, Any]],
    verdict: dict[str, Any],
) -> str:
    backbone, all_backbones = _extract_backbones(charter)
    bb_name = sanitize_tnr_text(str(backbone.get("name") or "Backbone"))
    frozen_flag = "Frozen" if backbone.get("frozen") else "Trainable"

    mod_lines = [f"- `{bb_name}` ({frozen_flag} primary backbone base)"]
    for extra_bb in all_backbones:
        eb_name = sanitize_tnr_text(str(extra_bb.get("name") or ""))
        if eb_name and eb_name != bb_name:
            eb_role = sanitize_tnr_text(str(extra_bb.get("role") or "secondary"))
            mod_lines.append(f"- `{eb_name}` ({eb_role} backbone)")
    symbol_rows = [
        f"| {bb_name} | Input / Backbone Features | x, F_bb | Eq. (1) | Fig. 1 (a) | Method Sec. 3.1 |"
    ]
    for idx, mod in enumerate(module_registry, 1):
        status = "Trainable" if mod.get("trainable_status") == "trainable" else str(mod.get("trainable_status"))
        hook = sanitize_tnr_text(str(mod.get("backbone_hook") or "backbone feature stream"))
        mod_lines.append(f"- `{mod['full_name']} ({mod['acronym']})` [{status}, hook: {hook}]")
        symbol_rows.append(
            f"| {mod['full_name']} ({mod['acronym']}) | F_bb -> F_out ({hook}) | F_out, L_{idx} | Eq. ({idx + 1}) | Fig. 1 (b) | Method Sec. 3.{idx + 1} |"
        )

    raw_doc = "\n".join([
        f"# suhan-cvpr-fig Phase 0 Fact Sheet: {sanitize_tnr_text(method_name)}",
        "",
        "> Auto-compiled from verified experiment handoff. Typography note: Times New Roman only; no top full-banner title; keep <= 1 short equation (<= 25 chars) per card; render vector circles/shapes for math operators instead of macOS TNR missing glyphs.",
        "",
        "## 1. 图类型",
        f"- `overview` (Method framework overview for {sanitize_tnr_text(method_name)}) + `module` (dedicated zoom-in panel per registered module).",
        "",
        "## 2. 精确模块清单",
        *mod_lines,
        "",
        "## 3. 数据流向与拓扑",
        f"- Forward solid path: Input -> {bb_name} -> " + " -> ".join(m["acronym"] for m in module_registry) + " -> Prediction Head.",
        "- Training-only loss/gradient path: dashed arrows from supervision objectives back into trainable modules only.",
        "",
        "## 4. 关键数学符号与张量形状",
        "- Feature tensor `F_bb` in `R^(B x C x H x W)` (or `R^(B x L x D)` per verified PyTorch sanity check); residual/gated fusion outputs `F_out` with matched shape.",
        f"- Verified against Reviewer Committee PASS verdict round {verdict.get('round', 1)}.",
        "",
        "## 5. 具象视觉锚点",
        "- Left panel: concrete domain input thumbnail feeding the backbone representation stack.",
        "- Right panels: compact schematic blocks showing module interaction and painpoint slice recovery comparison.",
        "",
        "## figure_symbol_registry",
        "",
        "| Module | IO Ports and Direction | Symbols | Equation Slot | Figure Panel | Text Section |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
        *symbol_rows,
        "",
    ])
    return sanitize_tnr_text(raw_doc)


def _build_cvpr_fig_fact_sheet_obj(
    method_name: str,
    charter: dict[str, Any],
    module_registry: list[dict[str, Any]],
) -> dict[str, Any]:
    backbone, _ = _extract_backbones(charter)
    bb_name = sanitize_tnr_text(str(backbone.get("name") or "Backbone")).replace("?", "").replace("？", "").strip()
    if SNAKE_CASE_RE.search(bb_name):
        bb_name = re.sub(r"_+", " ", bb_name).title()
    bb_status = "frozen" if backbone.get("frozen") else "trainable"

    fig_modules = [{"name": bb_name, "acronym": bb_name, "trainable_status": bb_status}]
    edges = []
    symbols = [{"symbol": "F_bb", "shape": "B x C x H x W", "eq_slot": "eq:backbone"}]
    registry_rows = [{
        "module_acronym": bb_name,
        "port_in": "Input x",
        "port_out": "Backbone features F_bb",
        "symbol": "F_bb",
        "shape": "B x C x H x W",
        "eq_label": "eq:backbone",
        "fig_panel": "Fig. 1 (a)",
    }]
    prev_node = bb_name
    for idx, mod in enumerate(module_registry, 1):
        fig_modules.append({
            "name": mod["full_name"],
            "acronym": mod["acronym"],
            "trainable_status": mod["trainable_status"],
        })
        edges.append({"src": prev_node, "dst": mod["acronym"], "edge_type": "forward_solid", "label": f"F_{idx}"})
        if mod["trainable_status"] in ("trainable", "mixed"):
            edges.append({"src": "Loss", "dst": mod["acronym"], "edge_type": "grad_loss_dashed", "label": f"L_{idx}"})
        symbols.append({"symbol": f"F_{idx}", "shape": "B x C x H x W", "eq_slot": f"eq:mod{idx}"})
        registry_rows.append({
            "module_acronym": mod["acronym"],
            "port_in": f"F_bb ({mod['backbone_hook']})",
            "port_out": f"F_{idx}",
            "symbol": f"F_{idx}",
            "shape": "B x C x H x W",
            "eq_label": f"eq:mod{idx}",
            "fig_panel": f"Fig. 1 ({chr(97 + idx)})",
        })
        prev_node = mod["acronym"]
    edges.append({"src": prev_node, "dst": "Prediction Head", "edge_type": "forward_solid", "label": "Output"})

    return {
        "markdown_path": "writing_handoff/cvpr_fig_fact_sheet.md",
        "figures": [
            {
                "figure_id": "fig:overview",
                "figure_type": "overview",
                "modules": fig_modules,
                "data_flow_edges": edges,
                "math_symbols_and_shapes": symbols,
                "visual_anchors": [
                    f"Concrete input sample thumbnail entering {bb_name}",
                    f"Module interaction zoom-in and painpoint slice recovery comparison for {method_name}",
                ],
                "no_top_banner_title": True,
                "max_formula_chars_per_card": 25,
                "tnr_safe_glyphs_verified": True,
            }
        ],
        "figure_symbol_registry": registry_rows,
    }


def _collect_painpoint_visualizations(charter: dict[str, Any]) -> list[dict[str, Any]]:
    """Collect deduplicated v1.3 painpoint_visualization_plan[] entries from root and painpoint_targets[]."""
    collected: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    def _add_items(items: Any, default_pp_id: str | None = None) -> None:
        if not isinstance(items, list):
            return
        for item in items:
            if not isinstance(item, dict):
                continue
            vid = str(item.get("viz_id") or "").strip()
            if not vid or vid in seen_ids:
                continue
            seen_ids.add(vid)
            rec = dict(item)
            if default_pp_id and not rec.get("painpoint_id"):
                rec["painpoint_id"] = default_pp_id
            collected.append(rec)

    _add_items(charter.get("painpoint_visualization_plan"))
    for pp in charter.get("painpoint_targets") or []:
        if isinstance(pp, dict):
            _add_items(pp.get("painpoint_visualization_plan"), default_pp_id=pp.get("painpoint_id"))
    return collected


def _infer_viz_gap_category(viz_type: str) -> str:
    low = viz_type.lower()
    if any(k in low for k in ("attention", "saliency", "heatmap", "gate", "feature", "manifold", "tsne", "t-sne", "umap")):
        return "feature_or_attention_viz"
    if any(k in low for k in ("failure", "rescue", "error", "counterfactual")):
        return "failure_case_analysis"
    if any(k in low for k in ("pareto", "latency", "efficiency")):
        return "pareto_efficiency"
    if any(k in low for k in ("ablation",)):
        return "ablation_breakdown"
    return "qualitative_comparison"


def _format_painpoint_viz_blueprints(pp_viz_items: list[dict[str, Any]], font_spec: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for item in pp_viz_items:
        vtype = str(item.get("viz_type") or "qualitative_comparison").strip()
        hooks = item.get("required_logging_hooks")
        out.append({
            "viz_id": str(item["viz_id"]),
            "painpoint_id": item.get("painpoint_id"),
            "viz_type": vtype,
            "viz_perspective": item.get("viz_perspective"),
            "viz_gap_category": _infer_viz_gap_category(vtype),
            "title": sanitize_tnr_text(str(item.get("title") or item["viz_id"])).replace("?", "").replace("？", ""),
            "what_it_shows": sanitize_tnr_text(str(item.get("what_it_shows") or "")).replace("?", "").replace("？", ""),
            "solves_painpoint_proof": sanitize_tnr_text(str(item.get("solves_painpoint_proof") or "")).replace("?", "").replace("？", ""),
            "required_data_logs": item.get("required_data_logs"),
            "required_logging_hooks": list(hooks) if isinstance(hooks, list) else hooks,
            "stage_generated": item.get("stage_generated"),
            "figure_ref": item.get("figure_ref"),
            "font_spec": dict(font_spec),
        })
    return out


def _export_csvs_and_figures(
    csv_dir: Path,
    entries: list[dict[str, Any]],
    tables_payload: dict[str, Any],
    charter: dict[str, Any],
    explicit_figures: dict[str, Any] | None,
) -> tuple[dict[str, Any], list[str]]:
    csv_dir.mkdir(parents=True, exist_ok=True)
    written_csvs: list[str] = []
    ms = charter.get("metrics_spec") if isinstance(charter.get("metrics_spec"), dict) else {}
    primary = ms.get("primary") if isinstance(ms.get("primary"), dict) else {}
    pm_name = str(primary.get("name") or "score")
    pm_dir = str(primary.get("direction") or "higher")
    pm_unit = str(primary.get("unit") or "")

    # 1. Ablation CSV from verified ablation table (dict or list cells)
    abl_csv = csv_dir / "ablation_main.csv"
    abl_rows: list[dict[str, Any]] = []
    abl_trial_ids: list[str] = []
    for tbl in tables_payload.get("tables") or []:
        kind = str(tbl.get("kind") or tbl.get("table_kind") or tbl.get("table_type") or "").lower()
        if isinstance(tbl, dict) and kind == "ablation":
            blocks = tbl.get("panels") or tbl.get("protocol_blocks") or [tbl]
            for blk in blocks:
                if not isinstance(blk, dict):
                    continue
                cols = blk.get("columns") if isinstance(blk.get("columns"), list) else []
                pm_col_idx = None
                for c_idx, c in enumerate(cols):
                    if isinstance(c, dict) and (c.get("metric_name") == pm_name or c.get("key") == pm_name or _infer_col_role(c, c_idx) == "metric"):
                        pm_col_idx = c_idx
                        break
                for r in blk.get("rows") or []:
                    if not isinstance(r, dict):
                        continue
                    vlabel = str(r.get("method") or r.get("name") or r.get("label") or "")
                    cells = r.get("cells")
                    val = None
                    if isinstance(cells, dict):
                        cell = cells.get(pm_name)
                        val = cell.get("value") if isinstance(cell, dict) else cell
                        if isinstance(cell, dict):
                            abl_trial_ids.extend(str(t) for t in (cell.get("trial_ids") or []))
                    elif isinstance(cells, list) and pm_col_idx is not None:
                        offset = 1 if (len(cols) > 0 and len(cells) == len(cols) - 1) else 0
                        li = pm_col_idx - offset
                        val = cells[li] if 0 <= li < len(cells) else None
                        abl_trial_ids.extend(str(t) for t in (r.get("trial_ids") or []))
                    if is_finite_number(val):
                        abl_rows.append({"variant": vlabel, pm_name: float(val)})
    if abl_rows:
        with abl_csv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["variant", pm_name])
            w.writeheader()
            w.writerows(abl_rows)
        written_csvs.append(str(abl_csv))

    # 2. Pareto efficiency CSV from verified non-sanity eval ledger entries with latency & primary metric
    pareto_csv = csv_dir / "pareto_efficiency.csv"
    pareto_rows: list[dict[str, Any]] = []
    pareto_trial_ids: list[str] = []
    eval_seeds: set[int] = set()
    for e in entries:
        if e.get("status") != "ok" or e.get("stage") == "S1_sanity" or e.get("split") == "train":
            continue
        if isinstance(e.get("seed"), int):
            eval_seeds.add(e["seed"])
        hw = e.get("hardware") if isinstance(e.get("hardware"), dict) else {}
        met = e.get("metrics") if isinstance(e.get("metrics"), dict) else {}
        if is_finite_number(hw.get("latency_p50_ms")) and is_finite_number(met.get(pm_name)):
            pareto_trial_ids.append(e["trial_id"])
            pareto_rows.append({
                "trial_id": e["trial_id"],
                "candidate_id": e.get("candidate_id", ""),
                "latency_p50_ms": float(hw["latency_p50_ms"]),
                "peak_vram_gb": float(hw["peak_vram_gb"]) if is_finite_number(hw.get("peak_vram_gb")) else "",
                pm_name: float(met[pm_name]),
            })
    if pareto_rows:
        with pareto_csv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["trial_id", "candidate_id", "latency_p50_ms", "peak_vram_gb", pm_name])
            w.writeheader()
            w.writerows(pareto_rows)
        written_csvs.append(str(pareto_csv))

    # 3. Verified trials summary CSV
    trials_csv = csv_dir / "verified_trials.csv"
    trial_rows = []
    for e in entries:
        met = e.get("metrics") if isinstance(e.get("metrics"), dict) else {}
        hw = e.get("hardware") if isinstance(e.get("hardware"), dict) else {}
        ft_val = e.get("full_training")
        if ft_val is None:
            ft_val = e.get("stage") != "S1_sanity"
        trial_rows.append({
            "trial_id": e.get("trial_id", ""),
            "candidate_id": e.get("candidate_id", ""),
            "stage": e.get("stage", ""),
            "trial_role": e.get("trial_role", ""),
            "full_training": ft_val,
            "split": e.get("split", ""),
            "seed": e.get("seed", ""),
            "status": e.get("status", ""),
            pm_name: met.get(pm_name, ""),
            "peak_vram_gb": hw.get("peak_vram_gb", ""),
            "wall_time_sec": hw.get("wall_time_sec", ""),
        })
    if trial_rows:
        with trials_csv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(trial_rows[0].keys()))
            w.writeheader()
            w.writerows(trial_rows)
        written_csvs.append(str(trials_csv))

    font_spec = {
        "family": "Times New Roman",
        "mathtext_fontset": "stix",
        "pdf_fonttype": 42,
        "zero_cm_fonts": True,
    }
    pp_viz_items = _collect_painpoint_visualizations(charter)
    pp_viz_blueprints = _format_painpoint_viz_blueprints(pp_viz_items, font_spec) if pp_viz_items else []

    if explicit_figures is not None:
        out_explicit = dict(explicit_figures)
        if pp_viz_blueprints and "painpoint_mechanism_visualizations" not in out_explicit:
            out_explicit["painpoint_mechanism_visualizations"] = pp_viz_blueprints
        return out_explicit, written_csvs

    seed_count = max(1, len(eval_seeds))
    y_axis_lbl = f"{pm_name.upper()}" + (f" ({pm_unit})" if pm_unit else "")
    figs: list[dict[str, Any]] = []
    if abl_rows:
        figs.append({
            "figure_id": "fig:ablation",
            "viz_gap_category": "ablation_breakdown",
            "chart_type": "bar",
            "caption": f"Component ablation breakdown on {pm_name.upper()} aligned 1:1 with Table ablation.",
            "csv_path": "csv/ablation_main.csv",
            "output_pdf_path": None,
            "x_axis": "Variant",
            "y_axis": y_axis_lbl,
            "error_bar_type": None,
            "seed_count": seed_count,
            "aligns_with_table_id": "tab:ablation",
            "variant_order": [r["variant"] for r in abl_rows],
            "trial_ids": list(dict.fromkeys(abl_trial_ids)),
            "font_spec": dict(font_spec),
            "x_col": "variant",
            "y_col": pm_name,
            "x_label": "Variant",
            "y_label": y_axis_lbl,
            "direction": pm_dir,
            "title": "Component Ablation Breakdown",
            "status": "ready_csv",
        })
    if pareto_rows:
        figs.append({
            "figure_id": "fig:pareto",
            "viz_gap_category": "pareto_efficiency",
            "chart_type": "pareto_scatter",
            "caption": f"Empirical quality-latency Pareto frontier across verified evaluations ({pm_name.upper()} vs. P50 latency).",
            "csv_path": "csv/pareto_efficiency.csv",
            "output_pdf_path": None,
            "x_axis": "Latency P50 (ms)",
            "y_axis": y_axis_lbl,
            "error_bar_type": None,
            "seed_count": seed_count,
            "aligns_with_table_id": None,
            "variant_order": [],
            "trial_ids": list(dict.fromkeys(pareto_trial_ids)),
            "font_spec": dict(font_spec),
            "x_col": "latency_p50_ms",
            "y_col": pm_name,
            "label_col": "candidate_id",
            "x_label": "Latency P50 (ms)",
            "y_label": y_axis_lbl,
            "x_direction": "lower",
            "y_direction": pm_dir,
            "title": "Quality-Latency Pareto Frontier",
            "status": "ready_csv",
        })
    fig_payload: dict[str, Any] = {"schema_version": "1.0", "figures": figs}
    if pp_viz_blueprints:
        fig_payload["painpoint_mechanism_visualizations"] = pp_viz_blueprints
    return fig_payload, written_csvs


def _build_audit_md(
    handoff_version: str,
    venue: str,
    method_name: str,
    verified: dict[str, Any],
    verdict: dict[str, Any],
    verdict_path: Path,
    tables_payload: dict[str, Any],
    archive_info: dict[str, Any] | None,
) -> str:
    charter = verified.get("charter") if isinstance(verified.get("charter"), dict) else {}
    exp_mode = charter.get("experiment_mode") or DEFAULT_EXPERIMENT_MODE
    _, all_backbones = _extract_backbones(charter)
    tvr = verdict.get("top_venue_readiness") if isinstance(verdict.get("top_venue_readiness"), dict) else None

    lines = [
        f"# EXPERIMENT-AUDIT ({handoff_version})",
        "",
        "> Machine-verified provenance report for `suhan-paper-writing`. Exclude from Overleaf `source.zip`.",
        "",
        "## 1. Verification Summary",
        f"- **Method**: {method_name}",
        f"- **Target Venue**: `{venue}`",
        f"- **Experiment Mode**: `{exp_mode}`",
        f"- **Ledger Integrity**: PASS (`head_seq={verified['head_seq']}`, `head_sha256={verified['head_sha256']}`)",
        f"- **Reviewer Committee Verdict**: `PASS` (`{verdict_path.name}`, round `{verdict.get('round')}`, score `{verdict.get('aggregate_score')}`)",
        f"- **Superseded Archive**: `{archive_info.get('batch_dir') if archive_info else None}`",
    ]
    if tvr is not None:
        gaps = ", ".join(str(g) for g in (tvr.get("remaining_gaps") or [])) or "None"
        vtype_s = f", venue_type=`{tvr['venue_type']}`" if tvr.get("venue_type") else ""
        lines.extend([
            f"- **Top-Venue Readiness**: `ready_for_top_venue={tvr.get('ready_for_top_venue')}` "
            f"(target=`{tvr.get('target_venue', venue)}`{vtype_s}, assessment={tvr.get('accept_bar_assessment', 'verified')}, remaining_gaps={gaps})",
        ])

    if all_backbones:
        lines.extend([
            "",
            "## 2. Confirmed Backbones",
            "",
            "| Backbone ID | Role | Name | Paper Reference | Est. Full-Train Hours | Fallback Trigger |",
            "| :--- | :--- | :--- | :--- | ---: | :--- |",
        ])
        for idx, bb in enumerate(all_backbones, 1):
            bid = bb.get("backbone_id") or f"BB-{idx}"
            role = bb.get("role") or "primary"
            bname = bb.get("name") or "Backbone"
            pref = bb.get("paper_ref") or "-"
            hrs = bb.get("full_train_est_hours")
            hrs_s = f"{hrs}" if hrs is not None else "-"
            fb_t = bb.get("fallback_trigger") or "-"
            lines.append(f"| {bid} | `{role}` | {bname} | {pref} | {hrs_s} | {fb_t} |")

    lines.extend([
        "",
        "## 3. Verified Ledger Provenance",
        "",
        "| Trial ID | Candidate | Stage | Role | Full Training | Split | Seed | Git SHA | Dirty | Log Path | Log SHA-256 (12) |",
        "| :--- | :--- | :--- | :--- | :---: | :--- | ---: | :--- | :---: | :--- | :--- |",
    ])
    for e in verified["entries"]:
        g = e.get("git") or {}
        ft = e.get("full_training")
        if ft is None:
            ft = e.get("stage") != "S1_sanity"
        lines.append(
            f"| {e.get('trial_id')} | {e.get('candidate_id')} | {e.get('stage')} | {e.get('trial_role')} "
            f"| {ft} | {e.get('split')} | {e.get('seed')} | `{str(g.get('sha', ''))[:10]}` | {g.get('dirty')} "
            f"| `{e.get('log_path')}` | `{str(e.get('log_sha256', ''))[:12]}` |"
        )
    lines.extend([
        "",
        "## 4. Exported Tables & Six Red-Team Rules",
        f"- Tables compiled: `{len(tables_payload.get('tables') or [])}` (all 6 red-team table rules verified).",
        "",
    ])

    # v1.3 Painpoint Visualization Series & Reviewer's 3 Core Questions summary
    pp_viz_items = _collect_painpoint_visualizations(charter)
    rationales = verdict.get("why_effective_and_solves_painpoints")
    if not isinstance(rationales, list) or not rationales:
        rationales = (charter.get("pre_experiment_review") or {}).get("per_painpoint_rationale")
    has_v13_design = any(
        isinstance(c, dict) and (c.get("design_origin") or c.get("math_formulation"))
        for c in (charter.get("candidate_queue") or [])
    )
    if pp_viz_items or has_v13_design or (isinstance(rationales, list) and rationales):
        lines.extend([
            "## 5. Painpoint Visualization Series & Reviewer's 3 Core Questions (v1.3)",
            "",
        ])
        if has_v13_design:
            lines.append("### Self-Designed Originality & Math Mapping")
            lines.append("")
            for cand in charter.get("candidate_queue") or []:
                if not isinstance(cand, dict):
                    continue
                if cand.get("design_origin") or cand.get("math_formulation"):
                    lines.append(
                        f"- **{cand.get('name', cand.get('candidate_id'))}** (`{cand.get('design_origin', 'self_designed')}`): "
                        f"Inspiration={cand.get('inspiration_from_survey') or '-'} | "
                        f"Self-Design={cand.get('self_designed_architecture') or '-'} | "
                        f"Math={cand.get('math_formulation') or '-'}"
                    )
            lines.append("")
        if pp_viz_items:
            lines.extend([
                "### Painpoint Mechanism Visualization Series",
                "",
                "| Viz ID | Painpoint | Type | Title | What It Shows | Solves Painpoint Proof |",
                "| :--- | :--- | :--- | :--- | :--- | :--- |",
            ])
            for vz in pp_viz_items:
                lines.append(
                    f"| `{vz.get('viz_id')}` | {vz.get('painpoint_id') or '-'} | `{vz.get('viz_type')}` "
                    f"| {vz.get('title')} | {vz.get('what_it_shows')} | {vz.get('solves_painpoint_proof')} |"
                )
            lines.append("")
        if isinstance(rationales, list) and rationales:
            structured_rats = [r for r in rationales if isinstance(r, dict)]
            if structured_rats:
                lines.extend([
                    "### Reviewer's 3 Core Questions Audit",
                    "",
                    "| Painpoint | Module | 1. Why Solves Painpoint (Mechanism & Math) | 2. Why Better Than Prior | 3. Why Others Missed or Failed |",
                    "| :--- | :--- | :--- | :--- | :--- |",
                ])
                for r in structured_rats:
                    pp_id = r.get("painpoint_id") or "-"
                    mname = r.get("module_name") or "-"
                    mech = r.get("mechanism_why_effective") or "-"
                    mj = r.get("math_justification") or r.get("math_formulation") or ""
                    q1 = f"{mech}" + (f" [Math: {mj}]" if mj else "")
                    q2 = r.get("why_better_than_prior") or "-"
                    q3 = r.get("why_others_missed_or_failed") or "-"
                    lines.append(f"| {pp_id} | {mname} | {q1} | {q2} | {q3} |")
                lines.append("")

    def _md_cell(val: Any) -> str:
        return str(val).replace("|", "/").replace("\n", " ").strip()

    # v1.4 Authenticity vs. Efficiency Policy summary
    auth_policy = charter.get("authenticity_vs_efficiency_policy")
    if isinstance(auth_policy, dict):
        lines.extend([
            "## 6. Authenticity vs. Efficiency Policy",
            "",
            f"- **Authenticity Overrides Efficiency**: `{auth_policy.get('authenticity_overrides_efficiency')}`",
        ])
        diag_matrix = charter.get("module_diagnostic_matrix")
        if isinstance(diag_matrix, list) and diag_matrix:
            lines.append(f"- **Pre-Registered Module Diagnostic Rules**: `{len(diag_matrix)}`")
        compromises = auth_policy.get("efficiency_compromises")
        if isinstance(compromises, list) and compromises:
            lines.extend([
                "",
                "| Compromise ID | Shortcut Taken | Authenticity Risk | Full-Fidelity Resolution |",
                "| :--- | :--- | :--- | :--- |",
            ])
            for comp in compromises:
                if not isinstance(comp, dict):
                    continue
                lines.append(
                    f"| `{_md_cell(comp.get('compromise_id') or '-')}` "
                    f"| {_md_cell(comp.get('shortcut_taken') or '-')} "
                    f"| {_md_cell(comp.get('authenticity_risk') or '-')} "
                    f"| {_md_cell(comp.get('full_fidelity_resolution') or '-')} |"
                )
        else:
            lines.append("- **Efficiency Compromises Logged**: None")
        lines.append("")

    # v1.4 Evidence-Based Module Fault Diagnosis Summary
    mfd_list = verdict.get("module_fault_diagnosis")
    if isinstance(mfd_list, list) and mfd_list:
        lines.extend([
            "## 7. Evidence-Based Module Fault Diagnosis Summary",
            "",
            "| Component | Health Status | Evidence Trial IDs | Matched Rule / Clue | Observed Symptom | Plain Root Cause | Targeted Fix |",
            "| :--- | :---: | :--- | :--- | :--- | :--- | :--- |",
        ])
        for item in mfd_list:
            if not isinstance(item, dict):
                continue
            tids = ", ".join(str(t) for t in (item.get("evidence_trial_ids") or [])) or "-"
            rule_or_clue = (
                f"`{_md_cell(item['matched_rule_id'])}`"
                if isinstance(item.get("matched_rule_id"), str) and item["matched_rule_id"].strip()
                else ("`unexpected_clue`" if item.get("unexpected_clue") else "-")
            )
            ruled_out = item.get("ruled_out_healthy_components")
            rc_text = str(item.get("plain_root_cause") or "-")
            if isinstance(ruled_out, list) and ruled_out:
                rc_text += f" (Ruled out healthy: {', '.join(str(x) for x in ruled_out)})"
            lines.append(
                f"| {_md_cell(item.get('component_name') or '-')} "
                f"| `{_md_cell(item.get('health_status') or '-')}` "
                f"| {_md_cell(tids)} "
                f"| {rule_or_clue} "
                f"| {_md_cell(item.get('observed_symptom') or '-')} "
                f"| {_md_cell(rc_text)} "
                f"| {_md_cell(item.get('targeted_fix') or '-')} |"
            )
        lines.append("")

    return "\n".join(lines)


def export_handoff(
    hub_dir: Path,
    venue: str,
    method_name: str | None = None,
    table_blueprints_path: Path | None = None,
    figure_blueprints_path: Path | None = None,
    verdict_path_arg: Path | None = None,
    bump: str = "minor",
    tmp_dir: Path | None = None,
) -> dict[str, Any]:
    """Compile writing_handoff/ from verified ledger + PASS verdict, with v1.xxxx versioning & tmp/ archival."""
    if venue not in VENUES:
        raise InputError(f"Unsupported venue '{venue}' (expected one of {VENUES})")
    verified = verify_ledger(hub_dir)
    if not verified["ok"]:
        return {
            "schema_version": "1.0",
            "ok": False,
            "error_code": "LEDGER_VERIFICATION_FAILED",
            "errors": verified["errors"],
        }

    charter = verified["charter"]
    vpath, verdict = _find_latest_pass_verdict(hub_dir, verdict_path_arg)
    if vpath is None or verdict is None:
        return {
            "schema_version": "1.0",
            "ok": False,
            "error_code": "MISSING_PASS_VERDICT",
            "errors": ["No review_verdict_v1.xxxx.json found in exp_hub"],
        }

    if verdict.get("review_phase") == "pre_experiment":
        return {
            "schema_version": "1.0",
            "ok": False,
            "error_code": "VERDICT_NOT_PASS",
            "errors": [
                "Cannot export writing handoff from a pre_experiment verdict; a post_experiment PASS verdict is required"
            ],
        }

    decision = verdict.get("verified_decision") or verdict.get("decision") or verdict.get("proposed_decision")
    hard_vetoes = verdict.get("hard_vetoes") or verdict.get("hard_vetoes_triggered") or []
    tvr = verdict.get("top_venue_readiness") if isinstance(verdict.get("top_venue_readiness"), dict) else None
    if decision != "PASS" or hard_vetoes or (tvr is not None and tvr.get("ready_for_top_venue") is False):
        return {
            "schema_version": "1.0",
            "ok": False,
            "error_code": "VERDICT_NOT_PASS",
            "errors": [
                f"Cannot export handoff: verdict decision={decision!r}, hard_vetoes={hard_vetoes}, "
                f"ready_for_top_venue={tvr.get('ready_for_top_venue') if tvr else None}"
            ],
        }

    candidate_id = str(verdict.get("candidate_id") or "")
    cqueue = charter.get("candidate_queue") if isinstance(charter.get("candidate_queue"), list) else []
    winner_cand = next((c for c in cqueue if isinstance(c, dict) and c.get("candidate_id") == candidate_id), None)
    resolved_method = sanitize_tnr_text(
        method_name
        or (winner_cand.get("name") if isinstance(winner_cand, dict) and winner_cand.get("name") else None)
        or str(charter.get("project_name") or "Ours")
    )

    if table_blueprints_path is not None:
        tables_payload = load_json_file(table_blueprints_path, "table_blueprints.json")
        if not isinstance(tables_payload, dict):
            raise InputError("table_blueprints.json must be a JSON object")
    else:
        tables_payload = _synthesize_default_tables(charter, verified["entries"], candidate_id, resolved_method, venue=venue)

    explicit_figs = None
    if figure_blueprints_path is not None:
        explicit_figs = load_json_file(figure_blueprints_path, "figure_blueprints.json")
        if not isinstance(explicit_figs, dict):
            raise InputError("figure_blueprints.json must be a JSON object")

    # Anti-fabrication & 6 table rules pre-flight gate before mutating disk
    gate_errors: list[str] = []
    gate_errors.extend(_validate_table_provenance(tables_payload, verified["by_id"]))
    gate_errors.extend(_run_six_table_rules_internal(tables_payload))
    if gate_errors:
        return {
            "schema_version": "1.0",
            "ok": False,
            "error_code": "HANDOFF_VALIDATION_FAILED",
            "errors": gate_errors,
        }

    target_tmp = tmp_dir.expanduser().resolve() if tmp_dir else default_tmp_dir(hub_dir)
    history = load_version_history(hub_dir, target_tmp)
    new_ver = next_version(history, bump)

    ok_cand_trials = [
        e for e in verified["entries"]
        if e.get("candidate_id") == candidate_id and e.get("status") == "ok"
    ]
    module_registry = _build_module_registry(charter, winner_cand, ok_cand_trials)

    # Strict 3-state evidence inventory adhering 1:1 to writing-handoff.schema.json ($defs.evidence_item)
    baseline_trial_ids = [
        e["trial_id"] for e in verified["entries"] if e.get("trial_role") == "baseline" and e.get("status") == "ok"
    ]
    datasets_cfg = (charter.get("evaluation_protocol") or {}).get("datasets") or []
    default_dataset = (
        str(datasets_cfg[0].get("name") or "benchmark")
        if datasets_cfg and isinstance(datasets_cfg[0], dict)
        else "benchmark"
    )
    evidence_inventory: list[dict[str, Any]] = []
    for e in verified["entries"]:
        if e.get("status") != "ok":
            continue
        split_val = str(e.get("split") or "val")
        if split_val not in ("train", "val", "test", "n/a"):
            split_val = "val"
        for mk, mv in (e.get("metrics") or {}).items():
            evidence_inventory.append({
                "claim_id": f"{e['trial_id']}:{mk}",
                "claim_text": f"Verified {e.get('trial_role')} evaluation for {e.get('candidate_id')} on {split_val} split.",
                "evidence_state": "measured",
                "evidence_state_zh": "已有实测数值",
                "dataset": str(e.get("dataset") or default_dataset),
                "split": split_val,
                "metric_name": mk,
                "value": float(mv),
                "std": None,
                "ci95": None,
                "trial_ids": [e["trial_id"]],
                "log_refs": [str(e.get("log_path") or "")],
                "source_type": "local_verified",
                "bib_key": None,
            })

    limitations = []
    for raw_lim in verdict.get("limitations") or []:
        if isinstance(raw_lim, dict) and {"condition", "observed_or_unverified", "affected_claim", "evidence_trial_ids", "suggested_closing_sentence"}.issubset(raw_lim.keys()):
            limitations.append({
                "condition": str(raw_lim["condition"]),
                "observed_or_unverified": str(raw_lim["observed_or_unverified"]),
                "affected_claim": str(raw_lim["affected_claim"]),
                "evidence_trial_ids": list(raw_lim["evidence_trial_ids"]),
                "suggested_closing_sentence": str(raw_lim["suggested_closing_sentence"]).replace("?", "").replace("？", ""),
            })
        elif isinstance(raw_lim, str) and raw_lim.strip():
            clean_lim = raw_lim.strip().replace("?", "").replace("？", "")
            limitations.append({
                "condition": clean_lim,
                "observed_or_unverified": "unverified_scope",
                "affected_claim": "Generalization beyond evaluated conditions",
                "evidence_trial_ids": [t["trial_id"] for t in ok_cand_trials[:3]],
                "suggested_closing_sentence": clean_lim,
            })
    if not limitations:
        limitations.append({
            "condition": f"Datasets and hardware budget defined in charter '{charter.get('charter_id', 'default')}'",
            "observed_or_unverified": "unverified_scope",
            "affected_claim": "Out-of-benchmark generalization beyond evaluated splits",
            "evidence_trial_ids": [t["trial_id"] for t in ok_cand_trials[:3]],
            "suggested_closing_sentence": (
                f"Our evaluation is bounded to the benchmark splits and compute budget in {charter.get('project_name') or 'this study'}, "
                "and generalization to unmeasured physical domains remains unverified."
            ),
        })

    bb_cfg, all_backbones = _extract_backbones(charter)
    raw_git_sha = str((ok_cand_trials[-1].get("git") or {}).get("sha") or "0000000") if ok_cand_trials else "0000000"
    final_git_sha = raw_git_sha if re.fullmatch(r"[0-9a-f]{7,40}", raw_git_sha) else "0000000"
    raw_bb_sha = str(bb_cfg.get("local_commit_sha") or final_git_sha)
    bb_commit_sha = raw_bb_sha if re.fullmatch(r"[0-9a-f]{7,40}", raw_bb_sha) else final_git_sha
    eval_manifest_sha = (
        (charter.get("evaluation_protocol") or {}).get("eval_manifest_sha256")
        or (verified["entries"][-1].get("eval_manifest_sha256") if verified["entries"] else "0" * 64)
    )
    cvpr_fact_obj = _build_cvpr_fig_fact_sheet_obj(resolved_method, charter, module_registry)

    handoff_obj = {
        "schema_version": "1.0",
        "handoff_version": new_ver,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "target_venue": venue,
        "method_name": resolved_method,
        "backbone": {
            "name": str(bb_cfg.get("name") or "Backbone"),
            "paper_ref": str(bb_cfg.get("paper_ref") or "Backbone Reference"),
            "bib_key": bb_cfg.get("bib_key"),
            "repo_url": bb_cfg.get("repo_url"),
            "commit_sha": bb_commit_sha,
            "baseline_trial_ids": baseline_trial_ids or ([verified["entries"][0]["trial_id"]] if verified["entries"] else []),
        },
        "winning_candidate_id": candidate_id,
        "final_git_tag": "exp/ours-final",
        "final_git_sha": final_git_sha,
        "eval_manifest_sha256": eval_manifest_sha,
        "ledger_head_seq": verified["head_seq"],
        "ledger_head_sha256": verified["head_sha256"],
        "pass_verdict_ref": vpath.name,
        "module_registry": module_registry,
        "evidence_inventory": evidence_inventory,
        "table_blueprints": tables_payload.get("tables") or [],
        "figure_blueprints": [],
        "cvpr_fig_fact_sheet": cvpr_fact_obj,
        "claim_boundaries_and_negative_results": limitations,
        "supplemental_experiment_suggestions": list(verdict.get("supplemental_suggestions") or []),
        "artifacts": {
            "module_registry_path": "writing_handoff/module_registry.json",
            "table_blueprints_path": "writing_handoff/table_blueprints.json",
            "figure_blueprints_path": "writing_handoff/figure_blueprints.json",
            "cvpr_fig_fact_sheet_path": "writing_handoff/cvpr_fig_fact_sheet.md",
            "experiment_audit_md_path": "writing_handoff/EXPERIMENT-AUDIT.md",
            "tables_dir": "writing_handoff/tables",
            "csv_dir": "writing_handoff/csv",
        },
    }

    # Stage everything in a temp directory inside hub_dir, then swap atomically
    archive_info: dict[str, Any] | None = None
    with tempfile.TemporaryDirectory(dir=str(hub_dir), prefix=".staging_handoff_") as tmp_stage_str:
        stage_dir = Path(tmp_stage_str)
        tables_dir = stage_dir / "tables"
        csv_dir = stage_dir / "csv"

        table_render = render_tables(tables_payload, venue, tables_dir)
        if not table_render["ok"]:
            return {
                "schema_version": "1.0",
                "ok": False,
                "error_code": "TABLE_RENDER_FAILED",
                "errors": table_render["errors"],
            }

        figure_blueprints, written_csvs = _export_csvs_and_figures(
            csv_dir, verified["entries"], tables_payload, charter, explicit_figs
        )
        handoff_obj["figure_blueprints"] = figure_blueprints.get("figures") or []
        fact_sheet_md = _build_cvpr_fig_fact_sheet(resolved_method, charter, module_registry, verdict)

        atomic_write_text(stage_dir / "experiment_handoff.json", dump_json(handoff_obj, indent=2) + "\n")
        atomic_write_text(stage_dir / "module_registry.json", dump_json(module_registry, indent=2) + "\n")
        atomic_write_text(stage_dir / "table_blueprints.json", dump_json(tables_payload, indent=2) + "\n")
        atomic_write_text(stage_dir / "figure_blueprints.json", dump_json(figure_blueprints, indent=2) + "\n")
        atomic_write_text(stage_dir / "cvpr_fig_fact_sheet.md", fact_sheet_md)

        # Archive prior writing_handoff and ONLY strictly older per-stem files (NEVER evict active PASS verdict)
        archive_info = archive_superseded(
            hub_dir,
            keep_version=new_ver,
            tmp_dir=target_tmp,
            include_handoff_dir=True,
            per_stem_older_only=True,
        )
        audit_md = _build_audit_md(
            new_ver, venue, resolved_method, verified, verdict, vpath, tables_payload, archive_info
        )
        atomic_write_text(stage_dir / "EXPERIMENT-AUDIT.md", audit_md)

        dest_handoff = hub_dir / "writing_handoff"
        if dest_handoff.exists():
            # Fallback safety if empty dir remained
            shutil.rmtree(dest_handoff)
        shutil.move(str(stage_dir), str(dest_handoff))

    versions_doc = {"latest": new_ver, "versions": history + [new_ver]}
    atomic_write_text(hub_dir / "versions.json", dump_json(versions_doc, indent=2) + "\n")

    return {
        "schema_version": "1.0",
        "ok": True,
        "handoff_version": new_ver,
        "venue": venue,
        "experiment_mode": charter.get("experiment_mode") or DEFAULT_EXPERIMENT_MODE,
        "backbones_count": len(all_backbones),
        "top_venue_ready": tvr.get("ready_for_top_venue") if tvr is not None else None,
        "method_name": resolved_method,
        "handoff_dir": str(hub_dir / "writing_handoff"),
        "tables_rendered": len(table_render["rendered_files"]),
        "csvs_exported": len(written_csvs),
        "archive": archive_info,
    }


def audit_handoff(hub_dir: Path) -> dict[str, Any]:
    """Audit writing_handoff/ end-to-end: provenance, forbidden tokens, aliases, TNR glyphs, 6 rules."""
    verified = verify_ledger(hub_dir)
    errors: list[str] = []
    warnings: list[str] = []
    if not verified["ok"]:
        errors.extend(f"ledger: {e}" for e in verified["errors"])

    handoff_dir = hub_dir / "writing_handoff"
    if not handoff_dir.is_dir():
        return {
            "schema_version": "1.0",
            "ok": False,
            "errors": [f"writing_handoff directory not found in {hub_dir}"],
            "warnings": warnings,
        }

    required_files = (
        "experiment_handoff.json",
        "module_registry.json",
        "table_blueprints.json",
        "figure_blueprints.json",
        "cvpr_fig_fact_sheet.md",
        "EXPERIMENT-AUDIT.md",
    )
    for fname in required_files:
        if not (handoff_dir / fname).is_file():
            errors.append(f"missing required handoff file: {fname}")

    if errors and not (handoff_dir / "table_blueprints.json").is_file():
        return {"schema_version": "1.0", "ok": False, "errors": errors, "warnings": warnings}

    # Audit table provenance + 6 red-team rules
    tables_payload = load_json_file(handoff_dir / "table_blueprints.json", "table_blueprints.json")
    errors.extend(_validate_table_provenance(tables_payload, verified["by_id"]))
    errors.extend(_run_six_table_rules_internal(tables_payload))

    # Audit experiment_handoff.json evidence_inventory provenance & verdict readiness
    if (handoff_dir / "experiment_handoff.json").is_file():
        eh = load_json_file(handoff_dir / "experiment_handoff.json", "experiment_handoff.json")
        vref = eh.get("pass_verdict_ref")
        if isinstance(vref, str) and vref.strip():
            vfile = hub_dir / vref
            if vfile.is_file():
                vobj = load_json_file(vfile, vref)
                if isinstance(vobj, dict):
                    if vobj.get("review_phase") == "pre_experiment":
                        errors.append(f"pass_verdict_ref '{vref}' is a pre_experiment review, not a post_experiment PASS verdict")
                    v_tvr = vobj.get("top_venue_readiness")
                    if isinstance(v_tvr, dict) and v_tvr.get("ready_for_top_venue") is False:
                        errors.append(f"pass_verdict_ref '{vref}' has top_venue_readiness.ready_for_top_venue=false")
        for idx, item in enumerate(eh.get("evidence_inventory") or []):
            if not isinstance(item, dict):
                continue
            state = str(item.get("evidence_state") or "")
            if state == "measured":
                tid = item.get("trial_id")
                tids = item.get("trial_ids") if isinstance(item.get("trial_ids"), list) else ([tid] if tid else [])
                if not tids or any(t not in verified["by_id"] for t in tids):
                    errors.append(f"experiment_handoff.evidence_inventory[{idx}]: unknown trial_id(s) {tids!r}")
            elif state in ("code_only_unrun", "missing"):
                if item.get("value") is not None:
                    errors.append(f"experiment_handoff.evidence_inventory[{idx}]: state '{state}' cannot carry numeric value")

    # Collect module_registry forbidden aliases
    forbidden_aliases: list[str] = []
    if (handoff_dir / "module_registry.json").is_file():
        mreg = load_json_file(handoff_dir / "module_registry.json", "module_registry.json")
        if not isinstance(mreg, list):
            errors.append("module_registry.json must be a JSON list")
        else:
            for item in mreg:
                if isinstance(item, dict):
                    for a in item.get("forbidden_aliases") or []:
                        if isinstance(a, str) and a.strip():
                            forbidden_aliases.append(a.strip())

    # Audit rendered .tex tables
    tables_dir = handoff_dir / "tables"
    tex_files_checked = 0
    if tables_dir.is_dir():
        for tex_path in sorted(tables_dir.glob("*.tex")):
            tex_files_checked += 1
            text = tex_path.read_text(encoding="utf-8")
            errors.extend(_check_tex_snippet_hygiene(text, tex_path.name))
            for alias in forbidden_aliases:
                if re.search(rf"(?<![A-Za-z0-9_]){re.escape(alias)}(?![A-Za-z0-9_])", text, re.I):
                    errors.append(f"{tex_path.name}: leaked forbidden module alias '{alias}'")

    # Audit cvpr_fig_fact_sheet.md
    if (handoff_dir / "cvpr_fig_fact_sheet.md").is_file():
        fs_text = (handoff_dir / "cvpr_fig_fact_sheet.md").read_text(encoding="utf-8")
        for sec in REQUIRED_FACT_SHEET_SECTIONS:
            if sec not in fs_text:
                errors.append(f"cvpr_fig_fact_sheet.md: missing Phase 0 section '{sec}'")
        if "figure_symbol_registry" not in fs_text:
            errors.append("cvpr_fig_fact_sheet.md: missing 'figure_symbol_registry'")
        for glyph in MACOS_TNR_MISSING_GLYPHS:
            if glyph in fs_text:
                errors.append(f"cvpr_fig_fact_sheet.md: contains macOS TNR missing glyph '{glyph}'")
        if "?" in fs_text or "？" in fs_text:
            errors.append("cvpr_fig_fact_sheet.md: contains forbidden question mark (? / ？)")
        for alias in forbidden_aliases:
            if re.search(rf"(?<![A-Za-z0-9_]){re.escape(alias)}(?![A-Za-z0-9_])", fs_text, re.I):
                errors.append(f"cvpr_fig_fact_sheet.md: leaked forbidden module alias '{alias}'")

    return {
        "schema_version": "1.0",
        "ok": len(errors) == 0,
        "handoff_dir": str(handoff_dir),
        "tex_files_checked": tex_files_checked,
        "forbidden_aliases_checked": len(forbidden_aliases),
        "errors": errors,
        "warnings": warnings,
    }


def _print_result(result: dict[str, Any], as_json: bool, title: str) -> None:
    if as_json:
        print(dump_json(result, indent=2))
        return
    status = "PASS" if result.get("ok") else "FAIL"
    print(f"[{status}] {title}")
    for key in ("handoff_version", "venue", "handoff_dir", "tables_rendered", "csvs_exported", "batch_dir"):
        if key in result and result[key] is not None:
            print(f"  {key}: {result[key]}")
    for err in result.get("errors") or []:
        print(f"  ERROR: {err}")
    for w in result.get("warnings") or []:
        print(f"  WARN: {w}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Compile, render, audit, and archive suhan-paper-experiment writing_handoff bundles."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_exp = sub.add_parser("export", help="Export verified writing_handoff/ bundle with v1.xxxx versioning")
    p_exp.add_argument("--hub", type=Path, required=True, help="Path to exp_hub directory")
    p_exp.add_argument("--venue", choices=VENUES, required=True, help="Target top venue")
    p_exp.add_argument("--method-name", help="Canonical method name")
    p_exp.add_argument("--table-blueprints", type=Path, help="Optional curated table_blueprints.json")
    p_exp.add_argument("--figure-blueprints", type=Path, help="Optional curated figure_blueprints.json")
    p_exp.add_argument("--verdict", type=Path, help="Optional explicit PASS verdict JSON path")
    p_exp.add_argument("--bump", choices=("minor", "major"), default="minor")
    p_exp.add_argument("--tmp-dir", type=Path, help="Override tmp archive directory")
    p_exp.add_argument("--json", action="store_true")

    p_rt = sub.add_parser("render-tables", help="Render pure-booktabs LaTeX tables from table_blueprints.json")
    p_rt.add_argument("--tables", type=Path, required=True)
    p_rt.add_argument("--venue", choices=VENUES, required=True)
    p_rt.add_argument("--out-dir", type=Path, required=True)
    p_rt.add_argument("--json", action="store_true")

    p_aud = sub.add_parser("audit", help="Audit writing_handoff/ provenance, hygiene, aliases, and 6 rules")
    p_aud.add_argument("--hub", type=Path, required=True)
    p_aud.add_argument("--json", action="store_true")

    p_arc = sub.add_parser("archive", help="Move superseded v1.xxxx artifacts to tmp/suhan-paper-experiment/")
    p_arc.add_argument("--hub", type=Path, required=True)
    p_arc.add_argument("--keep-version", required=True)
    p_arc.add_argument("--tmp-dir", type=Path)
    p_arc.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "export":
            res = export_handoff(
                hub_dir=args.hub.expanduser().resolve(),
                venue=args.venue,
                method_name=args.method_name,
                table_blueprints_path=args.table_blueprints.expanduser().resolve() if args.table_blueprints else None,
                figure_blueprints_path=args.figure_blueprints.expanduser().resolve() if args.figure_blueprints else None,
                verdict_path_arg=args.verdict.expanduser().resolve() if args.verdict else None,
                bump=args.bump,
                tmp_dir=args.tmp_dir,
            )
            _print_result(res, args.json, "Writing Handoff Export")
            return 0 if res["ok"] else 1

        if args.command == "render-tables":
            payload = load_json_file(args.tables.expanduser().resolve(), "table_blueprints.json")
            res = render_tables(payload, args.venue, args.out_dir.expanduser().resolve())
            _print_result(res, args.json, "LaTeX Booktabs Renderer")
            return 0 if res["ok"] else 1

        if args.command == "audit":
            res = audit_handoff(args.hub.expanduser().resolve())
            _print_result(res, args.json, "Writing Handoff Audit")
            return 0 if res["ok"] else 1

        if args.command == "archive":
            res = archive_superseded(
                hub_dir=args.hub.expanduser().resolve(),
                keep_version=args.keep_version,
                tmp_dir=args.tmp_dir,
            )
            _print_result(res, args.json, "Superseded Version Archiver")
            return 0 if res["ok"] else 1

        raise InputError(f"Unknown command: {args.command}")
    except InputError as exc:
        if getattr(args, "json", False):
            print(dump_json({"ok": False, "error_type": "input_error", "message": str(exc)}, indent=2))
        else:
            sys.stderr.write(f"InputError: {exc}\n")
        return 2
    except OSError as exc:
        if getattr(args, "json", False):
            print(dump_json({"ok": False, "error_type": "os_error", "message": str(exc)}, indent=2))
        else:
            sys.stderr.write(f"OSError: {exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
