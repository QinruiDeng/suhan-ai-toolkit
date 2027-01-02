#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-dependency scientific gate, compatibility, plan audit, table-rule, and reviewer evaluator.

Standalone Wave B CLI for suhan-paper-experiment (v1.4). Pure Python 3.9+ stdlib only.
Exit codes: 0 = pass, 1 = gate/audit fail, 2 = invalid input / schema error.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

VALID_SCHEMA_VERSIONS = ("1.0", "1.1", "1.2", "1.3", "1.4")
VALID_MODULE_HEALTH_STATUSES = ("HEALTHY", "PARTIAL_FAULT", "FAULT_CONFIRMED", "INCONCLUSIVE")
VALID_DESIGN_ORIGINS = (
    "self_designed_from_survey_idea",
    "novel_from_scratch",
    "direct_port_forbidden",
)
VALID_VENUE_TYPES = ("top_conference", "top_journal", "both")
STAGES = (
    "S0_baseline",
    "S1_sanity",
    "S2_full_ablation",
    "S2_falsify",
    "S3_compat",
    "S4_full_multiseed",
    "S5_ablation_stress",
)
VALID_EXPERIMENT_MODES = ("full_train_first", "proxy_then_full")
DEFAULT_EXPERIMENT_MODE = "full_train_first"
FULL_TRAINING_REQUIRED_STAGES = frozenset({
    "S2_full_ablation",
    "S3_compat",
    "S4_full_multiseed",
    "S5_ablation_stress",
})
STRICT_CLEAN_STAGES = frozenset({"S4_full_multiseed", "S5_ablation_stress"})
VALID_REVIEW_PHASES = ("pre_experiment", "post_experiment")
PRE_EXPERIMENT_DECISIONS = (
    "APPROVE_LAUNCH",
    "REVISE_COMBINATION",
    "SWITCH_TO_BACKUP",
)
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
HARD_VETO_CODES = (
    "VETO_INTEGRITY",
    "VETO_PLACEBO_FAIL",
    "VETO_INCOMPATIBLE",
    "VETO_STAT_INSIGNIFICANT",
    "VETO_UNFAIR_BUDGET",
    "VETO_PHACKING_LIMIT",
    "VETO_INCOMPLETE_EVIDENCE",
    "VETO_INCREMENTAL_OR_DERIVATIVE",
)
VALID_COUPLING_DEPTHS = (
    "loose_auxiliary_head",
    "inference_only_hook",
    "optimization_coupled",
    "paradigm_shift",
)
VALID_NOVELTY_VERDICTS = (
    "HIGH_ORIGINALITY",
    "MODERATE_NEEDS_COUPLING",
    "INCREMENTAL_HIGH_RISK",
)
DECISIONS = (
    "PASS",
    "TUNE_HYPERPARAMS",
    "DIAGNOSE_COMPATIBILITY",
    "REDESIGN_MODULE",
    "PIVOT_CANDIDATE",
    "ABORT_ESCALATE",
)
DIMENSION_WEIGHTS = {
    "painpoint_effectiveness": 0.25,
    "backbone_compatibility_efficiency": 0.20,
    "statistical_rigor_reproducibility": 0.20,
    "fairness_integrity": 0.20,
    "venue_competitiveness_writing_readiness": 0.15,
}
REQUIRED_SPECIALISTS = (
    "R1_integrity_fairness",
    "R2_stats_ablation",
    "R3_compat_systems",
    "R4_venue_writing",
)
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
LOG_REF_RE = re.compile(r"^(?P<path>.+?)(?::L(?P<start>\d+)(?:-L?(?P<end>\d+))?)?$")
SNAKE_CASE_RE = re.compile(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]{2,})+\b")
FORBIDDEN_TEX_RE = re.compile(r"\\(?:texttt|textsc|resizebox)\b")
REPR_TAG_RE = re.compile(r"\(\s*(?:repr\.?|reproduced|local)\s*\)", re.I)
PREPRINT_TAG_RE = re.compile(r"\(\s*(?:preprint|arxiv|paper|orig\.?|reported)\s*\)", re.I)
SUBMODULE_NAME_RE = re.compile(
    r"(?:^|\s)(?:w/o\b|without\b|\+\s*[A-Z][A-Za-z0-9_-]*|ours\s*[-+]\s*[A-Za-z0-9])",
    re.I,
)
BLANK_CELL_TOKENS = frozenset({"", "--", "-", "—", "–", "n/a", "na", "tbd", "todo", "none", "null"})


class InputError(ValueError):
    """Raised when CLI inputs, files, or schemas are invalid (exit 2)."""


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
        text = path.read_text(encoding="utf-8")
        return json.loads(text)
    except (OSError, json.JSONDecodeError) as exc:
        raise InputError(f"Failed to read/parse {label} ({path}): {exc}") from exc


def atomic_write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rendered = dump_json(payload, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp_", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(rendered)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise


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
        raw_charter = load_json_file(charter_path, "experiment_charter.json")
        if not isinstance(raw_charter, dict):
            raise InputError("experiment_charter.json must be a JSON object")
        charter = raw_charter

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

        seq = entry.get("seq")
        if not isinstance(seq, int) or isinstance(seq, bool) or seq != seq_expected:
            errors.append(f"{trial_id}: seq={seq!r} does not match expected {seq_expected}")

        recorded_prev = entry.get("prev_entry_sha256")
        if recorded_prev != prev_hash:
            errors.append(
                f"{trial_id}: prev_entry_sha256 mismatch (got {recorded_prev!r}, expected {prev_hash})"
            )

        recorded_sha = entry.get("entry_sha256")
        payload_without_sha = {k: v for k, v in entry.items() if k != "entry_sha256"}
        try:
            computed_sha = sha256_bytes(canonical_json_bytes(payload_without_sha))
        except ValueError as exc:
            errors.append(f"{trial_id}: non-finite value in canonical JSON ({exc})")
            computed_sha = ""
        if not isinstance(recorded_sha, str) or not HEX64_RE.fullmatch(recorded_sha):
            errors.append(f"{trial_id}: invalid entry_sha256 format")
        elif computed_sha and recorded_sha != computed_sha:
            errors.append(
                f"{trial_id}: entry_sha256 tamper detected (recorded {recorded_sha}, computed {computed_sha})"
            )
        prev_hash = recorded_sha if isinstance(recorded_sha, str) else ""

        if entry.get("schema_version") is not None and entry["schema_version"] not in VALID_SCHEMA_VERSIONS:
            errors.append(f"{trial_id}: unsupported schema_version {entry['schema_version']!r}")

        stage = entry.get("stage")
        if stage not in STAGES:
            errors.append(f"{trial_id}: invalid stage {stage!r}")
        role = entry.get("trial_role")
        if role not in TRIAL_ROLES:
            errors.append(f"{trial_id}: invalid trial_role {role!r}")
        status = entry.get("status")
        if status not in STATUSES:
            errors.append(f"{trial_id}: invalid status {status!r}")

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
        else:
            if stage in STRICT_CLEAN_STAGES and git_info.get("dirty") is not False:
                errors.append(
                    f"{trial_id}: git.dirty must be false in {stage}"
                )

        manifest_sha = entry.get("eval_manifest_sha256")
        if not isinstance(manifest_sha, str) or not HEX64_RE.fullmatch(manifest_sha):
            errors.append(f"{trial_id}: invalid eval_manifest_sha256")
        elif charter_manifest and manifest_sha != charter_manifest:
            errors.append(
                f"{trial_id}: eval_manifest_sha256 mismatch against charter ({manifest_sha} != {charter_manifest})"
            )

        log_path_str = entry.get("log_path")
        log_sha = entry.get("log_sha256")
        resolved_log = resolve_artifact_path(hub_dir, log_path_str or "", repo_root)
        if resolved_log is None:
            errors.append(f"{trial_id}: log_path does not exist ({log_path_str!r})")
        elif not isinstance(log_sha, str) or not HEX64_RE.fullmatch(log_sha):
            errors.append(f"{trial_id}: invalid log_sha256 format")
        else:
            actual_log_sha = sha256_file(resolved_log)
            if actual_log_sha != log_sha:
                errors.append(
                    f"{trial_id}: log_sha256 mismatch for {log_path_str} (recorded {log_sha}, actual {actual_log_sha})"
                )

        metrics = entry.get("metrics")
        if not isinstance(metrics, dict):
            errors.append(f"{trial_id}: metrics must be a dict")
        else:
            for mk, mv in metrics.items():
                if not is_finite_number(mv):
                    errors.append(f"{trial_id}: metric '{mk}' is not a finite number ({mv!r})")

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


def _primary_metric_info(charter: dict[str, Any]) -> tuple[str | None, str]:
    ms = charter.get("metrics_spec")
    if isinstance(ms, dict) and isinstance(ms.get("primary"), dict):
        primary = ms["primary"]
        name = primary.get("name")
        direction = primary.get("direction", "higher")
        if direction not in ("higher", "lower"):
            direction = "higher"
        return (name if isinstance(name, str) and name else None), direction
    return None, "higher"


def _oriented_delta(cand_val: float, ref_val: float, direction: str) -> float:
    return (cand_val - ref_val) if direction == "higher" else (ref_val - cand_val)


def _mean_metric(trials: list[dict[str, Any]], metric_name: str | None) -> float | None:
    if not metric_name:
        return None
    vals = [
        float(t["metrics"][metric_name])
        for t in trials
        if t.get("status") == "ok"
        and isinstance(t.get("metrics"), dict)
        and metric_name in t["metrics"]
        and is_finite_number(t["metrics"][metric_name])
    ]
    if not vals:
        return None
    return sum(vals) / len(vals)


def _resolve_vram_ceiling(hub_dir: Path, charter: dict[str, Any]) -> float | None:
    margin = float((charter.get("goal_budget") or {}).get("vram_safety_margin_gb", 3.0))
    prof_ref = charter.get("hardware_profile_ref") or "exp_hub/compute_profile.json"
    repo_root = Path(charter["repo_root"]) if isinstance(charter.get("repo_root"), str) and charter.get("repo_root") else None
    prof_path = resolve_artifact_path(hub_dir, prof_ref, repo_root) or (hub_dir / "compute_profile.json")
    if prof_path.is_file():
        prof = load_json_file(prof_path, "compute_profile.json")
        if isinstance(prof, dict):
            hw = prof.get("hardware") if isinstance(prof.get("hardware"), dict) else prof
            for key in ("safe_vram_ceiling_gb", "vram_safe_ceiling_gb"):
                if is_finite_number(hw.get(key)):
                    return float(hw[key])
                if is_finite_number(prof.get(key)):
                    return float(prof[key])
            for key in ("vram_per_gpu_gb", "gpu_vram_gb", "total_vram_gb"):
                if is_finite_number(hw.get(key)):
                    return max(0.0, float(hw[key]) - margin)
    return None


def check_compat(hub_dir: Path, candidate_id: str) -> dict[str, Any]:
    """Evaluate 6-point backbone compatibility, full-training policy, and placebo/scramble checks."""
    verified = verify_ledger(hub_dir)
    charter = verified["charter"]
    entries = verified["entries"]
    experiment_mode = charter.get("experiment_mode") or DEFAULT_EXPERIMENT_MODE
    primary_metric, direction = _primary_metric_info(charter)
    vram_ceiling = _resolve_vram_ceiling(hub_dir, charter)

    blockers: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []

    if not verified["ok"]:
        for err in verified["errors"]:
            blockers.append({"code": "LEDGER_INTEGRITY", "message": err})

    baseline_trials = [
        e for e in entries
        if e.get("trial_role") == "baseline" and e.get("status") == "ok"
    ]
    baseline_eval_trials = [
        e for e in baseline_trials
        if e.get("stage") != "S1_sanity" and e.get("split") != "train"
    ]
    all_cand_entries = [e for e in entries if e.get("candidate_id") == candidate_id]
    cand_main_trials = [
        e for e in all_cand_entries
        if e.get("trial_role") in ("candidate", "tune", "redesign")
    ]
    cand_ok_trials = [e for e in cand_main_trials if e.get("status") == "ok"]
    cand_eval_trials = [
        e for e in cand_ok_trials
        if e.get("stage") != "S1_sanity" and e.get("split") != "train"
    ]
    placebo_trials = [
        e for e in entries
        if e.get("trial_role") == "placebo"
        and e.get("status") == "ok"
        and e.get("stage") != "S1_sanity"
        and e.get("split") != "train"
        and (e.get("candidate_id") == candidate_id or e.get("candidate_id") == "baseline")
    ]
    scramble_trials = [
        e for e in all_cand_entries
        if e.get("trial_role") == "scramble"
        and e.get("status") == "ok"
        and e.get("stage") != "S1_sanity"
        and e.get("split") != "train"
    ]
    bypass_trials = [
        e for e in all_cand_entries
        if e.get("trial_role") == "bypass"
        and e.get("status") == "ok"
        and e.get("stage") != "S1_sanity"
        and e.get("split") != "train"
    ]

    if not all_cand_entries:
        blockers.append({
            "code": "NO_CANDIDATE_TRIALS",
            "message": f"No ledger trials found for candidate_id='{candidate_id}'",
        })

    # Merge compat_signals prioritizing non-sanity eval trials (and S3_compat highest)
    def _signal_priority(e: dict[str, Any]) -> tuple[int, int]:
        stg = e.get("stage")
        if stg == "S3_compat":
            return (2, int(e.get("seq", 0)))
        if stg != "S1_sanity" and e.get("split") != "train":
            return (1, int(e.get("seq", 0)))
        return (0, int(e.get("seq", 0)))

    merged_signals: dict[str, Any] = {}
    for e in sorted(cand_main_trials, key=_signal_priority):
        sig = e.get("compat_signals")
        if isinstance(sig, dict):
            for sk, sv in sig.items():
                if sv is not None:
                    merged_signals[sk] = sv

    def _first_sig(*keys: str) -> Any:
        for k in keys:
            if k in merged_signals and merged_signals[k] is not None:
                return merged_signals[k]
        return None

    # 1. Feature Norm / Rank / CKA
    feat_issues: list[str] = []
    fnr = _first_sig("feature_norm_ratio")
    rank_ratio = _first_sig("feature_effective_rank_ratio", "effective_rank_ratio")
    cka = _first_sig("cka_similarity")
    if merged_signals.get("feature_collapse") is True:
        feat_issues.append("explicit feature_collapse=true reported")
    if fnr is not None:
        if not is_finite_number(fnr) or not (0.1 <= float(fnr) <= 10.0):
            feat_issues.append(f"feature_norm_ratio={fnr!r} outside safe bounds [0.1, 10.0]")
    if rank_ratio is not None:
        if not is_finite_number(rank_ratio) or float(rank_ratio) < 0.3:
            feat_issues.append(f"feature_effective_rank_ratio={rank_ratio!r} < 0.30 (rank collapse risk)")
    if cka is not None:
        if not is_finite_number(cka) or float(cka) < 0.05:
            feat_issues.append(f"cka_similarity={cka!r} < 0.05 (representation drift/collapse)")
    for msg in feat_issues:
        blockers.append({"code": "FEATURE_REPRESENTATION_FAIL", "message": msg})
    check1_feature = {
        "ok": len(feat_issues) == 0,
        "feature_norm_ratio": fnr,
        "feature_effective_rank_ratio": rank_ratio,
        "effective_rank_ratio": rank_ratio,
        "cka_similarity": cka,
        "issues": feat_issues,
    }

    # 2. Gradient Ratio ||grad_mod||/||grad_bb|| & NaN/Inf
    grad_issues: list[str] = []
    grad_ratio_bounds = (
        (charter.get("goal_budget") or {}).get("grad_ratio_bounds")
        or [1e-3, 1e2]
    )
    gr_low, gr_high = float(grad_ratio_bounds[0]), float(grad_ratio_bounds[1])
    grad_ratio = _first_sig("grad_norm_ratio", "grad_ratio")
    grad_cos = _first_sig("grad_cosine_similarity", "grad_cosine_sim")
    nan_events = 0
    for e in all_cand_entries:
        if e.get("status") == "nan_diverged":
            nan_events += 1
        sig = e.get("compat_signals") if isinstance(e.get("compat_signals"), dict) else {}
        if is_finite_number(sig.get("nan_inf_events")):
            nan_events += int(sig["nan_inf_events"])
    if nan_events > 0:
        grad_issues.append(f"detected {nan_events} NaN/Inf divergence event(s)")
    if grad_ratio is not None:
        if not is_finite_number(grad_ratio) or not (gr_low <= float(grad_ratio) <= gr_high):
            grad_issues.append(
                f"grad_norm_ratio={grad_ratio!r} outside safe bounds [{gr_low}, {gr_high}]"
            )
    if grad_cos is not None:
        if not is_finite_number(grad_cos) or float(grad_cos) < -0.5:
            grad_issues.append(f"grad_cosine_similarity={grad_cos!r} < -0.5 (severe gradient conflict)")
    for msg in grad_issues:
        blockers.append({"code": "GRADIENT_HEALTH_FAIL", "message": msg})
    check2_grad = {
        "ok": len(grad_issues) == 0,
        "grad_norm_ratio": grad_ratio,
        "grad_ratio": grad_ratio,
        "grad_ratio_bounds": [gr_low, gr_high],
        "grad_cosine_similarity": grad_cos,
        "grad_cosine_sim": grad_cos,
        "nan_inf_events": nan_events,
        "issues": grad_issues,
    }

    # Helper to pick same-stage non-sanity candidate eval trials
    def _stage_matched_cand_mean(ref_trials: list[dict[str, Any]], preferred_stage: str) -> float | None:
        ref_stages = {t.get("stage") for t in ref_trials if t.get("stage")}
        same_stage = [t for t in cand_eval_trials if t.get("stage") in ref_stages]
        if same_stage:
            return _mean_metric(same_stage, primary_metric)
        pref = [t for t in cand_eval_trials if t.get("stage") == preferred_stage]
        if pref:
            return _mean_metric(pref, primary_metric)
        return _mean_metric(cand_eval_trials, primary_metric)

    # 3. Inference Bypass / Dead-Gate (delta_bypass > 0)
    bypass_issues: list[str] = []
    cand_bypass_mean = _stage_matched_cand_mean(bypass_trials, "S3_compat")
    bypass_mean = _mean_metric(bypass_trials, primary_metric)
    delta_bypass: float | None = None
    if cand_bypass_mean is not None and bypass_mean is not None:
        delta_bypass = round(_oriented_delta(cand_bypass_mean, bypass_mean, direction), 6)
    elif is_finite_number(merged_signals.get("delta_bypass")):
        delta_bypass = float(merged_signals["delta_bypass"])
    if delta_bypass is not None and delta_bypass <= 0.0:
        bypass_issues.append(f"delta_bypass={delta_bypass} <= 0 (module dead-gated or harmful at inference)")
    gate_open = _first_sig("gate_open_ratio")
    dead_gate_frac = _first_sig("dead_gate_fraction")
    if gate_open is not None and (not is_finite_number(gate_open) or float(gate_open) <= 1e-4):
        bypass_issues.append(f"gate_open_ratio={gate_open!r} <= 1e-4 (dead gate)")
    if dead_gate_frac is not None:
        if not is_finite_number(dead_gate_frac) or float(dead_gate_frac) >= 0.95 or (1.0 - float(dead_gate_frac)) <= 1e-4:
            bypass_issues.append(f"dead_gate_fraction={dead_gate_frac!r} >= 0.95 (dead gate)")
    if delta_bypass is None and cand_eval_trials:
        warnings.append({"code": "BYPASS_NOT_MEASURED", "message": "No bypass trial or delta_bypass signal recorded"})
    for msg in bypass_issues:
        blockers.append({"code": "DEAD_GATE_BYPASS_FAIL", "message": msg})
    check3_bypass = {
        "ok": len(bypass_issues) == 0,
        "delta_bypass": delta_bypass,
        "gate_open_ratio": gate_open,
        "dead_gate_fraction": dead_gate_frac,
        "bypass_trial_ids": [t["trial_id"] for t in bypass_trials],
        "issues": bypass_issues,
    }

    # 4. Optimization Stability
    stab_issues: list[str] = []
    oom_trials = [e["trial_id"] for e in all_cand_entries if e.get("status") == "oom"]
    nan_trials = [e["trial_id"] for e in all_cand_entries if e.get("status") == "nan_diverged"]
    failed_trials = [
        e["trial_id"] for e in all_cand_entries if e.get("status") in ("timeout", "failed", "aborted")
    ]
    if oom_trials:
        stab_issues.append(f"OOM trial(s): {oom_trials}")
    if nan_trials:
        stab_issues.append(f"NaN-diverged trial(s): {nan_trials}")
    if merged_signals.get("loss_diverged") is True:
        stab_issues.append("compat_signals.loss_diverged=true")
    if all_cand_entries and not cand_ok_trials:
        stab_issues.append("zero status=='ok' candidate trials")
    for msg in stab_issues:
        blockers.append({"code": "OPTIMIZATION_UNSTABLE", "message": msg})
    check4_stability = {
        "ok": len(stab_issues) == 0,
        "ok_trials": len(cand_ok_trials),
        "oom_trials": oom_trials,
        "nan_trials": nan_trials,
        "failed_trials": failed_trials,
        "issues": stab_issues,
    }

    # 5. Painpoint Net_Rescue = Fixed - Regressed > 0 & Non-target collateral check
    pp_issues: list[str] = []
    net_rescues: list[float] = []
    pp_details: dict[str, Any] = {}

    def _extract_fixed_broken(obj: dict[str, Any]) -> tuple[float, float] | None:
        f_val = obj.get("fixed_count") if is_finite_number(obj.get("fixed_count")) else obj.get("fixed")
        b_val = obj.get("broken_count") if is_finite_number(obj.get("broken_count")) else obj.get("broken")
        if is_finite_number(f_val) and is_finite_number(b_val):
            return float(f_val), float(b_val)
        return None

    for e in cand_eval_trials:
        ppm = e.get("painpoint_slice_metrics")
        if not isinstance(ppm, dict):
            continue
        if is_finite_number(ppm.get("net_rescue")):
            net_rescues.append(float(ppm["net_rescue"]))
            pp_details[e["trial_id"]] = {"net_rescue": float(ppm["net_rescue"])}
        else:
            fb_top = _extract_fixed_broken(ppm)
            if fb_top is not None:
                nr = fb_top[0] - fb_top[1]
                net_rescues.append(nr)
                pp_details[e["trial_id"]] = {"fixed_count": fb_top[0], "broken_count": fb_top[1], "net_rescue": nr}
            else:
                for pp_id, slice_obj in ppm.items():
                    if not isinstance(slice_obj, dict):
                        continue
                    if is_finite_number(slice_obj.get("net_rescue")):
                        nr = float(slice_obj["net_rescue"])
                        net_rescues.append(nr)
                        pp_details[f"{e['trial_id']}:{pp_id}"] = {"net_rescue": nr}
                    else:
                        fb = _extract_fixed_broken(slice_obj)
                        if fb is not None:
                            nr = fb[0] - fb[1]
                            net_rescues.append(nr)
                            pp_details[f"{e['trial_id']}:{pp_id}"] = {"fixed_count": fb[0], "broken_count": fb[1], "net_rescue": nr}
                        elif is_finite_number(slice_obj.get("baseline_delta")):
                            bd = float(slice_obj["baseline_delta"])
                            oriented_bd = bd if direction == "higher" else -bd
                            net_rescues.append(oriented_bd)
                            pp_details[f"{e['trial_id']}:{pp_id}"] = {"oriented_baseline_delta": oriented_bd}

    if not net_rescues and is_finite_number(merged_signals.get("net_rescue")):
        net_rescues.append(float(merged_signals["net_rescue"]))
        pp_details["compat_signals"] = {"net_rescue": float(merged_signals["net_rescue"])}

    mean_net_rescue = (sum(net_rescues) / len(net_rescues)) if net_rescues else None
    if mean_net_rescue is not None and mean_net_rescue <= 0.0:
        pp_issues.append(f"painpoint net_rescue={mean_net_rescue:.4f} <= 0")
    elif not net_rescues and cand_eval_trials:
        warnings.append({"code": "PAINPOINT_SLICE_MISSING", "message": "No painpoint_slice_metrics recorded on ok eval trials"})

    if merged_signals.get("non_target_regression") is True:
        pp_issues.append("non_target_regression=true reported")
    collat_delta = merged_signals.get("collateral_regression_delta")
    if is_finite_number(collat_delta) and float(collat_delta) < 0.0:
        pp_issues.append(f"collateral_regression_delta={collat_delta} < 0")

    # Check secondary metric non_regression_floor (on non-sanity eval trials only)
    secondary_specs = (charter.get("metrics_spec") or {}).get("secondary") or []
    for sec in secondary_specs:
        if not isinstance(sec, dict):
            continue
        sname = sec.get("name")
        floor = sec.get("non_regression_floor")
        sdir = sec.get("direction", "higher")
        if isinstance(sname, str) and is_finite_number(floor):
            smean = _mean_metric(cand_eval_trials, sname)
            if smean is not None:
                if (sdir == "higher" and smean < float(floor)) or (sdir == "lower" and smean > float(floor)):
                    pp_issues.append(
                        f"secondary metric '{sname}'={smean:.4f} violates non_regression_floor={floor} ({sdir})"
                    )
    for msg in pp_issues:
        blockers.append({"code": "PAINPOINT_OR_COLLATERAL_FAIL", "message": msg})
    check5_painpoint = {
        "ok": len(pp_issues) == 0,
        "mean_net_rescue": round(mean_net_rescue, 6) if mean_net_rescue is not None else None,
        "details": pp_details,
        "issues": pp_issues,
    }

    # 6. Single-GPU VRAM <= safe_vram_ceiling_gb & Latency/Params Overhead
    sys_issues: list[str] = []
    peak_vrams = [
        float(e["hardware"]["peak_vram_gb"])
        for e in all_cand_entries
        if isinstance(e.get("hardware"), dict) and is_finite_number(e["hardware"].get("peak_vram_gb"))
    ]
    max_peak_vram = max(peak_vrams) if peak_vrams else None
    if max_peak_vram is not None and vram_ceiling is not None and max_peak_vram > vram_ceiling:
        sys_issues.append(
            f"peak_vram_gb={max_peak_vram:.2f} exceeds safe_vram_ceiling_gb={vram_ceiling:.2f}"
        )

    base_vrams = [
        float(e["hardware"]["peak_vram_gb"])
        for e in (baseline_eval_trials or baseline_trials)
        if isinstance(e.get("hardware"), dict) and is_finite_number(e["hardware"].get("peak_vram_gb"))
    ]
    vram_delta = (max_peak_vram - max(base_vrams)) if (max_peak_vram is not None and base_vrams) else None

    cand_lat = [
        float(e["hardware"]["latency_p50_ms"])
        for e in (cand_eval_trials or cand_ok_trials)
        if isinstance(e.get("hardware"), dict) and is_finite_number(e["hardware"].get("latency_p50_ms"))
    ]
    base_lat = [
        float(e["hardware"]["latency_p50_ms"])
        for e in (baseline_eval_trials or baseline_trials)
        if isinstance(e.get("hardware"), dict) and is_finite_number(e["hardware"].get("latency_p50_ms"))
    ]
    lat_overhead_pct = None
    if cand_lat and base_lat and (sum(base_lat) / len(base_lat)) > 0:
        lat_overhead_pct = round(((sum(cand_lat) / len(cand_lat)) - (sum(base_lat) / len(base_lat))) / (sum(base_lat) / len(base_lat)) * 100.0, 2)

    max_lat_pct = (charter.get("goal_budget") or {}).get("max_latency_overhead_pct")
    if lat_overhead_pct is not None and is_finite_number(max_lat_pct) and lat_overhead_pct > float(max_lat_pct):
        sys_issues.append(
            f"latency_p50 overhead {lat_overhead_pct:.2f}% exceeds charter cap {float(max_lat_pct):.2f}%"
        )
    for msg in sys_issues:
        blockers.append({"code": "SYSTEMS_BUDGET_FAIL", "message": msg})
    check6_systems = {
        "ok": len(sys_issues) == 0,
        "max_peak_vram_gb": max_peak_vram,
        "safe_vram_ceiling_gb": vram_ceiling,
        "vram_delta_gb": round(vram_delta, 4) if vram_delta is not None else None,
        "latency_p50_overhead_pct": lat_overhead_pct,
        "issues": sys_issues,
    }

    # Minimal Falsification Placebo & Scramble Checks + v1.1 Full-Training Enforcement
    falsify_issues: list[str] = []
    non_full_training_trials: list[str] = []
    if experiment_mode == "full_train_first":
        non_full_training_trials = [
            e["trial_id"]
            for e in all_cand_entries
            if e.get("stage") != "S1_sanity"
            and e.get("split") != "train"
            and e.get("full_training") is False
        ]
        if non_full_training_trials:
            msg = (
                f"full_train_first mode forbids full_training=false on core evaluation trial(s): "
                f"{non_full_training_trials}"
            )
            falsify_issues.append(msg)
            blockers.append({"code": "NON_FULL_TRAINING_RUN", "message": msg})

    preferred_ctrl_stage = "S2_full_ablation" if experiment_mode == "full_train_first" else "S2_falsify"
    cand_placebo_mean = _stage_matched_cand_mean(placebo_trials, preferred_ctrl_stage)
    cand_scramble_mean = _stage_matched_cand_mean(scramble_trials, preferred_ctrl_stage)
    placebo_mean = _mean_metric(placebo_trials, primary_metric)
    scramble_mean = _mean_metric(scramble_trials, primary_metric)
    delta_vs_placebo: float | None = None
    scramble_drop: float | None = None
    if cand_placebo_mean is not None and placebo_mean is not None:
        delta_vs_placebo = round(_oriented_delta(cand_placebo_mean, placebo_mean, direction), 6)
    elif is_finite_number(merged_signals.get("delta_vs_placebo")):
        delta_vs_placebo = float(merged_signals["delta_vs_placebo"])
    if cand_scramble_mean is not None and scramble_mean is not None:
        scramble_drop = round(_oriented_delta(cand_scramble_mean, scramble_mean, direction), 6)
    elif is_finite_number(merged_signals.get("scramble_drop")):
        scramble_drop = float(merged_signals["scramble_drop"])

    placebo_scramble_issues: list[str] = []
    if delta_vs_placebo is not None and delta_vs_placebo <= 0.0:
        placebo_scramble_issues.append(
            f"candidate fails to beat equal-param placebo (delta_vs_placebo={delta_vs_placebo} <= 0)"
        )
    if scramble_drop is not None and scramble_drop <= 0.0:
        placebo_scramble_issues.append(
            f"key-signal scramble failed to degrade candidate (scramble_drop={scramble_drop} <= 0)"
        )
    for msg in placebo_scramble_issues:
        falsify_issues.append(msg)
        blockers.append({"code": "FALSIFICATION_PLACEBO_OR_SCRAMBLE_FAIL", "message": msg})
    check_falsification = {
        "ok": len(falsify_issues) == 0,
        "experiment_mode": experiment_mode,
        "non_full_training_trial_ids": non_full_training_trials,
        "delta_vs_placebo": delta_vs_placebo,
        "scramble_drop": scramble_drop,
        "placebo_trial_ids": [t["trial_id"] for t in placebo_trials],
        "scramble_trial_ids": [t["trial_id"] for t in scramble_trials],
        "issues": falsify_issues,
    }

    overall_compatible = len(blockers) == 0
    if overall_compatible:
        routing = "PROCEED"
    elif any(b["code"] == "FALSIFICATION_PLACEBO_OR_SCRAMBLE_FAIL" for b in blockers):
        routing = "PIVOT_CANDIDATE"
    elif any(b["code"] in ("FEATURE_REPRESENTATION_FAIL", "DEAD_GATE_BYPASS_FAIL") for b in blockers):
        routing = "REDESIGN_MODULE"
    else:
        routing = "DIAGNOSE_COMPATIBILITY"

    return {
        "schema_version": "1.0",
        "experiment_mode": experiment_mode,
        "version": "v1.0001",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "ok": overall_compatible,
        "overall_compatible": overall_compatible,
        "candidate_id": candidate_id,
        "primary_metric": primary_metric,
        "metric_direction": direction,
        "ledger_head_seq": verified["head_seq"],
        "ledger_head_sha256": verified["head_sha256"],
        "baseline_trial_ids": [t["trial_id"] for t in baseline_trials],
        "candidate_trial_ids": [t["trial_id"] for t in cand_main_trials],
        "checks": {
            "feature_norm_rank_cka": {
                **check1_feature,
                "summary": "OK" if check1_feature["ok"] else "; ".join(feat_issues),
            },
            "gradient_ratio_conflict": {
                **check2_grad,
                "summary": "OK" if check2_grad["ok"] else "; ".join(grad_issues),
            },
            "inference_bypass_dead_gate": {
                **check3_bypass,
                "summary": "OK" if check3_bypass["ok"] else "; ".join(bypass_issues),
            },
            "optimization_stability": {
                **check4_stability,
                "summary": "OK" if check4_stability["ok"] else "; ".join(stab_issues),
            },
            "painpoint_net_rescue": {
                **check5_painpoint,
                "summary": "OK" if check5_painpoint["ok"] else "; ".join(pp_issues),
            },
            "vram_latency_pareto": {
                **check6_systems,
                "summary": "OK" if check6_systems["ok"] else "; ".join(sys_issues),
            },
            "minimal_falsification_gate": {
                **check_falsification,
                "summary": "OK" if check_falsification["ok"] else "; ".join(falsify_issues),
            },
            "full_training_ablation_gate": {
                "ok": len(non_full_training_trials) == 0,
                "experiment_mode": experiment_mode,
                "non_full_training_trial_ids": non_full_training_trials,
                "s2_full_ablation_trial_ids": [
                    e["trial_id"] for e in all_cand_entries if e.get("stage") == "S2_full_ablation" and e.get("status") == "ok"
                ],
                "summary": (
                    "OK"
                    if len(non_full_training_trials) == 0
                    else f"NON_FULL_TRAINING_RUN on {non_full_training_trials}"
                ),
            },
        },
        "blocking_incompatibilities": blockers,
        "warnings": warnings,
        "recommended_routing": routing,
    }


def _iter_table_panels(table: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Yield (panel_label, block_dict) across protocol_blocks or dual-panel panels."""
    out: list[tuple[str, dict[str, Any]]] = []
    if isinstance(table.get("panels"), list) and table["panels"]:
        for idx, panel in enumerate(table["panels"]):
            if isinstance(panel, dict):
                pid = str(panel.get("panel_id") or f"panel_{idx + 1}")
                if isinstance(panel.get("protocol_blocks"), list) and panel["protocol_blocks"]:
                    for b_idx, blk in enumerate(panel["protocol_blocks"]):
                        if isinstance(blk, dict):
                            out.append((f"{pid}/block_{b_idx + 1}", blk))
                else:
                    out.append((pid, panel))
    elif isinstance(table.get("protocol_blocks"), list) and table["protocol_blocks"]:
        for idx, blk in enumerate(table["protocol_blocks"]):
            if isinstance(blk, dict):
                pid = str(blk.get("protocol_id") or f"block_{idx + 1}")
                out.append((pid, blk))
    elif isinstance(table.get("rows"), list):
        out.append(("default", table))
    return out


def _cell_is_blank_or_dash(cell_val: Any) -> bool:
    if cell_val is None:
        return True
    if isinstance(cell_val, dict):
        if cell_val.get("evidence_state") in ("missing", "code_only_unrun") and cell_val.get("value") is None:
            return True
        if "value" in cell_val:
            return _cell_is_blank_or_dash(cell_val["value"])
        if "formatted" in cell_val:
            return _cell_is_blank_or_dash(cell_val["formatted"])
        return True
    if isinstance(cell_val, str):
        return cell_val.strip().lower() in BLANK_CELL_TOKENS
    if isinstance(cell_val, (int, float)) and not isinstance(cell_val, bool):
        return not math.isfinite(cell_val)
    return False


def _canonical_method_stem(name: str) -> str:
    cleaned = REPR_TAG_RE.sub("", name)
    cleaned = PREPRINT_TAG_RE.sub("", cleaned)
    cleaned = re.sub(r"\\cite\w*\{[^}]*\}", "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def _detect_repr_preprint_kind(row: dict[str, Any]) -> str | None:
    name = str(row.get("method") or row.get("name") or "")
    st = str(row.get("source_type") or "").lower()
    if REPR_TAG_RE.search(name) or st in ("local_repro", "repro", "reproduced"):
        return "repr"
    if PREPRINT_TAG_RE.search(name) or st in ("preprint", "arxiv"):
        return "preprint"
    return None


def _is_submodule_row(row: dict[str, Any]) -> bool:
    if row.get("is_submodule") is True or row.get("is_intermediate_submodule") is True:
        return True
    vtype = str(row.get("variant_type") or "").lower()
    if vtype in ("ablation", "submodule", "wo", "plus_module", "partial", "intermediate"):
        return True
    name = str(row.get("method") or row.get("name") or row.get("label") or "")
    if SUBMODULE_NAME_RE.search(name):
        return True
    return False


def _check_text_hygiene(text: str, location: str, errors: list[str]) -> None:
    if "?" in text or "？" in text:
        errors.append(f"{location}: contains forbidden question mark (? / ？)")
    if FORBIDDEN_TEX_RE.search(text):
        errors.append(f"{location}: contains forbidden LaTeX command (\\texttt / \\textsc / \\resizebox)")
    # Strip LaTeX label/cite/ref commands before checking snake_case
    visible = re.sub(r"\\(?:label|ref|eqref|cite\w*)\{[^}]*\}", "", text)
    # Strip simple math mode expressions like $F_{in}$
    visible = re.sub(r"\$[^$]*\$", "", visible)
    hit = SNAKE_CASE_RE.search(visible)
    if hit:
        errors.append(f"{location}: contains forbidden snake_case code identifier '{hit.group(0)}'")


def check_table_rules(tables_payload: dict[str, Any]) -> dict[str, Any]:
    """Deterministically enforce ALL 6 red-team table rules from suhan-paper-writing v3.4."""
    if not isinstance(tables_payload, dict) or not isinstance(tables_payload.get("tables"), list):
        raise InputError("table_blueprints JSON must be an object with a 'tables' list")

    tables = tables_payload["tables"]
    errors: list[str] = []
    warnings: list[str] = []
    rule_status = {
        "rule1_dual_main_year_asc": True,
        "rule2_no_repr_preprint_dup": True,
        "rule3_min6_sota_baselines": True,
        "rule4_stress_no_submodules": True,
        "rule5_ablation_no_dash_panels": True,
        "rule6_no_redundant_1st_or_tiny_tail": True,
    }
    hygiene_ok = True

    main_overall_order: list[tuple[str, int | None]] | None = None

    for idx, tbl in enumerate(tables):
        if not isinstance(tbl, dict):
            raise InputError(f"tables[{idx}] must be an object")
        tid = str(tbl.get("table_id") or f"table_{idx + 1}")
        kind = str(tbl.get("kind") or tbl.get("table_kind") or tbl.get("table_type") or "other").lower()

        for field in ("title", "caption"):
            if isinstance(tbl.get(field), str):
                prev_len = len(errors)
                _check_text_hygiene(tbl[field], f"{tid}.{field}", errors)
                if len(errors) > prev_len:
                    hygiene_ok = False

        panels = _iter_table_panels(tbl)
        total_data_rows = 0

        for panel_label, blk in panels:
            columns = blk.get("columns") if isinstance(blk.get("columns"), list) else []
            rows = blk.get("rows") if isinstance(blk.get("rows"), list) else []
            total_data_rows += len(rows)

            metric_col_keys: list[str] = []
            metric_col_indices: list[tuple[int, str]] = []
            for c_idx, col in enumerate(columns):
                if not isinstance(col, dict):
                    continue
                clabel = str(col.get("label") or col.get("header") or "")
                prev_len = len(errors)
                _check_text_hygiene(clabel, f"{tid}[{panel_label}].col({col.get('key') or c_idx})", errors)
                if len(errors) > prev_len:
                    hygiene_ok = False
                crole = col.get("role")
                cdir = col.get("direction")
                is_metric_col = (crole == "metric") if crole is not None else (cdir in ("higher", "lower") or bool(col.get("metric_name")))
                if is_metric_col:
                    if isinstance(col.get("key"), str):
                        metric_col_keys.append(col["key"])
                    metric_col_indices.append((c_idx, str(col.get("key") or col.get("metric_name") or clabel or c_idx)))

            # Rule 1: Ascending Year in Table I (main_overall/main_summary) and Table II (main_detail)
            if kind in ("main_overall", "main_summary", "main_detail"):
                ext_years: list[tuple[str, int]] = []
                seen_ours = False
                for r_idx, row in enumerate(rows):
                    if not isinstance(row, dict):
                        continue
                    mname = str(row.get("method") or row.get("name") or row.get("label") or f"row_{r_idx}")
                    is_ours = bool(row.get("is_ours")) or mname.strip().lower().startswith("ours")
                    if is_ours:
                        seen_ours = True
                        continue
                    if seen_ours:
                        rule_status["rule1_dual_main_year_asc"] = False
                        errors.append(
                            f"Rule 1 ({tid}[{panel_label}]): external baseline '{mname}' appears after Ours row"
                        )
                    yr = row.get("year")
                    if not isinstance(yr, int) or isinstance(yr, bool):
                        rule_status["rule1_dual_main_year_asc"] = False
                        errors.append(
                            f"Rule 1 ({tid}[{panel_label}]): external baseline '{mname}' missing integer 'year'"
                        )
                    else:
                        if ext_years and yr < ext_years[-1][1]:
                            rule_status["rule1_dual_main_year_asc"] = False
                            errors.append(
                                f"Rule 1 ({tid}[{panel_label}]): methods not sorted ascending by Year "
                                f"('{ext_years[-1][0]}' {ext_years[-1][1]} -> '{mname}' {yr})"
                            )
                        ext_years.append((mname, yr))

                if kind in ("main_overall", "main_summary") and main_overall_order is None:
                    main_overall_order = [(_canonical_method_stem(m), y) for m, y in ext_years]
                elif kind == "main_detail" and main_overall_order is not None:
                    detail_order = [(_canonical_method_stem(m), y) for m, y in ext_years]
                    common_overall = [x for x in main_overall_order if x[0] in {d[0] for d in detail_order}]
                    common_detail = [x for x in detail_order if x[0] in {o[0] for o in main_overall_order}]
                    if common_overall and common_detail and common_overall != common_detail:
                        rule_status["rule1_dual_main_year_asc"] = False
                        errors.append(
                            f"Rule 1 ({tid}[{panel_label}]): Table II method/year ordering diverges from Table I"
                        )

            # Rule 2: No dual (Repr.) + (Preprint) entries for the same baseline in one table
            seen_stems: dict[str, set[str]] = {}
            for r_idx, row in enumerate(rows):
                if not isinstance(row, dict):
                    continue
                mname = str(row.get("method") or row.get("name") or row.get("label") or f"row_{r_idx}")
                prev_len = len(errors)
                _check_text_hygiene(mname, f"{tid}[{panel_label}].row({r_idx})", errors)
                if len(errors) > prev_len:
                    hygiene_ok = False
                stem = str(row.get("base_method_id") or _canonical_method_stem(mname)).lower()
                tag = _detect_repr_preprint_kind({**row, "method": mname})
                if tag:
                    seen_stems.setdefault(stem, set()).add(tag)
            for stem, tags in seen_stems.items():
                if "repr" in tags and "preprint" in tags:
                    rule_status["rule2_no_repr_preprint_dup"] = False
                    errors.append(
                        f"Rule 2 ({tid}[{panel_label}]): duplicate baseline '{stem}' has both (Repr.) and (Preprint) entries"
                    )

            # Also check column-wise duplicate (Repr.) + (Preprint) headers for wide tables
            col_stems: dict[str, set[str]] = {}
            for col in columns:
                if not isinstance(col, dict):
                    continue
                clabel = str(col.get("label") or col.get("header") or "")
                cstem = _canonical_method_stem(clabel)
                if REPR_TAG_RE.search(clabel):
                    col_stems.setdefault(cstem, set()).add("repr")
                if PREPRINT_TAG_RE.search(clabel):
                    col_stems.setdefault(cstem, set()).add("preprint")
            for cstem, tags in col_stems.items():
                if "repr" in tags and "preprint" in tags:
                    rule_status["rule2_no_repr_preprint_dup"] = False
                    errors.append(
                        f"Rule 2 ({tid}[{panel_label}]): wide table mixes (Repr.) and (Preprint) columns for '{cstem}'"
                    )

            # Rule 3: Main comparison table must have >= 6 same-protocol SOTA baselines
            if kind in ("main_overall", "main_summary", "main_detail"):
                external_count = sum(
                    1
                    for r in rows
                    if isinstance(r, dict)
                    and not (
                        bool(r.get("is_ours"))
                        or str(r.get("method") or r.get("name") or r.get("label") or "").strip().lower().startswith("ours")
                        or bool(r.get("is_summary_row"))
                        or str(r.get("source_type") or "").lower() == "summary_row"
                    )
                )
                if external_count < 6:
                    rule_status["rule3_min6_sota_baselines"] = False
                    errors.append(
                        f"Rule 3 ({tid}[{panel_label}]): main table has only {external_count} same-protocol baseline(s) (< 6 required)"
                    )

            # Rule 4: Stress/Noise/OOD/Robustness tables forbid intermediate ablation submodules
            if kind in ("stress_robustness", "stress_ood", "stress", "robustness", "ood", "noise"):
                for r_idx, row in enumerate(rows):
                    if not isinstance(row, dict):
                        continue
                    if _is_submodule_row(row):
                        mname = str(row.get("method") or row.get("name") or row.get("label") or f"row_{r_idx}")
                        rule_status["rule4_stress_no_submodules"] = False
                        errors.append(
                            f"Rule 4 ({tid}[{panel_label}]): stress/robustness table includes forbidden intermediate submodule '{mname}'"
                        )

            # Rule 5: Ablation table must have 0 '--' or blank metric cells (split into (a)/(b) panels instead)
            if kind == "ablation":
                for r_idx, row in enumerate(rows):
                    if not isinstance(row, dict):
                        continue
                    mname = str(row.get("method") or row.get("name") or row.get("label") or f"row_{r_idx}")
                    cells = row.get("cells")
                    if isinstance(cells, dict):
                        keys_to_check = metric_col_keys or list(cells.keys())
                        for mk in keys_to_check:
                            if mk not in cells or _cell_is_blank_or_dash(cells.get(mk)):
                                rule_status["rule5_ablation_no_dash_panels"] = False
                                errors.append(
                                    f"Rule 5 ({tid}[{panel_label}]): ablation row '{mname}' has blank/'--' result cell for '{mk}'; split cross-protocol ablations into (a)/(b) panels"
                                )
                    elif isinstance(cells, list):
                        for c_idx, mlabel in metric_col_indices:
                            val = cells[c_idx] if c_idx < len(cells) else None
                            if _cell_is_blank_or_dash(val):
                                rule_status["rule5_ablation_no_dash_panels"] = False
                                errors.append(
                                    f"Rule 5 ({tid}[{panel_label}]): ablation row '{mname}' has blank/'--' result cell for '{mlabel}'; split cross-protocol ablations into (a)/(b) panels"
                                )

            # Rule 6 (part A): Redundant 1st Count row when Mean/Overall exists
            has_mean = bool(tbl.get("has_mean_or_overall_row")) or any(
                re.search(r"\b(?:mean|avg|average|overall)\b", str(c.get("label") or c.get("header") or ""), re.I)
                for c in columns
                if isinstance(c, dict)
            ) or any(
                re.search(r"\b(?:mean|avg|average|overall)\b", str(r.get("method") or r.get("name") or r.get("label") or ""), re.I)
                for r in rows
                if isinstance(r, dict)
            )
            has_first_count = bool(tbl.get("has_first_count_row")) or any(
                re.search(r"\b(?:1st\s*count|first\s*count|win\s*count|top-?1\s*count)\b", str(r.get("method") or r.get("name") or r.get("label") or ""), re.I)
                for r in rows
                if isinstance(r, dict)
            )
            if has_mean and has_first_count:
                rule_status["rule6_no_redundant_1st_or_tiny_tail"] = False
                errors.append(
                    f"Rule 6 ({tid}[{panel_label}]): redundant '1st Count' row present alongside Mean/Overall summary"
                )

            # Check cell text hygiene
            for r_idx, row in enumerate(rows):
                if not isinstance(row, dict):
                    continue
                cells = row.get("cells")
                if isinstance(cells, dict):
                    for ck, cv in cells.items():
                        text_val = cv.get("formatted") if isinstance(cv, dict) else (cv if isinstance(cv, str) else "")
                        if isinstance(text_val, str) and text_val:
                            prev_len = len(errors)
                            _check_text_hygiene(text_val, f"{tid}[{panel_label}].row({r_idx}).{ck}", errors)
                            if len(errors) > prev_len:
                                hygiene_ok = False
                elif isinstance(cells, list):
                    for c_idx, cv in enumerate(cells):
                        if isinstance(cv, str) and cv:
                            prev_len = len(errors)
                            _check_text_hygiene(cv, f"{tid}[{panel_label}].row({r_idx}).col({c_idx})", errors)
                            if len(errors) > prev_len:
                                hygiene_ok = False

        # Rule 6 (part B): Efficiency table with <= 3 rows should be inline in prose
        if kind == "efficiency" and total_data_rows <= 3 and not bool(tbl.get("inline_in_prose")):
            rule_status["rule6_no_redundant_1st_or_tiny_tail"] = False
            errors.append(
                f"Rule 6 ({tid}): efficiency table has only {total_data_rows} row(s) (<= 3); report inline in prose (set inline_in_prose: true) instead of a tiny tail table"
            )

    ok = len(errors) == 0 and all(rule_status.values()) and hygiene_ok
    return {
        "schema_version": "1.0",
        "ok": ok,
        "tables_checked": len(tables),
        "rules": rule_status,
        "hygiene_ok": hygiene_ok,
        "errors": errors,
        "warnings": warnings,
    }


def check_ablation(
    hub_dir: Path,
    candidate_id: str,
    table_blueprints_path: Path | None = None,
) -> dict[str, Any]:
    """Validate ablation completeness, full-training compliance, -Ctrl check, zero '--' cells, and bar-chart order."""
    verified = verify_ledger(hub_dir)
    charter = verified["charter"]
    entries = verified["entries"]
    experiment_mode = charter.get("experiment_mode") or DEFAULT_EXPERIMENT_MODE
    primary_metric, direction = _primary_metric_info(charter)

    errors: list[str] = []
    warnings: list[str] = []
    if not verified["ok"]:
        errors.extend(f"ledger: {e}" for e in verified["errors"])

    baseline_trials = [e for e in entries if e.get("trial_role") == "baseline" and e.get("status") == "ok"]
    cand_ok = [
        e for e in entries
        if e.get("candidate_id") == candidate_id
        and e.get("trial_role") in ("candidate", "tune", "redesign")
        and e.get("status") == "ok"
    ]
    ablation_trials = [
        e for e in entries
        if e.get("candidate_id") == candidate_id
        and e.get("trial_role") == "ablation"
        and e.get("status") == "ok"
    ]
    s2_full_ablation_trials = [
        e for e in entries
        if e.get("candidate_id") == candidate_id
        and e.get("stage") == "S2_full_ablation"
        and e.get("status") == "ok"
    ]
    if experiment_mode == "full_train_first":
        non_full_abl = [
            e["trial_id"]
            for e in (cand_ok + ablation_trials)
            if e.get("stage") != "S1_sanity"
            and e.get("split") != "train"
            and e.get("full_training") is False
        ]
        if non_full_abl:
            errors.append(
                f"NON_FULL_TRAINING_RUN: full_train_first mode forbids full_training=false on ablation/candidate trial(s): {non_full_abl}"
            )
    ctrl_trials = [
        e for e in entries
        if (e.get("candidate_id") == candidate_id or e.get("candidate_id") == "baseline")
        and e.get("status") == "ok"
        and (
            e.get("trial_role") == "placebo"
            or "ctrl" in str(e.get("notes") or "").lower()
            or any("ctrl" in str(m).lower() for m in (e.get("active_modules") or []))
        )
    ]

    if not baseline_trials:
        errors.append("MISSING_BASELINE: no status=='ok' baseline trial in ledger")
    if not cand_ok:
        errors.append(f"MISSING_FULL_MODEL: no status=='ok' full candidate trial for '{candidate_id}'")

    # Determine full module set from full candidate trials
    full_modules: list[str] = []
    for t in reversed(cand_ok):
        mods = t.get("active_modules")
        if isinstance(mods, list) and mods:
            full_modules = [str(m) for m in mods]
            break

    # Validate progressive or leave-one-out coverage across active_modules
    ablation_module_sets = [
        frozenset(str(m) for m in (t.get("active_modules") or []))
        for t in ablation_trials
    ]
    full_set = frozenset(full_modules)
    coverage_mode = "none"
    if len(full_modules) == 0:
        if not ablation_trials:
            warnings.append("NO_ACTIVE_MODULES_LISTED: cannot verify progressive/LOO module ablation coverage")
    elif len(full_modules) == 1:
        # Single module: baseline vs full suffices (plus optional ablation/ctrl)
        coverage_mode = "single_module_baseline_vs_full"
    else:
        # Check Leave-One-Out (w/o each module)
        loo_expected = [full_set - {m} for m in full_modules]
        has_loo = all(req in ablation_module_sets for req in loo_expected)
        # Check Progressive addition (sizes 1, 2, ..., k-1 nested chain)
        chain_sets = [frozenset(full_modules[:k]) for k in range(1, len(full_modules))]
        has_progressive = all(req in ablation_module_sets for req in chain_sets)
        # Also accept any valid permutation progressive chain of strict subsets sizes 1..k-1
        if not has_progressive:
            sizes_present = {len(s) for s in ablation_module_sets if s.issubset(full_set) and 0 < len(s) < len(full_set)}
            has_progressive = all(k in sizes_present for k in range(1, len(full_modules)))
        if has_loo and has_progressive:
            coverage_mode = "progressive_and_loo"
        elif has_loo:
            coverage_mode = "leave_one_out"
        elif has_progressive:
            coverage_mode = "progressive"
        else:
            errors.append(
                f"INCOMPLETE_ABLATION_COVERAGE: candidate '{candidate_id}' has {len(full_modules)} modules "
                f"({full_modules}) but ledger ablations cover neither progressive chain nor full leave-one-out"
            )

    if not ctrl_trials:
        warnings.append(
            "MISSING_PARAM_CTRL: no parameter-matched -Ctrl / placebo control trial found; recommended for top venues"
        )

    # Check if any intermediate ablation beats full model (excluding S1_sanity/train)
    cand_eval_ok = [e for e in cand_ok if e.get("stage") != "S1_sanity" and e.get("split") != "train"]
    full_mean = _mean_metric(cand_eval_ok or cand_ok, primary_metric)
    if full_mean is not None:
        for ab in ablation_trials:
            ab_val = (ab.get("metrics") or {}).get(primary_metric)
            if is_finite_number(ab_val):
                if _oriented_delta(float(ab_val), full_mean, direction) > 0:
                    warnings.append(
                        f"SUBMODULE_EXCEEDS_FULL: ablation trial '{ab['trial_id']}' ({ab_val}) exceeds full model mean ({full_mean:.4f}); report honestly in ablation analysis"
                    )

    # Optional table_blueprints.json ablation panel & 1:1 bar chart order checks
    table_checks: dict[str, Any] = {"checked": False, "ablation_tables": 0, "bar_alignment_checked": 0}
    if table_blueprints_path is not None:
        payload = load_json_file(table_blueprints_path, "table_blueprints.json")
        if not isinstance(payload, dict) or not isinstance(payload.get("tables"), list):
            raise InputError("table_blueprints.json must contain a 'tables' list")
        table_checks["checked"] = True
        for tbl in payload["tables"]:
            if not isinstance(tbl, dict):
                continue
            kind = str(tbl.get("kind") or tbl.get("table_kind") or tbl.get("table_type") or "").lower()
            if kind != "ablation":
                continue
            table_checks["ablation_tables"] += 1
            tid = str(tbl.get("table_id") or "tab:ablation")
            panels = _iter_table_panels(tbl)
            table_variants: list[str] = []
            for panel_label, blk in panels:
                cols = blk.get("columns") if isinstance(blk.get("columns"), list) else []
                metric_keys: list[str] = []
                metric_indices: list[tuple[int, str]] = []
                for c_idx, c in enumerate(cols):
                    if not isinstance(c, dict):
                        continue
                    crole = c.get("role")
                    cdir = c.get("direction")
                    is_metric = (crole == "metric") if crole is not None else (cdir in ("higher", "lower") or bool(c.get("metric_name")))
                    if is_metric:
                        if isinstance(c.get("key"), str):
                            metric_keys.append(c["key"])
                        metric_indices.append((c_idx, str(c.get("key") or c.get("metric_name") or c.get("header") or c.get("label") or c_idx)))
                rows = blk.get("rows") if isinstance(blk.get("rows"), list) else []
                for r_idx, row in enumerate(rows):
                    if not isinstance(row, dict):
                        continue
                    vname = str(row.get("method") or row.get("name") or row.get("label") or f"row_{r_idx}")
                    table_variants.append(vname)
                    cells = row.get("cells")
                    if isinstance(cells, dict):
                        keys = metric_keys or list(cells.keys())
                        for mk in keys:
                            if mk not in cells or _cell_is_blank_or_dash(cells.get(mk)):
                                errors.append(
                                    f"ABLATION_BLANK_OR_DASH_CELL ({tid}[{panel_label}]): variant '{vname}' metric '{mk}' is blank/'--'"
                                )
                    elif isinstance(cells, list):
                        offset = 1 if (len(cols) > 0 and len(cells) == len(cols) - 1) else 0
                        for c_idx, mlabel in metric_indices:
                            list_idx = c_idx - offset
                            val = cells[list_idx] if 0 <= list_idx < len(cells) else None
                            if _cell_is_blank_or_dash(val):
                                errors.append(
                                    f"ABLATION_BLANK_OR_DASH_CELL ({tid}[{panel_label}]): variant '{vname}' metric '{mlabel}' is blank/'--'"
                                )
                    else:
                        errors.append(
                            f"ABLATION_BLANK_OR_DASH_CELL ({tid}[{panel_label}]): variant '{vname}' missing cells"
                        )
                # Panel-level chart alignment
                if isinstance(blk.get("paired_bar_chart_variants"), list):
                    table_checks["bar_alignment_checked"] += 1
                    panel_variants = [str(r.get("method") or r.get("name") or r.get("label") or "") for r in rows if isinstance(r, dict)]
                    chart_vars = [str(x) for x in blk["paired_bar_chart_variants"]]
                    if panel_variants != chart_vars:
                        errors.append(
                            f"ABLATION_CHART_ORDER_MISMATCH ({tid}[{panel_label}]): table={panel_variants} != bar_chart={chart_vars}"
                        )
            # Table-level chart alignment
            if isinstance(tbl.get("paired_bar_chart_variants"), list):
                table_checks["bar_alignment_checked"] += 1
                chart_vars = [str(x) for x in tbl["paired_bar_chart_variants"]]
                if table_variants != chart_vars:
                    errors.append(
                        f"ABLATION_CHART_ORDER_MISMATCH ({tid}): table={table_variants} != bar_chart={chart_vars}"
                    )

    return {
        "schema_version": "1.0",
        "ok": len(errors) == 0,
        "experiment_mode": experiment_mode,
        "candidate_id": candidate_id,
        "full_modules": full_modules,
        "coverage_mode": coverage_mode,
        "baseline_trial_ids": [t["trial_id"] for t in baseline_trials],
        "full_trial_ids": [t["trial_id"] for t in cand_ok],
        "ablation_trial_ids": [t["trial_id"] for t in ablation_trials],
        "s2_full_ablation_trial_ids": [t["trial_id"] for t in s2_full_ablation_trials],
        "ctrl_trial_ids": [t["trial_id"] for t in ctrl_trials],
        "table_checks": table_checks,
        "errors": errors,
        "warnings": warnings,
    }


def _verify_log_ref(hub_dir: Path, log_ref: str, repo_root: Path | None) -> tuple[bool, str]:
    m = LOG_REF_RE.fullmatch(log_ref.strip())
    if not m:
        return False, f"malformed log_ref '{log_ref}'"
    raw_path = m.group("path")
    resolved = resolve_artifact_path(hub_dir, raw_path, repo_root)
    if resolved is None:
        return False, f"log_ref file not found: '{raw_path}'"
    start_s, end_s = m.group("start"), m.group("end")
    if start_s is not None:
        start_ln = int(start_s)
        end_ln = int(end_s) if end_s is not None else start_ln
        total_lines = len(resolved.read_text(encoding="utf-8", errors="replace").splitlines())
        if start_ln < 1 or end_ln < start_ln or end_ln > total_lines:
            return False, f"log_ref line range L{start_ln}-L{end_ln} out of bounds for {raw_path} ({total_lines} lines)"
    return True, str(resolved)


def _audit_originality(
    audit: Any,
    *,
    venue_tier: str = "CCF-A",
) -> dict[str, Any]:
    """Deterministically audit originality, anti-derivative differentiation, coupling depth, and backbone-swap confound."""
    if not isinstance(audit, dict):
        raise InputError("originality_audit must be an object")

    closest = audit.get("closest_prior_work")
    if not isinstance(closest, str) or not closest.strip():
        raise InputError("originality_audit.closest_prior_work must be a non-empty string")

    coupling = audit.get("mechanism_coupling_depth")
    if coupling not in VALID_COUPLING_DEPTHS:
        raise InputError(
            f"originality_audit.mechanism_coupling_depth must be one of {VALID_COUPLING_DEPTHS}, got {coupling!r}"
        )

    bb_controlled = audit.get("backbone_swap_confound_controlled")
    if not isinstance(bb_controlled, bool):
        raise InputError("originality_audit.backbone_swap_confound_controlled must be a boolean")

    novelty = audit.get("novelty_verdict")
    if novelty not in VALID_NOVELTY_VERDICTS:
        raise InputError(
            f"originality_audit.novelty_verdict must be one of {VALID_NOVELTY_VERDICTS}, got {novelty!r}"
        )

    diff_matrix = audit.get("differentiation_matrix")
    if not isinstance(diff_matrix, list):
        raise InputError("originality_audit.differentiation_matrix must be a list")

    valid_diffs = 0
    for idx, row in enumerate(diff_matrix):
        if not isinstance(row, dict):
            raise InputError(f"originality_audit.differentiation_matrix[{idx}] must be an object")
        req_ok = all(
            isinstance(row.get(k), str) and len(row[k].strip()) >= 3
            for k in ("dimension", "closest_prior_work", "ours", "why_not_incremental")
        )
        if req_ok:
            valid_diffs += 1

    blocking_reasons: list[str] = []
    warnings: list[str] = []

    if valid_diffs < 3:
        blocking_reasons.append(
            f"INSUFFICIENT_DIFFERENTIATION_MATRIX: originality_audit requires >= 3 complete differentiation dimensions vs '{closest.strip()}' (found {valid_diffs})"
        )
    if not bb_controlled:
        blocking_reasons.append(
            "BACKBONE_SWAP_CONFOUND_UNCONTROLLED: same-backbone baseline control is missing, leaving gains confounded by backbone generation gap"
        )
    if novelty == "INCREMENTAL_HIGH_RISK":
        blocking_reasons.append(
            f"ORIGINALITY_INCREMENTAL_HIGH_RISK: originality_audit marked method as high incremental/derivative risk relative to '{closest.strip()}'"
        )
    if coupling == "loose_auxiliary_head" and venue_tier.upper() == "CCF-A":
        blocking_reasons.append(
            f"LOOSE_AUXILIARY_HEAD_ON_CCFA: mechanism_coupling_depth='loose_auxiliary_head' is insufficient for CCF-A target; upgrade to optimization_coupled or paradigm_shift"
        )
    elif coupling == "inference_only_hook" and venue_tier.upper() == "CCF-A":
        warnings.append(
            "mechanism_coupling_depth='inference_only_hook' carries reviewer incremental-novelty risk on CCF-A; consider coupling the mechanism into training optimization/credit assignment"
        )
    if novelty == "MODERATE_NEEDS_COUPLING":
        warnings.append(
            "novelty_verdict='MODERATE_NEEDS_COUPLING': strengthen algorithmic coupling beyond the closest prior work before final top-venue submission"
        )

    return {
        "ok": len(blocking_reasons) == 0,
        "closest_prior_work": closest.strip(),
        "mechanism_coupling_depth": coupling,
        "backbone_swap_confound_controlled": bb_controlled,
        "novelty_verdict": novelty,
        "differentiation_dimensions_valid": valid_diffs,
        "blocking_reasons": blocking_reasons,
        "warnings": warnings,
    }


def _find_direct_port_violations(charter_obj: dict[str, Any], verdict_obj: dict[str, Any] | None = None) -> list[str]:
    """Detect forbidden direct copy-paste ports (`design_origin == 'direct_port_forbidden'`) on charter or verdict."""
    hits: list[str] = []
    if isinstance(verdict_obj, dict) and verdict_obj.get("design_origin") == "direct_port_forbidden":
        hits.append(
            "DIRECT_PORT_FORBIDDEN: verdict declares design_origin='direct_port_forbidden'; "
            "innovation modules must be self-designed, never direct copy-paste ports"
        )
    if not isinstance(charter_obj, dict):
        return hits
    for idx, cand in enumerate(charter_obj.get("candidate_queue") or []):
        if isinstance(cand, dict) and cand.get("design_origin") == "direct_port_forbidden":
            cid = cand.get("candidate_id") or f"candidate_{idx}"
            hits.append(
                f"DIRECT_PORT_FORBIDDEN: charter candidate_queue[{idx}] ({cid}) has design_origin='direct_port_forbidden'; "
                "innovation modules may draw inspiration from surveyed papers but must be self-designed"
            )
    for idx, pp in enumerate(charter_obj.get("painpoint_targets") or []):
        if not isinstance(pp, dict):
            continue
        pp_id = pp.get("painpoint_id") or f"PP-{idx + 1}"
        pm = pp.get("primary_method")
        if isinstance(pm, dict) and pm.get("design_origin") == "direct_port_forbidden":
            hits.append(
                f"DIRECT_PORT_FORBIDDEN: charter painpoint_targets[{idx}] ({pp_id}) primary_method "
                "has design_origin='direct_port_forbidden'"
            )
        for b_idx, bm in enumerate(pp.get("backup_methods") or []):
            if isinstance(bm, dict) and bm.get("design_origin") == "direct_port_forbidden":
                hits.append(
                    f"DIRECT_PORT_FORBIDDEN: charter painpoint_targets[{idx}] ({pp_id}) backup_methods[{b_idx}] "
                    "has design_origin='direct_port_forbidden'"
                )
    return hits


def _evaluate_pre_experiment_review(hub_dir: Path, verdict: dict[str, Any]) -> dict[str, Any]:
    """Validate Phase-A pre-experiment reviewer critique (before launching full training)."""
    if verdict.get("schema_version") is not None and verdict["schema_version"] not in VALID_SCHEMA_VERSIONS:
        raise InputError(
            f"Unsupported verdict schema_version {verdict['schema_version']!r} (expected one of {VALID_SCHEMA_VERSIONS})"
        )

    candidate_id = verdict.get("candidate_id")
    if candidate_id is None:
        candidate_id = "plan"
    elif not isinstance(candidate_id, str) or not candidate_id.strip():
        raise InputError("pre_experiment verdict 'candidate_id' must be a non-empty string")

    round_num = verdict.get("round", 1)
    if not isinstance(round_num, int) or isinstance(round_num, bool) or round_num < 1:
        raise InputError("pre_experiment verdict 'round' must be an integer >= 1")

    proposed = verdict.get("proposed_decision") or verdict.get("decision") or verdict.get("verdict")
    if proposed not in PRE_EXPERIMENT_DECISIONS:
        raise InputError(
            f"pre_experiment verdict decision {proposed!r} must be one of {PRE_EXPERIMENT_DECISIONS}"
        )

    errors: list[str] = []
    warnings: list[str] = []

    # Load optional charter early so v1.3 enforcement & direct_port_forbidden checks apply cleanly
    charter_path = hub_dir / "experiment_charter.json"
    charter_obj: dict[str, Any] = {}
    if charter_path.is_file():
        try:
            raw_ch = load_json_file(charter_path, "experiment_charter.json")
            if isinstance(raw_ch, dict):
                charter_obj = raw_ch
        except InputError:
            pass

    is_v14 = (verdict.get("schema_version") == "1.4") or (charter_obj.get("schema_version") == "1.4")
    is_v13 = is_v14 or (verdict.get("schema_version") == "1.3") or (charter_obj.get("schema_version") == "1.3")

    # 1. Plain-language summary required
    plain_summary = verdict.get("plain_language_summary")
    plain_ok = isinstance(plain_summary, str) and len(plain_summary.strip()) >= 10
    if not plain_ok:
        errors.append(
            "MISSING_PLAIN_LANGUAGE_SUMMARY: pre_experiment review must provide a non-empty plain_language_summary (>= 10 chars)"
        )

    # 2. Mechanism rationale explaining why chosen backbone+modules work & solve painpoints (+ v1.3 3 core questions)
    rationales = verdict.get("why_effective_and_solves_painpoints")
    if rationales is None:
        rationales = verdict.get("per_painpoint_rationale")
    valid_rationales = 0
    three_questions_ok = True
    if not isinstance(rationales, list) or len(rationales) == 0:
        three_questions_ok = not is_v13
        errors.append(
            "MISSING_EFFECTIVENESS_RATIONALE: pre_experiment review must include non-empty why_effective_and_solves_painpoints[]"
        )
    else:
        for idx, item in enumerate(rationales):
            if not isinstance(item, dict):
                if is_v13:
                    three_questions_ok = False
                errors.append(f"why_effective_and_solves_painpoints[{idx}] must be an object")
                continue
            pp_id = item.get("painpoint_id") or item.get("painpoint")
            mod_name = item.get("module_name") or item.get("module") or item.get("method")
            mech = (
                item.get("mechanism_why_effective")
                or item.get("why_effective")
                or item.get("rationale")
                or item.get("explanation")
            )
            emp = item.get("empirical_check") or item.get("verification_plan") or item.get("how_to_verify")
            missing_parts = []
            if not isinstance(pp_id, str) or not pp_id.strip():
                missing_parts.append("painpoint_id")
            if not isinstance(mod_name, str) or not mod_name.strip():
                missing_parts.append("module_name")
            if not isinstance(mech, str) or len(mech.strip()) < 5:
                missing_parts.append("mechanism_why_effective")
            if missing_parts:
                errors.append(
                    f"INCOMPLETE_PAINPOINT_RATIONALE: why_effective_and_solves_painpoints[{idx}] missing {', '.join(missing_parts)}"
                )
            else:
                valid_rationales += 1
                if not isinstance(emp, str) or len(emp.strip()) < 3:
                    warnings.append(
                        f"why_effective_and_solves_painpoints[{idx}] ({pp_id}) omits optional empirical_check"
                    )
            if is_v13:
                math_val = item.get("math_justification") or item.get("math_formulation")
                better_val = item.get("why_better_than_prior")
                missed_val = item.get("why_others_missed_or_failed")
                if not isinstance(math_val, str) or len(math_val.strip()) < 5:
                    three_questions_ok = False
                    errors.append(
                        f"MISSING_MATH_JUSTIFICATION: why_effective_and_solves_painpoints[{idx}] "
                        "must provide math_justification (or math_formulation, >= 5 chars)"
                    )
                if not isinstance(better_val, str) or len(better_val.strip()) < 5:
                    three_questions_ok = False
                    errors.append(
                        f"MISSING_WHY_BETTER_THAN_PRIOR: why_effective_and_solves_painpoints[{idx}] "
                        "must answer why_better_than_prior (>= 5 chars)"
                    )
                if not isinstance(missed_val, str) or len(missed_val.strip()) < 5:
                    three_questions_ok = False
                    errors.append(
                        f"MISSING_WHY_OTHERS_MISSED: why_effective_and_solves_painpoints[{idx}] "
                        "must answer why_others_missed_or_failed (>= 5 chars)"
                    )

    # 3. Compatibility risks OR specialist reviewer findings required (without demanding post-run trial_ids)
    compat_risks = verdict.get("compatibility_risks")
    has_compat_risks = isinstance(compat_risks, list) and len(compat_risks) > 0
    reviews = verdict.get("specialist_reviews")
    if reviews is None:
        reviews = verdict.get("committee_reviews")
    reviewer_findings_count = 0
    unresolved_blockers: list[dict[str, Any]] = []
    if isinstance(reviews, list):
        for rev in reviews:
            if not isinstance(rev, dict):
                continue
            rid = str(rev.get("reviewer_id") or rev.get("specialist_id") or "")
            findings = rev.get("findings")
            if findings is None:
                findings = rev.get("concerns") or []
            if isinstance(findings, list):
                for f in findings:
                    reviewer_findings_count += 1
                    if isinstance(f, dict):
                        sev = str(f.get("severity") or "").upper()
                        if sev == "BLOCKER" and not bool(f.get("resolved", False)):
                            unresolved_blockers.append({
                                "reviewer_id": rid,
                                "issue_id": f.get("issue_id"),
                                "severity": sev,
                                "message": f.get("description") or f.get("message") or "",
                            })
    for bf in verdict.get("blocking_issues") or []:
        if isinstance(bf, dict) and not bool(bf.get("resolved", False)):
            unresolved_blockers.append({
                "reviewer_id": "AC_meta_synthesizer",
                "issue_id": bf.get("issue_id"),
                "severity": str(bf.get("severity") or "BLOCKER").upper(),
                "message": bf.get("description") or bf.get("message") or "",
            })

    if not has_compat_risks and reviewer_findings_count == 0:
        errors.append(
            "MISSING_COMPATIBILITY_RISKS_OR_FINDINGS: pre_experiment review must provide compatibility_risks[] or reviewer findings"
        )

    # Optional dimension_scores validation if supplied
    aggregate_score: float | None = None
    dim_scores_raw = verdict.get("dimension_scores")
    if isinstance(dim_scores_raw, dict):
        dim_scores: dict[str, float] = {}
        for dim in DIMENSION_WEIGHTS:
            val = dim_scores_raw.get(dim)
            if not is_finite_number(val) or not (1.0 <= float(val) <= 10.0):
                raise InputError(f"dimension_scores['{dim}'] must be a finite number in [1.0, 10.0], got {val!r}")
            dim_scores[dim] = float(val)
        aggregate_score = round(10.0 * sum(dim_scores[k] * w for k, w in DIMENSION_WEIGHTS.items()), 2)

    # Charter painpoint coverage warnings
    if isinstance(charter_obj.get("painpoint_targets"), list) and isinstance(rationales, list):
        covered_ids = {
            str(item.get("painpoint_id") or item.get("painpoint") or "").strip()
            for item in rationales
            if isinstance(item, dict)
        }
        for pp in charter_obj["painpoint_targets"]:
            if isinstance(pp, dict) and pp.get("painpoint_id") and pp["painpoint_id"] not in covered_ids:
                warnings.append(
                    f"charter painpoint '{pp['painpoint_id']}' not explicitly cited in why_effective_and_solves_painpoints"
                )

    orig_raw = verdict.get("originality_audit")
    if orig_raw is None and isinstance(charter_obj.get("originality_audit"), dict):
        orig_raw = charter_obj["originality_audit"]
    if orig_raw is None and isinstance((charter_obj.get("pre_experiment_review") or {}).get("originality_audit"), dict):
        orig_raw = charter_obj["pre_experiment_review"]["originality_audit"]

    orig_result: dict[str, Any] | None = None
    pre_hard_vetoes: list[str] = []
    if orig_raw is not None:
        ac_syn_pre = verdict.get("ac_synthesis") if isinstance(verdict.get("ac_synthesis"), dict) else {}
        venue_tier_pre = str(
            ac_syn_pre.get("venue_tier_target")
            or ((charter_obj.get("upstream_research") or {}).get("venue_tier_target"))
            or "CCF-A"
        )
        orig_result = _audit_originality(orig_raw, venue_tier=venue_tier_pre)
        warnings.extend(orig_result["warnings"])
        if not orig_result["ok"]:
            pre_hard_vetoes.append("VETO_INCREMENTAL_OR_DERIVATIVE")
            errors.extend(orig_result["blocking_reasons"])

    # v1.3 direct_port_forbidden check on charter/verdict
    direct_port_hits = _find_direct_port_violations(charter_obj, verdict)
    if direct_port_hits:
        if "VETO_INCREMENTAL_OR_DERIVATIVE" not in pre_hard_vetoes:
            pre_hard_vetoes.append("VETO_INCREMENTAL_OR_DERIVATIVE")
        errors.extend(direct_port_hits)

    # v1.4 pre-experiment module_diagnostic_matrix[] & authenticity policy check
    raw_diag_rules: list[Any] = []
    if isinstance(charter_obj.get("module_diagnostic_matrix"), list):
        raw_diag_rules.extend(charter_obj["module_diagnostic_matrix"])
    if isinstance(verdict.get("module_diagnostic_matrix"), list):
        raw_diag_rules.extend(verdict["module_diagnostic_matrix"])

    valid_diag_rules = 0
    invalid_diag_rules = 0
    for rule in raw_diag_rules:
        if (
            isinstance(rule, dict)
            and isinstance(rule.get("component_name"), str)
            and rule["component_name"].strip()
            and isinstance(rule.get("expected_result_symptom"), str)
            and rule["expected_result_symptom"].strip()
            and isinstance(rule.get("identifiability_rule"), str)
            and rule["identifiability_rule"].strip()
        ):
            valid_diag_rules += 1
        else:
            invalid_diag_rules += 1

    diag_matrix_ok = True
    if is_v14:
        if valid_diag_rules < 1:
            diag_matrix_ok = False
            errors.append(
                "MISSING_MODULE_DIAGNOSTIC_MATRIX: v1.4 pre_experiment review requires module_diagnostic_matrix[] "
                "(in charter or verdict) with >= 1 valid rule specifying component_name, expected_result_symptom, "
                "and identifiability_rule"
            )
        elif invalid_diag_rules > 0:
            warnings.append(
                f"module_diagnostic_matrix contains {invalid_diag_rules} incomplete rule(s) missing component_name, "
                "expected_result_symptom, or identifiability_rule"
            )

    auth_pol = charter_obj.get("authenticity_vs_efficiency_policy")
    if isinstance(auth_pol, dict) and auth_pol.get("authenticity_overrides_efficiency") is False:
        errors.append(
            "AUTHENTICITY_POLICY_VIOLATION: charter authenticity_vs_efficiency_policy.authenticity_overrides_efficiency must be true"
        )

    can_approve = len(errors) == 0 and len(unresolved_blockers) == 0
    if can_approve and proposed == "APPROVE_LAUNCH":
        verified_decision = "APPROVE_LAUNCH"
    elif proposed in ("REVISE_COMBINATION", "SWITCH_TO_BACKUP"):
        verified_decision = proposed
    else:
        verified_decision = "REVISE_COMBINATION"

    return {
        "schema_version": "1.0",
        "review_phase": "pre_experiment",
        "ok": verified_decision == "APPROVE_LAUNCH",
        "can_pass": can_approve,
        "can_approve_launch": can_approve,
        "candidate_id": candidate_id,
        "round": round_num,
        "proposed_decision": proposed,
        "verified_decision": verified_decision,
        "aggregate_score": aggregate_score,
        "plain_language_summary_ok": plain_ok,
        "painpoints_rationale_count": valid_rationales,
        "reviewer_three_questions_ok": three_questions_ok,
        "module_diagnostic_matrix_ok": diag_matrix_ok,
        "module_diagnostic_rules_count": valid_diag_rules,
        "compatibility_risks_count": len(compat_risks) if isinstance(compat_risks, list) else 0,
        "reviewer_findings_count": reviewer_findings_count,
        "unresolved_major_count": len(unresolved_blockers),
        "unresolved_major_blockers": unresolved_blockers,
        "originality_audit": orig_result,
        "hard_vetoes": pre_hard_vetoes,
        "errors": errors,
        "warnings": warnings,
    }


def evaluate_review(hub_dir: Path, verdict_path: Path) -> dict[str, Any]:
    """Deterministically validate Reviewer Committee verdict (pre_experiment or post_experiment)."""
    verdict = load_json_file(verdict_path, "verdict JSON")
    if not isinstance(verdict, dict):
        raise InputError("verdict JSON must be an object")

    if verdict.get("schema_version") is not None and verdict["schema_version"] not in VALID_SCHEMA_VERSIONS:
        raise InputError(
            f"Unsupported verdict schema_version {verdict['schema_version']!r} (expected one of {VALID_SCHEMA_VERSIONS})"
        )

    review_phase = verdict.get("review_phase", "post_experiment")
    if review_phase not in VALID_REVIEW_PHASES:
        raise InputError(f"verdict review_phase {review_phase!r} must be one of {VALID_REVIEW_PHASES}")

    if review_phase == "pre_experiment":
        return _evaluate_pre_experiment_review(hub_dir, verdict)

    candidate_id = verdict.get("candidate_id")
    if not isinstance(candidate_id, str) or not candidate_id.strip():
        raise InputError("verdict missing required string 'candidate_id'")
    round_num = verdict.get("round")
    if not isinstance(round_num, int) or isinstance(round_num, bool) or round_num < 1:
        raise InputError("verdict missing required integer 'round' >= 1")

    proposed = verdict.get("proposed_decision") or verdict.get("decision")
    if proposed not in DECISIONS:
        raise InputError(f"verdict decision {proposed!r} must be one of {DECISIONS}")

    dim_scores_raw = verdict.get("dimension_scores")
    if not isinstance(dim_scores_raw, dict):
        raise InputError("verdict missing required 'dimension_scores' dict")
    dim_scores: dict[str, float] = {}
    for dim in DIMENSION_WEIGHTS:
        val = dim_scores_raw.get(dim)
        if not is_finite_number(val) or not (1.0 <= float(val) <= 10.0):
            raise InputError(f"dimension_scores['{dim}'] must be a finite number in [1.0, 10.0], got {val!r}")
        dim_scores[dim] = float(val)

    # Recompute exact weighted 100-pt score
    aggregate_score = round(
        10.0 * sum(dim_scores[k] * w for k, w in DIMENSION_WEIGHTS.items()),
        2,
    )
    min_dim_score = min(dim_scores.values())
    ac_syn = verdict.get("ac_synthesis") if isinstance(verdict.get("ac_synthesis"), dict) else {}
    pass_bar_score = float(verdict.get("pass_bar_score") or ac_syn.get("pass_threshold") or 80.0)

    verified = verify_ledger(hub_dir)
    charter = verified["charter"]
    by_id = verified["by_id"]
    entries = verified["entries"]
    repo_root = Path(charter["repo_root"]) if isinstance(charter.get("repo_root"), str) and charter.get("repo_root") else None

    goal_state: dict[str, Any] = {}
    gs_path = hub_dir / "goal_state.json"
    if gs_path.is_file():
        raw_gs = load_json_file(gs_path, "goal_state.json")
        if isinstance(raw_gs, dict):
            goal_state = raw_gs

    vetoes: dict[str, list[str]] = {}

    def add_veto(code: str, reason: str) -> None:
        if code not in HARD_VETO_CODES:
            raise InputError(f"unknown hard veto code: {code}")
        vetoes.setdefault(code, []).append(reason)

    # Inherit any explicit hard vetoes already flagged by committee
    for ev in verdict.get("hard_vetoes_triggered") or []:
        if isinstance(ev, str):
            add_veto(ev, "flagged explicitly by Reviewer Committee")
        elif isinstance(ev, dict) and isinstance(ev.get("code"), str):
            add_veto(ev["code"], str(ev.get("reason") or "flagged explicitly by Reviewer Committee"))

    # 1. VETO_INTEGRITY: ledger chain + log digests + S4/S5 dirty git + eval_manifest_sha256 + cited refs
    if not verified["ok"]:
        for err in verified["errors"]:
            add_veto("VETO_INTEGRITY", f"ledger verification failed: {err}")

    verdict_head_sha = verdict.get("ledger_head_sha256")
    if isinstance(verdict_head_sha, str) and verdict_head_sha and verdict_head_sha != verified["head_sha256"]:
        add_veto(
            "VETO_INTEGRITY",
            f"verdict ledger_head_sha256 ({verdict_head_sha}) does not match live ledger ({verified['head_sha256']})",
        )

    # Audit every cited trial_id & log_ref across specialist reviews
    reviews = verdict.get("specialist_reviews")
    if reviews is None:
        reviews = verdict.get("committee_reviews")
    if not isinstance(reviews, list) or not reviews:
        raise InputError("verdict must include non-empty 'specialist_reviews' or 'committee_reviews' list")

    cited_trials_checked = 0
    cited_logs_checked = 0
    unresolved_major_blockers: list[dict[str, Any]] = []
    reviewers_present: set[str] = set()

    for rev in reviews:
        if not isinstance(rev, dict):
            continue
        rid = str(rev.get("reviewer_id") or rev.get("specialist_id") or "")
        if rid:
            reviewers_present.add(rid)
        for vr in rev.get("vetoes_raised") or []:
            if isinstance(vr, str):
                add_veto(vr, f"raised by {rid or 'specialist'}")
        findings = rev.get("findings")
        if findings is None:
            findings = rev.get("concerns") or []
        for f in findings:
            if not isinstance(f, dict):
                continue
            sev = str(f.get("severity") or "").upper()
            resolved = bool(f.get("resolved", False))
            if sev in ("MAJOR", "BLOCKER") and not resolved:
                unresolved_major_blockers.append({
                    "reviewer_id": rid,
                    "issue_id": f.get("issue_id"),
                    "severity": sev,
                    "message": f.get("description") or f.get("message") or f.get("claim_affected") or f.get("required_action") or "",
                })
            tids = f.get("trial_ids") if isinstance(f.get("trial_ids"), list) else f.get("evidence_trial_ids") or []
            lrefs = f.get("log_refs") if isinstance(f.get("log_refs"), list) else []
            for tid in tids:
                cited_trials_checked += 1
                if not isinstance(tid, str) or tid not in by_id:
                    add_veto("VETO_INTEGRITY", f"finding cites non-existent trial_id '{tid}'")
            for lref in lrefs:
                cited_logs_checked += 1
                if not isinstance(lref, str):
                    add_veto("VETO_INTEGRITY", f"invalid non-string log_ref {lref!r}")
                else:
                    ok_ref, detail = _verify_log_ref(hub_dir, lref, repo_root)
                    if not ok_ref:
                        add_veto("VETO_INTEGRITY", detail)

    # Top-level blocking_issues findings audit (schema compliance)
    for bf in verdict.get("blocking_issues") or []:
        if not isinstance(bf, dict):
            continue
        if not bool(bf.get("resolved", False)):
            unresolved_major_blockers.append({
                "reviewer_id": "AC_meta_synthesizer",
                "issue_id": bf.get("issue_id"),
                "severity": str(bf.get("severity") or "BLOCKER").upper(),
                "message": bf.get("description") or bf.get("message") or "",
            })
        for tid in bf.get("trial_ids") or []:
            cited_trials_checked += 1
            if not isinstance(tid, str) or tid not in by_id:
                add_veto("VETO_INTEGRITY", f"blocking_issue cites non-existent trial_id '{tid}'")
        for lref in bf.get("log_refs") or []:
            cited_logs_checked += 1
            if not isinstance(lref, str):
                add_veto("VETO_INTEGRITY", f"invalid non-string log_ref {lref!r}")
            else:
                ok_ref, detail = _verify_log_ref(hub_dir, lref, repo_root)
                if not ok_ref:
                    add_veto("VETO_INTEGRITY", detail)

    # Top-level evidence_trial_ids / log_refs if present
    for tid in verdict.get("evidence_trial_ids") or []:
        cited_trials_checked += 1
        if not isinstance(tid, str) or tid not in by_id:
            add_veto("VETO_INTEGRITY", f"verdict cites non-existent trial_id '{tid}'")
    for lref in verdict.get("log_refs") or []:
        cited_logs_checked += 1
        if not isinstance(lref, str):
            add_veto("VETO_INTEGRITY", f"invalid non-string log_ref {lref!r}")
        else:
            ok_ref, detail = _verify_log_ref(hub_dir, lref, repo_root)
            if not ok_ref:
                add_veto("VETO_INTEGRITY", detail)

    q = verdict.get("quantitative_checks") if isinstance(verdict.get("quantitative_checks"), dict) else {}
    if q.get("test_set_tuning_detected") is True or q.get("data_leakage_detected") is True:
        add_veto("VETO_INTEGRITY", "test-set tuning or data leakage flagged in quantitative_checks")
    if q.get("git_clean_verified") is False or q.get("eval_manifest_verified") is False:
        add_veto("VETO_INTEGRITY", "git_clean_verified or eval_manifest_verified is false")

    # 2. VETO_PLACEBO_FAIL
    if q.get("placebo_passed") is False:
        add_veto("VETO_PLACEBO_FAIL", "candidate failed equal-parameter placebo check")
    if q.get("scramble_passed") is False:
        add_veto("VETO_PLACEBO_FAIL", "candidate failed key-signal scramble check")

    # 3. VETO_INCOMPATIBLE
    if q.get("overall_compatible") is False or q.get("compat_passed") is False:
        add_veto("VETO_INCOMPATIBLE", "backbone compatibility report failed")
    compat_ref = q.get("compatibility_report_ref")
    if isinstance(compat_ref, str) and compat_ref.strip():
        cpath = resolve_artifact_path(hub_dir, compat_ref, repo_root)
        if cpath is None:
            add_veto("VETO_INTEGRITY", f"compatibility_report_ref not found: {compat_ref}")
        else:
            crep = load_json_file(cpath, "compatibility_report")
            if isinstance(crep, dict) and crep.get("overall_compatible") is False:
                add_veto("VETO_INCOMPATIBLE", f"referenced compatibility report ({compat_ref}) failed")

    # 4. VETO_STAT_INSIGNIFICANT
    alpha = float(q.get("alpha", 0.05))
    min_delta = float(((charter.get("metrics_spec") or {}).get("primary") or {}).get("min_meaningful_delta", 0.0))
    if q.get("ci95_excludes_zero") is False:
        add_veto("VETO_STAT_INSIGNIFICANT", "paired bootstrap 95% CI includes 0")
    ci95 = q.get("ci95")
    if isinstance(ci95, list) and len(ci95) == 2 and all(is_finite_number(x) for x in ci95):
        if float(ci95[0]) <= 0.0 <= float(ci95[1]):
            add_veto("VETO_STAT_INSIGNIFICANT", f"paired bootstrap 95% CI {ci95} includes 0")
    if is_finite_number(q.get("p_value")) and float(q["p_value"]) >= alpha:
        add_veto("VETO_STAT_INSIGNIFICANT", f"p_value={q['p_value']} >= alpha={alpha}")
    if is_finite_number(q.get("primary_metric_delta")) and float(q["primary_metric_delta"]) < min_delta:
        add_veto(
            "VETO_STAT_INSIGNIFICANT",
            f"primary_metric_delta={q['primary_metric_delta']} < min_meaningful_delta={min_delta}",
        )
    if q.get("painpoint_slice_verified") is False:
        add_veto("VETO_STAT_INSIGNIFICANT", "painpoint slice improvement not verified")

    # 5. VETO_UNFAIR_BUDGET
    if q.get("fair_budget_verified") is False:
        add_veto("VETO_UNFAIR_BUDGET", "unfair compute/data/call budget relative to baseline")

    # 6. VETO_PHACKING_LIMIT (budgets & test_evals from charter + goal_state + ledger)
    budget = charter.get("goal_budget") if isinstance(charter.get("goal_budget"), dict) else {}
    proto = charter.get("evaluation_protocol") if isinstance(charter.get("evaluation_protocol"), dict) else {}
    counters = goal_state.get("counters") if isinstance(goal_state.get("counters"), dict) else {}
    used = goal_state.get("budget_used") if isinstance(goal_state.get("budget_used"), dict) else {}

    max_test_evals = int(proto.get("max_test_evals", 2))
    ledger_test_evals = sum(
        1
        for e in entries
        if e.get("candidate_id") == candidate_id and e.get("split") == "test" and e.get("status") == "ok"
    )
    test_evals = max(int(counters.get("test_evals", 0)), ledger_test_evals)
    if test_evals > max_test_evals:
        add_veto("VETO_PHACKING_LIMIT", f"test_evals={test_evals} exceeds max_test_evals={max_test_evals}")

    global_budget_exhausted = False
    if "max_total_trials" in budget and int(counters.get("total_trials", len(entries))) > int(budget["max_total_trials"]):
        global_budget_exhausted = True
        add_veto("VETO_PHACKING_LIMIT", "total_trials exceeds charter max_total_trials")
    if "max_global_review_rounds" in budget and max(int(counters.get("review_rounds_global", 0)), round_num) > int(budget["max_global_review_rounds"]):
        global_budget_exhausted = True
        add_veto("VETO_PHACKING_LIMIT", "global review rounds exceeds max_global_review_rounds")
    if "max_gpu_hours" in budget and float(used.get("gpu_hours", 0.0)) > float(budget["max_gpu_hours"]):
        global_budget_exhausted = True
        add_veto("VETO_PHACKING_LIMIT", "gpu_hours exceeds max_gpu_hours")
    if "max_wall_hours" in budget and float(used.get("wall_hours", 0.0)) > float(budget["max_wall_hours"]):
        global_budget_exhausted = True
        add_veto("VETO_PHACKING_LIMIT", "wall_hours exceeds max_wall_hours")

    per_cand_review_limit_hit = False
    if "max_review_rounds_per_candidate" in budget and round_num > int(budget["max_review_rounds_per_candidate"]):
        per_cand_review_limit_hit = True
        add_veto(
            "VETO_PHACKING_LIMIT",
            f"candidate review round {round_num} exceeds max_review_rounds_per_candidate={budget['max_review_rounds_per_candidate']}",
        )
    if "max_tune_trials_per_candidate" in budget and int(counters.get("tune_trials", 0)) > int(budget["max_tune_trials_per_candidate"]):
        per_cand_review_limit_hit = True
        add_veto(
            "VETO_PHACKING_LIMIT",
            f"tune_trials={counters.get('tune_trials')} exceeds max_tune_trials_per_candidate={budget['max_tune_trials_per_candidate']}",
        )

    # 7. VETO_INCOMPLETE_EVIDENCE
    min_seeds_full = int(proto.get("min_seeds_full", 3))
    cand_full_seeds = {
        e["seed"]
        for e in entries
        if e.get("candidate_id") == candidate_id
        and e.get("stage") in ("S4_full_multiseed", "S5_ablation_stress")
        and e.get("trial_role") in ("candidate", "tune", "redesign")
        and e.get("status") == "ok"
        and isinstance(e.get("seed"), int)
    }
    seeds_completed = int(q.get("seeds_completed", len(cand_full_seeds)))
    if proposed == "PASS":
        if seeds_completed < min_seeds_full:
            add_veto(
                "VETO_INCOMPLETE_EVIDENCE",
                f"seeds_completed={seeds_completed} < min_seeds_full={min_seeds_full}",
            )
        if q.get("six_table_rules_ok") is False:
            add_veto("VETO_INCOMPLETE_EVIDENCE", "six_table_rules_ok is false")
        missing_specialists = [s for s in REQUIRED_SPECIALISTS if s not in reviewers_present]
        if missing_specialists:
            add_veto(
                "VETO_INCOMPLETE_EVIDENCE",
                f"missing required specialist review(s) for PASS: {missing_specialists}",
            )
    elif q.get("six_table_rules_ok") is False:
        add_veto("VETO_INCOMPLETE_EVIDENCE", "six_table_rules_ok is false")

    # 8. VETO_INCREMENTAL_OR_DERIVATIVE (v1.2 originality, coupling depth, backbone-swap confound + v1.3 direct_port & 3-questions + v1.4)
    is_v14 = (verdict.get("schema_version") == "1.4") or (charter.get("schema_version") == "1.4")
    is_v13 = is_v14 or (verdict.get("schema_version") == "1.3") or (charter.get("schema_version") == "1.3")
    post_orig_result: dict[str, Any] | None = None
    if q.get("same_backbone_baseline_verified") is False:
        add_veto(
            "VETO_INCREMENTAL_OR_DERIVATIVE",
            "same_backbone_baseline_verified is false: backbone generation-gap confound is uncontrolled",
        )
    if verdict.get("originality_audit") is not None:
        venue_tier_post = str(
            ac_syn.get("venue_tier_target")
            or ((charter.get("upstream_research") or {}).get("venue_tier_target"))
            or "CCF-A"
        )
        post_orig_result = _audit_originality(verdict["originality_audit"], venue_tier=venue_tier_post)
        for reason in post_orig_result["blocking_reasons"]:
            add_veto("VETO_INCREMENTAL_OR_DERIVATIVE", reason)

    for dp_hit in _find_direct_port_violations(charter, verdict):
        add_veto("VETO_INCREMENTAL_OR_DERIVATIVE", dp_hit)

    if is_v13:
        post_rationales = verdict.get("why_effective_and_solves_painpoints")
        if not isinstance(post_rationales, list) or len(post_rationales) == 0:
            add_veto(
                "VETO_INCOMPLETE_EVIDENCE",
                "v1.3 post_experiment verdict must include non-empty why_effective_and_solves_painpoints[] answering the Reviewer's 3 Core Questions",
            )
        else:
            for idx, item in enumerate(post_rationales):
                if not isinstance(item, dict):
                    add_veto("VETO_INCOMPLETE_EVIDENCE", f"why_effective_and_solves_painpoints[{idx}] must be an object")
                    continue
                mech = (
                    item.get("mechanism_why_effective")
                    or item.get("why_effective")
                    or item.get("rationale")
                    or item.get("explanation")
                )
                math_val = item.get("math_justification") or item.get("math_formulation")
                better_val = item.get("why_better_than_prior")
                missed_val = item.get("why_others_missed_or_failed")
                if not isinstance(mech, str) or len(mech.strip()) < 5:
                    add_veto(
                        "VETO_INCOMPLETE_EVIDENCE",
                        f"why_effective_and_solves_painpoints[{idx}] missing mechanism_why_effective",
                    )
                if not isinstance(math_val, str) or len(math_val.strip()) < 5:
                    add_veto(
                        "VETO_INCOMPLETE_EVIDENCE",
                        f"MISSING_MATH_JUSTIFICATION: why_effective_and_solves_painpoints[{idx}] missing math_justification",
                    )
                if not isinstance(better_val, str) or len(better_val.strip()) < 5:
                    add_veto(
                        "VETO_INCREMENTAL_OR_DERIVATIVE",
                        f"MISSING_WHY_BETTER_THAN_PRIOR: why_effective_and_solves_painpoints[{idx}] missing why_better_than_prior",
                    )
                if not isinstance(missed_val, str) or len(missed_val.strip()) < 5:
                    add_veto(
                        "VETO_INCREMENTAL_OR_DERIVATIVE",
                        f"MISSING_WHY_OTHERS_MISSED: why_effective_and_solves_painpoints[{idx}] missing why_others_missed_or_failed",
                    )
        if q.get("painpoint_visualization_verified") is False:
            add_veto(
                "VETO_INCOMPLETE_EVIDENCE",
                "painpoint mechanism visualization series not verified",
            )

    # v1.1 top_venue_readiness check (blocks PASS whenever ready_for_top_venue is False)
    tvr = verdict.get("top_venue_readiness")
    top_venue_ready: bool | None = None
    if tvr is not None:
        if not isinstance(tvr, dict):
            raise InputError("verdict.top_venue_readiness must be an object")
        if not isinstance(tvr.get("ready_for_top_venue"), bool):
            raise InputError("verdict.top_venue_readiness.ready_for_top_venue must be a boolean")
        if tvr.get("target_venue") is not None and (
            not isinstance(tvr["target_venue"], str) or not tvr["target_venue"].strip()
        ):
            raise InputError("verdict.top_venue_readiness.target_venue must be a non-empty string")
        if tvr.get("venue_type") is not None and tvr["venue_type"] not in VALID_VENUE_TYPES:
            raise InputError(
                f"verdict.top_venue_readiness.venue_type invalid: {tvr['venue_type']!r} (expected one of {VALID_VENUE_TYPES})"
            )
        if tvr.get("accept_bar_assessment") is not None and not isinstance(tvr["accept_bar_assessment"], str):
            raise InputError("verdict.top_venue_readiness.accept_bar_assessment must be a string")
        if tvr.get("remaining_gaps") is not None and not isinstance(tvr["remaining_gaps"], list):
            raise InputError("verdict.top_venue_readiness.remaining_gaps must be a list")
        top_venue_ready = tvr["ready_for_top_venue"]
        if top_venue_ready is False:
            gaps = [str(g) for g in (tvr.get("remaining_gaps") or [])]
            gap_note = f" (remaining_gaps: {'; '.join(gaps)})" if gaps else ""
            add_veto(
                "VETO_INCOMPLETE_EVIDENCE",
                f"top_venue_readiness.ready_for_top_venue is false{gap_note}",
            )

    # 9. v1.4 Evidence-First Module Fault Diagnosis audit
    mfd_raw = verdict.get("module_fault_diagnosis")
    mfd_warnings: list[str] = []
    mfd_status_counts: dict[str, int] = {s: 0 for s in VALID_MODULE_HEALTH_STATUSES}
    mfd_unresolved_faults: list[str] = []
    mfd_ungrounded_components: list[str] = []
    mfd_checked = False
    mfd_count = 0

    charter_rule_ids = {
        str(r["rule_id"]).strip()
        for r in (charter.get("module_diagnostic_matrix") or [])
        if isinstance(r, dict) and isinstance(r.get("rule_id"), str) and r["rule_id"].strip()
    }

    if mfd_raw is not None:
        if not isinstance(mfd_raw, list):
            raise InputError("verdict.module_fault_diagnosis must be a list")
        if len(mfd_raw) == 0:
            if is_v14:
                add_veto(
                    "VETO_INCOMPLETE_EVIDENCE",
                    "MISSING_MODULE_FAULT_DIAGNOSIS: v1.4 post_experiment review requires evidence-based module_fault_diagnosis[]",
                )
        else:
            mfd_checked = True
            mfd_count = len(mfd_raw)
            for idx, item in enumerate(mfd_raw):
                if not isinstance(item, dict):
                    raise InputError(f"verdict.module_fault_diagnosis[{idx}] must be an object")
                cname_raw = item.get("component_name")
                if not isinstance(cname_raw, str) or not cname_raw.strip():
                    raise InputError(f"verdict.module_fault_diagnosis[{idx}].component_name must be a non-empty string")
                cname = cname_raw.strip()
                hstatus = item.get("health_status")
                if hstatus not in VALID_MODULE_HEALTH_STATUSES:
                    raise InputError(
                        f"verdict.module_fault_diagnosis[{idx}].health_status invalid: {hstatus!r} "
                        f"(expected one of {VALID_MODULE_HEALTH_STATUSES})"
                    )
                mfd_status_counts[hstatus] += 1

                for req_txt_k in ("observed_symptom", "plain_root_cause", "targeted_fix"):
                    val_txt = item.get(req_txt_k)
                    if not isinstance(val_txt, str) or not val_txt.strip():
                        add_veto(
                            "VETO_INCOMPLETE_EVIDENCE",
                            f"INCOMPLETE_MODULE_DIAGNOSIS: module_fault_diagnosis[{idx}] ({cname}) missing non-empty '{req_txt_k}'",
                        )

                ev_tids = item.get("evidence_trial_ids")
                if ev_tids is not None and not isinstance(ev_tids, list):
                    raise InputError(f"verdict.module_fault_diagnosis[{idx}].evidence_trial_ids must be a list")
                ev_tids_list = ev_tids if isinstance(ev_tids, list) else []

                if hstatus in ("HEALTHY", "PARTIAL_FAULT", "FAULT_CONFIRMED") and len(ev_tids_list) == 0:
                    mfd_ungrounded_components.append(cname)
                    add_veto(
                        "VETO_INTEGRITY",
                        f"UNGROUNDED_MODULE_DIAGNOSIS: component '{cname}' marked '{hstatus}' without evidence_trial_ids",
                    )
                for tid in ev_tids_list:
                    cited_trials_checked += 1
                    if not isinstance(tid, str) or tid not in by_id:
                        if cname not in mfd_ungrounded_components:
                            mfd_ungrounded_components.append(cname)
                        add_veto(
                            "VETO_INTEGRITY",
                            f"UNGROUNDED_MODULE_DIAGNOSIS: component '{cname}' cites non-existent trial_id '{tid}'",
                        )

                lrefs = item.get("log_refs")
                if lrefs is not None:
                    if not isinstance(lrefs, list):
                        raise InputError(f"verdict.module_fault_diagnosis[{idx}].log_refs must be a list")
                    for lref in lrefs:
                        cited_logs_checked += 1
                        if not isinstance(lref, str):
                            add_veto(
                                "VETO_INTEGRITY",
                                f"UNGROUNDED_MODULE_DIAGNOSIS: component '{cname}' has invalid non-string log_ref {lref!r}",
                            )
                        else:
                            ok_ref, detail = _verify_log_ref(hub_dir, lref, repo_root)
                            if not ok_ref:
                                add_veto(
                                    "VETO_INTEGRITY",
                                    f"UNGROUNDED_MODULE_DIAGNOSIS: component '{cname}' {detail}",
                                )

                if hstatus == "FAULT_CONFIRMED" and not bool(item.get("resolved", False)):
                    mfd_unresolved_faults.append(cname)
                    add_veto(
                        "VETO_INCOMPATIBLE",
                        f"UNRESOLVED_MODULE_FAULT: component '{cname}' has confirmed fault",
                    )

                mrule = item.get("matched_rule_id")
                if (
                    isinstance(mrule, str)
                    and mrule.strip()
                    and charter_rule_ids
                    and mrule.strip() not in charter_rule_ids
                    and not bool(item.get("unexpected_clue", False))
                ):
                    mfd_warnings.append(
                        f"module_fault_diagnosis[{idx}] ({cname}): matched_rule_id '{mrule.strip()}' "
                        "not found in charter module_diagnostic_matrix[] and unexpected_clue is not true"
                    )
    elif is_v14:
        add_veto(
            "VETO_INCOMPLETE_EVIDENCE",
            "MISSING_MODULE_FAULT_DIAGNOSIS: v1.4 post_experiment review requires evidence-based module_fault_diagnosis[]",
        )

    module_fault_diagnosis_audit = {
        "checked": mfd_checked,
        "required": is_v14,
        "components_count": mfd_count,
        "status_counts": mfd_status_counts,
        "unresolved_confirmed_faults": mfd_unresolved_faults,
        "ungrounded_components": mfd_ungrounded_components,
        "warnings": mfd_warnings,
    }

    hard_veto_codes = sorted(vetoes.keys())
    can_pass = (
        len(hard_veto_codes) == 0
        and aggregate_score >= pass_bar_score
        and min_dim_score >= 7.0
        and len(unresolved_major_blockers) == 0
        and top_venue_ready is not False
    )

    # Check if more queued candidates exist in charter
    cqueue = charter.get("candidate_queue") if isinstance(charter.get("candidate_queue"), list) else []
    has_queued_candidates = any(
        isinstance(c, dict) and c.get("status") == "queued" and c.get("candidate_id") != candidate_id
        for c in cqueue
    )

    # Deterministic verdict routing
    if can_pass and proposed == "PASS":
        verified_decision = "PASS"
    else:
        if (
            "VETO_INTEGRITY" in vetoes
            or global_budget_exhausted
            or test_evals > max_test_evals
            or proposed == "ABORT_ESCALATE"
        ):
            verified_decision = "ABORT_ESCALATE"
        elif "VETO_PLACEBO_FAIL" in vetoes or per_cand_review_limit_hit:
            verified_decision = "PIVOT_CANDIDATE" if has_queued_candidates else "ABORT_ESCALATE"
        elif "VETO_INCOMPATIBLE" in vetoes:
            compat_cycles = int(counters.get("compat_cycles", 0))
            max_compat = int(budget.get("max_compat_cycles_per_candidate", 2))
            if compat_cycles < max_compat:
                verified_decision = "DIAGNOSE_COMPATIBILITY"
            else:
                verified_decision = "REDESIGN_MODULE" if int(counters.get("redesigns", 0)) < int(budget.get("max_redesigns_per_candidate", 2)) else ("PIVOT_CANDIDATE" if has_queued_candidates else "ABORT_ESCALATE")
        elif "VETO_INCREMENTAL_OR_DERIVATIVE" in vetoes:
            if int(counters.get("redesigns", 0)) < int(budget.get("max_redesigns_per_candidate", 2)):
                verified_decision = "REDESIGN_MODULE"
            else:
                verified_decision = "PIVOT_CANDIDATE" if has_queued_candidates else "ABORT_ESCALATE"
        elif "VETO_STAT_INSIGNIFICANT" in vetoes:
            if int(counters.get("tune_trials", 0)) < int(budget.get("max_tune_trials_per_candidate", 6)):
                verified_decision = "TUNE_HYPERPARAMS"
            elif int(counters.get("redesigns", 0)) < int(budget.get("max_redesigns_per_candidate", 2)):
                verified_decision = "REDESIGN_MODULE"
            else:
                verified_decision = "PIVOT_CANDIDATE" if has_queued_candidates else "ABORT_ESCALATE"
        elif proposed != "PASS":
            verified_decision = proposed
        elif dim_scores["backbone_compatibility_efficiency"] < 7.0:
            verified_decision = "DIAGNOSE_COMPATIBILITY"
        elif dim_scores["painpoint_effectiveness"] < 7.0:
            verified_decision = "REDESIGN_MODULE"
        else:
            verified_decision = "TUNE_HYPERPARAMS"

    veto_details = [
        {"code": code, "reasons": vetoes[code]} for code in hard_veto_codes
    ]

    return {
        "schema_version": "1.0",
        "review_phase": "post_experiment",
        "ok": verified_decision == "PASS",
        "can_pass": can_pass,
        "candidate_id": candidate_id,
        "round": round_num,
        "proposed_decision": proposed,
        "verified_decision": verified_decision,
        "aggregate_score": aggregate_score,
        "pass_bar_score": pass_bar_score,
        "min_dimension_score": min_dim_score,
        "dimension_scores": dim_scores,
        "top_venue_readiness": tvr,
        "originality_audit": post_orig_result,
        "module_fault_diagnosis_audit": module_fault_diagnosis_audit,
        "unresolved_major_count": len(unresolved_major_blockers),
        "unresolved_major_blockers": unresolved_major_blockers,
        "hard_vetoes": hard_veto_codes,
        "veto_details": veto_details,
        "warnings": mfd_warnings,
        "evidence_audit": {
            "ledger_ok": verified["ok"],
            "ledger_head_seq": verified["head_seq"],
            "ledger_head_sha256": verified["head_sha256"],
            "cited_trials_checked": cited_trials_checked,
            "cited_logs_checked": cited_logs_checked,
            "seeds_completed": seeds_completed,
            "min_seeds_full": min_seeds_full,
            "test_evals": test_evals,
            "max_test_evals": max_test_evals,
            "specialists_present": sorted(reviewers_present),
        },
        "has_queued_candidates": has_queued_candidates,
    }


APPENDIX_HEADING_RE = re.compile(r"附录|appendix|技术对照|术语对照|technical\s+reference", re.I)
FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})\s*([A-Za-z0-9_-]*)\s*$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
INTERNAL_JARGON_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("VETO_*", re.compile(r"\bVETO_(?:[A-Z_]+|\*)")),
    ("PAUSED_FOR_TEST_UNLOCK", re.compile(r"\bPAUSED_FOR_TEST_UNLOCK\b")),
    ("BUDGET_EXHAUSTED_SAFE_STOP", re.compile(r"\bBUDGET_EXHAUSTED_SAFE_STOP\b")),
    ("eval_manifest_sha256", re.compile(r"\beval_manifest_sha256\b")),
    ("tried_signatures", re.compile(r"\btried_signatures\b")),
    ("git.dirty == false", re.compile(r"git\.dirty\s*==\s*false", re.I)),
    ("S2_falsify", re.compile(r"\bS2_falsify\b")),
)
FULL_TRAIN_NEGATED_RE = re.compile(
    r"(?:不(?:做|跑|进行|进入|需要|采用|依赖).{0,12}全量(?:训练|重训|消融)|"
    r"无需.{0,8}全量(?:训练|重训)|"
    r"avoid\s+(?:running\s+)?full[- ]?train(?:ing)?|"
    r"no\s+full[- ]?train(?:ing)?)",
    re.I,
)
FULL_TRAIN_POSITIVE_RE = re.compile(
    r"完整全量训练|全量训练|完整消融实验|全量消融|端到端全量训练|"
    r"complete\s+full\s+training|full[- ]training\s+ablation|full\s+training",
    re.I,
)
PROXY_ONLY_CUE_RE = re.compile(
    r"(?:冻结.{0,20}(?:轻量头|主干|骨干|7B)|只训轻量头|仅训轻量头|"
    r"\bVal-?500\b|最小证伪|proxy[- ]?only|frozen[- ]?backbone\s+(?:proxy|head))",
    re.I,
)
REJECT_FULL_TRAIN_RE = re.compile(
    r"(?:坚决不进入.{0,10}全量(?:训练|重训)|仅(?:做|跑|用).{0,12}(?:轻量头|代理|proxy|最小证伪)|"
    r"不(?:做|跑|进行)全量训练|proxy[- ]?only\s+validation)",
    re.I,
)


def check_plan(
    plan_path: Path,
    charter_path: Path | None = None,
    mode: str | None = None,
    strict_originality: bool = False,
    strict_v13: bool = False,
    strict_v14: bool = False,
) -> dict[str, Any]:
    """Deterministically audit a user-facing experiment plan Markdown file against v1.4 quality gates."""
    if not plan_path.is_file():
        raise InputError(f"Plan markdown file not found: {plan_path}")

    charter: dict[str, Any] = {}
    if charter_path is not None:
        raw_ch = load_json_file(charter_path, "experiment_charter.json")
        if not isinstance(raw_ch, dict):
            raise InputError("charter JSON must be an object")
        charter = raw_ch

    if mode is not None:
        if mode not in VALID_EXPERIMENT_MODES:
            raise InputError(f"Invalid --mode {mode!r} (expected one of {VALID_EXPERIMENT_MODES})")
        resolved_mode = mode
        mode_source = "cli"
    elif isinstance(charter.get("experiment_mode"), str) and charter["experiment_mode"] in VALID_EXPERIMENT_MODES:
        resolved_mode = charter["experiment_mode"]
        mode_source = "charter"
    else:
        resolved_mode = DEFAULT_EXPERIMENT_MODE
        mode_source = "default"

    text = plan_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    # Single-pass Markdown parser: extract fenced json blocks + main-body (non-appendix, non-fence) lines & headings
    json_dump_violations: list[dict[str, Any]] = []
    main_prose_lines: list[tuple[int, str]] = []
    main_headings: list[tuple[int, int, str]] = []

    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_lang = ""
    fence_start_line = 0
    fence_body_lines = 0

    in_appendix = False
    appendix_level = 0

    for line_no, raw in enumerate(lines, 1):
        if not in_fence:
            fm = FENCE_OPEN_RE.match(raw)
            if fm:
                in_fence = True
                fence_char = fm.group(1)[0]
                fence_len = len(fm.group(1))
                fence_lang = fm.group(2).strip().lower()
                fence_start_line = line_no
                fence_body_lines = 0
                continue

            hm = HEADING_RE.match(raw)
            if hm:
                lvl = len(hm.group(1))
                title = hm.group(2).strip()
                if APPENDIX_HEADING_RE.search(title):
                    in_appendix = True
                    appendix_level = lvl
                elif in_appendix and lvl <= appendix_level:
                    in_appendix = False
                    appendix_level = 0
                if not in_appendix:
                    main_headings.append((line_no, lvl, title))
                    main_prose_lines.append((line_no, raw))
            else:
                if not in_appendix:
                    main_prose_lines.append((line_no, raw))
        else:
            stripped = raw.strip()
            if stripped and all(ch == fence_char for ch in stripped) and len(stripped) >= fence_len:
                if fence_lang == "json" and fence_body_lines > 25:
                    json_dump_violations.append({
                        "start_line": fence_start_line,
                        "end_line": line_no,
                        "line_count": fence_body_lines,
                        "message": (
                            f"fenced json block at L{fence_start_line}-L{line_no} has {fence_body_lines} lines (> 25 limit); "
                            "store charter JSON in exp_hub/experiment_charter.json instead"
                        ),
                    })
                in_fence = False
                fence_lang = ""
                fence_body_lines = 0
            else:
                fence_body_lines += 1

    # Handle unclosed fenced json block at EOF
    if in_fence and fence_lang == "json" and fence_body_lines > 25:
        json_dump_violations.append({
            "start_line": fence_start_line,
            "end_line": len(lines),
            "line_count": fence_body_lines,
            "message": f"unclosed fenced json block starting at L{fence_start_line} has {fence_body_lines} lines (> 25 limit)",
        })

    errors: list[str] = []
    warnings: list[str] = []

    # Check 1: raw_json_dump
    raw_json_ok = len(json_dump_violations) == 0
    for v in json_dump_violations:
        errors.append(f"raw_json_dump: {v['message']}")

    # Check 2: internal_jargon_leak (headings + main body prose outside Appendix/技术对照)
    jargon_hits: list[dict[str, Any]] = []
    for line_no, content in main_prose_lines:
        for label, pat in INTERNAL_JARGON_PATTERNS:
            for m in pat.finditer(content):
                jargon_hits.append({
                    "line": line_no,
                    "token": m.group(0),
                    "category": label,
                })
    jargon_ok = len(jargon_hits) == 0
    if not jargon_ok:
        unique_tokens = list(dict.fromkeys(h["token"] for h in jargon_hits))
        errors.append(
            f"internal_jargon_leak: found {len(jargon_hits)} unexplained internal token(s) in main body/headings "
            f"({', '.join(unique_tokens[:8])}); rewrite in plain language or move to an Appendix/技术对照 section"
        )

    # Check 3: required_sections (4 core user sections + pre/post reviewer sections)
    main_text = "\n".join(txt for _, txt in main_prose_lines)
    heading_text = "\n".join(title for _, _, title in main_headings)

    has_backbone = bool(
        re.search(r"基座|backbone", heading_text, re.I)
        or re.search(r"(?:确定|选定|采用|主|对比).{0,12}(?:基座|骨干|backbone)|基座模型", main_text, re.I)
    )
    has_painpoint_topic = bool(re.search(r"痛点|pain[- ]?points?", main_text, re.I))
    has_painpoint_summary = bool(
        re.search(
            r"一句(?:人话|话|白话)?(?:总结|概括)?|one[- ]?sentence|核心痛点|痛点\s*[1-9一二三四五]|PP-?\d+",
            main_text,
            re.I,
        )
    )
    has_painpoints = has_painpoint_topic and has_painpoint_summary

    has_primary_method = bool(re.search(r"首选|主方案|主攻|首选方法|primary\s+method|primary", main_text, re.I))
    has_backup_method = bool(re.search(r"备选|备用|兜底|backup|fallback", main_text, re.I))
    has_methods_and_backups = has_primary_method and has_backup_method

    has_combination = bool(re.search(r"组合|集成|装配|combination|assembled", main_text, re.I))
    has_schedule_ablation = bool(re.search(r"全量|消融|ablation|full[- ]?train", main_text, re.I))
    has_combined_schedule = has_combination and has_schedule_ablation

    has_reviewer_cue = bool(re.search(r"审稿人|评判|评审|reviewer|critique", main_text, re.I))
    has_pre_why_effective = bool(
        re.search(
            r"为什么有效|为何有效|为什么能解决|为何能解决|事前评判|事前审查|"
            r"开工前.{0,12}(?:审稿|评判)|pre[- ]?experiment|why.{0,24}(?:effective|work|solv)",
            main_text,
            re.I,
        )
    )
    has_pre_review = has_reviewer_cue and has_pre_why_effective

    has_top_venue = bool(
        re.search(
            r"顶会|顶刊|top[- ]?venue|top[- ]?journal|"
            r"cvpr|iclr|neurips|icml|iccv|eccv|acl|emnlp|acm\s*mm|ccf-?a|"
            r"tpami|t-?pami|ijcv|jmlr|\bt-?ro\b|\bra-?l\b|ieee\s+tip|\btnnls\b|\btmm\b",
            main_text,
            re.I,
        )
    )
    has_post_data_criteria = bool(
        re.search(
            r"实测|实证数据|真实数据|跑完后|事后|实验结果|数据评判|post[- ]?experiment|accept\s*bar|发表标准|录用标准",
            main_text,
            re.I,
        )
    )
    has_post_review = has_top_venue and has_post_data_criteria

    section_details = {
        "confirmed_backbones": has_backbone,
        "one_sentence_painpoints": has_painpoints,
        "primary_and_backup_methods": has_methods_and_backups,
        "combined_full_training_schedule": has_combined_schedule,
        "pre_experiment_reviewer_critique": has_pre_review,
        "post_experiment_top_venue_criteria": has_post_review,
    }
    missing_sections = [k for k, ok_val in section_details.items() if not ok_val]
    sections_ok = len(missing_sections) == 0
    if not sections_ok:
        errors.append(
            f"required_sections: missing required user-facing section(s): {', '.join(missing_sections)}"
        )

    # Check 4: full_training_coverage (enforced when mode == full_train_first)
    sanitized_for_ft = FULL_TRAIN_NEGATED_RE.sub("", main_text)
    pos_ft_matches = [m.group(0) for m in FULL_TRAIN_POSITIVE_RE.finditer(sanitized_for_ft)]
    proxy_matches = [m.group(0) for m in PROXY_ONLY_CUE_RE.finditer(main_text)]
    reject_ft_matches = [m.group(0) for m in REJECT_FULL_TRAIN_RE.finditer(main_text)]

    full_train_ok = True
    full_train_reason = "OK"
    if resolved_mode == "full_train_first":
        if not pos_ft_matches:
            full_train_ok = False
            if proxy_matches:
                full_train_reason = (
                    "plan relies on frozen-backbone/subset proxy cues "
                    f"({', '.join(list(dict.fromkeys(proxy_matches))[:5])}) without explicitly scheduling complete full training"
                )
            else:
                full_train_reason = (
                    "full_train_first mode requires explicitly scheduling complete full training / full ablation "
                    "(e.g., 完整全量训练 / 全量训练 / 完整消融实验)"
                )
            errors.append(f"full_training_coverage: {full_train_reason}")
        elif reject_ft_matches:
            full_train_ok = False
            full_train_reason = (
                f"plan explicitly rejects full training or restricts core validation to proxy-only "
                f"({', '.join(list(dict.fromkeys(reject_ft_matches))[:4])}) under full_train_first mode"
            )
            errors.append(f"full_training_coverage: {full_train_reason}")
    else:
        if not pos_ft_matches:
            warnings.append("proxy_then_full mode active; plan does not yet mention follow-up full training")

    # Check 5 (v1.2) + Checks 6 & 7 (v1.3) + Checks 8 & 9 (v1.4)
    enforce_v14 = bool(strict_v14 or charter.get("schema_version") == "1.4")
    enforce_v13 = bool(strict_v13 or enforce_v14 or charter.get("schema_version") == "1.3")
    enforce_originality = bool(
        strict_originality
        or enforce_v13
        or charter.get("schema_version") == "1.2"
        or isinstance(charter.get("originality_audit"), dict)
        or isinstance((charter.get("pre_experiment_review") or {}).get("originality_audit"), dict)
    )
    has_orig_diff = bool(
        re.search(
            r"原创性|差异化|最近邻|反套壳|本质区别|非增量|differentiation|originality|anti[- ]?derivative",
            main_text,
            re.I,
        )
    )
    has_same_bb = bool(
        re.search(
            r"同基座|纯基座|剥离基座代差|基座代差|same[- ]?backbone|pure\s+backbone",
            main_text,
            re.I,
        )
    )
    has_coupling_depth = bool(
        re.search(
            r"耦合|策略优化|信用分配|反事实|端到端联合|闭环优化|optimization[- ]?coupled|paradigm[- ]?shift|tightly[- ]?coupled",
            main_text,
            re.I,
        )
    )
    originality_ok = True
    missing_orig_items: list[str] = []
    if not has_orig_diff:
        missing_orig_items.append("originality_differentiation_vs_closest_prior")
    if not has_same_bb:
        missing_orig_items.append("same_backbone_baseline_control")
    if not has_coupling_depth:
        missing_orig_items.append("mechanism_coupling_depth")
    if enforce_originality and missing_orig_items:
        originality_ok = False
        errors.append(
            f"originality_coverage: missing required v1.2 originality/anti-derivative section items: {', '.join(missing_orig_items)}"
        )
    elif not enforce_originality and missing_orig_items:
        warnings.append(
            f"originality_coverage (advisory): consider adding {', '.join(missing_orig_items)} to preempt top-venue incremental-novelty critiques"
        )

    # Check 6 (v1.3): v13_design_and_math_viz
    has_backup_bb = bool(
        re.search(r"备选基座|备用基座|兜底基座|备选[^\n]{0,6}基座|backup\s+backbone|fallback\s+backbone", main_text, re.I)
    )
    has_self_designed = bool(
        re.search(r"自己设计|自研|原创设计|独立设计|自己原创|自主设计|self[- ]?designed", main_text, re.I)
    ) and bool(
        re.search(
            r"思想[^\n]{0,16}(?:来自|源于|源自|借鉴)|灵感[^\n]{0,16}(?:来自|源于|源自|借鉴)|"
            r"调研论文|严禁[^\n]{0,16}(?:照搬|复制|拼装|套壳)|非简单拼装|拒绝[^\n]{0,16}(?:照搬|复制)|inspired\s+by",
            main_text,
            re.I,
        )
    )
    has_math_with_plain = bool(
        re.search(r"数学|公式|目标函数|损失函数|算子|\$\$|math(?:ematical)?\s+(?:explanation|formulation|justification)", main_text, re.I)
    ) and bool(
        re.search(r"大白话|通俗|直观理解|白话翻译|人话|plain[- ]?language", main_text, re.I)
    )
    has_viz_series = bool(
        re.search(r"可视化|热图|注意力图|特征空间|轨迹对比|显著图|t-?SNE|UMAP|visualization", main_text, re.I)
    )
    has_survey_retry = bool(
        re.search(
            r"调研[^\n]{0,30}(?:md|文档|报告)[^\n]{0,40}备选|"
            r"回到[^\n]{0,20}调研[^\n]{0,30}(?:md|文档|报告)|"
            r"从[^\n]{0,20}调研[^\n]{0,30}(?:挑选|选取|提取|挖掘)[^\n]{0,16}备选|"
            r"备选[^\n]{0,30}(?:新一轮|下一轮)|"
            r"未达[^\n]{0,16}(?:顶会|顶刊)[^\n]{0,40}备选|"
            r"survey[^\n]{0,40}backup[^\n]{0,30}(?:round|retry)",
            main_text,
            re.I,
        )
    )
    missing_v13_design: list[str] = []
    if not has_backup_bb:
        missing_v13_design.append("backup_backbone_defined")
    if not has_self_designed:
        missing_v13_design.append("self_designed_originality")
    if not has_math_with_plain:
        missing_v13_design.append("math_explanation_with_plain_translation")
    if not has_viz_series:
        missing_v13_design.append("painpoint_visualization_series")
    if not has_survey_retry:
        missing_v13_design.append("survey_md_backup_retry_loop")

    v13_design_ok = True
    if enforce_v13 and missing_v13_design:
        v13_design_ok = False
        errors.append(
            f"v13_design_and_math_viz: missing required v1.3 design/math/viz/retry items: {', '.join(missing_v13_design)}"
        )
    elif not enforce_v13 and missing_v13_design:
        warnings.append(
            f"v13_design_and_math_viz (advisory): consider adding {', '.join(missing_v13_design)} for v1.3 compliance"
        )

    # Check 7 (v1.3): v13_reviewer_three_questions
    has_q1_solves_pp = bool(
        re.search(
            r"为什么[^\n]{0,20}解决[^\n]{0,12}痛点|为何[^\n]{0,20}解决[^\n]{0,12}痛点|"
            r"如何解决[^\n]{0,12}痛点|能解决[^\n]{0,12}痛点|why[^\n]{0,24}solv[^\n]{0,24}painpoint",
            main_text,
            re.I,
        )
    )
    has_q2_better = bool(
        re.search(
            r"比别人好在哪|好在哪里|优势在哪|优于现有|超越[^\n]{0,16}(?:前作|现有|竞品)|"
            r"比现有[^\n]{0,12}(?:方法|方案|工作)[^\n]{0,8}(?:好|强|优)|why[^\n]{0,20}better\s+than",
            main_text,
            re.I,
        )
    )
    has_q3_missed = bool(
        re.search(
            r"别人为什么想不到|为什么没有做到|为何[^\n]{0,16}没想到|为何[^\n]{0,16}未做到|"
            r"想到了[^\n]{0,12}(?:为什么)?没(?:有)?做到|没做到|认知盲区|范式惯性|"
            r"why\s+others\s+(?:missed|failed|did\s+not)",
            main_text,
            re.I,
        )
    )
    missing_v13_three_q: list[str] = []
    if not has_q1_solves_pp:
        missing_v13_three_q.append("why_solves_painpoint")
    if not has_q2_better:
        missing_v13_three_q.append("why_better_than_others")
    if not has_q3_missed:
        missing_v13_three_q.append("why_others_missed_or_failed")

    v13_three_q_ok = True
    if enforce_v13 and missing_v13_three_q:
        v13_three_q_ok = False
        errors.append(
            f"v13_reviewer_three_questions: missing required v1.3 Reviewer's 3 Core Questions items: {', '.join(missing_v13_three_q)}"
        )
    elif not enforce_v13 and missing_v13_three_q:
        warnings.append(
            f"v13_reviewer_three_questions (advisory): consider answering {', '.join(missing_v13_three_q)} in the pre-experiment review"
        )

    # Check 8 (v1.4): v14_module_fault_pre_registration
    has_fault_matrix = bool(
        re.search(
            r"故障诊断矩阵|模块故障|哪一?(?:个)?部分.{0,12}问题|出问题后.{0,16}(?:呈现|表现|状况)|症状.*定位|fault[- ]?symptom",
            main_text,
            re.I,
        )
    )
    has_identifiability = bool(
        re.search(
            r"判别力|能否(?:据此|精准)?(?:判断|定位)|精准锁定|排除其他|交叉排除|区分.*部件|disambiguat|identifiability",
            main_text,
            re.I,
        )
    )
    has_evidence_first = bool(
        re.search(
            r"基于(?:真实)?实验结果.{0,16}(?:判断|诊断|定位)|以(?:真实)?实验结果为(?:唯一)?根基|无实测.{0,10}不下结论|evidence[- ]?first",
            main_text,
            re.I,
        )
    )
    missing_v14_fault: list[str] = []
    if not has_fault_matrix:
        missing_v14_fault.append("pre_experiment_fault_symptom_matrix")
    if not has_identifiability:
        missing_v14_fault.append("component_identifiability_rule")
    if not has_evidence_first:
        missing_v14_fault.append("evidence_first_diagnosis_rule")

    v14_fault_ok = True
    if enforce_v14 and missing_v14_fault:
        v14_fault_ok = False
        errors.append(
            f"v14_module_fault_pre_registration: missing required v1.4 module fault pre-registration items: {', '.join(missing_v14_fault)}"
        )
    elif not enforce_v14 and missing_v14_fault:
        warnings.append(
            f"v14_module_fault_pre_registration (advisory): consider adding {', '.join(missing_v14_fault)} for v1.4 compliance"
        )

    # Check 9 (v1.4): v14_authenticity_and_dual_viz
    has_auth_over_eff = bool(
        re.search(
            r"真实性.{0,12}(?:第一|最重要|优先|压倒|高于|大于).{0,12}效率|"
            r"效率.{0,16}真实性.{0,12}(?:最重要|第一|优先)|"
            r"效率妥协|authenticity.{0,16}efficiency",
            main_text,
            re.I,
        )
    )
    has_viz_dataset_proc = bool(
        re.search(
            r"数据集如何被(?:模型|模块)?(?:一步步)?处理|处理过程.*可视化|特征提纯|样本.{0,12}处理流程|dataset[- ]?processing",
            main_text,
            re.I,
        )
    )
    has_viz_prog_impr = bool(
        re.search(
            r"表现.{0,12}(?:一步步|逐步)变好|渐进.{0,12}(?:跃升|变好|改善)|净救回流转|提前埋.{0,10}钩子|progressive[- ]?improvement",
            main_text,
            re.I,
        )
    )
    missing_v14_auth_viz: list[str] = []
    if not has_auth_over_eff:
        missing_v14_auth_viz.append("authenticity_over_efficiency")
    if not has_viz_dataset_proc:
        missing_v14_auth_viz.append("viz_dataset_processing_perspective")
    if not has_viz_prog_impr:
        missing_v14_auth_viz.append("viz_progressive_improvement_perspective")

    v14_auth_viz_ok = True
    if enforce_v14 and missing_v14_auth_viz:
        v14_auth_viz_ok = False
        errors.append(
            f"v14_authenticity_and_dual_viz: missing required v1.4 authenticity/dual-viz items: {', '.join(missing_v14_auth_viz)}"
        )
    elif not enforce_v14 and missing_v14_auth_viz:
        warnings.append(
            f"v14_authenticity_and_dual_viz (advisory): consider adding {', '.join(missing_v14_auth_viz)} for v1.4 compliance"
        )

    ok = (
        raw_json_ok
        and jargon_ok
        and sections_ok
        and full_train_ok
        and originality_ok
        and v13_design_ok
        and v13_three_q_ok
        and v14_fault_ok
        and v14_auth_viz_ok
    )
    return {
        "schema_version": "1.0",
        "ok": ok,
        "plan_path": str(plan_path),
        "mode": resolved_mode,
        "mode_source": mode_source,
        "checks": {
            "raw_json_dump": {
                "ok": raw_json_ok,
                "max_allowed_lines": 25,
                "violations": json_dump_violations,
            },
            "internal_jargon_leak": {
                "ok": jargon_ok,
                "hit_count": len(jargon_hits),
                "hits": jargon_hits[:50],
            },
            "required_sections": {
                "ok": sections_ok,
                "sections": section_details,
                "missing": missing_sections,
            },
            "full_training_coverage": {
                "ok": full_train_ok,
                "mode": resolved_mode,
                "full_training_markers_found": len(pos_ft_matches),
                "proxy_markers_found": len(proxy_matches),
                "reason": full_train_reason,
            },
            "originality_coverage": {
                "ok": originality_ok,
                "enforced": enforce_originality,
                "missing": missing_orig_items,
            },
            "v13_design_and_math_viz": {
                "ok": v13_design_ok,
                "enforced": enforce_v13,
                "missing": missing_v13_design,
            },
            "v13_reviewer_three_questions": {
                "ok": v13_three_q_ok,
                "enforced": enforce_v13,
                "missing": missing_v13_three_q,
            },
            "v14_module_fault_pre_registration": {
                "ok": v14_fault_ok,
                "enforced": enforce_v14,
                "missing": missing_v14_fault,
            },
            "v14_authenticity_and_dual_viz": {
                "ok": v14_auth_viz_ok,
                "enforced": enforce_v14,
                "missing": missing_v14_auth_viz,
            },
        },
        "errors": errors,
        "warnings": warnings,
    }


def _print_result(result: dict[str, Any], as_json: bool, title: str) -> None:
    if as_json:
        print(dump_json(result, indent=2))
        return
    status = "PASS" if result.get("ok") else "FAIL"
    print(f"[{status}] {title}")
    for key in (
        "candidate_id",
        "overall_compatible",
        "recommended_routing",
        "verified_decision",
        "aggregate_score",
        "tables_checked",
        "hard_vetoes",
    ):
        if key in result:
            print(f"  {key}: {result[key]}")
    for err in result.get("errors") or []:
        print(f"  ERROR: {err}")
    for blk in result.get("blocking_incompatibilities") or []:
        print(f"  BLOCKER [{blk.get('code')}]: {blk.get('message')}")
    for w in result.get("warnings") or []:
        print(f"  WARN: {w}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Deterministic compatibility, ablation, 6-table-rule, and reviewer gate evaluator."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_compat = sub.add_parser("check-compat", help="Run 6-point backbone compatibility & falsification checks")
    p_compat.add_argument("--hub", type=Path, required=True, help="Path to exp_hub directory")
    p_compat.add_argument("--candidate", required=True, help="Candidate ID to evaluate")
    p_compat.add_argument("--out", type=Path, help="Optional output path for compatibility_report JSON")
    p_compat.add_argument("--json", action="store_true", help="Emit JSON to stdout")

    p_abl = sub.add_parser("check-ablation", help="Validate ablation completeness and bar-chart alignment")
    p_abl.add_argument("--hub", type=Path, required=True, help="Path to exp_hub directory")
    p_abl.add_argument("--candidate", required=True, help="Candidate ID to evaluate")
    p_abl.add_argument("--table-blueprints", type=Path, help="Optional path to table_blueprints.json")
    p_abl.add_argument("--json", action="store_true", help="Emit JSON to stdout")

    p_tbl = sub.add_parser("check-table-rules", help="Enforce all 6 red-team table rules from suhan-paper-writing v3.4")
    p_tbl.add_argument("--tables", type=Path, required=True, help="Path to table_blueprints.json")
    p_tbl.add_argument("--json", action="store_true", help="Emit JSON to stdout")

    p_rev = sub.add_parser("evaluate-review", help="Validate Reviewer Committee verdict (pre_experiment or post_experiment)")
    p_rev.add_argument("--hub", type=Path, required=True, help="Path to exp_hub directory")
    p_rev.add_argument("--verdict", type=Path, required=True, help="Path to review_verdict JSON")
    p_rev.add_argument("--json", action="store_true", help="Emit JSON to stdout")

    p_plan = sub.add_parser("check-plan", help="Audit user-facing experiment plan Markdown against v1.4 plain-language, full-training, originality, math/viz, 3-question, fault-matrix & authenticity gates")
    p_plan.add_argument("--plan", type=Path, required=True, help="Path to experiment plan Markdown file")
    p_plan.add_argument("--charter", type=Path, help="Optional experiment_charter.json path for mode resolution")
    p_plan.add_argument("--mode", choices=VALID_EXPERIMENT_MODES, help="Override experiment mode (full_train_first|proxy_then_full)")
    p_plan.add_argument("--strict-originality", action="store_true", help="Enforce v1.2 originality differentiation, coupling depth, and same-backbone control checks")
    p_plan.add_argument("--strict-v13", action="store_true", help="Enforce v1.3 dual-backup, self-designed originality, math+plain explanation, painpoint viz series, survey retry loop, and Reviewer's 3 Core Questions (implies --strict-originality)")
    p_plan.add_argument("--strict-v14", action="store_true", help="Enforce v1.4 module fault-symptom pre-registration, identifiability, evidence-first diagnosis, authenticity-over-efficiency, and dual-perspective viz (implies --strict-v13 and --strict-originality)")
    p_plan.add_argument("--json", action="store_true", help="Emit JSON to stdout")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "check-compat":
            res = check_compat(args.hub.expanduser().resolve(), args.candidate)
            if args.out is not None:
                atomic_write_json(args.out.expanduser().resolve(), res)
            _print_result(res, args.json, f"Compatibility Check ({args.candidate})")
            return 0 if res["ok"] else 1

        if args.command == "check-ablation":
            tb = args.table_blueprints.expanduser().resolve() if args.table_blueprints else None
            res = check_ablation(args.hub.expanduser().resolve(), args.candidate, tb)
            _print_result(res, args.json, f"Ablation Check ({args.candidate})")
            return 0 if res["ok"] else 1

        if args.command == "check-table-rules":
            payload = load_json_file(args.tables.expanduser().resolve(), "table_blueprints.json")
            res = check_table_rules(payload)
            _print_result(res, args.json, "6 Red-Team Table Rules Check")
            return 0 if res["ok"] else 1

        if args.command == "evaluate-review":
            res = evaluate_review(args.hub.expanduser().resolve(), args.verdict.expanduser().resolve())
            _print_result(res, args.json, f"Reviewer Gate ({res['candidate_id']} R{res['round']})")
            return 0 if res["ok"] else 1

        if args.command == "check-plan":
            ch = args.charter.expanduser().resolve() if args.charter else None
            res = check_plan(
                args.plan.expanduser().resolve(),
                charter_path=ch,
                mode=args.mode,
                strict_originality=bool(getattr(args, "strict_originality", False)),
                strict_v13=bool(getattr(args, "strict_v13", False)),
                strict_v14=bool(getattr(args, "strict_v14", False)),
            )
            _print_result(res, args.json, f"Experiment Plan Audit ({res['mode']})")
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
