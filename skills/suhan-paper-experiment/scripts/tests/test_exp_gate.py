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


if __name__ == "__main__":
    unittest.main()
