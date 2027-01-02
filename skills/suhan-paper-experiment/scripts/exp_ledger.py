#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Append-only tamper-evident experiment ledger & /goal state machine (v1.4).

Pure Python 3.9+ stdlib only. Zero third-party dependencies.
Exit codes: 0 = pass/success, 1 = gate/audit/integrity failure, 2 = invalid input/schema.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any

SCHEMA_VERSION = "1.0"
VALID_SCHEMA_VERSIONS = ("1.0", "1.1", "1.2", "1.3", "1.4")
VALID_VIZ_PERSPECTIVES = ("dataset_processing", "progressive_improvement", "both")
VALID_EXPERIMENT_MODES = ("full_train_first", "proxy_then_full")
DEFAULT_EXPERIMENT_MODE = "full_train_first"
VALID_BACKBONE_ROLES = ("primary", "backup", "secondary", "cross_backbone")
VALID_DESIGN_ORIGINS = (
    "self_designed_from_survey_idea",
    "novel_from_scratch",
    "direct_port_forbidden",
)
VALID_PRE_REVIEW_VERDICTS = ("APPROVE_LAUNCH", "REVISE_COMBINATION", "SWITCH_TO_BACKUP")
VALID_STAGES = (
    "S0_baseline",
    "S1_sanity",
    "S2_full_ablation",
    "S2_falsify",
    "S3_compat",
    "S4_full_multiseed",
    "S5_ablation_stress",
)
FULL_TRAINING_REQUIRED_STAGES = frozenset((
    "S2_full_ablation",
    "S3_compat",
    "S4_full_multiseed",
    "S5_ablation_stress",
))
CLEAN_GIT_REQUIRED_STAGES = frozenset(("S4_full_multiseed", "S5_ablation_stress"))
VALID_TRIAL_ROLES = (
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
VALID_STATUSES = ("ok", "oom", "nan_diverged", "timeout", "failed", "aborted")
VALID_SPLITS = ("train", "val", "test")
VALID_GOAL_STATUSES = (
    "INIT",
    "RUNNING",
    "PAUSED_FOR_TEST_UNLOCK",
    "HANDOFF_READY",
    "ESCALATED_TO_USER",
    "BUDGET_EXHAUSTED_SAFE_STOP",
)
VALID_CANDIDATE_STATUSES = ("queued", "active", "passed", "failed", "pivoted", "deferred")
VALID_MARK_STATUSES = ("failed", "pivoted", "passed")
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
GENESIS_HASH = "0" * 64

CHARTER_REQUIRED_KEYS = (
    "schema_version",
    "charter_id",
    "created_at",
    "project_name",
    "repo_root",
    "upstream_research",
    "backbone",
    "painpoint_targets",
    "candidate_queue",
    "metrics_spec",
    "evaluation_protocol",
    "hardware_profile_ref",
    "goal_budget",
)

GOAL_BUDGET_DEFAULTS: dict[str, Any] = {
    "max_total_trials": 20,
    "max_candidates_to_try": 5,
    "max_tune_trials_per_candidate": 6,
    "max_compat_cycles_per_candidate": 2,
    "max_redesigns_per_candidate": 2,
    "max_review_rounds_per_candidate": 3,
    "max_global_review_rounds": 6,
    "max_gpu_hours": 16.0,
    "max_wall_hours": 8.0,
    "max_consecutive_failures": 3,
    "sanity_max_steps": 20,
    "vram_safety_margin_gb": 3.0,
    "require_human_approval_before_test_unlock": False,
    "stop_rules": {},
}

REQUIRED_ENTRY_KEYS = (
    "trial_id",
    "parent_trial_id",
    "candidate_id",
    "stage",
    "trial_role",
    "status",
    "git",
    "eval_manifest_sha256",
    "hyperparams",
    "active_modules",
    "split",
    "seed",
    "hardware",
    "metrics",
    "painpoint_slice_metrics",
    "compat_signals",
    "log_path",
    "notes",
)

HARDWARE_KEYS = (
    "backend",
    "gpu_model",
    "num_gpus",
    "peak_vram_gb",
    "wall_time_sec",
    "gpu_hours",
    "params_m",
    "flops_g",
    "latency_p50_ms",
    "latency_p95_ms",
)


class InputError(ValueError):
    """Raised on malformed CLI arguments, JSON syntax, or schema errors (exit 2)."""


class GateError(RuntimeError):
    """Raised on integrity, provenance, duplicate, or gate violations (exit 1)."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _reject_nan_constant(token: str) -> Any:
    raise InputError(f"Non-finite JSON constant not allowed: {token}")


def strict_json_loads(text: str, label: str = "JSON") -> Any:
    try:
        return json.loads(text, parse_constant=_reject_nan_constant)
    except InputError:
        raise
    except json.JSONDecodeError as exc:
        raise InputError(f"Invalid {label}: {exc}") from exc


def load_json_arg(arg: str, label: str = "JSON") -> Any:
    stripped = arg.strip()
    if stripped.startswith(("{", "[")):
        return strict_json_loads(stripped, label=label)
    path = Path(arg).expanduser()
    if not path.is_file():
        raise InputError(f"{label} file not found: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"Failed reading {label} file {path}: {exc}") from exc
    return strict_json_loads(text, label=str(path))


def canonical_json_bytes(obj: Any) -> bytes:
    try:
        return json.dumps(
            obj,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise InputError(f"Object not canonically JSON-serializable: {exc}") from exc


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def is_finite_number(value: Any) -> bool:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    return math.isfinite(float(value))


def assert_all_finite(obj: Any, path: str = "root") -> None:
    if isinstance(obj, bool) or obj is None or isinstance(obj, str):
        return
    if isinstance(obj, (int, float)):
        if not math.isfinite(float(obj)):
            raise InputError(f"Non-finite number at {path}: {obj}")
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            assert_all_finite(v, f"{path}.{k}")
        return
    if isinstance(obj, list):
        for idx, v in enumerate(obj):
            assert_all_finite(v, f"{path}[{idx}]")
        return
    raise InputError(f"Unsupported value type at {path}: {type(obj).__name__}")


def write_atomic_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(str(tmp_path), str(path))
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def write_atomic_json(path: Path, obj: Any) -> None:
    assert_all_finite(obj, str(path.name))
    text = json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    write_atomic_text(path, text)


def _validate_design_origin_fields(obj: dict[str, Any], label: str) -> None:
    origin = obj.get("design_origin")
    if origin is not None:
        if not isinstance(origin, str) or origin not in VALID_DESIGN_ORIGINS:
            raise InputError(
                f"{label}.design_origin invalid: {origin!r} (expected one of {VALID_DESIGN_ORIGINS})"
            )
        if origin == "direct_port_forbidden":
            raise InputError(
                "DIRECT_PORT_FORBIDDEN: innovation modules may draw inspiration from surveyed papers "
                "but must be self-designed, never direct copy-paste ports"
            )
    for str_k in (
        "inspiration_from_survey",
        "self_designed_architecture",
        "math_formulation",
        "math_plain_explanation",
        "survey_md_ref",
    ):
        val = obj.get(str_k)
        if val is not None and (not isinstance(val, str) or not val.strip()):
            raise InputError(f"{label}.{str_k} must be a non-empty string or null")


def _validate_painpoint_viz_plan(plan: Any, label: str) -> None:
    if plan is None:
        return
    if not isinstance(plan, list):
        raise InputError(f"{label} must be a list")
    req_keys = ("viz_id", "viz_type", "title", "what_it_shows", "solves_painpoint_proof")
    for idx, item in enumerate(plan):
        if not isinstance(item, dict):
            raise InputError(f"{label}[{idx}] must be an object")
        for rk in req_keys:
            if not isinstance(item.get(rk), str) or not item[rk].strip():
                raise InputError(f"{label}[{idx}].{rk} must be a non-empty string")
        vp = item.get("viz_perspective")
        if vp is not None:
            if not isinstance(vp, str) or vp not in VALID_VIZ_PERSPECTIVES:
                raise InputError(
                    f"{label}[{idx}].viz_perspective invalid: {vp!r} (expected one of {VALID_VIZ_PERSPECTIVES})"
                )
        hooks = item.get("required_logging_hooks")
        if hooks is not None:
            if not isinstance(hooks, list) or not all(isinstance(x, str) and x.strip() for x in hooks):
                raise InputError(f"{label}[{idx}].required_logging_hooks must be a list of non-empty strings")
        logs_val = item.get("required_data_logs")
        if logs_val is not None:
            if isinstance(logs_val, list):
                if not all(isinstance(x, str) and x.strip() for x in logs_val):
                    raise InputError(f"{label}[{idx}].required_data_logs must contain non-empty strings")
            elif isinstance(logs_val, str):
                if not logs_val.strip():
                    raise InputError(f"{label}[{idx}].required_data_logs must be a non-empty string")
            else:
                raise InputError(f"{label}[{idx}].required_data_logs must be a list of strings, string, or null")


def _validate_authenticity_policy(policy: Any) -> None:
    if policy is None:
        return
    if not isinstance(policy, dict):
        raise InputError("Charter field 'authenticity_vs_efficiency_policy' must be an object")
    aoe = policy.get("authenticity_overrides_efficiency")
    if not isinstance(aoe, bool):
        raise InputError(
            "authenticity_vs_efficiency_policy.authenticity_overrides_efficiency must be a boolean"
        )
    if aoe is False:
        raise InputError(
            "AUTHENTICITY_POLICY_VIOLATION: authenticity_overrides_efficiency must be true"
        )
    comps = policy.get("efficiency_compromises")
    if comps is not None:
        if not isinstance(comps, list):
            raise InputError("authenticity_vs_efficiency_policy.efficiency_compromises must be a list")
        req_ckeys = ("compromise_id", "shortcut_taken", "authenticity_risk", "full_fidelity_resolution")
        for idx, item in enumerate(comps):
            if not isinstance(item, dict):
                raise InputError(
                    f"authenticity_vs_efficiency_policy.efficiency_compromises[{idx}] must be an object"
                )
            for ck in req_ckeys:
                if not isinstance(item.get(ck), str) or not item[ck].strip():
                    raise InputError(
                        f"authenticity_vs_efficiency_policy.efficiency_compromises[{idx}].{ck} must be a non-empty string"
                    )


def _validate_module_diagnostic_matrix(matrix: Any) -> None:
    if matrix is None:
        return
    if not isinstance(matrix, list):
        raise InputError("Charter field 'module_diagnostic_matrix' must be a list")
    seen_rule_ids: set[str] = set()
    str_keys = (
        "rule_id",
        "component_name",
        "potential_failure_mode",
        "expected_result_symptom",
        "identifiability_rule",
        "targeted_fix_action",
    )
    for idx, item in enumerate(matrix):
        if not isinstance(item, dict):
            raise InputError(f"module_diagnostic_matrix[{idx}] must be an object")
        for rk in str_keys:
            if not isinstance(item.get(rk), str) or not item[rk].strip():
                raise InputError(f"module_diagnostic_matrix[{idx}].{rk} must be a non-empty string")
        rid = item["rule_id"].strip()
        if rid in seen_rule_ids:
            raise InputError(f"Duplicate rule_id in module_diagnostic_matrix: {rid}")
        seen_rule_ids.add(rid)
        probes = item.get("diagnostic_probes_and_controls")
        if isinstance(probes, str):
            if not probes.strip():
                raise InputError(
                    f"module_diagnostic_matrix[{idx}].diagnostic_probes_and_controls must be non-empty"
                )
        elif isinstance(probes, list):
            if not probes or not all(isinstance(x, str) and x.strip() for x in probes):
                raise InputError(
                    f"module_diagnostic_matrix[{idx}].diagnostic_probes_and_controls must be a non-empty list of non-empty strings"
                )
        else:
            raise InputError(
                f"module_diagnostic_matrix[{idx}].diagnostic_probes_and_controls must be a non-empty string or list of non-empty strings"
            )
        dis = item.get("disambiguates_from")
        if dis is not None:
            if not isinstance(dis, list) or not all(isinstance(x, str) and x.strip() for x in dis):
                raise InputError(
                    f"module_diagnostic_matrix[{idx}].disambiguates_from must be a list of non-empty strings"
                )


def validate_charter(charter: Any) -> dict[str, Any]:
    if not isinstance(charter, dict):
        raise InputError("Charter must be a JSON object")
    assert_all_finite(charter, "charter")

    missing = [k for k in CHARTER_REQUIRED_KEYS if k not in charter]
    if missing:
        raise InputError(f"Charter missing required keys: {', '.join(missing)}")

    if charter["schema_version"] not in VALID_SCHEMA_VERSIONS:
        raise InputError(
            f"Unsupported charter schema_version: {charter['schema_version']!r} (expected one of {VALID_SCHEMA_VERSIONS})"
        )

    for str_key in ("charter_id", "created_at", "project_name", "repo_root", "hardware_profile_ref"):
        if not isinstance(charter[str_key], str) or not charter[str_key].strip():
            raise InputError(f"Charter field '{str_key}' must be a non-empty string")

    if not isinstance(charter["upstream_research"], dict):
        raise InputError("Charter field 'upstream_research' must be an object")
    srp = charter["upstream_research"].get("survey_report_path")
    if srp is not None and not isinstance(srp, str):
        raise InputError("Charter field 'upstream_research.survey_report_path' must be a string or null")
    if not isinstance(charter["backbone"], dict) or not str(charter["backbone"].get("name", "")).strip():
        raise InputError("Charter field 'backbone' must be an object with a non-empty 'name'")

    exp_mode = charter.get("experiment_mode", DEFAULT_EXPERIMENT_MODE)
    if not isinstance(exp_mode, str) or exp_mode not in VALID_EXPERIMENT_MODES:
        raise InputError(
            f"Charter field 'experiment_mode' invalid: {exp_mode!r} (expected one of {VALID_EXPERIMENT_MODES})"
        )

    if charter.get("backbones") is not None:
        if not isinstance(charter["backbones"], list):
            raise InputError("Charter field 'backbones' must be a list")
        seen_bb_ids: set[str] = set()
        for idx, bb in enumerate(charter["backbones"]):
            if not isinstance(bb, dict):
                raise InputError(f"backbones[{idx}] must be an object")
            bb_id = bb.get("backbone_id")
            if not isinstance(bb_id, str) or not bb_id.strip():
                raise InputError(f"backbones[{idx}].backbone_id must be a non-empty string")
            if bb_id in seen_bb_ids:
                raise InputError(f"Duplicate backbone_id in backbones: {bb_id}")
            seen_bb_ids.add(bb_id)
            if not isinstance(bb.get("name"), str) or not bb["name"].strip():
                raise InputError(f"backbones[{idx}].name must be a non-empty string")
            role = bb.get("role", "primary")
            if role not in VALID_BACKBONE_ROLES:
                raise InputError(
                    f"backbones[{idx}].role invalid: {role!r} (expected one of {VALID_BACKBONE_ROLES})"
                )
            fb_trig = bb.get("fallback_trigger")
            if fb_trig is not None and (not isinstance(fb_trig, str) or not fb_trig.strip()):
                raise InputError(f"backbones[{idx}].fallback_trigger must be a non-empty string or null")
            for num_k in ("full_train_est_hours", "est_vram_gb"):
                if bb.get(num_k) is not None and (not is_finite_number(bb[num_k]) or float(bb[num_k]) < 0):
                    raise InputError(f"backbones[{idx}].{num_k} must be a non-negative finite number")
            for map_k in ("reported_metrics", "repro_tolerance_abs"):
                if bb.get(map_k) is not None:
                    if not isinstance(bb[map_k], dict) or not all(is_finite_number(v) for v in bb[map_k].values()):
                        raise InputError(f"backbones[{idx}].{map_k} must be a dict of finite numbers")

    if not isinstance(charter["painpoint_targets"], list):
        raise InputError("Charter field 'painpoint_targets' must be a list")
    for idx, pp in enumerate(charter["painpoint_targets"]):
        if not isinstance(pp, dict):
            raise InputError(f"painpoint_targets[{idx}] must be an object")
        if pp.get("one_sentence_summary") is not None:
            if not isinstance(pp["one_sentence_summary"], str) or not pp["one_sentence_summary"].strip():
                raise InputError(f"painpoint_targets[{idx}].one_sentence_summary must be a non-empty string")
        pm = pp.get("primary_method")
        if pm is not None:
            if isinstance(pm, str):
                if not pm.strip():
                    raise InputError(f"painpoint_targets[{idx}].primary_method must be a non-empty string")
            elif isinstance(pm, dict):
                if not isinstance(pm.get("name"), str) or not pm["name"].strip():
                    raise InputError(f"painpoint_targets[{idx}].primary_method.name must be a non-empty string")
                _validate_design_origin_fields(pm, f"painpoint_targets[{idx}].primary_method")
            else:
                raise InputError(f"painpoint_targets[{idx}].primary_method must be a string or object")
        bms = pp.get("backup_methods")
        if bms is not None:
            if not isinstance(bms, list):
                raise InputError(f"painpoint_targets[{idx}].backup_methods must be a list")
            for b_idx, bm in enumerate(bms):
                if isinstance(bm, str):
                    if not bm.strip():
                        raise InputError(
                            f"painpoint_targets[{idx}].backup_methods[{b_idx}] must be a non-empty string"
                        )
                elif isinstance(bm, dict):
                    if not isinstance(bm.get("name"), str) or not bm["name"].strip():
                        raise InputError(
                            f"painpoint_targets[{idx}].backup_methods[{b_idx}].name must be a non-empty string"
                        )
                    _validate_design_origin_fields(bm, f"painpoint_targets[{idx}].backup_methods[{b_idx}]")
                else:
                    raise InputError(
                        f"painpoint_targets[{idx}].backup_methods[{b_idx}] must be a string or object"
                    )
        _validate_painpoint_viz_plan(
            pp.get("painpoint_visualization_plan"),
            f"painpoint_targets[{idx}].painpoint_visualization_plan",
        )

    _validate_painpoint_viz_plan(
        charter.get("painpoint_visualization_plan"),
        "painpoint_visualization_plan",
    )
    _validate_authenticity_policy(charter.get("authenticity_vs_efficiency_policy"))
    _validate_module_diagnostic_matrix(charter.get("module_diagnostic_matrix"))

    if charter.get("combination_plan") is not None:
        cp = charter["combination_plan"]
        if not isinstance(cp, dict):
            raise InputError("Charter field 'combination_plan' must be an object")
        if cp.get("assembled_name") is not None and (
            not isinstance(cp["assembled_name"], str) or not cp["assembled_name"].strip()
        ):
            raise InputError("combination_plan.assembled_name must be a non-empty string")
        for list_k in ("backbone_ids", "module_ids"):
            if cp.get(list_k) is not None and (
                not isinstance(cp[list_k], list) or not all(isinstance(x, str) and x.strip() for x in cp[list_k])
            ):
                raise InputError(f"combination_plan.{list_k} must be a list of non-empty strings")
        for list_k in ("full_training_ablation_steps", "backup_combinations"):
            if cp.get(list_k) is not None and not isinstance(cp[list_k], list):
                raise InputError(f"combination_plan.{list_k} must be a list")

    if charter.get("pre_experiment_review") is not None:
        pr = charter["pre_experiment_review"]
        if not isinstance(pr, dict):
            raise InputError("Charter field 'pre_experiment_review' must be an object")
        if pr.get("review_phase") is not None and pr["review_phase"] != "pre_experiment":
            raise InputError("pre_experiment_review.review_phase must be 'pre_experiment'")
        if pr.get("verdict") is not None and pr["verdict"] not in VALID_PRE_REVIEW_VERDICTS:
            raise InputError(
                f"pre_experiment_review.verdict invalid: {pr['verdict']!r} (expected one of {VALID_PRE_REVIEW_VERDICTS})"
            )
        for str_k in ("why_effective_summary", "plain_language_summary"):
            if pr.get(str_k) is not None and (not isinstance(pr[str_k], str) or not pr[str_k].strip()):
                raise InputError(f"pre_experiment_review.{str_k} must be a non-empty string")
        for list_k in ("per_painpoint_rationale", "compatibility_risks", "top_venue_attack_rebuttals"):
            if pr.get(list_k) is not None and not isinstance(pr[list_k], list):
                raise InputError(f"pre_experiment_review.{list_k} must be a list")

    if not isinstance(charter["candidate_queue"], list):
        raise InputError("Charter field 'candidate_queue' must be a list")

    seen_cands: set[str] = set()
    for idx, cand in enumerate(charter["candidate_queue"]):
        if not isinstance(cand, dict):
            raise InputError(f"candidate_queue[{idx}] must be an object")
        cid = cand.get("candidate_id")
        if not isinstance(cid, str) or not cid.strip():
            raise InputError(f"candidate_queue[{idx}].candidate_id must be a non-empty string")
        if cid in seen_cands:
            raise InputError(f"Duplicate candidate_id in candidate_queue: {cid}")
        seen_cands.add(cid)
        cstatus = cand.get("status", "queued")
        if cstatus not in VALID_CANDIDATE_STATUSES:
            raise InputError(f"candidate_queue[{idx}].status invalid: {cstatus!r}")
        _validate_design_origin_fields(cand, f"candidate_queue[{idx}]")

    ms = charter["metrics_spec"]
    if not isinstance(ms, dict) or not isinstance(ms.get("primary"), dict):
        raise InputError("Charter field 'metrics_spec.primary' must be an object")
    primary = ms["primary"]
    for pk in ("name", "direction", "decimals", "min_meaningful_delta", "unit"):
        if pk not in primary:
            raise InputError(f"metrics_spec.primary missing required key: {pk}")
    if not isinstance(primary["name"], str) or not primary["name"].strip():
        raise InputError("metrics_spec.primary.name must be a non-empty string")
    if primary["direction"] not in ("higher", "lower"):
        raise InputError("metrics_spec.primary.direction must be 'higher' or 'lower'")
    if not is_strict_int(primary["decimals"]) or primary["decimals"] < 0:
        raise InputError("metrics_spec.primary.decimals must be a non-negative integer")
    if not is_finite_number(primary["min_meaningful_delta"]):
        raise InputError("metrics_spec.primary.min_meaningful_delta must be finite")
    if not isinstance(ms.get("secondary", []), list) or not isinstance(ms.get("efficiency", []), list):
        raise InputError("metrics_spec.secondary and metrics_spec.efficiency must be lists")

    ep = charter["evaluation_protocol"]
    if not isinstance(ep, dict):
        raise InputError("Charter field 'evaluation_protocol' must be an object")
    for ek in ("datasets", "min_seeds_full", "seed_list", "val_split", "test_split", "test_set_tuning_forbidden", "max_test_evals", "external_sota_baselines"):
        if ek not in ep:
            raise InputError(f"evaluation_protocol missing required key: {ek}")
    if ep["test_set_tuning_forbidden"] is not True:
        raise InputError("evaluation_protocol.test_set_tuning_forbidden must be true")
    if not is_strict_int(ep["min_seeds_full"]) or ep["min_seeds_full"] < 1:
        raise InputError("evaluation_protocol.min_seeds_full must be an integer >= 1")
    if not isinstance(ep["seed_list"], list) or not all(is_strict_int(s) for s in ep["seed_list"]):
        raise InputError("evaluation_protocol.seed_list must be a list of integers")
    if not is_strict_int(ep["max_test_evals"]) or ep["max_test_evals"] < 1:
        raise InputError("evaluation_protocol.max_test_evals must be an integer >= 1")
    ev_hash = ep.get("eval_manifest_sha256")
    if ev_hash is not None and ev_hash != "":
        if not isinstance(ev_hash, str) or not HEX64_RE.fullmatch(ev_hash):
            raise InputError("evaluation_protocol.eval_manifest_sha256 must be a 64-char lowercase hex SHA-256")

    gb = charter["goal_budget"]
    if not isinstance(gb, dict):
        raise InputError("Charter field 'goal_budget' must be an object")
    normalized_gb = dict(GOAL_BUDGET_DEFAULTS)
    normalized_gb.update(gb)

    int_positive_keys = (
        "max_total_trials",
        "max_candidates_to_try",
        "max_tune_trials_per_candidate",
        "max_compat_cycles_per_candidate",
        "max_redesigns_per_candidate",
        "max_review_rounds_per_candidate",
        "max_global_review_rounds",
        "max_consecutive_failures",
        "sanity_max_steps",
    )
    for k in int_positive_keys:
        if not is_strict_int(normalized_gb[k]) or normalized_gb[k] < 1:
            raise InputError(f"goal_budget.{k} must be an integer >= 1")
    for k in ("max_gpu_hours", "max_wall_hours"):
        if not is_finite_number(normalized_gb[k]) or float(normalized_gb[k]) <= 0:
            raise InputError(f"goal_budget.{k} must be a positive number")
    if not is_finite_number(normalized_gb["vram_safety_margin_gb"]) or float(normalized_gb["vram_safety_margin_gb"]) < 0:
        raise InputError("goal_budget.vram_safety_margin_gb must be >= 0")
    if not isinstance(normalized_gb["require_human_approval_before_test_unlock"], bool):
        raise InputError("goal_budget.require_human_approval_before_test_unlock must be boolean")
    if not isinstance(normalized_gb["stop_rules"], dict):
        raise InputError("goal_budget.stop_rules must be an object")

    result = dict(charter)
    result["experiment_mode"] = exp_mode
    result["goal_budget"] = normalized_gb
    return result


def resolve_log_path(hub: Path, log_path_str: str) -> Path:
    raw = Path(log_path_str).expanduser()
    if raw.is_absolute():
        return raw.resolve()
    # Prefer workspace-relative (hub.parent / raw), fall back to hub / raw.
    ws_candidate = (hub.parent / raw).resolve()
    if ws_candidate.exists():
        return ws_candidate
    hub_candidate = (hub / raw).resolve()
    if hub_candidate.exists():
        return hub_candidate
    return ws_candidate


def load_ledger_entries(hub: Path) -> list[dict[str, Any]]:
    ledger_path = hub / "experiment_ledger.jsonl"
    if not ledger_path.exists():
        return []
    entries: list[dict[str, Any]] = []
    text = ledger_path.read_text(encoding="utf-8")
    for line_no, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        obj = strict_json_loads(line, label=f"{ledger_path}:L{line_no}")
        if not isinstance(obj, dict):
            raise InputError(f"Ledger line {line_no} is not a JSON object")
        entries.append(obj)
    return entries


def compute_entry_sha256(entry: dict[str, Any]) -> str:
    payload = {k: v for k, v in entry.items() if k != "entry_sha256"}
    return sha256_bytes(canonical_json_bytes(payload))


def compute_config_signature(entry: dict[str, Any], hyperparams_hash: str) -> str:
    sig_payload: dict[str, Any] = {
        "active_modules": sorted(str(m) for m in entry["active_modules"]),
        "candidate_id": entry["candidate_id"],
        "git_sha": entry["git"]["sha"],
        "hyperparams_hash": hyperparams_hash,
        "seed": entry["seed"],
        "split": entry["split"],
        "stage": entry["stage"],
        "trial_role": entry["trial_role"],
    }
    if "full_training" in entry and entry["full_training"] is not None:
        sig_payload["full_training"] = entry["full_training"]
    return sha256_bytes(canonical_json_bytes(sig_payload))


def _check_full_training_policy(entry: dict[str, Any], charter: dict[str, Any] | None) -> str | None:
    """Enforce FULL_TRAINING_REQUIRED on core stages under full_train_first (or S2_full_ablation)."""
    if entry.get("full_training") is not False:
        return None
    stage = entry.get("stage")
    if stage not in FULL_TRAINING_REQUIRED_STAGES:
        return None
    mode = (
        charter.get("experiment_mode", DEFAULT_EXPERIMENT_MODE)
        if isinstance(charter, dict)
        else DEFAULT_EXPERIMENT_MODE
    )
    if mode == "full_train_first" or stage == "S2_full_ablation":
        return (
            f"FULL_TRAINING_REQUIRED: full_training=false is forbidden on stage {stage} "
            f"(experiment_mode={mode!r}; run complete full training or switch mode to 'proxy_then_full' for S2_falsify)"
        )
    return None


def _probe_live_git(repo_root: Path) -> dict[str, Any]:
    if not repo_root.is_dir():
        raise GateError(f"repo_root does not exist for --check-git: {repo_root}")
    try:
        sha = subprocess.check_output(
            ["git", "-C", str(repo_root), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.PIPE,
        ).strip()
        branch = subprocess.check_output(
            ["git", "-C", str(repo_root), "rev-parse", "--abbrev-ref", "HEAD"],
            text=True,
            stderr=subprocess.PIPE,
        ).strip()
        porcelain = subprocess.check_output(
            ["git", "-C", str(repo_root), "status", "--porcelain"],
            text=True,
            stderr=subprocess.PIPE,
        ).strip()
    except (OSError, subprocess.CalledProcessError) as exc:
        raise GateError(f"git inspection failed in {repo_root}: {exc}") from exc
    return {"sha": sha, "branch": branch, "dirty": bool(porcelain)}


def evaluate_goal_state(state: dict[str, Any], charter: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Deterministically evaluate /goal budget ceilings & state transitions."""
    gb = charter["goal_budget"]
    ep = charter["evaluation_protocol"]
    counters = state["counters"]
    budget = state["budget_used"]
    alerts: list[str] = []

    updated = json.loads(json.dumps(state))
    cur_status = updated["status"]

    if counters["total_trials"] >= gb["max_total_trials"]:
        alerts.append(f"max_total_trials reached ({counters['total_trials']}/{gb['max_total_trials']})")
    if float(budget["gpu_hours"]) >= float(gb["max_gpu_hours"]):
        alerts.append(f"max_gpu_hours reached ({budget['gpu_hours']:.3f}/{gb['max_gpu_hours']})")
    if float(budget["wall_hours"]) >= float(gb["max_wall_hours"]):
        alerts.append(f"max_wall_hours reached ({budget['wall_hours']:.3f}/{gb['max_wall_hours']})")

    escalation_reasons: list[str] = []
    if counters["consecutive_failures"] >= gb["max_consecutive_failures"]:
        escalation_reasons.append(
            f"max_consecutive_failures reached ({counters['consecutive_failures']}/{gb['max_consecutive_failures']})"
        )
    if counters["review_rounds_global"] >= gb["max_global_review_rounds"]:
        escalation_reasons.append(
            f"max_global_review_rounds reached ({counters['review_rounds_global']}/{gb['max_global_review_rounds']})"
        )
    if counters["test_evals"] >= ep["max_test_evals"]:
        alerts.append(f"max_test_evals reached ({counters['test_evals']}/{ep['max_test_evals']})")

    # Terminal HANDOFF_READY is preserved unless explicitly overridden by caller.
    if cur_status not in ("HANDOFF_READY", "ESCALATED_TO_USER", "BUDGET_EXHAUSTED_SAFE_STOP"):
        if escalation_reasons:
            updated["status"] = "ESCALATED_TO_USER"
            updated["halt_reason"] = "; ".join(escalation_reasons)
            updated["next_action"] = "ESCALATE_USER"
        elif any("max_total_trials" in a or "max_gpu_hours" in a or "max_wall_hours" in a for a in alerts):
            updated["status"] = "BUDGET_EXHAUSTED_SAFE_STOP"
            updated["halt_reason"] = "; ".join(
                a for a in alerts if "max_total_trials" in a or "max_gpu_hours" in a or "max_wall_hours" in a
            )
            updated["next_action"] = "SAFE_STOP_REPORT_USER"
        elif (
            gb.get("require_human_approval_before_test_unlock", False)
            and updated["stage"] == "S4_full_multiseed"
            and counters["test_evals"] == 0
            and not updated.get("test_unlocked", False)
        ):
            updated["status"] = "PAUSED_FOR_TEST_UNLOCK"
            updated["halt_reason"] = "require_human_approval_before_test_unlock"
            updated["next_action"] = "REQUEST_USER_TEST_UNLOCK"
        elif cur_status == "PAUSED_FOR_TEST_UNLOCK" and updated.get("test_unlocked", False):
            updated["status"] = "RUNNING"
            updated["halt_reason"] = None
            updated["next_action"] = "run_S4_test_eval"

    return updated, alerts + escalation_reasons


_STATUS_ZH = {
    "INIT": "初始化就绪（尚未启动正式训练）",
    "RUNNING": "实验正常推进中",
    "PAUSED_FOR_TEST_UNLOCK": "已暂停：等待人工确认后再解锁最终测试集",
    "HANDOFF_READY": "实验已达顶会标准，可导出论文写作交接包",
    "ESCALATED_TO_USER": "已安全暂停，需要你拍板确认",
    "BUDGET_EXHAUSTED_SAFE_STOP": "预算已达安全上限，已自动停机",
}
_STAGE_ZH = {
    "S0_baseline": "阶段 0：基座模型复现与痛点基线摸底",
    "S1_sanity": "阶段 1：短时工程冒烟自检（查显存与代码无报错）",
    "S2_full_ablation": "阶段 2：完整全量训练与逐模块消融验证",
    "S2_falsify": "阶段 2（省卡筛选模式）：轻量对照筛选",
    "S3_compat": "阶段 3：基座与创新模块深度适配诊断",
    "S4_full_multiseed": "阶段 4：多随机种子完整全量复核与最终测试",
    "S5_ablation_stress": "阶段 5：顶会完整对比表、压力测试与收尾审计",
}
_MODE_ZH = {
    "full_train_first": "完整全量训练优先（默认）",
    "proxy_then_full": "先轻量筛选再全量验证（省卡模式）",
}
_VERDICT_ZH = {
    "PASS": "通过（达到顶会发表水准，可冻结成果）",
    "TUNE_HYPERPARAMS": "方向有效，建议微调超参数后再复测",
    "DIAGNOSE_COMPATIBILITY": "发现模块与基座适配问题，需先排查兼容性",
    "REDESIGN_MODULE": "当前模块设计需重构后再测",
    "PIVOT_CANDIDATE": "当前方案未达预期，切换至下一备选方案",
    "ABORT_ESCALATE": "存在阻断性问题，已暂停等待人工裁决",
    "APPROVE_LAUNCH": "事前评判通过，批准按计划启动全量训练",
    "REVISE_COMBINATION": "事前评判建议调整模块组合后再启动",
    "SWITCH_TO_BACKUP": "事前评判建议直接启用备选方案",
}
_CAND_STATUS_ZH = {
    "queued": "待验证",
    "active": "正在验证",
    "passed": "已通过",
    "failed": "未通过",
    "pivoted": "已切换备选",
    "deferred": "暂缓",
}


def _humanize_next_action(action: str | None, active_cand_label: str) -> str:
    if not action:
        return "按当前实验计划继续推进下一步验证"
    if action == "run_S0_baseline":
        return "复现并核验基座模型基准成绩，建立验证集痛点基线"
    if action.startswith("run_S1_sanity"):
        return f"先对「{active_cand_label}」做 5 分钟以内工程冒烟检查，确认无显存溢出或代码报错后再启动完整全量训练"
    if action == "REQUEST_USER_TEST_UNLOCK":
        return "请核对当前验证集成绩与兼容结论；确认无误后批准解锁最终测试集"
    if action == "run_S4_test_eval":
        return "在代码干净无改动的前提下执行多随机种子最终测试集评测"
    if action == "export_writing_handoff":
        return "冻结最终代码版本并导出论文写作与画图交接包"
    if action == "SAFE_STOP_REPORT_USER":
        return "本次预授权预算已用完，请审阅当前成果后决定是否追加预算或收尾"
    if action == "ESCALATE_USER":
        return "已触发安全停机护栏，请审阅提醒事项后决定下一步方向"
    return str(action)


def _humanize_alert(msg: str) -> str:
    text = str(msg)
    replacements = (
        ("max_total_trials reached", "总实验轮次已达上限"),
        ("max_gpu_hours reached", "GPU 机时已达预算上限"),
        ("max_wall_hours reached", "实际运行总耗时已达上限"),
        ("max_consecutive_failures reached", "连续失败次数已达安全停机阈值"),
        ("max_global_review_rounds reached", "总审稿轮次已达上限"),
        ("max_test_evals reached", "最终测试集评测次数已达上限"),
        ("require_human_approval_before_test_unlock", "等待人工确认后再解锁最终测试集"),
        ("candidate_queue_exhausted", "全部候选方案均已验证完毕，无剩余备选"),
        ("max_candidates_to_try reached", "可尝试候选方案数量已达上限"),
    )
    for src, dst in replacements:
        text = text.replace(src, dst)
    return text


def build_goal_checkpoint_md(state: dict[str, Any], charter: dict[str, Any], alerts: list[str]) -> str:
    gb = charter["goal_budget"]
    ep = charter["evaluation_protocol"]
    c = state["counters"]
    b = state["budget_used"]
    mode = charter.get("experiment_mode", DEFAULT_EXPERIMENT_MODE)

    # Resolve confirmed backbone summary (primary + backup + cross-backbone)
    backbones = charter.get("backbones")
    backup_bb_parts: list[str] = []
    if isinstance(backbones, list) and backbones:
        bb_parts = []
        for bb in backbones:
            if isinstance(bb, dict) and bb.get("name"):
                role_raw = str(bb.get("role", "primary"))
                role_zh = {
                    "primary": "主基座",
                    "backup": "备选基座",
                    "secondary": "辅助基座",
                    "cross_backbone": "跨基座泛化",
                }.get(role_raw, "基座")
                bb_parts.append(f"{bb['name']}（{role_zh}）")
                if role_raw == "backup":
                    trig = bb.get("fallback_trigger")
                    backup_bb_parts.append(
                        f"{bb['name']}" + (f"（切换条件：{trig}）" if isinstance(trig, str) and trig.strip() else "")
                    )
        bb_summary = "；".join(bb_parts) if bb_parts else str(charter["backbone"].get("name", "未命名基座"))
    else:
        bb_summary = str(charter["backbone"].get("name", "未命名基座"))
    backup_bb_summary = "；".join(backup_bb_parts) if backup_bb_parts else "未登记独立备选基座"

    # Resolve active candidate & combination
    active_cid = state.get("active_candidate_id")
    active_cand_obj = next(
        (item for item in charter["candidate_queue"] if item.get("candidate_id") == active_cid),
        None,
    )
    if active_cand_obj:
        active_cand_label = f"{active_cand_obj.get('name', active_cid)}（编号 {active_cid}）"
    elif active_cid:
        active_cand_label = str(active_cid)
    else:
        active_cand_label = "纯基座基线"

    # Self-designed originality & mathematical explanation summary
    origin_map_zh = {
        "self_designed_from_survey_idea": "灵感源于调研论文 · 模块自研原创",
        "novel_from_scratch": "完全自研原创设计",
    }
    if active_cand_obj and active_cand_obj.get("design_origin"):
        origin_zh = origin_map_zh.get(str(active_cand_obj["design_origin"]), "自研原创模块")
    else:
        origin_zh = "按实验规划自研验证"
    has_math = bool(
        (active_cand_obj and active_cand_obj.get("math_formulation"))
        or any(
            isinstance(pp, dict)
            and isinstance(pp.get("primary_method"), dict)
            and pp["primary_method"].get("math_formulation")
            for pp in charter.get("painpoint_targets") or []
        )
    )
    has_viz = bool(
        charter.get("painpoint_visualization_plan")
        or any(
            isinstance(pp, dict) and pp.get("painpoint_visualization_plan")
            for pp in charter.get("painpoint_targets") or []
        )
    )
    design_math_zh = (
        f"{origin_zh} ｜ 数学机理解释：{'已登记' if has_math else '待补充'} ｜ 痛点可视化规划：{'已登记' if has_viz else '待补充'}"
    )

    # Upstream survey MD backup pool paths
    ur = charter.get("upstream_research") if isinstance(charter.get("upstream_research"), dict) else {}
    survey_paths = [
        f"{lbl}：{ur[k]}"
        for lbl, k in (
            ("调研总报告", "survey_report_path"),
            ("选题简报", "focus_brief_path"),
            ("论文库", "papers_json_path"),
        )
        if isinstance(ur.get(k), str) and ur[k].strip()
    ]
    survey_pool_zh = "；".join(survey_paths) if survey_paths else "未登记上游调研文档路径"

    combo_plan = charter.get("combination_plan") if isinstance(charter.get("combination_plan"), dict) else {}
    combo_name = combo_plan.get("assembled_name")
    lock_text = "已锁定防篡改测评集" if state.get("eval_manifest_sha256") else "尚未锁定测评集"

    last_verdict = state.get("last_verdict")
    verdict_zh = _VERDICT_ZH.get(str(last_verdict), str(last_verdict)) if last_verdict else "暂无（尚未进入审稿环节）"
    halt_reason = state.get("halt_reason")
    halt_zh = _humanize_alert(halt_reason) if halt_reason else "无"
    next_step_zh = _humanize_next_action(state.get("next_action"), active_cand_label)

    # v1.4 Pre-registered module diagnostic rules & authenticity-over-efficiency summary
    diag_matrix = charter.get("module_diagnostic_matrix")
    auth_policy = charter.get("authenticity_vs_efficiency_policy")
    v14_summary_lines: list[str] = []
    if isinstance(diag_matrix, list) and diag_matrix:
        v14_summary_lines.append(
            f"- **事前模块故障诊断规则**：已预登记 {len(diag_matrix)} 条组件级故障—症状定位规则（必须基于真实实验结果定责）"
        )
    if isinstance(auth_policy, dict):
        comp_cnt = len(auth_policy.get("efficiency_compromises") or [])
        comp_note = f"；已登记 {comp_cnt} 项临时效率妥协及全量复核预案" if comp_cnt else "；当前未引入任何快捷近似妥协"
        v14_summary_lines.append(
            f"- **真实性与效率原则**：真实性第一（效率优化绝不替代完整全量真实痛点验证{comp_note}）"
        )

    health_zh_map = {
        "HEALTHY": "健康正常",
        "PARTIAL_FAULT": "部分异常",
        "FAULT_CONFIRMED": "已确认故障",
        "INCONCLUSIVE": "数据不足待定",
    }
    latest_diag = state.get("latest_module_diagnosis")
    latest_diag_zh: str | None = None
    if isinstance(latest_diag, list) and latest_diag:
        parts = []
        for item in latest_diag[:6]:
            if isinstance(item, dict) and item.get("component_name"):
                st_zh = health_zh_map.get(str(item.get("health_status", "")), "已核查")
                parts.append(f"{item['component_name']}（{st_zh}）")
        if parts:
            latest_diag_zh = "；".join(parts)

    lines = [
        f"# 实验进度简报 — {charter['project_name']}",
        "",
        "## 当前进度",
        "",
        f"- **更新时间（UTC）**：{utc_now_iso()}",
        f"- **当前状态**：{_STATUS_ZH.get(state['status'], state['status'])}",
        f"- **所处阶段**：{_STAGE_ZH.get(state['stage'], state['stage'])}",
        f"- **实验策略**：{_MODE_ZH.get(mode, mode)} ｜ **测评防篡改锁**：{lock_text}",
        "",
        "## 正在验证的基座与创新组合",
        "",
        f"- **已确定基座**：{bb_summary}",
        f"- **备选基座概况**：{backup_bb_summary}",
        f"- **当前验证方案**：{active_cand_label}" + (f" ｜ **组合名称**：{combo_name}" if combo_name else ""),
        f"- **自研模块与数学/可视化状态**：{design_math_zh}",
        *v14_summary_lines,
        f"- **上游调研备选池路径**：{survey_pool_zh}",
        f"- **代码分支**：{state.get('active_branch') or '尚未切换独立分支'}",
        f"- **最近一次试次**：{state.get('current_trial_id') or '暂无'} ｜ **当前最佳已验试次**：{state.get('best_verified_trial_id') or '暂无'}",
        "",
        "## 已消耗预算与安全余量",
        "",
        "| 资源项 | 已使用 | 预算上限 |",
        "| :--- | ---: | ---: |",
        f"| 总实验试次 | {c['total_trials']} 次 | {gb['max_total_trials']} 次 |",
        f"| GPU 机时 | {b['gpu_hours']:.2f} 小时 | {gb['max_gpu_hours']} 小时 |",
        f"| 实际耗时 | {b['wall_hours']:.2f} 小时 | {gb['max_wall_hours']} 小时 |",
        f"| 连续失败次数 | {c['consecutive_failures']} 次 | {gb['max_consecutive_failures']} 次 |",
        f"| 当前方案调参 / 适配排查 / 重构 | {c['tune_trials']} / {c['compat_cycles']} / {c['redesigns']} | {gb['max_tune_trials_per_candidate']} / {gb['max_compat_cycles_per_candidate']} / {gb['max_redesigns_per_candidate']} |",
        f"| 审稿轮次（当前方案 / 全局） | {c['review_rounds_candidate']} / {c['review_rounds_global']} | {gb['max_review_rounds_per_candidate']} / {gb['max_global_review_rounds']} |",
        f"| 最终测试集评测次数 | {c['test_evals']} 次 | {ep['max_test_evals']} 次 |",
        "",
        "## 候选方案排期状态",
        "",
    ]
    for cand in charter["candidate_queue"]:
        st_zh = _CAND_STATUS_ZH.get(cand.get("status", "queued"), cand.get("status", "queued"))
        lines.append(
            f"- 排序 {cand.get('rank', '-')}｜**{cand.get('name', cand['candidate_id'])}**（{cand['candidate_id']}）：{st_zh}"
        )

    lines.extend([
        "",
        "## 最新审稿结论与下一步动作",
        "",
        f"- **最新审稿结论**：{verdict_zh}",
        *(
            [f"- **最近实证模块健康诊断**：{latest_diag_zh}"]
            if latest_diag_zh
            else []
        ),
        f"- **暂停或风险说明**：{halt_zh}",
        f"- **下一步动作**：{next_step_zh}",
    ])
    if alerts:
        lines.extend(["", "## 安全提醒", ""])
        for alert in alerts:
            lines.append(f"- {_humanize_alert(alert)}")
    return "\n".join(lines) + "\n"


def cmd_init_charter(args: argparse.Namespace) -> int:
    raw = load_json_arg(args.charter, label="charter")
    charter = validate_charter(raw)
    hub = Path(args.hub).expanduser().resolve()
    hub.mkdir(parents=True, exist_ok=True)
    (hub / "logs").mkdir(parents=True, exist_ok=True)

    charter_dst = hub / "experiment_charter.json"
    write_atomic_json(charter_dst, charter)

    ledger_path = hub / "experiment_ledger.jsonl"
    if not ledger_path.exists():
        write_atomic_text(ledger_path, "")

    active_cand = next(
        (c["candidate_id"] for c in charter["candidate_queue"] if c.get("status") == "active"),
        None,
    )
    if active_cand is None:
        queued = sorted(
            (c for c in charter["candidate_queue"] if c.get("status", "queued") == "queued"),
            key=lambda c: (c.get("rank", 9999), c["candidate_id"]),
        )
        active_cand = queued[0]["candidate_id"] if queued else "baseline"

    goal_state = {
        "schema_version": charter["schema_version"],
        "experiment_mode": charter["experiment_mode"],
        "status": "INIT",
        "stage": "S0_baseline",
        "active_candidate_id": active_cand,
        "active_branch": None,
        "current_trial_id": None,
        "best_verified_trial_id": None,
        "eval_manifest_sha256": charter["evaluation_protocol"].get("eval_manifest_sha256"),
        "counters": {
            "total_trials": 0,
            "tune_trials": 0,
            "compat_cycles": 0,
            "redesigns": 0,
            "review_rounds_candidate": 0,
            "review_rounds_global": 0,
            "consecutive_failures": 0,
            "test_evals": 0,
        },
        "budget_used": {
            "gpu_hours": 0.0,
            "wall_hours": 0.0,
        },
        "tried_signatures": [],
        "active_jobs": [],
        "last_verdict": None,
        "halt_reason": None,
        "next_action": "run_S0_baseline",
    }
    state_dst = hub / "goal_state.json"
    write_atomic_json(state_dst, goal_state)

    result = {
        "ok": True,
        "hub": str(hub),
        "charter_path": str(charter_dst),
        "goal_state_path": str(state_dst),
        "ledger_path": str(ledger_path),
        "charter_id": charter["charter_id"],
        "experiment_mode": charter["experiment_mode"],
        "candidates": len(charter["candidate_queue"]),
        "active_candidate_id": active_cand,
    }
    _emit(result, args.json, lambda r: f"[OK] Initialized exp_hub at {r['hub']} (charter={r['charter_id']}, candidates={r['candidates']})")
    return 0


def cmd_hash_manifest(args: argparse.Namespace) -> int:
    raw_items = [p.strip() for p in args.paths.split(",") if p.strip()]
    if not raw_items:
        raise InputError("--paths must specify at least one file or directory")

    base_dir = Path(args.base_dir).expanduser().resolve() if args.base_dir else None
    collected: dict[str, Path] = {}
    skip_names = {".git", "__pycache__", ".DS_Store"}

    for item in raw_items:
        p = Path(item).expanduser().resolve()
        if not p.exists():
            raise InputError(f"Manifest path not found: {p}")
        if p.is_file():
            key = p.relative_to(base_dir).as_posix() if base_dir and _is_relative_to(p, base_dir) else p.as_posix()
            collected[key] = p
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if child.is_file() and not any(part in skip_names for part in child.parts):
                    key = child.relative_to(base_dir).as_posix() if base_dir and _is_relative_to(child, base_dir) else child.as_posix()
                    collected[key] = child
        else:
            raise InputError(f"Unsupported manifest path type: {p}")

    if not collected:
        raise InputError("No files found under --paths")

    files_meta = []
    manifest_hasher = hashlib.sha256()
    for key in sorted(collected):
        fp = collected[key]
        digest = sha256_file(fp)
        size = fp.stat().st_size
        manifest_hasher.update(f"{key}\0{digest}\n".encode("utf-8"))
        files_meta.append({"path": key, "size_bytes": size, "sha256": digest})

    manifest_sha = manifest_hasher.hexdigest()
    result = {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        "eval_manifest_sha256": manifest_sha,
        "file_count": len(files_meta),
        "files": files_meta,
    }
    if args.out:
        out_path = Path(args.out).expanduser().resolve()
        write_atomic_json(out_path, result)
        result["out_path"] = str(out_path)

    _emit(result, args.json, lambda r: f"[OK] eval_manifest_sha256={r['eval_manifest_sha256']} ({r['file_count']} files)")
    return 0


def _is_relative_to(path: Path, base: Path) -> bool:
    try:
        path.relative_to(base)
        return True
    except ValueError:
        return False


def _validate_entry_fields(entry: Any) -> dict[str, Any]:
    if not isinstance(entry, dict):
        raise InputError("Ledger entry must be a JSON object")
    assert_all_finite(entry, "entry")

    missing = [k for k in REQUIRED_ENTRY_KEYS if k not in entry]
    if missing:
        raise InputError(f"Ledger entry missing required keys: {', '.join(missing)}")

    if not isinstance(entry["trial_id"], str) or not entry["trial_id"].strip():
        raise InputError("entry.trial_id must be a non-empty string")
    if entry["parent_trial_id"] is not None and (not isinstance(entry["parent_trial_id"], str) or not entry["parent_trial_id"].strip()):
        raise InputError("entry.parent_trial_id must be null or a non-empty string")
    if not isinstance(entry["candidate_id"], str) or not entry["candidate_id"].strip():
        raise InputError("entry.candidate_id must be a non-empty string")
    if entry["stage"] not in VALID_STAGES:
        raise InputError(f"Invalid stage: {entry['stage']!r} (expected one of {VALID_STAGES})")
    if entry["trial_role"] not in VALID_TRIAL_ROLES:
        raise InputError(f"Invalid trial_role: {entry['trial_role']!r}")
    if entry["status"] not in VALID_STATUSES:
        raise InputError(f"Invalid status: {entry['status']!r}")
    if entry["split"] not in VALID_SPLITS:
        raise InputError(f"Invalid split: {entry['split']!r}")
    if not is_strict_int(entry["seed"]):
        raise InputError("entry.seed must be an integer")

    git = entry["git"]
    if not isinstance(git, dict):
        raise InputError("entry.git must be an object")
    for gk in ("sha", "branch", "dirty", "diff_patch_sha256"):
        if gk not in git:
            raise InputError(f"entry.git missing key: {gk}")
    if not isinstance(git["sha"], str) or not git["sha"].strip():
        raise InputError("entry.git.sha must be a non-empty string")
    if not isinstance(git["branch"], str) or not git["branch"].strip():
        raise InputError("entry.git.branch must be a non-empty string")
    if not isinstance(git["dirty"], bool):
        raise InputError("entry.git.dirty must be a boolean")
    if git["diff_patch_sha256"] is not None and (
        not isinstance(git["diff_patch_sha256"], str) or not HEX64_RE.fullmatch(git["diff_patch_sha256"])
    ):
        raise InputError("entry.git.diff_patch_sha256 must be null or 64-hex SHA-256")

    if not isinstance(entry["eval_manifest_sha256"], str) or not HEX64_RE.fullmatch(entry["eval_manifest_sha256"]):
        raise InputError("entry.eval_manifest_sha256 must be a 64-char lowercase hex SHA-256")
    if not isinstance(entry["hyperparams"], dict):
        raise InputError("entry.hyperparams must be an object")
    if not isinstance(entry["active_modules"], list) or not all(isinstance(m, str) for m in entry["active_modules"]):
        raise InputError("entry.active_modules must be a list of strings")

    hw = entry["hardware"]
    if not isinstance(hw, dict):
        raise InputError("entry.hardware must be an object")
    missing_hw = [k for k in HARDWARE_KEYS if k not in hw]
    if missing_hw:
        raise InputError(f"entry.hardware missing keys: {', '.join(missing_hw)}")

    metrics = entry["metrics"]
    if not isinstance(metrics, dict):
        raise InputError("entry.metrics must be an object")
    for mk, mv in metrics.items():
        if not is_finite_number(mv):
            raise InputError(f"entry.metrics[{mk!r}] must be a finite number")

    if not isinstance(entry["painpoint_slice_metrics"], dict):
        raise InputError("entry.painpoint_slice_metrics must be an object")
    if not isinstance(entry["compat_signals"], dict):
        raise InputError("entry.compat_signals must be an object")
    if not isinstance(entry["log_path"], str) or not entry["log_path"].strip():
        raise InputError("entry.log_path must be a non-empty string")
    if not isinstance(entry["notes"], str):
        raise InputError("entry.notes must be a string")
    if "full_training" in entry and entry["full_training"] is not None:
        if not isinstance(entry["full_training"], bool):
            raise InputError("entry.full_training must be a boolean")

    return dict(entry)


def _load_hub_files(hub: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    charter_path = hub / "experiment_charter.json"
    state_path = hub / "goal_state.json"
    if not charter_path.is_file():
        raise InputError(f"Charter not found in hub: {charter_path}")
    if not state_path.is_file():
        raise InputError(f"goal_state.json not found in hub: {state_path}")
    charter = validate_charter(strict_json_loads(charter_path.read_text(encoding="utf-8"), label=str(charter_path)))
    state = strict_json_loads(state_path.read_text(encoding="utf-8"), label=str(state_path))
    if not isinstance(state, dict):
        raise InputError("goal_state.json must be a JSON object")
    return charter, state


def cmd_record(args: argparse.Namespace) -> int:
    hub = Path(args.hub).expanduser().resolve()
    charter, state = _load_hub_files(hub)
    raw_entry = load_json_arg(args.entry, label="entry")
    entry = _validate_entry_fields(raw_entry)

    existing = load_ledger_entries(hub)
    existing_ids = {e["trial_id"] for e in existing}
    if entry["trial_id"] in existing_ids:
        raise GateError(f"Duplicate trial_id already exists in ledger: {entry['trial_id']}")
    if entry["parent_trial_id"] is not None and entry["parent_trial_id"] not in existing_ids:
        raise GateError(f"parent_trial_id not found in ledger: {entry['parent_trial_id']}")

    # Verify log file existence and SHA-256.
    resolved_log = resolve_log_path(hub, entry["log_path"])
    if not resolved_log.is_file():
        raise GateError(f"Raw log file does not exist: {entry['log_path']} (resolved: {resolved_log})")
    actual_log_sha = sha256_file(resolved_log)
    if entry.get("log_sha256") is not None and entry["log_sha256"] != actual_log_sha:
        raise GateError(
            f"log_sha256 mismatch for {entry['log_path']}: provided={entry['log_sha256']} actual={actual_log_sha}"
        )
    entry["log_sha256"] = actual_log_sha

    # Optional live git check.
    if args.check_git:
        live = _probe_live_git(Path(charter["repo_root"]).expanduser().resolve())
        if live["sha"] != entry["git"]["sha"] or live["dirty"] != entry["git"]["dirty"]:
            raise GateError(
                f"--check-git mismatch: entry=({entry['git']['sha']}, dirty={entry['git']['dirty']}) "
                f"vs live=({live['sha']}, dirty={live['dirty']})"
            )

    # Hard invariant: clean git tree required on S4/S5.
    if entry["stage"] in CLEAN_GIT_REQUIRED_STAGES and entry["git"]["dirty"]:
        raise GateError(f"git.dirty=true is FORBIDDEN for stage {entry['stage']} (VETO_INTEGRITY)")

    # Hard invariant (v1.1): full_training=false is forbidden on core stages under full_train_first (or S2_full_ablation).
    ft_err = _check_full_training_policy(entry, charter)
    if ft_err:
        raise GateError(ft_err)

    # Hard invariant: eval_manifest_sha256 must match charter if set in charter.
    charter_ev_hash = charter["evaluation_protocol"].get("eval_manifest_sha256")
    if charter_ev_hash and entry["eval_manifest_sha256"] != charter_ev_hash:
        raise GateError(
            f"eval_manifest_sha256 mismatch: entry={entry['eval_manifest_sha256']} != charter={charter_ev_hash} (VETO_INTEGRITY)"
        )

    # Hold-out test budget check.
    max_test_evals = charter["evaluation_protocol"]["max_test_evals"]
    if entry["split"] == "test":
        if state["counters"]["test_evals"] >= max_test_evals:
            raise GateError(
                f"Hold-out test eval limit exceeded ({state['counters']['test_evals']}/{max_test_evals}) (VETO_PHACKING_LIMIT)"
            )
        if charter["goal_budget"].get("require_human_approval_before_test_unlock", False) and not state.get("test_unlocked", False):
            raise GateError("Hold-out test split is locked awaiting human approval (PAUSED_FOR_TEST_UNLOCK)")

    # Compute/verify hyperparams_hash and config_signature.
    hp_hash = sha256_bytes(canonical_json_bytes(entry["hyperparams"]))
    if entry.get("hyperparams_hash") is not None and entry["hyperparams_hash"] != hp_hash:
        raise GateError(f"hyperparams_hash mismatch: provided={entry['hyperparams_hash']} computed={hp_hash}")
    entry["hyperparams_hash"] = hp_hash

    cfg_sig = compute_config_signature(entry, hp_hash)
    if entry.get("config_signature") is not None and entry["config_signature"] != cfg_sig:
        raise GateError(f"config_signature mismatch: provided={entry['config_signature']} computed={cfg_sig}")
    entry["config_signature"] = cfg_sig

    known_sigs = set(state.get("tried_signatures", [])) | {e.get("config_signature") for e in existing}
    if not args.allow_duplicate and cfg_sig in known_sigs:
        raise GateError(f"Duplicate config_signature already tried: {cfg_sig} (pass --allow-duplicate to override)")

    # Chain fields.
    entry_sv = entry.get("schema_version")
    if entry_sv is not None and entry_sv not in VALID_SCHEMA_VERSIONS:
        raise InputError(
            f"Unsupported entry schema_version: {entry_sv!r} (expected one of {VALID_SCHEMA_VERSIONS})"
        )
    entry["schema_version"] = entry_sv or charter.get("schema_version") or SCHEMA_VERSION
    entry["timestamp_utc"] = entry.get("timestamp_utc") or utc_now_iso()
    entry["seq"] = len(existing) + 1
    entry["prev_entry_sha256"] = existing[-1]["entry_sha256"] if existing else GENESIS_HASH
    entry["entry_sha256"] = compute_entry_sha256(entry)

    # Atomic rewrite of ledger with appended canonical line.
    ledger_path = hub / "experiment_ledger.jsonl"
    lines = [canonical_json_bytes(e).decode("utf-8") for e in existing]
    lines.append(canonical_json_bytes(entry).decode("utf-8"))
    write_atomic_text(ledger_path, "\n".join(lines) + "\n")

    # Update goal_state counters atomically.
    c = state["counters"]
    c["total_trials"] += 1
    if entry["trial_role"] == "tune":
        c["tune_trials"] += 1
    if entry["stage"] == "S3_compat":
        c["compat_cycles"] += 1
    if entry["trial_role"] == "redesign":
        c["redesigns"] += 1
    if entry["split"] == "test":
        c["test_evals"] += 1
    c["consecutive_failures"] = 0 if entry["status"] == "ok" else c["consecutive_failures"] + 1

    hw = entry["hardware"]
    gpu_h = float(hw["gpu_hours"]) if is_finite_number(hw.get("gpu_hours")) else 0.0
    wall_s = float(hw["wall_time_sec"]) if is_finite_number(hw.get("wall_time_sec")) else 0.0
    state["budget_used"]["gpu_hours"] = round(float(state["budget_used"]["gpu_hours"]) + gpu_h, 6)
    state["budget_used"]["wall_hours"] = round(float(state["budget_used"]["wall_hours"]) + (wall_s / 3600.0), 6)

    if cfg_sig not in state["tried_signatures"]:
        state["tried_signatures"].append(cfg_sig)
    state["current_trial_id"] = entry["trial_id"]
    state["stage"] = entry["stage"]
    state["active_branch"] = entry["git"]["branch"]
    if state["status"] == "INIT":
        state["status"] = "RUNNING"

    state, alerts = evaluate_goal_state(state, charter)
    write_atomic_json(hub / "goal_state.json", state)

    result = {
        "ok": True,
        "seq": entry["seq"],
        "trial_id": entry["trial_id"],
        "entry_sha256": entry["entry_sha256"],
        "prev_entry_sha256": entry["prev_entry_sha256"],
        "log_sha256": entry["log_sha256"],
        "hyperparams_hash": entry["hyperparams_hash"],
        "config_signature": entry["config_signature"],
        "goal_status": state["status"],
        "budget_alerts": alerts,
    }
    _emit(
        result,
        args.json,
        lambda r: f"[OK] Recorded seq={r['seq']} trial={r['trial_id']} sha256={r['entry_sha256'][:12]} goal={r['goal_status']}",
    )
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    hub = Path(args.hub).expanduser().resolve()
    charter_path = hub / "experiment_charter.json"
    charter = None
    if charter_path.is_file():
        charter = validate_charter(strict_json_loads(charter_path.read_text(encoding="utf-8"), label=str(charter_path)))

    ledger_path = hub / "experiment_ledger.jsonl"
    if not ledger_path.is_file():
        raise InputError(f"Ledger not found: {ledger_path}")

    violations: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    prev_hash = GENESIS_HASH
    head_seq = 0
    head_sha = GENESIS_HASH
    charter_ev_hash = charter["evaluation_protocol"].get("eval_manifest_sha256") if charter else None

    raw_lines = [ln for ln in ledger_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    for expected_seq, raw in enumerate(raw_lines, 1):
        try:
            entry = strict_json_loads(raw, label=f"ledger:L{expected_seq}")
        except InputError as exc:
            violations.append({"seq": expected_seq, "code": "VETO_INTEGRITY", "message": str(exc)})
            continue

        if not isinstance(entry, dict):
            violations.append({"seq": expected_seq, "code": "VETO_INTEGRITY", "message": "entry is not an object"})
            continue

        tid = entry.get("trial_id", f"<line-{expected_seq}>")

        # Sequence & chain checks.
        if entry.get("seq") != expected_seq:
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": f"seq={entry.get('seq')} expected={expected_seq}"})
        if entry.get("prev_entry_sha256") != prev_hash:
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": "prev_entry_sha256 broken chain link"})

        stored_hash = entry.get("entry_sha256")
        try:
            recomputed = compute_entry_sha256(entry)
        except InputError as exc:
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": str(exc)})
            recomputed = ""
        if not stored_hash or stored_hash != recomputed:
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": "entry_sha256 mismatch (tampered entry)"})

        prev_hash = stored_hash if isinstance(stored_hash, str) else ""
        head_seq = expected_seq
        head_sha = prev_hash

        if "schema_version" in entry and entry["schema_version"] not in VALID_SCHEMA_VERSIONS:
            violations.append({
                "seq": expected_seq,
                "trial_id": tid,
                "code": "VETO_INTEGRITY",
                "message": f"unsupported schema_version: {entry['schema_version']!r}",
            })

        # Schema & provenance checks.
        try:
            _validate_entry_fields(entry)
        except InputError as exc:
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": str(exc)})
            continue

        if tid in seen_ids:
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": "duplicate trial_id"})
        parent_id = entry.get("parent_trial_id")
        if parent_id is not None and parent_id not in seen_ids:
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": f"parent_trial_id {parent_id!r} missing before seq {expected_seq}"})
        seen_ids.add(tid)

        # Hyperparams hash check.
        hp_hash = sha256_bytes(canonical_json_bytes(entry["hyperparams"]))
        if entry.get("hyperparams_hash") != hp_hash:
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": "hyperparams_hash mismatch"})

        # Clean git check on S4/S5.
        if entry["stage"] in CLEAN_GIT_REQUIRED_STAGES and entry["git"]["dirty"]:
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": f"git.dirty=true on {entry['stage']}"})

        # Full-training-first check (v1.1).
        ft_err = _check_full_training_policy(entry, charter)
        if ft_err:
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "FULL_TRAINING_REQUIRED", "message": ft_err})

        # Eval manifest lock check.
        if charter_ev_hash and entry["eval_manifest_sha256"] != charter_ev_hash:
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": "eval_manifest_sha256 differs from charter"})

        # Raw log file existence & SHA-256 verification.
        resolved_log = resolve_log_path(hub, entry["log_path"])
        if not resolved_log.is_file():
            violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": f"log_path missing: {entry['log_path']}"})
        else:
            actual_log_sha = sha256_file(resolved_log)
            if entry.get("log_sha256") != actual_log_sha:
                violations.append({"seq": expected_seq, "trial_id": tid, "code": "VETO_INTEGRITY", "message": f"log_sha256 mismatch for {entry['log_path']}"})

    ok = len(violations) == 0
    result = {
        "ok": ok,
        "hub": str(hub),
        "entries_checked": len(raw_lines),
        "head_seq": head_seq,
        "head_sha256": head_sha,
        "violation_count": len(violations),
        "violations": violations,
    }
    _emit(
        result,
        args.json,
        lambda r: f"[{'PASS' if r['ok'] else 'FAIL'}] Ledger verify: {r['entries_checked']} entries, {r['violation_count']} violations",
    )
    return 0 if ok else 1


def cmd_state(args: argparse.Namespace) -> int:
    hub = Path(args.hub).expanduser().resolve()
    charter, state = _load_hub_files(hub)

    if args.update:
        patch = load_json_arg(args.update, label="state update")
        if not isinstance(patch, dict):
            raise InputError("--update must be a JSON object")
        assert_all_finite(patch, "state_update")
        if "status" in patch and patch["status"] not in VALID_GOAL_STATUSES:
            raise InputError(f"Invalid goal status: {patch['status']!r}")
        if "stage" in patch and patch["stage"] not in VALID_STAGES:
            raise InputError(f"Invalid stage: {patch['stage']!r}")
        for k, v in patch.items():
            if k in ("counters", "budget_used") and isinstance(v, dict) and isinstance(state.get(k), dict):
                state[k].update(v)
            else:
                state[k] = v

    state, alerts = evaluate_goal_state(state, charter)
    write_atomic_json(hub / "goal_state.json", state)

    checkpoint_path = None
    if args.write_checkpoint:
        cp = hub / "goal_checkpoint.md"
        write_atomic_text(cp, build_goal_checkpoint_md(state, charter, alerts))
        checkpoint_path = str(cp)

    can_continue = state["status"] in ("INIT", "RUNNING")
    result = {
        "ok": True,
        "can_continue": can_continue,
        "status": state["status"],
        "stage": state["stage"],
        "active_candidate_id": state.get("active_candidate_id"),
        "halt_reason": state.get("halt_reason"),
        "next_action": state.get("next_action"),
        "alerts": alerts,
        "checkpoint_path": checkpoint_path,
        "state": state,
    }
    _emit(
        result,
        args.json,
        lambda r: f"[STATE] status={r['status']} stage={r['stage']} cand={r['active_candidate_id']} can_continue={r['can_continue']}",
    )
    return 0


def cmd_queue_next(args: argparse.Namespace) -> int:
    hub = Path(args.hub).expanduser().resolve()
    charter, state = _load_hub_files(hub)
    queue = charter["candidate_queue"]

    backup_backbones = [
        bb for bb in (charter.get("backbones") or [])
        if isinstance(bb, dict) and bb.get("role") == "backup"
    ]
    ur = charter.get("upstream_research") if isinstance(charter.get("upstream_research"), dict) else {}
    upstream_survey_sources = {
        "survey_report_path": ur.get("survey_report_path"),
        "focus_brief_path": ur.get("focus_brief_path"),
        "papers_json_path": ur.get("papers_json_path"),
    }

    cur_id = state.get("active_candidate_id")
    if args.mark_current:
        if args.mark_current not in VALID_MARK_STATUSES:
            raise InputError(f"Invalid --mark-current value: {args.mark_current!r}")
        for cand in queue:
            if cand["candidate_id"] == cur_id:
                cand["status"] = args.mark_current
                break

    if args.mark_current == "passed":
        state["status"] = "HANDOFF_READY"
        state["halt_reason"] = None
        state["next_action"] = "export_writing_handoff"
        write_atomic_json(hub / "experiment_charter.json", charter)
        write_atomic_json(hub / "goal_state.json", state)
        result = {
            "ok": True,
            "action": "CANDIDATE_PASSED",
            "candidate_id": cur_id,
            "goal_status": state["status"],
            "candidate": next((c for c in queue if c["candidate_id"] == cur_id), None),
            "backup_backbones": backup_backbones,
            "upstream_survey_sources": upstream_survey_sources,
            "next_step_guidance": (
                "Candidate passed full-training and top-venue/top-journal review gates; "
                "freeze final git tag and export writing_handoff with painpoint visualizations."
            ),
        }
        _emit(result, args.json, lambda r: f"[OK] Candidate {r['candidate_id']} marked passed -> HANDOFF_READY")
        return 0

    tried_count = sum(1 for c in queue if c.get("status") in ("active", "passed", "failed", "pivoted"))
    max_cands = charter["goal_budget"]["max_candidates_to_try"]
    queued = sorted(
        (c for c in queue if c.get("status", "queued") == "queued"),
        key=lambda c: (c.get("rank", 9999), c["candidate_id"]),
    )

    if not queued or tried_count >= max_cands:
        reason = "candidate_queue_exhausted" if not queued else f"max_candidates_to_try reached ({tried_count}/{max_cands})"
        state["status"] = "ESCALATED_TO_USER"
        state["halt_reason"] = reason
        state["next_action"] = "ESCALATE_USER"
        write_atomic_json(hub / "experiment_charter.json", charter)
        write_atomic_json(hub / "goal_state.json", state)

        survey_refs = [
            f"{k}={v}"
            for k, v in upstream_survey_sources.items()
            if isinstance(v, str) and v.strip()
        ]
        survey_hint = (
            f"mine upstream_survey_sources ({', '.join(survey_refs)})"
            if survey_refs
            else "return to the upstream suhan-paper-research survey MD (focus_brief_path / survey_report_path)"
        )
        if backup_backbones:
            bb_names = ", ".join(str(b.get("name") or b.get("backbone_id")) for b in backup_backbones)
            bb_hint = f" OR switch to backup_backbones ({bb_names}) if the primary backbone is the bottleneck"
        else:
            bb_hint = ""
        guidance = (
            f"Candidate queue exhausted ({reason}): before escalating to user, {survey_hint} "
            f"to pick a new backup innovation method (self-designed with mathematical explanation & painpoint visualization plan){bb_hint}, "
            "pass pre-experiment review, and launch a new complete full-training + ablation round."
        )

        result = {
            "ok": False,
            "action": "ESCALATE_USER",
            "reason": reason,
            "goal_status": state["status"],
            "candidate": None,
            "backup_backbones": backup_backbones,
            "upstream_survey_sources": upstream_survey_sources,
            "next_step_guidance": guidance,
        }
        _emit(result, args.json, lambda r: f"[ESCALATE] {r['reason']} -> ESCALATED_TO_USER")
        return 1

    nxt = queued[0]
    nxt["status"] = "active"
    state["active_candidate_id"] = nxt["candidate_id"]
    state["stage"] = "S1_sanity"
    state["status"] = "RUNNING"
    state["halt_reason"] = None
    state["next_action"] = f"run_S1_sanity:{nxt['candidate_id']}"
    state["counters"]["tune_trials"] = 0
    state["counters"]["compat_cycles"] = 0
    state["counters"]["redesigns"] = 0
    state["counters"]["review_rounds_candidate"] = 0

    write_atomic_json(hub / "experiment_charter.json", charter)
    write_atomic_json(hub / "goal_state.json", state)
    result = {
        "ok": True,
        "action": "ADVANCE_CANDIDATE",
        "goal_status": state["status"],
        "candidate": nxt,
        "backup_backbones": backup_backbones,
        "upstream_survey_sources": upstream_survey_sources,
        "next_step_guidance": (
            f"Run <5 min S1_sanity smoke check on '{nxt['candidate_id']}', then execute complete full training + "
            "full ablations before running post-experiment top-venue/top-journal review."
        ),
    }
    _emit(result, args.json, lambda r: f"[OK] Advanced to candidate {r['candidate']['candidate_id']} ({r['candidate'].get('name', '')})")
    return 0


def _emit(payload: dict[str, Any], as_json: bool, summary_fn: Any) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))
    else:
        print(summary_fn(payload))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init-charter", help="Validate charter and initialize exp_hub/")
    p_init.add_argument("--charter", required=True, help="Path to charter JSON (or inline JSON)")
    p_init.add_argument("--hub", required=True, help="Path to exp_hub directory")
    p_init.add_argument("--json", action="store_true")

    p_hash = sub.add_parser("hash-manifest", help="Compute deterministic eval_manifest_sha256")
    p_hash.add_argument("--paths", required=True, help="Comma-separated file/directory paths")
    p_hash.add_argument("--base-dir", help="Optional base directory for relative manifest keys")
    p_hash.add_argument("--out", help="Optional path to write manifest JSON")
    p_hash.add_argument("--json", action="store_true")

    p_rec = sub.add_parser("record", help="Append verified hash-chained trial entry to ledger")
    p_rec.add_argument("--hub", required=True, help="Path to exp_hub directory")
    p_rec.add_argument("--entry", required=True, help="Path to entry JSON (or inline JSON)")
    p_rec.add_argument("--check-git", action="store_true", help="Cross-check git sha/dirty against live repo_root")
    p_rec.add_argument("--allow-duplicate", action="store_true", help="Allow duplicate config_signature")
    p_rec.add_argument("--json", action="store_true")

    p_ver = sub.add_parser("verify", help="Verify hash chain, log digests, and integrity invariants")
    p_ver.add_argument("--hub", required=True, help="Path to exp_hub directory")
    p_ver.add_argument("--json", action="store_true")

    p_st = sub.add_parser("state", help="Read/update goal_state.json and evaluate budget ceilings")
    p_st.add_argument("--hub", required=True, help="Path to exp_hub directory")
    p_st.add_argument("--update", help="Optional JSON patch (file path or inline JSON)")
    p_st.add_argument("--write-checkpoint", action="store_true", help="Write concise exp_hub/goal_checkpoint.md")
    p_st.add_argument("--json", action="store_true")

    p_q = sub.add_parser("queue-next", help="Advance candidate_queue and update goal_state")
    p_q.add_argument("--hub", required=True, help="Path to exp_hub directory")
    p_q.add_argument("--mark-current", choices=VALID_MARK_STATUSES, help="Status to set on current active candidate")
    p_q.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    dispatch = {
        "init-charter": cmd_init_charter,
        "hash-manifest": cmd_hash_manifest,
        "record": cmd_record,
        "verify": cmd_verify,
        "state": cmd_state,
        "queue-next": cmd_queue_next,
    }
    try:
        return dispatch[args.command](args)
    except InputError as exc:
        if getattr(args, "json", False):
            print(json.dumps({"ok": False, "error_type": "input_error", "error": str(exc)}, ensure_ascii=False))
        else:
            sys.stderr.write(f"Input error: {exc}\n")
        return 2
    except GateError as exc:
        if getattr(args, "json", False):
            print(json.dumps({"ok": False, "error_type": "gate_error", "error": str(exc)}, ensure_ascii=False))
        else:
            sys.stderr.write(f"Gate failure: {exc}\n")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
