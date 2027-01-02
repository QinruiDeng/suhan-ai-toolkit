#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprehensive stdlib unit tests for exp_gate.py (suhan-paper-experiment v1.0)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import exp_gate as gate


MANIFEST_SHA = "a" * 64


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _build_entry(
    seq: int,
    prev_sha: str,
    trial_id: str,
    log_path: str,
    log_sha: str,
    *,
    candidate_id: str = "C01",
    stage: str = "S4_full_multiseed",
    trial_role: str = "candidate",
    status: str = "ok",
    dirty: bool = False,
    split: str = "val",
    seed: int = 42,
    metrics: dict | None = None,
    active_modules: list[str] | None = None,
    painpoint_slice_metrics: dict | None = None,
    compat_signals: dict | None = None,
    peak_vram_gb: float = 16.5,
    latency_p50_ms: float = 24.0,
    eval_manifest_sha256: str = MANIFEST_SHA,
    notes: str = "",
    full_training: bool | None = None,
) -> dict:
    payload = {
        "schema_version": "1.0",
        "seq": seq,
        "prev_entry_sha256": prev_sha,
        "trial_id": trial_id,
        "parent_trial_id": None,
        "candidate_id": candidate_id,
        "timestamp_utc": "2026-12-30T10:00:00Z",
        "stage": stage,
        "trial_role": trial_role,
        "status": status,
        "git": {
            "sha": "1234567890abcdef1234567890abcdef12345678",
            "branch": "exp/cand-c01",
            "dirty": dirty,
            "diff_patch_sha256": None,
        },
        "eval_manifest_sha256": eval_manifest_sha256,
        "config_signature": _sha256_text(f"{trial_id}-{seed}"),
        "hyperparams": {"lr": 1e-4, "batch_size": 16},
        "hyperparams_hash": _sha256_text("lr=1e-4"),
        "active_modules": active_modules if active_modules is not None else ["GeoGate", "MemFuse"],
        "split": split,
        "seed": seed,
        "hardware": {
            "backend": "local-cuda",
            "gpu_model": "RTX 4090",
            "num_gpus": 1,
            "peak_vram_gb": peak_vram_gb,
            "wall_time_sec": 300.0,
            "gpu_hours": 0.08,
            "params_m": 42.5,
            "flops_g": 18.2,
            "latency_p50_ms": latency_p50_ms,
            "latency_p95_ms": latency_p50_ms * 1.15,
        },
        "metrics": metrics if metrics is not None else {"sr": 64.5, "spl": 55.2},
        "painpoint_slice_metrics": (
            painpoint_slice_metrics
            if painpoint_slice_metrics is not None
            else {"PP1": {"fixed": 18, "broken": 3, "net_rescue": 15}}
        ),
        "compat_signals": (
            compat_signals
            if compat_signals is not None
            else {
                "feature_norm_ratio": 1.12,
                "effective_rank_ratio": 0.85,
                "cka_similarity": 0.78,
                "grad_ratio": 0.95,
                "grad_cosine_sim": 0.42,
                "nan_inf_events": 0,
                "gate_open_ratio": 0.65,
            }
        ),
        "log_path": log_path,
        "log_sha256": log_sha,
        "notes": notes,
    }
    if full_training is not None:
        payload["full_training"] = full_training
    entry_sha = gate.sha256_bytes(gate.canonical_json_bytes(payload))
    payload["entry_sha256"] = entry_sha
    return payload


class ExpGateTestBase(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = Path(tmp.name)
        self.hub = self.ws / "exp_hub"
        self.logs = self.hub / "logs"
        self.logs.mkdir(parents=True, exist_ok=True)
        self._entries: list[dict] = []
        self._prev_sha = "0" * 64
        self._write_charter()
        self._write_compute_profile()

    def _write_charter(self, **overrides) -> None:
        charter = {
            "schema_version": "1.0",
            "charter_id": "ch-001",
            "created_at": "2026-12-30T09:00:00Z",
            "project_name": "NavBridge",
            "repo_root": str(self.ws),
            "upstream_research": {"survey_version": "v1.0001"},
            "backbone": {"name": "BaseNav", "paper_ref": "CVPR 2024"},
            "painpoint_targets": [{"painpoint_id": "PP1", "description": "Long-horizon drift"}],
            "candidate_queue": [
                {"candidate_id": "C01", "rank": 1, "name": "GeoGate Fusion", "status": "active"},
                {"candidate_id": "C02", "rank": 2, "name": "TopoMemory", "status": "queued"},
            ],
            "metrics_spec": {
                "primary": {
                    "name": "sr",
                    "direction": "higher",
                    "decimals": 2,
                    "min_meaningful_delta": 1.0,
                    "unit": "%",
                },
                "secondary": [
                    {"name": "spl", "direction": "higher", "decimals": 2, "non_regression_floor": 50.0}
                ],
                "efficiency": ["peak_vram_gb", "latency_p50_ms"],
            },
            "evaluation_protocol": {
                "eval_manifest_sha256": MANIFEST_SHA,
                "datasets": [{"name": "R2R", "splits": ["val", "test"]}],
                "min_seeds_full": 3,
                "seed_list": [42, 1337, 2025],
                "val_split": "val",
                "test_split": "test",
                "test_set_tuning_forbidden": True,
                "max_test_evals": 2,
                "external_sota_baselines": [],
            },
            "hardware_profile_ref": "exp_hub/compute_profile.json",
            "goal_budget": {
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
                "stop_rules": {"pass_requires_review_verdict": "PASS"},
            },
        }
        charter.update(overrides)
        (self.hub / "experiment_charter.json").write_text(json.dumps(charter, indent=2), encoding="utf-8")

    def _write_compute_profile(self, safe_vram_ceiling_gb: float = 21.0) -> None:
        prof = {
            "backend": "local-cuda",
            "hardware": {
                "gpu_model": "RTX 4090",
                "num_gpus": 1,
                "vram_per_gpu_gb": 24.0,
                "safe_vram_ceiling_gb": safe_vram_ceiling_gb,
            },
        }
        (self.hub / "compute_profile.json").write_text(json.dumps(prof, indent=2), encoding="utf-8")

    def _add_trial(self, trial_id: str, log_text: str = "step 1 loss=0.4\nstep 2 sr=64.5\n", **kwargs) -> dict:
        rel_log = f"exp_hub/logs/{trial_id}.log"
        abs_log = self.ws / rel_log
        abs_log.write_text(log_text, encoding="utf-8")
        log_sha = _sha256_text(log_text)
        seq = len(self._entries) + 1
        entry = _build_entry(seq, self._prev_sha, trial_id, rel_log, log_sha, **kwargs)
        self._entries.append(entry)
        self._prev_sha = entry["entry_sha256"]
        self._flush_ledger()
        return entry

    def _flush_ledger(self) -> None:
        lines = [json.dumps(e, ensure_ascii=False, allow_nan=False) for e in self._entries]
        (self.hub / "experiment_ledger.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def _make_valid_verdict(self, **overrides) -> dict:
        head_seq = len(self._entries)
        head_sha = self._prev_sha
        verdict = {
            "schema_version": "1.0",
            "version": "v1.0001",
            "timestamp_utc": "2026-12-30T11:00:00Z",
            "round": 1,
            "candidate_id": "C01",
            "stage": "S4_full_multiseed",
            "ledger_head_seq": head_seq,
            "ledger_head_sha256": head_sha,
            "eval_manifest_sha256": MANIFEST_SHA,
            "dimension_scores": {
                "painpoint_effectiveness": 8.8,
                "backbone_compatibility_efficiency": 8.4,
                "statistical_rigor_reproducibility": 8.6,
                "fairness_integrity": 9.0,
                "venue_competitiveness_writing_readiness": 8.5,
            },
            "aggregate_score": 86.7,
            "hard_vetoes_triggered": [],
            "decision": "PASS",
            "ac_synthesis": {
                "synthesizer_id": "AC_meta_synthesizer",
                "summary": "All criteria passed.",
                "pass_threshold": 80.0,
                "unresolved_major_count": 0,
                "rationale": "Strong multi-seed gain on painpoint slice.",
            },
            "specialist_reviews": [
                {
                    "reviewer_id": rid,
                    "dimension_scores": {
                        "painpoint_effectiveness": 8.8,
                        "backbone_compatibility_efficiency": 8.4,
                        "statistical_rigor_reproducibility": 8.6,
                        "fairness_integrity": 9.0,
                        "venue_competitiveness_writing_readiness": 8.5,
                    },
                    "recommended_decision": "PASS",
                    "vetoes_raised": [],
                    "strengths": ["Verified gain"],
                    "findings": [
                        {
                            "issue_id": f"{rid}-1",
                            "severity": "MINOR",
                            "claim_affected": "Main gain",
                            "description": "Minor style note",
                            "trial_ids": [self._entries[-1]["trial_id"]],
                            "log_refs": [f"{self._entries[-1]['log_path']}:L1-L2"],
                            "code_refs": [],
                            "required_action": "None",
                            "resolved": True,
                        }
                    ],
                }
                for rid in gate.REQUIRED_SPECIALISTS
            ],
            "quantitative_checks": {
                "primary_metric_delta": 4.2,
                "ci95": [2.1, 6.3],
                "ci95_excludes_zero": True,
                "p_value": 0.008,
                "test_used": "paired_bootstrap",
                "seeds_completed": 3,
                "min_seeds_required": 3,
                "git_clean_verified": True,
                "eval_manifest_verified": True,
                "compat_passed": True,
                "placebo_passed": True,
                "scramble_passed": True,
                "fair_budget_verified": True,
                "painpoint_slice_verified": True,
                "six_table_rules_ok": True,
            },
            "blocking_issues": [],
            "next_action_spec": {"action": "PASS", "instructions": "Proceed to writing handoff."},
        }
        verdict.update(overrides)
        return verdict


class CompatibilityTests(ExpGateTestBase):
    def test_check_compat_happy_path_and_out_file(self) -> None:
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", metrics={"sr": 58.0, "spl": 52.0}, active_modules=[], latency_p50_ms=22.0)
        self._add_trial("T-0002", candidate_id="C01", stage="S2_falsify", trial_role="placebo", metrics={"sr": 58.4, "spl": 52.1}, active_modules=["Placebo"])
        self._add_trial("T-0003", candidate_id="C01", stage="S2_falsify", trial_role="scramble", metrics={"sr": 59.1, "spl": 52.5})
        self._add_trial("T-0004", candidate_id="C01", stage="S3_compat", trial_role="bypass", metrics={"sr": 58.2, "spl": 52.0})
        self._add_trial("T-0005", candidate_id="C01", stage="S3_compat", trial_role="candidate", metrics={"sr": 64.8, "spl": 56.1}, peak_vram_gb=18.2, latency_p50_ms=24.5)

        out_path = self.hub / "compatibility_report_v1.0001.json"
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_gate.py"), "check-compat", "--hub", str(self.hub), "--candidate", "C01", "--out", str(out_path), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(out_path.is_file())
        rep = json.loads(out_path.read_text(encoding="utf-8"))
        self.assertTrue(rep["overall_compatible"])
        self.assertEqual(rep["recommended_routing"], "PROCEED")
        self.assertGreater(rep["checks"]["inference_bypass_dead_gate"]["delta_bypass"], 0)
        self.assertGreater(rep["checks"]["minimal_falsification_gate"]["delta_vs_placebo"], 0)
        self.assertGreater(rep["checks"]["minimal_falsification_gate"]["scramble_drop"], 0)

    def test_check_compat_vram_exceeds_ceiling(self) -> None:
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", metrics={"sr": 58.0, "spl": 52.0})
        self._add_trial("T-0002", candidate_id="C01", stage="S3_compat", trial_role="candidate", metrics={"sr": 63.0, "spl": 55.0}, peak_vram_gb=22.4)
        res = gate.check_compat(self.hub, "C01")
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["vram_latency_pareto"]["ok"])
        self.assertTrue(any(b["code"] == "SYSTEMS_BUDGET_FAIL" for b in res["blocking_incompatibilities"]))

    def test_check_compat_nan_and_grad_ratio_fail(self) -> None:
        self._add_trial("T-0001", candidate_id="C01", stage="S3_compat", trial_role="candidate", status="nan_diverged", compat_signals={"grad_ratio": 500.0, "nan_inf_events": 2})
        res = gate.check_compat(self.hub, "C01")
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["gradient_ratio_conflict"]["ok"])
        self.assertFalse(res["checks"]["optimization_stability"]["ok"])

    def test_check_compat_dead_gate_bypass_routes_redesign(self) -> None:
        self._add_trial("T-0001", candidate_id="C01", stage="S3_compat", trial_role="bypass", metrics={"sr": 65.0, "spl": 56.0})
        self._add_trial("T-0002", candidate_id="C01", stage="S3_compat", trial_role="candidate", metrics={"sr": 64.5, "spl": 55.5})
        res = gate.check_compat(self.hub, "C01")
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["inference_bypass_dead_gate"]["ok"])
        self.assertEqual(res["recommended_routing"], "REDESIGN_MODULE")

    def test_check_compat_painpoint_net_rescue_and_collateral(self) -> None:
        self._add_trial(
            "T-0001",
            candidate_id="C01",
            stage="S3_compat",
            trial_role="candidate",
            metrics={"sr": 61.0, "spl": 48.0},
            painpoint_slice_metrics={"PP1": {"fixed": 3, "broken": 5, "net_rescue": -2}},
        )
        res = gate.check_compat(self.hub, "C01")
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["painpoint_net_rescue"]["ok"])
        self.assertGreaterEqual(len(res["checks"]["painpoint_net_rescue"]["issues"]), 2)

    def test_check_compat_placebo_or_scramble_fail_routes_pivot(self) -> None:
        self._add_trial("T-0001", candidate_id="C01", stage="S2_falsify", trial_role="placebo", metrics={"sr": 65.0, "spl": 55.0})
        self._add_trial("T-0002", candidate_id="C01", stage="S2_falsify", trial_role="scramble", metrics={"sr": 64.8, "spl": 55.0})
        self._add_trial("T-0003", candidate_id="C01", stage="S2_falsify", trial_role="candidate", metrics={"sr": 64.0, "spl": 55.0})
        res = gate.check_compat(self.hub, "C01")
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["minimal_falsification_gate"]["ok"])
        self.assertEqual(res["recommended_routing"], "PIVOT_CANDIDATE")

    def test_check_compat_excludes_s1_sanity_train_and_matches_stages(self) -> None:
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", split="val", metrics={"sr": 58.0, "spl": 52.0}, active_modules=[], latency_p50_ms=22.0)
        # Untrained S1_sanity (train) with very low metrics must NOT drag down eval comparisons
        self._add_trial("T-0002", candidate_id="C01", stage="S1_sanity", trial_role="candidate", split="train", metrics={"sr": 10.0, "spl": 10.0}, painpoint_slice_metrics={}, compat_signals={"grad_norm_ratio": 1.0, "nan_inf_events": 0})
        self._add_trial("T-0003", candidate_id="C01", stage="S2_falsify", trial_role="placebo", split="val", metrics={"sr": 58.5, "spl": 52.0})
        self._add_trial("T-0004", candidate_id="C01", stage="S2_falsify", trial_role="scramble", split="val", metrics={"sr": 58.0, "spl": 51.5})
        self._add_trial("T-0005", candidate_id="C01", stage="S2_falsify", trial_role="candidate", split="val", metrics={"sr": 63.0, "spl": 54.0}, painpoint_slice_metrics={"PP1": {"fixed_count": 10, "broken_count": 2}})
        self._add_trial("T-0006", candidate_id="C01", stage="S3_compat", trial_role="bypass", split="val", metrics={"sr": 59.0, "spl": 52.5})
        self._add_trial("T-0007", candidate_id="C01", stage="S3_compat", trial_role="candidate", split="val", metrics={"sr": 64.5, "spl": 55.5}, painpoint_slice_metrics={"PP1": {"fixed_count": 14, "broken_count": 2}})
        res = gate.check_compat(self.hub, "C01")
        self.assertTrue(res["ok"], res["blocking_incompatibilities"])
        self.assertAlmostEqual(res["checks"]["inference_bypass_dead_gate"]["delta_bypass"], 5.5, places=4)
        self.assertAlmostEqual(res["checks"]["minimal_falsification_gate"]["delta_vs_placebo"], 4.5, places=4)
        self.assertAlmostEqual(res["checks"]["minimal_falsification_gate"]["scramble_drop"], 5.0, places=4)

    def test_check_compat_canonical_schema_keys_detected(self) -> None:
        self._add_trial(
            "T-0001",
            candidate_id="C01",
            stage="S3_compat",
            trial_role="candidate",
            split="val",
            metrics={"sr": 62.0, "spl": 53.0},
            painpoint_slice_metrics={"PP1": {"fixed_count": 2, "broken_count": 6}},
            compat_signals={
                "feature_norm_ratio": 1.0,
                "feature_effective_rank_ratio": 0.12,
                "grad_norm_ratio": 250.0,
                "grad_cosine_similarity": -0.75,
                "dead_gate_fraction": 0.97,
                "nan_inf_events": 0,
            },
        )
        res = gate.check_compat(self.hub, "C01")
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["feature_norm_rank_cka"]["ok"])
        self.assertFalse(res["checks"]["gradient_ratio_conflict"]["ok"])
        self.assertFalse(res["checks"]["inference_bypass_dead_gate"]["ok"])
        self.assertFalse(res["checks"]["painpoint_net_rescue"]["ok"])


class AblationAndTableRulesTests(ExpGateTestBase):
    def _sample_six_sota_rows(self) -> list[dict]:
        return [
            {"method": f"Method{i}", "year": 2020 + (i // 2), "bib_key": f"m{i}", "source_type": "paper_reported", "is_ours": False, "cells": {"sr": {"value": 50.0 + i}}}
            for i in range(6)
        ] + [
            {"method": "Ours", "year": 2026, "source_type": "local_repro", "is_ours": True, "cells": {"sr": {"value": 65.0}}}
        ]

    def test_check_ablation_progressive_and_dual_panel_pass(self) -> None:
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", metrics={"sr": 58.0, "spl": 52.0}, active_modules=[])
        self._add_trial("T-0002", candidate_id="C01", stage="S5_ablation_stress", trial_role="ablation", metrics={"sr": 61.5, "spl": 53.5}, active_modules=["GeoGate"])
        self._add_trial("T-0003", candidate_id="C01", stage="S5_ablation_stress", trial_role="candidate", metrics={"sr": 64.8, "spl": 56.1}, active_modules=["GeoGate", "MemFuse"])
        tb_path = self.hub / "table_blueprints.json"
        tb_path.write_text(json.dumps({
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:abl",
                "kind": "ablation",
                "panels": [
                    {
                        "panel_id": "(a)",
                        "columns": [{"key": "method", "label": "Variant", "role": "method"}, {"key": "sr", "label": "SR", "role": "metric"}],
                        "rows": [
                            {"method": "Backbone", "cells": {"sr": {"value": 58.0}}},
                            {"method": "+ GeoGate", "cells": {"sr": {"value": 61.5}}},
                            {"method": "Full", "cells": {"sr": {"value": 64.8}}},
                        ],
                        "paired_bar_chart_variants": ["Backbone", "+ GeoGate", "Full"],
                    },
                    {
                        "panel_id": "(b)",
                        "columns": [{"key": "method", "label": "Variant", "role": "method"}, {"key": "spl", "label": "SPL", "role": "metric"}],
                        "rows": [
                            {"method": "Backbone", "cells": {"spl": {"value": 52.0}}},
                            {"method": "Full", "cells": {"spl": {"value": 56.1}}},
                        ],
                    },
                ],
            }],
        }), encoding="utf-8")

        res = gate.check_ablation(self.hub, "C01", tb_path)
        self.assertTrue(res["ok"], res["errors"])
        self.assertEqual(res["coverage_mode"], "progressive")
        self.assertTrue(any("MISSING_PARAM_CTRL" in w for w in res["warnings"]))

    def test_check_ablation_incomplete_blank_and_bar_mismatch(self) -> None:
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", active_modules=[])
        self._add_trial("T-0002", candidate_id="C01", stage="S5_ablation_stress", trial_role="candidate", active_modules=["GeoGate", "MemFuse", "ScaleHead"])
        tb_path = self.hub / "bad_abl.json"
        tb_path.write_text(json.dumps({
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:abl",
                "kind": "ablation",
                "paired_bar_chart_variants": ["Full", "Backbone"],
                "protocol_blocks": [{
                    "protocol_id": "p1",
                    "columns": [{"key": "method", "label": "Variant", "role": "method"}, {"key": "sr", "label": "SR", "role": "metric"}],
                    "rows": [
                        {"method": "Backbone", "cells": {"sr": {"value": "--"}}},
                        {"method": "Full", "cells": {"sr": {"value": 64.8}}},
                    ],
                }],
            }],
        }), encoding="utf-8")
        res = gate.check_ablation(self.hub, "C01", tb_path)
        self.assertFalse(res["ok"])
        joined = "\n".join(res["errors"])
        self.assertIn("INCOMPLETE_ABLATION_COVERAGE", joined)
        self.assertIn("ABLATION_BLANK_OR_DASH_CELL", joined)
        self.assertIn("ABLATION_CHART_ORDER_MISMATCH", joined)

    def test_check_ablation_schema_format_list_cells(self) -> None:
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", active_modules=[])
        self._add_trial("T-0002", candidate_id="C01", stage="S5_ablation_stress", trial_role="ablation", active_modules=["GeoGate"])
        self._add_trial("T-0003", candidate_id="C01", stage="S5_ablation_stress", trial_role="candidate", active_modules=["GeoGate", "MemFuse"])
        good_tb = self.hub / "schema_abl.json"
        good_tb.write_text(json.dumps({
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:abl",
                "table_kind": "ablation",
                "panels": [{
                    "panel_id": "(a)",
                    "columns": [
                        {"header": "Variant", "metric_name": None, "direction": "none", "decimals": None},
                        {"header": "SR", "metric_name": "sr", "direction": "higher", "decimals": 2},
                    ],
                    "rows": [
                        {"label": "Backbone", "source_type": "local_verified", "cells": ["Backbone", 58.0]},
                        {"label": "+ GeoGate", "source_type": "local_verified", "cells": ["+ GeoGate", 61.5]},
                        {"label": "Full", "source_type": "local_verified", "cells": ["Full", 64.8]},
                    ],
                }],
            }],
        }), encoding="utf-8")
        res_ok = gate.check_ablation(self.hub, "C01", good_tb)
        self.assertTrue(res_ok["ok"], res_ok["errors"])
        self.assertEqual(res_ok["table_checks"]["ablation_tables"], 1)

        bad_tb = self.hub / "schema_abl_bad.json"
        bad_obj = json.loads(good_tb.read_text(encoding="utf-8"))
        bad_obj["tables"][0]["panels"][0]["rows"][1]["cells"][1] = "--"
        bad_tb.write_text(json.dumps(bad_obj), encoding="utf-8")
        res_bad = gate.check_ablation(self.hub, "C01", bad_tb)
        self.assertFalse(res_bad["ok"])
        self.assertTrue(any("ABLATION_BLANK_OR_DASH_CELL" in e for e in res_bad["errors"]))

    def test_check_table_rules_all_six_pass(self) -> None:
        payload = {
            "schema_version": "1.0",
            "tables": [
                {
                    "table_id": "tab:main1",
                    "kind": "main_overall",
                    "caption": "Main benchmark comparison across domains.",
                    "has_mean_or_overall_row": True,
                    "has_first_count_row": False,
                    "protocol_blocks": [{
                        "protocol_id": "proto1",
                        "columns": [
                            {"key": "method", "label": "Method", "role": "method"},
                            {"key": "year", "label": "Year", "role": "year"},
                            {"key": "sr", "label": "SR", "role": "metric", "direction": "higher", "decimals": 2},
                        ],
                        "rows": self._sample_six_sota_rows(),
                    }],
                },
                {
                    "table_id": "tab:stress",
                    "kind": "stress_robustness",
                    "caption": "Robustness under sensor noise.",
                    "protocol_blocks": [{
                        "protocol_id": "noise",
                        "columns": [{"key": "method", "label": "Method", "role": "method"}, {"key": "sr", "label": "SR", "role": "metric"}],
                        "rows": [
                            {"method": "BaseNav", "is_ours": False, "cells": {"sr": {"value": 42.1}}},
                            {"method": "Ours", "is_ours": True, "cells": {"sr": {"value": 51.4}}},
                        ],
                    }],
                },
                {
                    "table_id": "tab:eff",
                    "kind": "efficiency",
                    "inline_in_prose": True,
                    "protocol_blocks": [{
                        "protocol_id": "gpu",
                        "columns": [{"key": "method", "label": "Method", "role": "method"}, {"key": "vram", "label": "VRAM", "role": "metric"}],
                        "rows": [
                            {"method": "BaseNav", "cells": {"vram": {"value": 14.0}}},
                            {"method": "Ours", "cells": {"vram": {"value": 16.5}}},
                        ],
                    }],
                },
            ],
        }
        res = gate.check_table_rules(payload)
        self.assertTrue(res["ok"], res["errors"])
        self.assertTrue(all(res["rules"].values()))

    def test_table_rule1_unsorted_year_and_table2_order(self) -> None:
        rows = self._sample_six_sota_rows()
        rows[2]["year"] = 2019  # out of ascending order
        payload = {
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:main",
                "kind": "main_overall",
                "protocol_blocks": [{"protocol_id": "p", "columns": [], "rows": rows}],
            }],
        }
        res = gate.check_table_rules(payload)
        self.assertFalse(res["ok"])
        self.assertFalse(res["rules"]["rule1_dual_main_year_asc"])

    def test_table_rule2_repr_preprint_duplicate(self) -> None:
        rows = self._sample_six_sota_rows()
        rows[0]["method"] = "AlphaNet (Repr.)"
        rows[1]["method"] = "AlphaNet (Preprint)"
        payload = {
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:main",
                "kind": "main_overall",
                "protocol_blocks": [{"protocol_id": "p", "columns": [], "rows": rows}],
            }],
        }
        res = gate.check_table_rules(payload)
        self.assertFalse(res["ok"])
        self.assertFalse(res["rules"]["rule2_no_repr_preprint_dup"])

    def test_table_rule3_fewer_than_6_sota(self) -> None:
        rows = self._sample_six_sota_rows()[:3] + [self._sample_six_sota_rows()[-1]]
        payload = {
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:main",
                "kind": "main_overall",
                "protocol_blocks": [{"protocol_id": "p", "columns": [], "rows": rows}],
            }],
        }
        res = gate.check_table_rules(payload)
        self.assertFalse(res["ok"])
        self.assertFalse(res["rules"]["rule3_min6_sota_baselines"])

    def test_table_rule4_stress_forbids_intermediate_submodule(self) -> None:
        payload = {
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:stress",
                "kind": "stress_ood",
                "protocol_blocks": [{
                    "protocol_id": "ood",
                    "columns": [{"key": "method", "label": "Method", "role": "method"}, {"key": "sr", "label": "SR", "role": "metric"}],
                    "rows": [
                        {"method": "BaseNav", "cells": {"sr": {"value": 40.0}}},
                        {"method": "Ours w/o MemFuse", "is_intermediate_submodule": True, "cells": {"sr": {"value": 49.0}}},
                        {"method": "Ours", "is_ours": True, "cells": {"sr": {"value": 48.0}}},
                    ],
                }],
            }],
        }
        res = gate.check_table_rules(payload)
        self.assertFalse(res["ok"])
        self.assertFalse(res["rules"]["rule4_stress_no_submodules"])

    def test_table_rule5_ablation_dash_rejected_toggles_allowed(self) -> None:
        # Toggle column with '--' is valid; metric column with '--' fails
        valid_abl = {
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:abl",
                "kind": "ablation",
                "protocol_blocks": [{
                    "protocol_id": "p1",
                    "columns": [
                        {"key": "method", "label": "Variant", "role": "method"},
                        {"key": "gate", "label": "GeoGate", "role": "toggle"},
                        {"key": "sr", "label": "SR", "role": "metric"},
                    ],
                    "rows": [
                        {"method": "Backbone", "cells": {"gate": "--", "sr": {"value": 58.0}}},
                        {"method": "Full", "cells": {"gate": "✓", "sr": {"value": 64.5}}},
                    ],
                }],
            }],
        }
        self.assertTrue(gate.check_table_rules(valid_abl)["ok"])

        bad_abl = json.loads(json.dumps(valid_abl))
        bad_abl["tables"][0]["protocol_blocks"][0]["rows"][0]["cells"]["sr"] = {"value": "--"}
        res = gate.check_table_rules(bad_abl)
        self.assertFalse(res["ok"])
        self.assertFalse(res["rules"]["rule5_ablation_no_dash_panels"])

    def test_table_rule6_redundant_1st_count_and_tiny_efficiency(self) -> None:
        payload = {
            "schema_version": "1.0",
            "tables": [
                {
                    "table_id": "tab:main",
                    "kind": "main_overall",
                    "has_mean_or_overall_row": True,
                    "has_first_count_row": True,
                    "protocol_blocks": [{"protocol_id": "p", "columns": [], "rows": self._sample_six_sota_rows()}],
                },
                {
                    "table_id": "tab:eff",
                    "kind": "efficiency",
                    "inline_in_prose": False,
                    "protocol_blocks": [{
                        "protocol_id": "p",
                        "columns": [{"key": "method", "label": "Method", "role": "method"}],
                        "rows": [{"method": "Base"}, {"method": "Ours"}],
                    }],
                },
            ],
        }
        res = gate.check_table_rules(payload)
        self.assertFalse(res["ok"])
        self.assertFalse(res["rules"]["rule6_no_redundant_1st_or_tiny_tail"])
        self.assertGreaterEqual(len(res["errors"]), 2)

    def test_table_hygiene_blocks_questions_snake_case_and_texttt(self) -> None:
        payload = {
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:abl",
                "kind": "ablation",
                "caption": "Does w_future improve performance?",
                "protocol_blocks": [{
                    "protocol_id": "p1",
                    "columns": [
                        {"key": "method", "label": r"\texttt{Variant}", "role": "method"},
                        {"key": "sr", "label": "SR", "role": "metric"},
                    ],
                    "rows": [{"method": "Backbone", "cells": {"sr": {"value": 58.0}}}],
                }],
            }],
        }
        res = gate.check_table_rules(payload)
        self.assertFalse(res["ok"])
        self.assertFalse(res["hygiene_ok"])
        joined = "\n".join(res["errors"])
        self.assertIn("question mark", joined)
        self.assertIn("snake_case", joined)
        self.assertIn(r"\texttt", joined)


class ReviewerGateTests(ExpGateTestBase):
    def _seed_full_multiseed_trials(self) -> None:
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", seed=42, metrics={"sr": 58.0, "spl": 52.0}, active_modules=[])
        for idx, sd in enumerate((42, 1337, 2025), 2):
            self._add_trial(f"T-000{idx}", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", seed=sd, dirty=False, metrics={"sr": 64.0 + idx * 0.2, "spl": 55.5})

    def test_evaluate_review_pass_happy_path(self) -> None:
        self._seed_full_multiseed_trials()
        vpath = self.hub / "review_verdict_v1.0001.json"
        vpath.write_text(json.dumps(self._make_valid_verdict(), indent=2), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vpath)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["verified_decision"], "PASS")
        self.assertEqual(res["hard_vetoes"], [])
        self.assertAlmostEqual(res["aggregate_score"], 86.75, places=2)

    def test_evaluate_review_veto_integrity_on_tamper_dirty_and_bad_refs(self) -> None:
        self._seed_full_multiseed_trials()
        # 1. Missing trial_id + out-of-range log line
        verdict = self._make_valid_verdict()
        verdict["specialist_reviews"][0]["findings"][0]["trial_ids"] = ["T-9999"]
        verdict["specialist_reviews"][0]["findings"][0]["log_refs"] = ["exp_hub/logs/T-0004.log:L999"]
        vpath = self.hub / "v_badref.json"
        vpath.write_text(json.dumps(verdict), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vpath)
        self.assertFalse(res["ok"])
        self.assertIn("VETO_INTEGRITY", res["hard_vetoes"])
        self.assertEqual(res["verified_decision"], "ABORT_ESCALATE")

        # 2. Tamper raw log file bytes
        (self.ws / "exp_hub/logs/T-0004.log").write_text("TAMPERED LOG\n", encoding="utf-8")
        vpath_ok = self.hub / "v_clean.json"
        vpath_ok.write_text(json.dumps(self._make_valid_verdict()), encoding="utf-8")
        res2 = gate.evaluate_review(self.hub, vpath_ok)
        self.assertFalse(res2["ok"])
        self.assertIn("VETO_INTEGRITY", res2["hard_vetoes"])
        self.assertEqual(res2["verified_decision"], "ABORT_ESCALATE")

    def test_evaluate_review_dirty_git_s4_triggers_veto_integrity(self) -> None:
        self._add_trial("T-0001", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", seed=42, dirty=True)
        vpath = self.hub / "v_dirty.json"
        vpath.write_text(json.dumps(self._make_valid_verdict()), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vpath)
        self.assertFalse(res["ok"])
        self.assertIn("VETO_INTEGRITY", res["hard_vetoes"])
        self.assertEqual(res["verified_decision"], "ABORT_ESCALATE")

    def test_evaluate_review_placebo_and_incompat_routing(self) -> None:
        self._seed_full_multiseed_trials()
        # Placebo fail -> PIVOT_CANDIDATE since C02 is queued
        v1 = self._make_valid_verdict()
        v1["quantitative_checks"]["placebo_passed"] = False
        p1 = self.hub / "v1.json"
        p1.write_text(json.dumps(v1), encoding="utf-8")
        r1 = gate.evaluate_review(self.hub, p1)
        self.assertIn("VETO_PLACEBO_FAIL", r1["hard_vetoes"])
        self.assertEqual(r1["verified_decision"], "PIVOT_CANDIDATE")

        # Incompatible -> DIAGNOSE_COMPATIBILITY
        v2 = self._make_valid_verdict()
        v2["quantitative_checks"]["compat_passed"] = False
        p2 = self.hub / "v2.json"
        p2.write_text(json.dumps(v2), encoding="utf-8")
        r2 = gate.evaluate_review(self.hub, p2)
        self.assertIn("VETO_INCOMPATIBLE", r2["hard_vetoes"])
        self.assertEqual(r2["verified_decision"], "DIAGNOSE_COMPATIBILITY")

    def test_evaluate_review_stat_insig_unfair_phacking_and_incomplete(self) -> None:
        self._seed_full_multiseed_trials()
        # Stat insignificant -> TUNE_HYPERPARAMS
        v1 = self._make_valid_verdict()
        v1["quantitative_checks"]["ci95"] = [-0.4, 2.3]
        v1["quantitative_checks"]["p_value"] = 0.21
        p1 = self.hub / "v_stat.json"
        p1.write_text(json.dumps(v1), encoding="utf-8")
        r1 = gate.evaluate_review(self.hub, p1)
        self.assertIn("VETO_STAT_INSIGNIFICANT", r1["hard_vetoes"])
        self.assertEqual(r1["verified_decision"], "TUNE_HYPERPARAMS")

        # Unfair budget + incomplete seeds (< 3)
        v2 = self._make_valid_verdict()
        v2["quantitative_checks"]["fair_budget_verified"] = False
        v2["quantitative_checks"]["seeds_completed"] = 2
        p2 = self.hub / "v_unfair.json"
        p2.write_text(json.dumps(v2), encoding="utf-8")
        r2 = gate.evaluate_review(self.hub, p2)
        self.assertIn("VETO_UNFAIR_BUDGET", r2["hard_vetoes"])
        self.assertIn("VETO_INCOMPLETE_EVIDENCE", r2["hard_vetoes"])

        # P-hacking global test_evals exceeded -> ABORT_ESCALATE
        (self.hub / "goal_state.json").write_text(json.dumps({
            "schema_version": "1.0",
            "counters": {"total_trials": 5, "test_evals": 3, "review_rounds_global": 1},
            "budget_used": {"gpu_hours": 1.0, "wall_hours": 0.5},
        }), encoding="utf-8")
        p3 = self.hub / "v_phack.json"
        p3.write_text(json.dumps(self._make_valid_verdict()), encoding="utf-8")
        r3 = gate.evaluate_review(self.hub, p3)
        self.assertIn("VETO_PHACKING_LIMIT", r3["hard_vetoes"])
        self.assertEqual(r3["verified_decision"], "ABORT_ESCALATE")

    def test_evaluate_review_recomputes_score_blocks_low_dim_and_cli_exits(self) -> None:
        self._seed_full_multiseed_trials()
        # Inflated fake aggregate_score=99.0 with dim < 7.0 must be recomputed and blocked
        v = self._make_valid_verdict(
            aggregate_score=99.0,
            dimension_scores={
                "painpoint_effectiveness": 6.5,
                "backbone_compatibility_efficiency": 8.5,
                "statistical_rigor_reproducibility": 8.5,
                "fairness_integrity": 9.0,
                "venue_competitiveness_writing_readiness": 8.5,
            },
        )
        vpath = self.hub / "v_lowdim.json"
        vpath.write_text(json.dumps(v), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_gate.py"), "evaluate-review", "--hub", str(self.hub), "--verdict", str(vpath), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 1, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertAlmostEqual(data["aggregate_score"], 81.0, places=2)
        self.assertFalse(data["can_pass"])
        self.assertEqual(data["verified_decision"], "REDESIGN_MODULE")

        # Missing file -> exit 2
        bad_proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_gate.py"), "check-table-rules", "--tables", str(self.hub / "nonexistent.json"), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(bad_proc.returncode, 2)
        self.assertEqual(json.loads(bad_proc.stdout)["error_type"], "input_error")


class V11FullTrainAndDualPhaseReviewTests(ExpGateTestBase):
    def test_v11_check_compat_full_train_first_s2_full_ablation_no_false_fail(self) -> None:
        self._write_charter(experiment_mode="full_train_first")
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", full_training=True, metrics={"sr": 58.0, "spl": 52.0}, active_modules=[], latency_p50_ms=22.0)
        self._add_trial("T-0002", candidate_id="C01", stage="S1_sanity", trial_role="candidate", split="train", full_training=False, metrics={"sr": 12.0, "spl": 10.0}, painpoint_slice_metrics={})
        self._add_trial("T-0003", candidate_id="C01", stage="S2_full_ablation", trial_role="ablation", full_training=True, metrics={"sr": 61.5, "spl": 54.0}, active_modules=["GeoGate"])
        self._add_trial("T-0004", candidate_id="C01", stage="S2_full_ablation", trial_role="candidate", full_training=True, metrics={"sr": 64.8, "spl": 56.1}, active_modules=["GeoGate", "MemFuse"])
        self._add_trial("T-0005", candidate_id="C01", stage="S3_compat", trial_role="bypass", full_training=True, metrics={"sr": 58.6, "spl": 52.1})
        self._add_trial("T-0006", candidate_id="C01", stage="S3_compat", trial_role="candidate", full_training=True, metrics={"sr": 65.1, "spl": 56.4})

        res = gate.check_compat(self.hub, "C01")
        self.assertTrue(res["ok"], res["blocking_incompatibilities"])
        self.assertEqual(res["experiment_mode"], "full_train_first")
        self.assertTrue(res["checks"]["full_training_ablation_gate"]["ok"])
        self.assertEqual(res["checks"]["full_training_ablation_gate"]["s2_full_ablation_trial_ids"], ["T-0003", "T-0004"])

    def test_v11_check_compat_blocks_non_full_training_run(self) -> None:
        self._write_charter(experiment_mode="full_train_first")
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", full_training=True, metrics={"sr": 58.0, "spl": 52.0}, active_modules=[])
        self._add_trial("T-0002", candidate_id="C01", stage="S2_full_ablation", trial_role="candidate", full_training=False, metrics={"sr": 64.0, "spl": 55.0})

        res = gate.check_compat(self.hub, "C01")
        self.assertFalse(res["ok"])
        codes = {b["code"] for b in res["blocking_incompatibilities"]}
        self.assertIn("NON_FULL_TRAINING_RUN", codes)
        self.assertFalse(res["checks"]["full_training_ablation_gate"]["ok"])

    def test_v11_check_compat_still_enforces_full_training_placebo_and_scramble(self) -> None:
        self._write_charter(experiment_mode="full_train_first")
        self._add_trial("T-0001", candidate_id="C01", stage="S2_full_ablation", trial_role="placebo", full_training=True, metrics={"sr": 65.0, "spl": 55.0})
        self._add_trial("T-0002", candidate_id="C01", stage="S2_full_ablation", trial_role="scramble", full_training=True, metrics={"sr": 64.5, "spl": 55.0})
        self._add_trial("T-0003", candidate_id="C01", stage="S2_full_ablation", trial_role="candidate", full_training=True, metrics={"sr": 64.0, "spl": 55.0})

        res = gate.check_compat(self.hub, "C01")
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["minimal_falsification_gate"]["ok"])
        self.assertEqual(res["recommended_routing"], "PIVOT_CANDIDATE")

    def test_v11_check_ablation_s2_full_ablation_passes_and_rejects_non_full(self) -> None:
        self._write_charter(experiment_mode="full_train_first")
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", full_training=True, active_modules=[])
        self._add_trial("T-0002", candidate_id="C01", stage="S2_full_ablation", trial_role="ablation", full_training=True, active_modules=["GeoGate"], metrics={"sr": 61.5, "spl": 54.0})
        self._add_trial("T-0003", candidate_id="C01", stage="S2_full_ablation", trial_role="candidate", full_training=True, active_modules=["GeoGate", "MemFuse"], metrics={"sr": 65.0, "spl": 56.0})
        res_ok = gate.check_ablation(self.hub, "C01")
        self.assertTrue(res_ok["ok"], res_ok["errors"])
        self.assertEqual(res_ok["coverage_mode"], "progressive")
        self.assertEqual(res_ok["s2_full_ablation_trial_ids"], ["T-0002", "T-0003"])

        # Add non-full ablation -> must fail
        self._add_trial("T-0004", candidate_id="C01", stage="S2_full_ablation", trial_role="ablation", full_training=False, active_modules=["MemFuse"])
        res_bad = gate.check_ablation(self.hub, "C01")
        self.assertFalse(res_bad["ok"])
        joined = "\n".join(res_bad["errors"])
        self.assertIn("NON_FULL_TRAINING_RUN", joined)

    def test_v11_evaluate_review_pre_experiment_approve_launch_without_ledger(self) -> None:
        # Notice: experiment_ledger.jsonl does not even exist yet before training starts!
        self.assertFalse((self.hub / "experiment_ledger.jsonl").exists())
        pre_verdict = {
            "schema_version": "1.1",
            "review_phase": "pre_experiment",
            "version": "v1.0001",
            "timestamp_utc": "2026-12-31T08:00:00Z",
            "round": 1,
            "candidate_id": "C01",
            "decision": "APPROVE_LAUNCH",
            "plain_language_summary": "基座与 GeoGate 门控组合机制清晰，针对长程漂移痛点有明确数学依据，批准直接进入全量训练消融。",
            "why_effective_and_solves_painpoints": [
                {
                    "painpoint_id": "PP1",
                    "module_name": "GeoGate Fusion",
                    "mechanism_why_effective": "在主干编码特征后引入轻量残差门控，通过空间先验抑制远距离累积漂移。",
                    "empirical_check": "全量训练对比 Pure Backbone 与 Backbone + GeoGate 在长程切片的成功率。",
                }
            ],
            "compatibility_risks": [
                {"risk_id": "R-1", "description": "新模块梯度初期偏大", "mitigation": "使用 Pre-Norm 与残差零初始化"}
            ],
        }
        vpath = self.hub / "pre_review_v1.0001.json"
        vpath.write_text(json.dumps(pre_verdict, ensure_ascii=False, indent=2), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_gate.py"), "evaluate-review", "--hub", str(self.hub), "--verdict", str(vpath), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = json.loads(proc.stdout)
        self.assertTrue(out["ok"])
        self.assertEqual(out["review_phase"], "pre_experiment")
        self.assertEqual(out["verified_decision"], "APPROVE_LAUNCH")

    def test_v11_evaluate_review_pre_experiment_missing_rationale_or_risks_blocked(self) -> None:
        bad_pre = {
            "schema_version": "1.1",
            "review_phase": "pre_experiment",
            "round": 1,
            "candidate_id": "C01",
            "decision": "APPROVE_LAUNCH",
            "plain_language_summary": "",
            "why_effective_and_solves_painpoints": [],
            "compatibility_risks": [],
        }
        vpath = self.hub / "bad_pre.json"
        vpath.write_text(json.dumps(bad_pre), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vpath)
        self.assertFalse(res["ok"])
        self.assertEqual(res["verified_decision"], "REVISE_COMBINATION")
        joined = "\n".join(res["errors"])
        self.assertIn("MISSING_PLAIN_LANGUAGE_SUMMARY", joined)
        self.assertIn("MISSING_EFFECTIVENESS_RATIONALE", joined)
        self.assertIn("MISSING_COMPATIBILITY_RISKS_OR_FINDINGS", joined)

        # Valid SWITCH_TO_BACKUP pre-review returns verified_decision=SWITCH_TO_BACKUP and ok=False (do not launch primary)
        switch_pre = {
            "schema_version": "1.1",
            "review_phase": "pre_experiment",
            "round": 1,
            "candidate_id": "C01",
            "decision": "SWITCH_TO_BACKUP",
            "plain_language_summary": "主方案与当前基座特征维度冲突风险高，建议直接切换至备选方案 C02。",
            "why_effective_and_solves_painpoints": [
                {"painpoint_id": "PP1", "module_name": "TopoMemory", "mechanism_why_effective": "通过拓扑记忆替代易坍塌潜预测"}
            ],
            "compatibility_risks": ["主方案特征对齐风险过高"],
        }
        sw_path = self.hub / "switch_pre.json"
        sw_path.write_text(json.dumps(switch_pre, ensure_ascii=False), encoding="utf-8")
        res_sw = gate.evaluate_review(self.hub, sw_path)
        self.assertFalse(res_sw["ok"])
        self.assertEqual(res_sw["verified_decision"], "SWITCH_TO_BACKUP")
        self.assertEqual(res_sw["errors"], [])

    def test_v11_evaluate_review_post_experiment_top_venue_readiness_veto(self) -> None:
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", seed=42, metrics={"sr": 58.0, "spl": 52.0}, active_modules=[])
        for idx, sd in enumerate((42, 1337, 2025), 2):
            self._add_trial(f"T-000{idx}", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", seed=sd, dirty=False, metrics={"sr": 64.0 + idx * 0.2, "spl": 55.5})

        # ready_for_top_venue=False MUST block PASS!
        v_not_ready = self._make_valid_verdict(
            review_phase="post_experiment",
            top_venue_readiness={
                "ready_for_top_venue": False,
                "target_venue": "cvpr",
                "accept_bar_assessment": "Borderline: lacks cross-backbone generalization.",
                "remaining_gaps": ["Run second backbone full-training check"],
            },
        )
        p1 = self.hub / "v_tv_false.json"
        p1.write_text(json.dumps(v_not_ready), encoding="utf-8")
        r1 = gate.evaluate_review(self.hub, p1)
        self.assertFalse(r1["ok"])
        self.assertFalse(r1["can_pass"])
        self.assertNotEqual(r1["verified_decision"], "PASS")
        self.assertIn("VETO_INCOMPLETE_EVIDENCE", r1["hard_vetoes"])

        # ready_for_top_venue=True allows PASS!
        v_ready = self._make_valid_verdict(
            review_phase="post_experiment",
            top_venue_readiness={
                "ready_for_top_venue": True,
                "target_venue": "cvpr",
                "accept_bar_assessment": "Exceeds CVPR accept bar with multi-seed gains and ablations.",
                "remaining_gaps": [],
            },
        )
        p2 = self.hub / "v_tv_true.json"
        p2.write_text(json.dumps(v_ready), encoding="utf-8")
        r2 = gate.evaluate_review(self.hub, p2)
        self.assertTrue(r2["ok"], r2)
        self.assertEqual(r2["verified_decision"], "PASS")

    # ------------------------------------------------------------------
    # v1.2 Originality, Anti-Derivative & Deep-Coupling Gate Tests
    # ------------------------------------------------------------------
    def _sample_originality_audit(
        self,
        *,
        coupling: str = "optimization_coupled",
        bb_controlled: bool = True,
        novelty: str = "HIGH_ORIGINALITY",
        n_dims: int = 3,
    ) -> dict[str, Any]:
        dims = [
            {
                "dimension": "World State Representation",
                "closest_prior_work": "Static single-view global map coordinate regression",
                "ours": "Decoder-free action-conditioned local latent world model with STOP absorbing bias",
                "why_not_incremental": "Introduces latent transition prediction rather than static 2D grounding",
            },
            {
                "dimension": "Optimization & Credit Assignment",
                "closest_prior_work": "Single-step open-loop GRPO on syntax and endpoint distance",
                "ours": "World-guided counterfactual credit assignment coupled into policy gradients",
                "why_not_incremental": "Directly alters RL exploration and per-step advantage estimation",
            },
            {
                "dimension": "Closed-Loop Decision & Memory",
                "closest_prior_work": "Memoryless per-round target overwrite",
                "ours": "Expectation-vs-observation cosine surprise arbiter with bounded episode memory",
                "why_not_incremental": "Replaces blind overwrite with verifiable expectation-mismatch arbitration",
            },
        ]
        return {
            "closest_prior_work": "FlightGPT (2025)",
            "training_paradigm_overlap": "Shared DeepSeek-R1 style SFT+GRPO recipe acknowledged as standard base",
            "mechanism_coupling_depth": coupling,
            "backbone_swap_confound_controlled": bb_controlled,
            "novelty_verdict": novelty,
            "differentiation_matrix": dims[:n_dims],
        }

    def test_v12_pre_experiment_blocks_incremental_loose_head_or_uncontrolled_backbone(self) -> None:
        base_pre = {
            "schema_version": "1.2",
            "review_phase": "pre_experiment",
            "version": "v1.0001",
            "timestamp_utc": "2026-12-31T08:00:00Z",
            "round": 1,
            "candidate_id": "C01",
            "decision": "APPROVE_LAUNCH",
            "plain_language_summary": "本方案在同基座上引入世界模型与仲裁器，用于验证全量训练收益。",
            "why_effective_and_solves_painpoints": [
                {
                    "painpoint_id": "PP-01",
                    "module_name": "LocalLWM",
                    "mechanism_why_effective": "通过局部潜在转移预测弥补低清全局地图漏检小目标的瓶颈。",
                    "empirical_check": "全量消融与等参数对照。",
                }
            ],
            "compatibility_risks": [{"description": "特征尺度失配风险，已加 RMSNorm 缓解"}],
            "ac_synthesis": {
                "synthesizer_id": "AC_meta_synthesizer",
                "summary": "Pre-experiment originality audit",
                "venue_tier_target": "CCF-A",
                "dimension_weights": gate.DIMENSION_WEIGHTS,
                "pass_threshold": 85.0,
                "unresolved_major_count": 0,
                "rationale": "Checking v1.2 originality gate.",
            },
        }
        bad_verdict = dict(base_pre)
        bad_verdict["originality_audit"] = self._sample_originality_audit(
            coupling="loose_auxiliary_head",
            bb_controlled=False,
            novelty="INCREMENTAL_HIGH_RISK",
            n_dims=2,
        )
        vp = self.hub / "pre_v12_bad.json"
        vp.write_text(json.dumps(bad_verdict, ensure_ascii=False), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vp)
        self.assertFalse(res["ok"])
        self.assertEqual(res["verified_decision"], "REVISE_COMBINATION")
        self.assertIn("VETO_INCREMENTAL_OR_DERIVATIVE", res["hard_vetoes"])
        joined_err = " | ".join(res["errors"])
        self.assertIn("INSUFFICIENT_DIFFERENTIATION_MATRIX", joined_err)
        self.assertIn("BACKBONE_SWAP_CONFOUND_UNCONTROLLED", joined_err)
        self.assertIn("ORIGINALITY_INCREMENTAL_HIGH_RISK", joined_err)
        self.assertIn("LOOSE_AUXILIARY_HEAD_ON_CCFA", joined_err)

    def test_v12_pre_experiment_approves_optimization_coupled_high_originality(self) -> None:
        good_pre = {
            "schema_version": "1.2",
            "review_phase": "pre_experiment",
            "version": "v1.0001",
            "timestamp_utc": "2026-12-31T08:00:00Z",
            "round": 1,
            "candidate_id": "C01",
            "decision": "APPROVE_LAUNCH",
            "plain_language_summary": "本方案将局部世界模型直接耦合进反事实策略优化，并配备同基座全量对照，具备冲击 CCF-A 原创深度。",
            "why_effective_and_solves_painpoints": [
                {
                    "painpoint_id": "PP-01",
                    "module_name": "WorldCoupledPolicy",
                    "mechanism_why_effective": "通过世界模型反事实信用分配直接重塑策略梯度与跨步闭环纠偏。",
                    "empirical_check": "同基座纯基线、全量等参数对照与关键信号置乱。",
                }
            ],
            "compatibility_risks": [{"description": "多步信用分配方差风险，已用组内归一化与 KL 锚定缓解"}],
            "originality_audit": self._sample_originality_audit(
                coupling="optimization_coupled",
                bb_controlled=True,
                novelty="HIGH_ORIGINALITY",
                n_dims=3,
            ),
        }
        vp = self.hub / "pre_v12_good.json"
        vp.write_text(json.dumps(good_pre, ensure_ascii=False), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vp)
        self.assertTrue(res["ok"], res["errors"])
        self.assertEqual(res["verified_decision"], "APPROVE_LAUNCH")
        self.assertEqual(res["hard_vetoes"], [])
        self.assertTrue(res["originality_audit"]["ok"])

    def test_v12_post_experiment_triggers_veto_incremental_or_derivative_and_routes_redesign(self) -> None:
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", seed=42, metrics={"sr": 58.0, "spl": 52.0}, active_modules=[])
        for idx, sd in enumerate((42, 1337, 2025), 2):
            self._add_trial(
                f"T-000{idx}",
                candidate_id="C01",
                stage="S4_full_multiseed",
                trial_role="candidate",
                seed=sd,
                dirty=False,
                metrics={"sr": 66.0 + idx * 0.2, "spl": 56.0},
            )
        verdict = self._make_valid_verdict(
            review_phase="post_experiment",
            originality_audit=self._sample_originality_audit(
                coupling="loose_auxiliary_head",
                bb_controlled=True,
                novelty="INCREMENTAL_HIGH_RISK",
                n_dims=3,
            ),
        )
        verdict["schema_version"] = "1.2"
        vp = self.hub / "post_v12_inc.json"
        vp.write_text(json.dumps(verdict, ensure_ascii=False), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vp)
        self.assertFalse(res["ok"])
        self.assertIn("VETO_INCREMENTAL_OR_DERIVATIVE", res["hard_vetoes"])
        self.assertEqual(res["verified_decision"], "REDESIGN_MODULE")

    def test_v12_post_experiment_blocks_unverified_same_backbone_baseline(self) -> None:
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", seed=42, metrics={"sr": 58.0, "spl": 52.0}, active_modules=[])
        for idx, sd in enumerate((42, 1337, 2025), 2):
            self._add_trial(
                f"T-000{idx}",
                candidate_id="C01",
                stage="S4_full_multiseed",
                trial_role="candidate",
                seed=sd,
                dirty=False,
                metrics={"sr": 66.5, "spl": 56.2},
            )
        verdict = self._make_valid_verdict(review_phase="post_experiment")
        verdict["schema_version"] = "1.2"
        verdict["quantitative_checks"]["same_backbone_baseline_verified"] = False
        vp = self.hub / "post_v12_nobb.json"
        vp.write_text(json.dumps(verdict, ensure_ascii=False), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vp)
        self.assertFalse(res["ok"])
        self.assertIn("VETO_INCREMENTAL_OR_DERIVATIVE", res["hard_vetoes"])
        self.assertEqual(res["verified_decision"], "REDESIGN_MODULE")

    # ------------------------------------------------------------------
    # v1.3 Reviewer's 3 Core Questions, Direct-Port Veto & Viz Check Tests
    # ------------------------------------------------------------------
    def _v13_three_question_item(self, **overrides) -> dict:
        item = {
            "painpoint_id": "PP1",
            "module_name": "SelfDesignedGeoGate",
            "mechanism_why_effective": "通过动作条件残差门控校准长程空间隐状态，消除终点盲区。",
            "math_justification": "h'_t = h_t + sigmoid(W_g[h_t; d_t]) * phi(d_t) 保证终点邻域梯度信噪比严格下界提升。",
            "why_better_than_prior": "相比现有固定阈值停机和启发式后处理，门控直接耦合进端到端策略优化且可微。",
            "why_others_missed_or_failed": "前作受限于解耦检测-控制范式惯性，未将距离不确定性注入潜状态转移，且直接拼接易梯度爆炸。",
            "empirical_check": "全量消融 + 等参对照 + 痛点注意力热图可视化。",
            "visualization_evidence_refs": ["VIZ-PP1-ATTN"],
        }
        item.update(overrides)
        return item

    def test_v13_pre_experiment_passes_with_complete_three_core_questions(self) -> None:
        self._write_charter(schema_version="1.3")
        pre = {
            "schema_version": "1.3",
            "review_phase": "pre_experiment",
            "round": 1,
            "candidate_id": "C01",
            "decision": "APPROVE_LAUNCH",
            "plain_language_summary": "自研几何门控模块具备严谨数学解释与痛点可视化规划，审稿人灵魂三问闭环，批准启动全量训练。",
            "why_effective_and_solves_painpoints": [self._v13_three_question_item()],
            "compatibility_risks": [{"description": "门控初期梯度尺度偏大，已加 Pre-Norm 与零初始化缓解"}],
        }
        vp = self.hub / "pre_v13_ok.json"
        vp.write_text(json.dumps(pre, ensure_ascii=False), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vp)
        self.assertTrue(res["ok"], res["errors"])
        self.assertEqual(res["verified_decision"], "APPROVE_LAUNCH")
        self.assertTrue(res["reviewer_three_questions_ok"])
        self.assertEqual(res["hard_vetoes"], [])

        # math_formulation alias also accepted
        pre_alias = json.loads(json.dumps(pre))
        item = pre_alias["why_effective_and_solves_painpoints"][0]
        item["math_formulation"] = item.pop("math_justification")
        vp2 = self.hub / "pre_v13_alias.json"
        vp2.write_text(json.dumps(pre_alias, ensure_ascii=False), encoding="utf-8")
        res2 = gate.evaluate_review(self.hub, vp2)
        self.assertTrue(res2["ok"], res2["errors"])

    def test_v13_pre_experiment_blocks_missing_three_core_questions(self) -> None:
        self._write_charter(schema_version="1.3")
        bad_pre = {
            "schema_version": "1.3",
            "review_phase": "pre_experiment",
            "round": 1,
            "candidate_id": "C01",
            "decision": "APPROVE_LAUNCH",
            "plain_language_summary": "缺少审稿人灵魂三问的事前评判必须被阻断，不能直接放行全量训练。",
            "why_effective_and_solves_painpoints": [
                {
                    "painpoint_id": "PP1",
                    "module_name": "GeoGate",
                    "mechanism_why_effective": "通过门控改善导航长程漂移。",
                }
            ],
            "compatibility_risks": [{"description": "存在显存波动风险"}],
        }
        vp = self.hub / "pre_v13_missing3q.json"
        vp.write_text(json.dumps(bad_pre, ensure_ascii=False), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vp)
        self.assertFalse(res["ok"])
        self.assertEqual(res["verified_decision"], "REVISE_COMBINATION")
        self.assertFalse(res["reviewer_three_questions_ok"])
        joined = " | ".join(res["errors"])
        self.assertIn("MISSING_MATH_JUSTIFICATION", joined)
        self.assertIn("MISSING_WHY_BETTER_THAN_PRIOR", joined)
        self.assertIn("MISSING_WHY_OTHERS_MISSED", joined)

        # Also enforced automatically when charter is v1.3 even if verdict omits schema_version
        del bad_pre["schema_version"]
        vp2 = self.hub / "pre_v13_via_charter.json"
        vp2.write_text(json.dumps(bad_pre, ensure_ascii=False), encoding="utf-8")
        res2 = gate.evaluate_review(self.hub, vp2)
        self.assertFalse(res2["ok"])
        self.assertIn("MISSING_WHY_OTHERS_MISSED", " | ".join(res2["errors"]))

    def test_v13_pre_experiment_vetoes_direct_port_forbidden_on_charter(self) -> None:
        self._write_charter(
            schema_version="1.3",
            candidate_queue=[
                {
                    "candidate_id": "C01",
                    "rank": 1,
                    "name": "CopiedBlock",
                    "design_origin": "direct_port_forbidden",
                    "status": "active",
                }
            ],
        )
        pre = {
            "schema_version": "1.3",
            "review_phase": "pre_experiment",
            "round": 1,
            "candidate_id": "C01",
            "decision": "APPROVE_LAUNCH",
            "plain_language_summary": "即便三问写满，直接照搬他人代码模块也必须一票否决。",
            "why_effective_and_solves_painpoints": [self._v13_three_question_item()],
            "compatibility_risks": [{"description": "无额外显存风险"}],
        }
        vp = self.hub / "pre_v13_port.json"
        vp.write_text(json.dumps(pre, ensure_ascii=False), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vp)
        self.assertFalse(res["ok"])
        self.assertEqual(res["verified_decision"], "REVISE_COMBINATION")
        self.assertIn("VETO_INCREMENTAL_OR_DERIVATIVE", res["hard_vetoes"])
        self.assertIn("DIRECT_PORT_FORBIDDEN", " | ".join(res["errors"]))

    def test_v13_post_experiment_passes_with_three_questions_viz_and_top_journal(self) -> None:
        self._write_charter(schema_version="1.3")
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", seed=42, metrics={"sr": 58.0, "spl": 52.0}, active_modules=[])
        for idx, sd in enumerate((42, 1337, 2025), 2):
            self._add_trial(f"T-000{idx}", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", seed=sd, dirty=False, metrics={"sr": 66.2 + idx * 0.2, "spl": 56.5})

        verdict = self._make_valid_verdict(
            schema_version="1.3",
            review_phase="post_experiment",
            why_effective_and_solves_painpoints=[self._v13_three_question_item()],
            top_venue_readiness={
                "ready_for_top_venue": True,
                "target_venue": "tpami",
                "venue_type": "top_journal",
                "accept_bar_assessment": "Meets IEEE TPAMI bar with full ablations and painpoint visualizations.",
                "remaining_gaps": [],
            },
        )
        verdict["quantitative_checks"]["painpoint_visualization_verified"] = True
        vp = self.hub / "post_v13_pass.json"
        vp.write_text(json.dumps(verdict, ensure_ascii=False), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vp)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["verified_decision"], "PASS")
        self.assertEqual(res["hard_vetoes"], [])

    def test_v13_post_experiment_blocks_missing_three_questions_and_unverified_viz(self) -> None:
        self._write_charter(schema_version="1.3")
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", seed=42, metrics={"sr": 58.0, "spl": 52.0}, active_modules=[])
        for idx, sd in enumerate((42, 1337, 2025), 2):
            self._add_trial(f"T-000{idx}", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", seed=sd, dirty=False, metrics={"sr": 66.0, "spl": 56.0})

        # 1. Missing why_effective_and_solves_painpoints + painpoint_visualization_verified=False
        v1 = self._make_valid_verdict(schema_version="1.3", review_phase="post_experiment")
        v1["quantitative_checks"]["painpoint_visualization_verified"] = False
        p1 = self.hub / "post_v13_noviz.json"
        p1.write_text(json.dumps(v1), encoding="utf-8")
        r1 = gate.evaluate_review(self.hub, p1)
        self.assertFalse(r1["ok"])
        self.assertIn("VETO_INCOMPLETE_EVIDENCE", r1["hard_vetoes"])
        reasons_flat = " | ".join(r for d in r1["veto_details"] for r in d["reasons"])
        self.assertIn("painpoint mechanism visualization series not verified", reasons_flat)

        # 2. Incomplete 3 questions triggers VETO_INCOMPLETE_EVIDENCE + VETO_INCREMENTAL_OR_DERIVATIVE
        v2 = self._make_valid_verdict(
            schema_version="1.3",
            review_phase="post_experiment",
            why_effective_and_solves_painpoints=[
                {
                    "painpoint_id": "PP1",
                    "module_name": "GeoGate",
                    "mechanism_why_effective": "通过空间门控缓解长程漂移。",
                }
            ],
        )
        p2 = self.hub / "post_v13_incomplete3q.json"
        p2.write_text(json.dumps(v2, ensure_ascii=False), encoding="utf-8")
        r2 = gate.evaluate_review(self.hub, p2)
        self.assertFalse(r2["ok"])
        self.assertIn("VETO_INCOMPLETE_EVIDENCE", r2["hard_vetoes"])
        self.assertIn("VETO_INCREMENTAL_OR_DERIVATIVE", r2["hard_vetoes"])
        self.assertEqual(r2["verified_decision"], "REDESIGN_MODULE")

    def test_v13_post_experiment_vetoes_direct_port_forbidden_on_charter(self) -> None:
        self._write_charter(
            schema_version="1.3",
            painpoint_targets=[
                {
                    "painpoint_id": "PP1",
                    "description": "Long-horizon drift",
                    "primary_method": {"name": "CopyPasteHead", "design_origin": "direct_port_forbidden"},
                }
            ],
        )
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", seed=42, metrics={"sr": 58.0, "spl": 52.0}, active_modules=[])
        for idx, sd in enumerate((42, 1337, 2025), 2):
            self._add_trial(f"T-000{idx}", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", seed=sd, dirty=False, metrics={"sr": 66.0, "spl": 56.0})

        verdict = self._make_valid_verdict(
            schema_version="1.3",
            review_phase="post_experiment",
            why_effective_and_solves_painpoints=[self._v13_three_question_item()],
        )
        vp = self.hub / "post_v13_port.json"
        vp.write_text(json.dumps(verdict, ensure_ascii=False), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vp)
        self.assertFalse(res["ok"])
        self.assertIn("VETO_INCREMENTAL_OR_DERIVATIVE", res["hard_vetoes"])
        self.assertEqual(res["verified_decision"], "REDESIGN_MODULE")

    # ------------------------------------------------------------------
    # v1.4 Evidence-First Module Fault Diagnosis & Pre-Reg Gate Tests
    # ------------------------------------------------------------------
    def _v14_diag_matrix(self) -> list[dict]:
        return [
            {
                "rule_id": "DIAG-01",
                "component_name": "CandidateProposer",
                "potential_failure_mode": "Candidate set misses target area",
                "diagnostic_probes_and_controls": ["oracle_candidate_ceiling", "backbone_cosine"],
                "expected_result_symptom": "Oracle ceiling < 40% while backbone cosine > 0.85",
                "identifiability_rule": "Low ceiling + high backbone cosine isolates proposer vs encoder",
                "targeted_fix_action": "Increase sampling coverage near goal regions",
            },
            {
                "rule_id": "DIAG-02",
                "component_name": "GeoGate",
                "potential_failure_mode": "Gate collapses shut and becomes inert",
                "diagnostic_probes_and_controls": ["bypass_test", "gate_open_ratio"],
                "expected_result_symptom": "delta_bypass <= 0 and gate_open_ratio < 0.01",
                "identifiability_rule": "Bypass equivalence + near-zero gate isolates dead gate from proposer",
                "targeted_fix_action": "Add Pre-Norm and positive gate bias init",
            },
        ]

    def _seed_v14_multiseed_hub(self) -> None:
        self._write_charter(
            schema_version="1.4",
            module_diagnostic_matrix=self._v14_diag_matrix(),
            authenticity_vs_efficiency_policy={
                "authenticity_overrides_efficiency": True,
                "efficiency_compromises": [],
            },
        )
        self._add_trial(
            "T-0001",
            candidate_id="baseline",
            stage="S0_baseline",
            trial_role="baseline",
            seed=42,
            metrics={"sr": 58.0, "spl": 52.0},
            active_modules=[],
        )
        for idx, sd in enumerate((42, 1337, 2025), 2):
            self._add_trial(
                f"T-000{idx}",
                candidate_id="C01",
                stage="S4_full_multiseed",
                trial_role="candidate",
                seed=sd,
                dirty=False,
                metrics={"sr": 66.2 + idx * 0.2, "spl": 56.5},
            )

    def test_v14_pre_experiment_requires_module_diagnostic_matrix_and_passes_when_present(self) -> None:
        # Missing diagnostic matrix on v1.4 charter blocks APPROVE_LAUNCH
        self._write_charter(schema_version="1.4")
        pre_base = {
            "schema_version": "1.4",
            "review_phase": "pre_experiment",
            "round": 1,
            "candidate_id": "C01",
            "decision": "APPROVE_LAUNCH",
            "plain_language_summary": "自研模块满足灵魂三问，但需要补齐事前模块故障诊断矩阵后方可开工。",
            "why_effective_and_solves_painpoints": [self._v13_three_question_item()],
            "compatibility_risks": [{"description": "门控梯度尺度风险，已加 Pre-Norm 缓解"}],
        }
        vp_miss = self.hub / "pre_v14_miss.json"
        vp_miss.write_text(json.dumps(pre_base, ensure_ascii=False), encoding="utf-8")
        r_miss = gate.evaluate_review(self.hub, vp_miss)
        self.assertFalse(r_miss["ok"])
        self.assertEqual(r_miss["verified_decision"], "REVISE_COMBINATION")
        self.assertFalse(r_miss["module_diagnostic_matrix_ok"])
        self.assertIn("MISSING_MODULE_DIAGNOSTIC_MATRIX", " | ".join(r_miss["errors"]))

        # Supplying valid module_diagnostic_matrix in verdict passes
        pre_with_mat = dict(pre_base, module_diagnostic_matrix=self._v14_diag_matrix())
        vp_ok1 = self.hub / "pre_v14_verdict_mat.json"
        vp_ok1.write_text(json.dumps(pre_with_mat, ensure_ascii=False), encoding="utf-8")
        r_ok1 = gate.evaluate_review(self.hub, vp_ok1)
        self.assertTrue(r_ok1["ok"], r_ok1["errors"])
        self.assertEqual(r_ok1["verified_decision"], "APPROVE_LAUNCH")
        self.assertTrue(r_ok1["module_diagnostic_matrix_ok"])
        self.assertEqual(r_ok1["module_diagnostic_rules_count"], 2)

        # Supplying valid module_diagnostic_matrix in charter also passes
        self._write_charter(schema_version="1.4", module_diagnostic_matrix=self._v14_diag_matrix())
        r_ok2 = gate.evaluate_review(self.hub, vp_miss)
        self.assertTrue(r_ok2["ok"], r_ok2["errors"])
        self.assertTrue(r_ok2["module_diagnostic_matrix_ok"])

        # v1.4 pre_experiment also enforces v1.3 Reviewer's 3 Core Questions!
        pre_no_3q = dict(pre_base)
        pre_no_3q["why_effective_and_solves_painpoints"] = [
            {"painpoint_id": "PP1", "module_name": "GeoGate", "mechanism_why_effective": "缓解长程漂移"}
        ]
        vp_no3q = self.hub / "pre_v14_no3q.json"
        vp_no3q.write_text(json.dumps(pre_no_3q, ensure_ascii=False), encoding="utf-8")
        r_no3q = gate.evaluate_review(self.hub, vp_no3q)
        self.assertFalse(r_no3q["ok"])
        self.assertFalse(r_no3q["reviewer_three_questions_ok"])

    def test_v14_post_experiment_passes_with_verified_healthy_module_diagnosis(self) -> None:
        self._seed_v14_multiseed_hub()
        verdict = self._make_valid_verdict(
            schema_version="1.4",
            review_phase="post_experiment",
            why_effective_and_solves_painpoints=[self._v13_three_question_item()],
            module_fault_diagnosis=[
                {
                    "component_name": "CandidateProposer",
                    "health_status": "HEALTHY",
                    "evidence_trial_ids": ["T-0001", "T-0002"],
                    "observed_metrics": {"oracle_ceiling": 88.2},
                    "observed_symptom": "Oracle candidate ceiling stayed at 88.2% across all seeds.",
                    "matched_rule_id": "DIAG-01",
                    "plain_root_cause": "Proposer coverage is healthy and not the bottleneck.",
                    "ruled_out_healthy_components": ["CandidateProposer"],
                    "targeted_fix": "No change needed; keep proposer frozen.",
                    "log_refs": ["exp_hub/logs/T-0002.log:L1-L2"],
                },
                {
                    "component_name": "GeoGate",
                    "health_status": "HEALTHY",
                    "evidence_trial_ids": ["T-0003", "T-0004"],
                    "observed_metrics": {"sr": 66.8, "gate_open_ratio": 0.65},
                    "observed_symptom": "Consistent +8.8% SR gain with active gate distribution.",
                    "matched_rule_id": "DIAG-02",
                    "plain_root_cause": "Gate activates specifically near goal boundaries as designed.",
                    "targeted_fix": "No repair required; freeze weights for handoff.",
                },
            ],
        )
        vp = self.hub / "post_v14_pass.json"
        vp.write_text(json.dumps(verdict, ensure_ascii=False), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vp)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["verified_decision"], "PASS")
        self.assertEqual(res["hard_vetoes"], [])
        audit = res["module_fault_diagnosis_audit"]
        self.assertTrue(audit["checked"])
        self.assertEqual(audit["components_count"], 2)
        self.assertEqual(audit["status_counts"]["HEALTHY"], 2)
        self.assertEqual(audit["warnings"], [])

    def test_v14_post_experiment_blocks_missing_module_fault_diagnosis(self) -> None:
        self._seed_v14_multiseed_hub()
        verdict = self._make_valid_verdict(
            schema_version="1.4",
            review_phase="post_experiment",
            why_effective_and_solves_painpoints=[self._v13_three_question_item()],
        )
        vp = self.hub / "post_v14_missing_mfd.json"
        vp.write_text(json.dumps(verdict, ensure_ascii=False), encoding="utf-8")
        res = gate.evaluate_review(self.hub, vp)
        self.assertFalse(res["ok"])
        self.assertIn("VETO_INCOMPLETE_EVIDENCE", res["hard_vetoes"])
        reasons_flat = " | ".join(r for d in res["veto_details"] for r in d["reasons"])
        self.assertIn("MISSING_MODULE_FAULT_DIAGNOSIS", reasons_flat)

    def test_v14_post_experiment_evidence_first_vetoes_ungrounded_diagnosis(self) -> None:
        self._seed_v14_multiseed_hub()
        # 1. HEALTHY with empty evidence_trial_ids -> VETO_INTEGRITY (UNGROUNDED_MODULE_DIAGNOSIS)
        v1 = self._make_valid_verdict(
            schema_version="1.4",
            review_phase="post_experiment",
            why_effective_and_solves_painpoints=[self._v13_three_question_item()],
            module_fault_diagnosis=[
                {
                    "component_name": "GeoGate",
                    "health_status": "HEALTHY",
                    "evidence_trial_ids": [],
                    "observed_symptom": "Looks fine from reading code.",
                    "plain_root_cause": "Armchair guess without experimental run.",
                    "targeted_fix": "None.",
                }
            ],
        )
        p1 = self.hub / "post_v14_empty_tids.json"
        p1.write_text(json.dumps(v1, ensure_ascii=False), encoding="utf-8")
        r1 = gate.evaluate_review(self.hub, p1)
        self.assertFalse(r1["ok"])
        self.assertIn("VETO_INTEGRITY", r1["hard_vetoes"])
        self.assertEqual(r1["verified_decision"], "ABORT_ESCALATE")
        self.assertIn("UNGROUNDED_MODULE_DIAGNOSIS", " | ".join(r for d in r1["veto_details"] for r in d["reasons"]))

        # 2. Non-existent trial_id -> VETO_INTEGRITY
        v2 = json.loads(json.dumps(v1))
        v2["module_fault_diagnosis"][0]["health_status"] = "PARTIAL_FAULT"
        v2["module_fault_diagnosis"][0]["evidence_trial_ids"] = ["T-9999"]
        p2 = self.hub / "post_v14_ghost_tid.json"
        p2.write_text(json.dumps(v2, ensure_ascii=False), encoding="utf-8")
        r2 = gate.evaluate_review(self.hub, p2)
        self.assertFalse(r2["ok"])
        self.assertIn("VETO_INTEGRITY", r2["hard_vetoes"])
        self.assertEqual(r2["verified_decision"], "ABORT_ESCALATE")

        # 3. Bad log_ref line range -> VETO_INTEGRITY
        v3 = json.loads(json.dumps(v1))
        v3["module_fault_diagnosis"][0]["evidence_trial_ids"] = ["T-0002"]
        v3["module_fault_diagnosis"][0]["log_refs"] = ["exp_hub/logs/T-0002.log:L999"]
        p3 = self.hub / "post_v14_bad_lref.json"
        p3.write_text(json.dumps(v3, ensure_ascii=False), encoding="utf-8")
        r3 = gate.evaluate_review(self.hub, p3)
        self.assertFalse(r3["ok"])
        self.assertIn("VETO_INTEGRITY", r3["hard_vetoes"])

    def test_v14_post_experiment_allows_inconclusive_without_trial_ids_but_blocks_ghost_ids(self) -> None:
        self._seed_v14_multiseed_hub()
        v_inc = self._make_valid_verdict(
            schema_version="1.4",
            review_phase="post_experiment",
            why_effective_and_solves_painpoints=[self._v13_three_question_item()],
            module_fault_diagnosis=[
                {
                    "component_name": "AuxiliarySensorAdapter",
                    "health_status": "INCONCLUSIVE",
                    "evidence_trial_ids": [],
                    "observed_symptom": "Probe hook not yet logged for auxiliary branch.",
                    "plain_root_cause": "No probe measurement yet; refuse armchair conclusion.",
                    "targeted_fix": "Add probe logging hook on next validation run.",
                }
            ],
        )
        p_ok = self.hub / "post_v14_inc_ok.json"
        p_ok.write_text(json.dumps(v_inc, ensure_ascii=False), encoding="utf-8")
        r_ok = gate.evaluate_review(self.hub, p_ok)
        self.assertTrue(r_ok["ok"], r_ok)
        self.assertNotIn("VETO_INTEGRITY", r_ok["hard_vetoes"])
        self.assertEqual(r_ok["module_fault_diagnosis_audit"]["status_counts"]["INCONCLUSIVE"], 1)

        # Even INCONCLUSIVE cannot cite a fabricated non-existent trial_id
        v_inc_ghost = json.loads(json.dumps(v_inc))
        v_inc_ghost["module_fault_diagnosis"][0]["evidence_trial_ids"] = ["T-GHOST"]
        p_bad = self.hub / "post_v14_inc_ghost.json"
        p_bad.write_text(json.dumps(v_inc_ghost, ensure_ascii=False), encoding="utf-8")
        r_bad = gate.evaluate_review(self.hub, p_bad)
        self.assertFalse(r_bad["ok"])
        self.assertIn("VETO_INTEGRITY", r_bad["hard_vetoes"])

    def test_v14_post_experiment_unresolved_fault_confirmed_triggers_veto_incompatible(self) -> None:
        self._seed_v14_multiseed_hub()
        v_fault = self._make_valid_verdict(
            schema_version="1.4",
            review_phase="post_experiment",
            why_effective_and_solves_painpoints=[self._v13_three_question_item()],
            module_fault_diagnosis=[
                {
                    "component_name": "GeoGate",
                    "health_status": "FAULT_CONFIRMED",
                    "evidence_trial_ids": ["T-0002", "T-0003"],
                    "observed_metrics": {"delta_bypass": -0.4, "gate_open_ratio": 0.002},
                    "observed_symptom": "Gate collapsed shut and bypass slightly outperformed module.",
                    "matched_rule_id": "DIAG-02",
                    "plain_root_cause": "Unnormalized input saturated sigmoid into dead zone.",
                    "ruled_out_healthy_components": ["CandidateProposer"],
                    "targeted_fix": "Insert RMSNorm before gate projection and re-run full training.",
                    "resolved": False,
                }
            ],
        )
        p_fault = self.hub / "post_v14_fault.json"
        p_fault.write_text(json.dumps(v_fault, ensure_ascii=False), encoding="utf-8")
        r_fault = gate.evaluate_review(self.hub, p_fault)
        self.assertFalse(r_fault["ok"])
        self.assertIn("VETO_INCOMPATIBLE", r_fault["hard_vetoes"])
        self.assertEqual(r_fault["verified_decision"], "DIAGNOSE_COMPATIBILITY")
        self.assertEqual(r_fault["module_fault_diagnosis_audit"]["unresolved_confirmed_faults"], ["GeoGate"])
        self.assertIn("UNRESOLVED_MODULE_FAULT", " | ".join(r for d in r_fault["veto_details"] for r in d["reasons"]))

        # Marking resolved=True allows PASS once surgical fix is verified
        v_fixed = json.loads(json.dumps(v_fault))
        v_fixed["module_fault_diagnosis"][0]["resolved"] = True
        p_fixed = self.hub / "post_v14_fixed.json"
        p_fixed.write_text(json.dumps(v_fixed, ensure_ascii=False), encoding="utf-8")
        r_fixed = gate.evaluate_review(self.hub, p_fixed)
        self.assertTrue(r_fixed["ok"], r_fixed)
        self.assertEqual(r_fixed["verified_decision"], "PASS")

    def test_v14_post_experiment_unknown_matched_rule_warning_and_invalid_status_exit_2(self) -> None:
        self._seed_v14_multiseed_hub()
        v_warn = self._make_valid_verdict(
            schema_version="1.4",
            review_phase="post_experiment",
            why_effective_and_solves_painpoints=[self._v13_three_question_item()],
            module_fault_diagnosis=[
                {
                    "component_name": "DecisionHead",
                    "health_status": "HEALTHY",
                    "evidence_trial_ids": ["T-0002"],
                    "observed_symptom": "Decision head matches prior calibration.",
                    "matched_rule_id": "DIAG-999",
                    "plain_root_cause": "Rule ID not in charter matrix.",
                    "targeted_fix": "None.",
                }
            ],
        )
        p_warn = self.hub / "post_v14_warn.json"
        p_warn.write_text(json.dumps(v_warn, ensure_ascii=False), encoding="utf-8")
        r_warn = gate.evaluate_review(self.hub, p_warn)
        self.assertTrue(r_warn["ok"], r_warn)
        self.assertTrue(any("DIAG-999" in w for w in r_warn["module_fault_diagnosis_audit"]["warnings"]))

        # Setting unexpected_clue=True suppresses the unknown matched_rule_id warning
        v_clue = json.loads(json.dumps(v_warn))
        v_clue["module_fault_diagnosis"][0]["unexpected_clue"] = True
        p_clue = self.hub / "post_v14_clue.json"
        p_clue.write_text(json.dumps(v_clue, ensure_ascii=False), encoding="utf-8")
        r_clue = gate.evaluate_review(self.hub, p_clue)
        self.assertTrue(r_clue["ok"])
        self.assertEqual(r_clue["module_fault_diagnosis_audit"]["warnings"], [])

        # Invalid health_status raises InputError (CLI exit 2)
        v_bad_st = json.loads(json.dumps(v_warn))
        v_bad_st["module_fault_diagnosis"][0]["health_status"] = "BROKEN_MAYBE"
        p_bad = self.hub / "post_v14_bad_status.json"
        p_bad.write_text(json.dumps(v_bad_st, ensure_ascii=False), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_gate.py"), "evaluate-review", "--hub", str(self.hub), "--verdict", str(p_bad), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["error_type"], "input_error")


class CheckPlanTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def _compliant_plan_text(self) -> str:
        return "\n".join([
            "# NavBridge 实验执行计划（人话版）",
            "",
            "## 一、一页纸总览",
            "本项目默认采用完整全量训练验证每一个创新模块。",
            "",
            "## 二、确定的基座模型",
            "- 主基座：BaseNav-7B（基准成功率 58.0%，单次完整全量训练约 8 小时）。",
            "- 跨基座验证：BaseNav-4B（验证模块不依赖单一老模型）。",
            "",
            "## 三、论文要解决的核心痛点（一句人话总结）",
            "- **痛点 1**：长程导航走到终点附近不主动停机，白白错过目标。",
            "- **痛点 2**：多步重新规划时盲目覆盖旧路线，把原本对的改错了。",
            "",
            "## 四、痛点 → 首选方法与备选方法",
            "- 针对痛点 1：首选方法为几何门控模块（GeoGate）；备选方案 1 为记忆桥接模块（MemBridge），备选方案 2 为规则停机兜底。",
            "- 针对痛点 2：首选方法为惊奇度仲裁器；备选方案为风险受控保守更新策略。",
            "",
            "## 五、组合方案与完整全量实验清单",
            "我们将两个首选模块组合到主基座上形成 NavBridge，并严格按顺序执行完整全量训练与完整消融实验：",
            "1. 纯基座模型（完整全量训练）",
            "2. 基座 + 模块 A（完整全量训练）",
            "3. 基座 + 模块 A + 模块 B 完整组合（完整全量训练）",
            "",
            "## 六、审稿人双阶段评判",
            "### 开工前事前评判（为什么有效、为什么能解决痛点）",
            "- 审稿人认为该组合为什么有效：GeoGate 显式补充了局部距离感知，能直接缓解痛点 1 的盲区；惊奇度仲裁能抑制误改，解决痛点 2。",
            "- 适配风险与预案：若多模块梯度失衡，使用归一化缩放；若全量消融未拉开差距，立即切换至备选方案。",
            "- 事前结论：批准启动完整全量训练。",
            "",
            "### 跑完后的顶会实测数据评判标准",
            "- 跑完完整全量训练与多随机种子实验后，依据真实实测数据判断是否达到 CVPR / ACM MM 等顶会录用标准；达标即冻结交接写论文，不达标则按规则调参或切换备选重跑。",
            "",
            "## 附录：技术对照表",
            "- 内部工程状态码如 `PAUSED_FOR_TEST_UNLOCK`、`eval_manifest_sha256`、`VETO_PLACEBO_FAIL` 仅用于脚本日志，不在正文堆砌。",
            "",
        ])

    def test_v11_check_plan_compliant_plan_and_official_template_pass(self) -> None:
        plan_file = self.root / "plan_v1.0001.md"
        plan_file.write_text(self._compliant_plan_text(), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_gate.py"), "check-plan", "--plan", str(plan_file), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        res = json.loads(proc.stdout)
        self.assertTrue(res["ok"])
        self.assertTrue(all(v["ok"] for v in res["checks"].values()))

        # Also validate the official v1.1 template if present
        tpl = SCRIPTS.parent / "templates" / "experiment-plan-template.md"
        if tpl.is_file():
            res_tpl = gate.check_plan(tpl)
            self.assertTrue(res_tpl["ok"], res_tpl["errors"])

    def test_v11_check_plan_detects_raw_json_dump_over_25_lines(self) -> None:
        small_json = "```json\n" + "\n".join(f'  "k{i}": {i},' for i in range(10)) + "\n```\n"
        p_ok = self.root / "small_json.md"
        p_ok.write_text(self._compliant_plan_text() + "\n" + small_json, encoding="utf-8")
        self.assertTrue(gate.check_plan(p_ok)["checks"]["raw_json_dump"]["ok"])

        big_json = "```json\n{\n" + "\n".join(f'  "field_{i}": {i},' for i in range(30)) + "\n}\n```\n"
        p_bad = self.root / "big_json.md"
        p_bad.write_text(self._compliant_plan_text() + "\n" + big_json, encoding="utf-8")
        res = gate.check_plan(p_bad)
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["raw_json_dump"]["ok"])
        self.assertEqual(res["checks"]["raw_json_dump"]["violations"][0]["line_count"], 32)

    def test_v11_check_plan_detects_jargon_in_main_body_but_allows_appendix(self) -> None:
        leaked = self._compliant_plan_text().replace(
            "本项目默认采用完整全量训练验证每一个创新模块。",
            "本计划先跑 S2_falsify 并由 eval_manifest_sha256 锁定，触发 VETO_PLACEBO_FAIL 或 PAUSED_FOR_TEST_UNLOCK 后按 tried_signatures 与 git.dirty == false 检查，避免 BUDGET_EXHAUSTED_SAFE_STOP。",
        )
        p_bad = self.root / "jargon.md"
        p_bad.write_text(leaked, encoding="utf-8")
        res = gate.check_plan(p_bad)
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["internal_jargon_leak"]["ok"])
        found_cats = {h["category"] for h in res["checks"]["internal_jargon_leak"]["hits"]}
        for expected_cat in (
            "S2_falsify",
            "eval_manifest_sha256",
            "VETO_*",
            "PAUSED_FOR_TEST_UNLOCK",
            "tried_signatures",
            "git.dirty == false",
            "BUDGET_EXHAUSTED_SAFE_STOP",
        ):
            self.assertIn(expected_cat, found_cats)

    def test_v11_check_plan_detects_missing_required_sections(self) -> None:
        minimal = "# 简陋计划\n\n## 一、完整全量训练\n直接开始完整全量训练。\n"
        p = self.root / "missing_secs.md"
        p.write_text(minimal, encoding="utf-8")
        res = gate.check_plan(p)
        self.assertFalse(res["ok"])
        self.assertFalse(res["checks"]["required_sections"]["ok"])
        missing = set(res["checks"]["required_sections"]["missing"])
        self.assertIn("confirmed_backbones", missing)
        self.assertIn("one_sentence_painpoints", missing)
        self.assertIn("primary_and_backup_methods", missing)
        self.assertIn("pre_experiment_reviewer_critique", missing)
        self.assertIn("post_experiment_top_venue_criteria", missing)

    def test_v11_check_plan_detects_proxy_only_plan_under_full_train_first_vs_proxy_mode(self) -> None:
        proxy_plan = "\n".join([
            "# Proxy-Only 计划",
            "## 一、确定的基座模型",
            "- 主基座：BaseNav-7B。",
            "## 二、核心痛点（一句人话总结）",
            "- 痛点 1：长程导航终点不刹车。",
            "## 三、首选与备选方法",
            "- 首选方法：GeoGate；备选方法：MemBridge。",
            "## 四、组合与省卡验证清单",
            "- 将模块组合到基座后，冻结主干 7B 只训轻量头，在 Val-500 上做最小证伪和轻量消融。",
            "## 五、审稿人事前评判与顶会标准",
            "- 事前评判说明为什么有效：GeoGate 补足局部感知。",
            "- 跑完后按 CVPR 顶会实测数据标准评判。",
        ])
        p = self.root / "proxy.md"
        p.write_text(proxy_plan, encoding="utf-8")

        # Fails under default full_train_first
        res_full = gate.check_plan(p)
        self.assertFalse(res_full["ok"])
        self.assertFalse(res_full["checks"]["full_training_coverage"]["ok"])

        # Passes full_training_coverage under explicit proxy_then_full via charter or --mode
        ch = self.root / "charter_proxy.json"
        ch.write_text(json.dumps({"experiment_mode": "proxy_then_full"}), encoding="utf-8")
        res_proxy = gate.check_plan(p, charter_path=ch)
        self.assertTrue(res_proxy["ok"], res_proxy["errors"])
        self.assertEqual(res_proxy["mode"], "proxy_then_full")
        self.assertEqual(res_proxy["mode_source"], "charter")

    def test_v11_check_plan_missing_file_returns_exit_2(self) -> None:
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_gate.py"), "check-plan", "--plan", str(self.root / "missing.md"), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(json.loads(proc.stdout)["error_type"], "input_error")

    def test_v12_check_plan_strict_originality_enforces_differentiation_coupling_and_same_backbone(self) -> None:
        # A v1.1 plan lacking originality differentiation / coupling depth fails under --strict-originality
        p_basic = self.root / "plan_v11_basic.md"
        p_basic.write_text(self._compliant_plan_text(), encoding="utf-8")
        res_basic_strict = gate.check_plan(p_basic, strict_originality=True)
        self.assertFalse(res_basic_strict["ok"])
        self.assertFalse(res_basic_strict["checks"]["originality_coverage"]["ok"])
        self.assertIn("originality_differentiation_vs_closest_prior", res_basic_strict["checks"]["originality_coverage"]["missing"])

        # Adding originality boundary, same-backbone control, and optimization coupling passes strict_originality
        enriched = self._compliant_plan_text().replace(
            "## 附录：技术对照表",
            "\n".join([
                "### 原创性边界与深度耦合审计",
                "- 与最近邻前作本质区别：将世界模型直接耦合进策略优化与信用分配，而非松散辅助头。",
                "- 同基座纯基线全量对照：在完全相同的主基座上跑纯基线全量训练，彻底剥离基座代差。",
                "",
                "## 附录：技术对照表",
            ]),
        )
        p_v12 = self.root / "plan_v12_ok.md"
        p_v12.write_text(enriched, encoding="utf-8")
        proc = subprocess.run(
            [
                sys.executable, "-B", str(SCRIPTS / "exp_gate.py"), "check-plan",
                "--plan", str(p_v12), "--strict-originality", "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        res_v12 = json.loads(proc.stdout)
        self.assertTrue(res_v12["ok"])
        self.assertTrue(res_v12["checks"]["originality_coverage"]["ok"])

    def test_v12_official_template_passes_strict_originality_and_v12_charter_auto_enforces(self) -> None:
        tpl = SCRIPTS.parent / "templates" / "experiment-plan-template.md"
        ch_v12 = self.root / "charter_v12.json"
        ch_v12.write_text(json.dumps({"schema_version": "1.2", "experiment_mode": "full_train_first"}), encoding="utf-8")
        res = gate.check_plan(tpl, charter_path=ch_v12)
        self.assertTrue(res["ok"], res["errors"])
        self.assertTrue(res["checks"]["originality_coverage"]["enforced"])
        self.assertTrue(res["checks"]["originality_coverage"]["ok"])

    # ------------------------------------------------------------------
    # v1.3 check-plan --strict-v13 & Top-Journal / Math / Viz / 3-Q Tests
    # ------------------------------------------------------------------
    def _v13_compliant_plan_text(self, *, venue_label: str = "IEEE TPAMI 顶刊") -> str:
        return "\n".join([
            "# NavBridge v1.3 实验执行计划（大白话版）",
            "",
            "## 一、一页纸总览",
            "本项目默认采用完整全量训练与完整消融实验验证每一个自研原创模块。",
            "",
            "## 二、确定的基座模型（主基座 + 备选基座）",
            "- 主基座：BaseNav-7B（基准成功率 58.0%，单次完整全量训练约 8 小时）。",
            "- 备选基座：BackupNav-4B（当主基座全量训练显存超线或成为性能天花板时，按预案切换至备选基座）。",
            "",
            "## 三、论文要解决的核心痛点（一句人话总结）",
            "- **痛点 1**：长程导航走到终点附近不主动停机，白白错过目标。",
            "",
            "## 四、痛点 → 首选自研创新模块与备选方法",
            "- **首选方法（几何残差门控 GeoGate）**：思想源于调研论文中的空间先验启发，但核心网络算子完全由我们自己设计（严禁直接照搬开源仓库拼装）。",
            "- **数学语言解释**：核心算子为 $$h'_t = h_t + \\sigma(W_g [h_t; d_t]) \\odot \\phi(d_t)$$，目标函数耦合进端到端策略优化与信用分配，从数学上提升终点邻域信噪比。",
            "- **大白话翻译这个公式**：模型会根据离目标的远近动态拧开或关小校正阀门，越接近终点越聚焦精准停机。",
            "- **备选方法 1（TopoMemory）**：来自上游调研文档的备选路线，若首选收益不足则切换。",
            "",
            "## 五、痛点解决系列可视化方案与完整全量实验清单",
            "- **痛点可视化系列**：规划改进前后注意力图热图对比、特征空间 t-SNE 分布迁移图与典型失败样本救回轨迹对比，让审稿人直观验证痛点被解决。",
            "- **组合与全量实验清单**：同基座纯基线全量对照（彻底剥离基座代差）→ 基座 + GeoGate 完整全量训练与完整消融实验 → 全量等参对照。",
            f"- **未达{venue_label}水平的闭环重试**：若一轮完整全量训练跑完后未达{venue_label}录用线，立即回到上游调研 MD 文档挑选下一套备选创新模块（必要时切备选基座），重新开启新一轮全量训练与消融。",
            "",
            "## 六、审稿人双阶段评判（灵魂三问 + 顶刊实测标准）",
            "### 开工前事前评判",
            "- **与最近邻前作的原创性差异化**：不同于松散辅助头，我们的机制深度耦合进策略优化与信用分配。",
            "- **审稿人灵魂三问**：",
            "  1. 为什么我们的模块能解决痛点 1：残差距离门控在数学与机理上直接补足终点距离感知盲区。",
            "  2. 比别人好在哪里：端到端可微耦合，优于现有固定阈值与启发式后处理竞品。",
            "  3. 别人为什么想不到或想到了为什么没有做到：前作受限于检测-控制解耦的范式惯性，且直接拼接距离特征会导致梯度震荡没做到稳定收敛，我们用零初始化归一化门控破局。",
            "- 事前结论：批准启动完整全量训练。",
            "",
            f"### 跑完后的{venue_label}实测数据评判标准",
            f"- 跑完完整全量训练与多随机种子实验后，依据真实实测数据判断是否达到 {venue_label} 录用标准。",
            "",
            "## 附录：技术对照表",
            "- 内部状态码如 `PAUSED_FOR_TEST_UNLOCK`、`eval_manifest_sha256` 仅用于脚本日志。",
            "",
        ])

    def test_v13_check_plan_strict_v13_passes_complete_plan_and_top_journal_criteria(self) -> None:
        p = self.root / "plan_v13_tpami.md"
        p.write_text(self._v13_compliant_plan_text(venue_label="IEEE TPAMI 顶刊"), encoding="utf-8")
        proc = subprocess.run(
            [
                sys.executable, "-B", str(SCRIPTS / "exp_gate.py"), "check-plan",
                "--plan", str(p), "--strict-v13", "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        res = json.loads(proc.stdout)
        self.assertTrue(res["ok"])
        self.assertTrue(res["checks"]["required_sections"]["sections"]["post_experiment_top_venue_criteria"])
        self.assertTrue(res["checks"]["originality_coverage"]["enforced"])
        self.assertTrue(res["checks"]["originality_coverage"]["ok"])
        self.assertTrue(res["checks"]["v13_design_and_math_viz"]["enforced"])
        self.assertTrue(res["checks"]["v13_design_and_math_viz"]["ok"])
        self.assertTrue(res["checks"]["v13_reviewer_three_questions"]["enforced"])
        self.assertTrue(res["checks"]["v13_reviewer_three_questions"]["ok"])

    def test_v13_check_plan_auto_enforces_on_v13_charter_and_keeps_legacy_advisory(self) -> None:
        # Legacy v1.1 plan passes under v1.0 charter with advisory warnings only
        p_legacy = self.root / "plan_legacy.md"
        p_legacy.write_text(self._compliant_plan_text(), encoding="utf-8")
        ch_v10 = self.root / "charter_v10.json"
        ch_v10.write_text(json.dumps({"schema_version": "1.0", "experiment_mode": "full_train_first"}), encoding="utf-8")
        res_v10 = gate.check_plan(p_legacy, charter_path=ch_v10)
        self.assertTrue(res_v10["ok"], res_v10["errors"])
        self.assertFalse(res_v10["checks"]["v13_design_and_math_viz"]["enforced"])
        self.assertTrue(res_v10["checks"]["v13_design_and_math_viz"]["ok"])
        self.assertTrue(res_v10["warnings"])

        # Same legacy plan fails automatically under v1.3 charter (auto-enforces v1.3 + originality!)
        ch_v13 = self.root / "charter_v13.json"
        ch_v13.write_text(json.dumps({"schema_version": "1.3", "experiment_mode": "full_train_first"}), encoding="utf-8")
        res_v13 = gate.check_plan(p_legacy, charter_path=ch_v13)
        self.assertFalse(res_v13["ok"])
        self.assertTrue(res_v13["checks"]["originality_coverage"]["enforced"])
        self.assertTrue(res_v13["checks"]["v13_design_and_math_viz"]["enforced"])
        self.assertTrue(res_v13["checks"]["v13_reviewer_three_questions"]["enforced"])
        self.assertFalse(res_v13["checks"]["v13_design_and_math_viz"]["ok"])
        self.assertFalse(res_v13["checks"]["v13_reviewer_three_questions"]["ok"])

    def test_v13_check_plan_negative_missing_backup_backbone_and_self_design(self) -> None:
        base = self._v13_compliant_plan_text()
        no_bb = base.replace("备选基座", "第二参考模型")
        p1 = self.root / "no_backup_bb.md"
        p1.write_text(no_bb, encoding="utf-8")
        r1 = gate.check_plan(p1, strict_v13=True)
        self.assertFalse(r1["ok"])
        self.assertIn("backup_backbone_defined", r1["checks"]["v13_design_and_math_viz"]["missing"])

        no_self = (
            base.replace("自研原创", "实验")
            .replace("首选自研创新模块", "首选模块")
            .replace("自己设计", "接入")
            .replace("严禁直接照搬开源仓库拼装", "兼容开源仓库")
            .replace("思想源于调研论文中的空间先验启发", "采用空间先验")
        )
        p2 = self.root / "no_self_design.md"
        p2.write_text(no_self, encoding="utf-8")
        r2 = gate.check_plan(p2, strict_v13=True)
        self.assertFalse(r2["ok"])
        self.assertIn("self_designed_originality", r2["checks"]["v13_design_and_math_viz"]["missing"])

    def test_v13_check_plan_negative_missing_math_plain_and_visualization(self) -> None:
        base = self._v13_compliant_plan_text()
        no_math = (
            base.replace("数学", "原理")
            .replace("公式", "过程")
            .replace("算子", "组件")
            .replace("目标函数", "训练目标")
            .replace("$$h'_t = h_t + \\sigma(W_g [h_t; d_t]) \\odot \\phi(d_t)$$", "门控计算")
        )
        p1 = self.root / "no_math.md"
        p1.write_text(no_math, encoding="utf-8")
        r1 = gate.check_plan(p1, strict_v13=True)
        self.assertFalse(r1["ok"])
        self.assertIn("math_explanation_with_plain_translation", r1["checks"]["v13_design_and_math_viz"]["missing"])

        no_viz = (
            base.replace("可视化", "展示")
            .replace("注意力图", "关注区域")
            .replace("热图", "分布")
            .replace("特征空间 t-SNE", "内部表征")
            .replace("轨迹对比", "路径分析")
        )
        p2 = self.root / "no_viz.md"
        p2.write_text(no_viz, encoding="utf-8")
        r2 = gate.check_plan(p2, strict_v13=True)
        self.assertFalse(r2["ok"])
        self.assertIn("painpoint_visualization_series", r2["checks"]["v13_design_and_math_viz"]["missing"])

    def test_v13_check_plan_negative_missing_survey_retry_and_three_questions(self) -> None:
        base = self._v13_compliant_plan_text()
        no_retry = base.replace(
            "- **未达IEEE TPAMI 顶刊水平的闭环重试**：若一轮完整全量训练跑完后未达IEEE TPAMI 顶刊录用线，立即回到上游调研 MD 文档挑选下一套备选创新模块（必要时切备选基座），重新开启新一轮全量训练与消融。",
            "- 若成绩不够理想则调整学习率。",
        ).replace("来自上游调研文档的备选路线", "轻量备用路线")
        p1 = self.root / "no_retry.md"
        p1.write_text(no_retry, encoding="utf-8")
        r1 = gate.check_plan(p1, strict_v13=True)
        self.assertFalse(r1["ok"])
        self.assertIn("survey_md_backup_retry_loop", r1["checks"]["v13_design_and_math_viz"]["missing"])

        no_q3 = base.replace(
            "  3. 别人为什么想不到或想到了为什么没有做到：前作受限于检测-控制解耦的范式惯性，且直接拼接距离特征会导致梯度震荡没做到稳定收敛，我们用零初始化归一化门控破局。",
            "  3. 后续我们会补充消融验证稳定性。",
        )
        p2 = self.root / "no_q3.md"
        p2.write_text(no_q3, encoding="utf-8")
        r2 = gate.check_plan(p2, strict_v13=True)
        self.assertFalse(r2["ok"])
        self.assertIn("why_others_missed_or_failed", r2["checks"]["v13_reviewer_three_questions"]["missing"])

        no_q2 = base.replace(
            "  2. 比别人好在哪里：端到端可微耦合，优于现有固定阈值与启发式后处理竞品。",
            "  2. 我们按标准指标进行评测对比。",
        )
        p3 = self.root / "no_q2.md"
        p3.write_text(no_q2, encoding="utf-8")
        r3 = gate.check_plan(p3, strict_v13=True)
        self.assertFalse(r3["ok"])
        self.assertIn("why_better_than_others", r3["checks"]["v13_reviewer_three_questions"]["missing"])

    def test_v13_official_template_passes_strict_v13_and_v13_charter(self) -> None:
        tpl = SCRIPTS.parent / "templates" / "experiment-plan-template.md"
        ch_v13 = self.root / "charter_v13.json"
        ch_v13.write_text(json.dumps({"schema_version": "1.3", "experiment_mode": "full_train_first"}), encoding="utf-8")
        res = gate.check_plan(tpl, charter_path=ch_v13)
        self.assertTrue(res["ok"], res["errors"])
        self.assertTrue(res["checks"]["originality_coverage"]["enforced"])
        self.assertTrue(res["checks"]["v13_design_and_math_viz"]["enforced"])
        self.assertTrue(res["checks"]["v13_design_and_math_viz"]["ok"])
        self.assertTrue(res["checks"]["v13_reviewer_three_questions"]["enforced"])
        self.assertTrue(res["checks"]["v13_reviewer_three_questions"]["ok"])

    # ------------------------------------------------------------------
    # v1.4 check-plan --strict-v14 & Fault-Matrix / Authenticity / Dual-Viz Tests
    # ------------------------------------------------------------------
    def _v14_compliant_plan_text(self) -> str:
        return self._v13_compliant_plan_text().replace(
            "## 附录：技术对照表",
            "\n".join([
                "### 真实性第一原则与效率妥协红线",
                "- **真实性第一、效率第二**：效率重要但真实性第一，任何加速缓存或快捷近似都必须记入效率妥协清单，绝不替代完整全量真实痛点验证。",
                "",
                "### 双视角痛点可视化预设计（提前埋钩子）",
                "- **视角 A（数据集如何被模型一步步处理）**：预先设计样本处理流程与特征提纯热图可视化，展示数据经过各部件时的去噪变化。",
                "- **视角 B（数据集表现如何一步步变好）**：预先设计纯基座到完整方案的渐进跃升曲线与样本净救回流转图，并在开工前提前埋好日志钩子。",
                "",
                "### 事前模块故障诊断矩阵与判别力自检",
                "- **故障诊断矩阵**：在开工前逐部件列出模块哪一个部分可能出问题、出问题后实验结果会呈现什么状况，做到按症状精准定位。",
                "- **部件判别力自检**：每个诊断规则配备双探针交叉排除规则，验证能否据此精准判断问题部件并排除其他健康部件干扰。",
                "- **实证定责铁律**：所有模块健康与故障结论必须基于真实实验结果判断，无实测数据不下结论。",
                "",
                "## 附录：技术对照表",
            ]),
        )

    def test_v14_check_plan_strict_v14_passes_complete_plan_via_cli(self) -> None:
        p = self.root / "plan_v14_ok.md"
        p.write_text(self._v14_compliant_plan_text(), encoding="utf-8")
        proc = subprocess.run(
            [
                sys.executable, "-B", str(SCRIPTS / "exp_gate.py"), "check-plan",
                "--plan", str(p), "--strict-v14", "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        res = json.loads(proc.stdout)
        self.assertTrue(res["ok"])
        for ck in (
            "originality_coverage",
            "v13_design_and_math_viz",
            "v13_reviewer_three_questions",
            "v14_module_fault_pre_registration",
            "v14_authenticity_and_dual_viz",
        ):
            self.assertTrue(res["checks"][ck]["enforced"], ck)
            self.assertTrue(res["checks"][ck]["ok"], ck)

    def test_v14_check_plan_auto_enforces_on_v14_charter_and_keeps_v13_advisory(self) -> None:
        p_v13 = self.root / "plan_v13_only.md"
        p_v13.write_text(self._v13_compliant_plan_text(), encoding="utf-8")

        # Under v1.3 charter: v1.4 checks are advisory warnings only (exit 0 / ok=True)
        ch_v13 = self.root / "charter_v13.json"
        ch_v13.write_text(json.dumps({"schema_version": "1.3", "experiment_mode": "full_train_first"}), encoding="utf-8")
        res_v13 = gate.check_plan(p_v13, charter_path=ch_v13)
        self.assertTrue(res_v13["ok"], res_v13["errors"])
        self.assertFalse(res_v13["checks"]["v14_module_fault_pre_registration"]["enforced"])
        self.assertTrue(res_v13["checks"]["v14_module_fault_pre_registration"]["ok"])
        self.assertFalse(res_v13["checks"]["v14_authenticity_and_dual_viz"]["enforced"])
        self.assertTrue(res_v13["checks"]["v14_authenticity_and_dual_viz"]["ok"])
        self.assertTrue(any("v14_module_fault_pre_registration" in w for w in res_v13["warnings"]))

        # Under v1.4 charter: auto-enforces v1.4 + v1.3 + originality -> fails on v1.3-only plan
        ch_v14 = self.root / "charter_v14.json"
        ch_v14.write_text(json.dumps({"schema_version": "1.4", "experiment_mode": "full_train_first"}), encoding="utf-8")
        res_v14 = gate.check_plan(p_v13, charter_path=ch_v14)
        self.assertFalse(res_v14["ok"])
        self.assertTrue(res_v14["checks"]["originality_coverage"]["enforced"])
        self.assertTrue(res_v14["checks"]["v13_design_and_math_viz"]["enforced"])
        self.assertTrue(res_v14["checks"]["v14_module_fault_pre_registration"]["enforced"])
        self.assertFalse(res_v14["checks"]["v14_module_fault_pre_registration"]["ok"])
        self.assertTrue(res_v14["checks"]["v14_authenticity_and_dual_viz"]["enforced"])
        self.assertFalse(res_v14["checks"]["v14_authenticity_and_dual_viz"]["ok"])

    def test_v14_check_plan_negative_missing_fault_matrix_identifiability_and_evidence_first(self) -> None:
        base = self._v14_compliant_plan_text()

        # 1. Missing pre_experiment_fault_symptom_matrix
        no_mat = (
            base.replace("事前模块故障诊断矩阵", "事前排障清单")
            .replace("故障诊断矩阵", "排障清单")
            .replace("模块哪一个部分可能出问题、出问题后实验结果会呈现什么状况，做到按症状精准定位", "提前记录工程细节")
        )
        p1 = self.root / "no_fault_mat.md"
        p1.write_text(no_mat, encoding="utf-8")
        r1 = gate.check_plan(p1, strict_v14=True)
        self.assertFalse(r1["ok"])
        self.assertIn("pre_experiment_fault_symptom_matrix", r1["checks"]["v14_module_fault_pre_registration"]["missing"])

        # 2. Missing component_identifiability_rule
        no_id = (
            base.replace("与判别力自检", "")
            .replace("部件判别力自检", "常规日志核查")
            .replace("双探针交叉排除规则，验证能否据此精准判断问题部件并排除其他健康部件干扰", "记录常规训练曲线")
        )
        p2 = self.root / "no_ident.md"
        p2.write_text(no_id, encoding="utf-8")
        r2 = gate.check_plan(p2, strict_v14=True)
        self.assertFalse(r2["ok"])
        self.assertIn("component_identifiability_rule", r2["checks"]["v14_module_fault_pre_registration"]["missing"])

        # 3. Missing evidence_first_diagnosis_rule
        no_ev = base.replace(
            "所有模块健康与故障结论必须基于真实实验结果判断，无实测数据不下结论。",
            "实验结束后会撰写完整技术复盘报告。",
        )
        p3 = self.root / "no_evfirst.md"
        p3.write_text(no_ev, encoding="utf-8")
        r3 = gate.check_plan(p3, strict_v14=True)
        self.assertFalse(r3["ok"])
        self.assertIn("evidence_first_diagnosis_rule", r3["checks"]["v14_module_fault_pre_registration"]["missing"])

    def test_v14_check_plan_negative_missing_authenticity_and_dual_viz(self) -> None:
        base = self._v14_compliant_plan_text()

        # 1. Missing authenticity_over_efficiency
        no_auth = (
            base.replace("真实性第一原则与效率妥协红线", "工程训练规范")
            .replace("真实性第一、效率第二", "工程规范")
            .replace("效率重要但真实性第一，任何加速缓存或快捷近似都必须记入效率妥协清单，绝不替代完整全量真实痛点验证。", "严格按照训练流程执行。")
        )
        p1 = self.root / "no_auth.md"
        p1.write_text(no_auth, encoding="utf-8")
        r1 = gate.check_plan(p1, strict_v14=True)
        self.assertFalse(r1["ok"])
        self.assertIn("authenticity_over_efficiency", r1["checks"]["v14_authenticity_and_dual_viz"]["missing"])

        # 2. Missing viz_dataset_processing_perspective
        no_proc = base.replace(
            "视角 A（数据集如何被模型一步步处理）**：预先设计样本处理流程与特征提纯热图可视化，展示数据经过各部件时的去噪变化。",
            "视角 A**：展示验证集基础统计图。",
        )
        p2 = self.root / "no_proc_viz.md"
        p2.write_text(no_proc, encoding="utf-8")
        r2 = gate.check_plan(p2, strict_v14=True)
        self.assertFalse(r2["ok"])
        self.assertIn("viz_dataset_processing_perspective", r2["checks"]["v14_authenticity_and_dual_viz"]["missing"])

        # 3. Missing viz_progressive_improvement_perspective
        no_prog = base.replace(
            "双视角痛点可视化预设计（提前埋钩子）",
            "双视角痛点可视化预设计",
        ).replace(
            "视角 B（数据集表现如何一步步变好）**：预先设计纯基座到完整方案的渐进跃升曲线与样本净救回流转图，并在开工前提前埋好日志钩子。",
            "视角 B**：展示最终测试集总分柱状图。",
        )
        p3 = self.root / "no_prog_viz.md"
        p3.write_text(no_prog, encoding="utf-8")
        r3 = gate.check_plan(p3, strict_v14=True)
        self.assertFalse(r3["ok"])
        self.assertIn("viz_progressive_improvement_perspective", r3["checks"]["v14_authenticity_and_dual_viz"]["missing"])

    def test_v14_official_template_passes_strict_v14_and_v14_charter(self) -> None:
        tpl = SCRIPTS.parent / "templates" / "experiment-plan-template.md"
        ch_v14 = self.root / "charter_v14.json"
        ch_v14.write_text(json.dumps({"schema_version": "1.4", "experiment_mode": "full_train_first"}), encoding="utf-8")
        res = gate.check_plan(tpl, charter_path=ch_v14)
        self.assertTrue(res["ok"], res["errors"])
        for ck in (
            "originality_coverage",
            "v13_design_and_math_viz",
            "v13_reviewer_three_questions",
            "v14_module_fault_pre_registration",
            "v14_authenticity_and_dual_viz",
        ):
            self.assertTrue(res["checks"][ck]["enforced"], ck)
            self.assertTrue(res["checks"][ck]["ok"], ck)

        # Also verify explicit --strict-v14 CLI pass on official template
        proc = subprocess.run(
            [
                sys.executable, "-B", str(SCRIPTS / "exp_gate.py"), "check-plan",
                "--plan", str(tpl), "--strict-v14", "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(json.loads(proc.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
