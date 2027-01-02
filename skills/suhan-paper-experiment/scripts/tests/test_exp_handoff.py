#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Comprehensive stdlib unit tests for exp_handoff.py and plot_figures_optional.py."""
from __future__ import annotations

import builtins
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
import exp_handoff as handoff
import plot_figures_optional as plotter


MANIFEST_SHA = "b" * 64


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _make_entry(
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
    split: str = "test",
    seed: int = 42,
    metrics: dict | None = None,
    active_modules: list[str] | None = None,
    latency_p50_ms: float = 24.0,
    full_training: bool | None = None,
) -> dict:
    payload = {
        "schema_version": "1.0",
        "seq": seq,
        "prev_entry_sha256": prev_sha,
        "trial_id": trial_id,
        "parent_trial_id": None,
        "candidate_id": candidate_id,
        "timestamp_utc": "2026-12-30T10:30:00Z",
        "stage": stage,
        "trial_role": trial_role,
        "status": status,
        "git": {
            "sha": "abcdef1234567890abcdef1234567890abcdef12",
            "branch": "exp/ours-final",
            "dirty": dirty,
            "diff_patch_sha256": None,
        },
        "eval_manifest_sha256": MANIFEST_SHA,
        "config_signature": _sha256_text(f"cfg-{trial_id}"),
        "hyperparams": {"lr": 1e-4},
        "hyperparams_hash": _sha256_text("hp"),
        "active_modules": active_modules if active_modules is not None else ["GeoGate", "MemFuse"],
        "split": split,
        "seed": seed,
        "hardware": {
            "backend": "local-cuda",
            "gpu_model": "RTX 4090",
            "num_gpus": 1,
            "peak_vram_gb": 16.5,
            "wall_time_sec": 320.0,
            "gpu_hours": 0.09,
            "params_m": 44.0,
            "flops_g": 19.0,
            "latency_p50_ms": latency_p50_ms,
            "latency_p95_ms": latency_p50_ms * 1.15,
        },
        "metrics": metrics if metrics is not None else {"sr": 65.4, "err": 12.1},
        "painpoint_slice_metrics": {"PP1": {"fixed": 16, "broken": 2, "net_rescue": 14}},
        "compat_signals": {"grad_ratio": 0.9, "nan_inf_events": 0},
        "log_path": log_path,
        "log_sha256": log_sha,
        "notes": "",
    }
    if full_training is not None:
        payload["full_training"] = full_training
    payload["entry_sha256"] = handoff.sha256_bytes(handoff.canonical_json_bytes(payload))
    return payload


class HandoffTestBase(unittest.TestCase):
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

    def _write_charter(self, **overrides) -> None:
        ext_sota = [
            {
                "name": f"Baseline{i}",
                "year": 2020 + (i // 2),
                "venue": "CVPR",
                "bib_key": f"base{i}",
                "source_type": "paper_reported",
                "metrics": {"sr": 50.0 + i * 2.0, "err": 22.0 - i},
            }
            for i in range(6)
        ]
        charter = {
            "schema_version": "1.0",
            "charter_id": "ch-handoff-1",
            "created_at": "2026-12-30T09:00:00Z",
            "project_name": "NavBridge",
            "repo_root": str(self.ws),
            "backbone": {
                "name": "BaseNav",
                "paper_ref": "CVPR 2024",
                "local_commit_sha": "abcdef1234567890",
                "frozen": False,
            },
            "candidate_queue": [
                {
                    "candidate_id": "C01",
                    "rank": 1,
                    "name": "Geometric Gate Fusion",
                    "module_acronym": "GGF",
                    "forbidden_aliases": ["old_gate_v0", "geo_gate_hack"],
                    "source_repo_files": ["src/models/ggf.py"],
                    "integration_hook": "encoder_stage3",
                    "trainable_status": "trainable",
                    "status": "passed",
                }
            ],
            "metrics_spec": {
                "primary": {"name": "sr", "direction": "higher", "decimals": 2, "unit": "%"},
                "secondary": [{"name": "err", "direction": "lower", "decimals": 2, "unit": "m"}],
                "efficiency": ["peak_vram_gb", "latency_p50_ms"],
            },
            "evaluation_protocol": {
                "eval_manifest_sha256": MANIFEST_SHA,
                "datasets": [{"name": "R2R", "splits": ["val", "test"]}],
                "min_seeds_full": 3,
                "seed_list": [42, 1337, 2025],
                "external_sota_baselines": ext_sota,
            },
        }
        charter.update(overrides)
        (self.hub / "experiment_charter.json").write_text(json.dumps(charter, indent=2), encoding="utf-8")

    def _add_trial(self, trial_id: str, **kwargs) -> dict:
        rel_log = f"exp_hub/logs/{trial_id}.log"
        log_text = f"trial={trial_id} ok\n"
        (self.ws / rel_log).write_text(log_text, encoding="utf-8")
        entry = _make_entry(len(self._entries) + 1, self._prev_sha, trial_id, rel_log, _sha256_text(log_text), **kwargs)
        self._entries.append(entry)
        self._prev_sha = entry["entry_sha256"]
        lines = [json.dumps(e, ensure_ascii=False, allow_nan=False) for e in self._entries]
        (self.hub / "experiment_ledger.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return entry

    def _seed_verified_trials_and_pass(self) -> None:
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", seed=42, metrics={"sr": 58.0, "err": 16.0}, active_modules=[], latency_p50_ms=21.0)
        self._add_trial("T-0002", candidate_id="C01", stage="S5_ablation_stress", trial_role="ablation", seed=42, metrics={"sr": 61.8, "err": 14.2}, active_modules=["GeoGate"], latency_p50_ms=22.5)
        self._add_trial("T-0003", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", seed=42, metrics={"sr": 65.2, "err": 12.4}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=24.0)
        self._add_trial("T-0004", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", seed=1337, metrics={"sr": 65.6, "err": 12.0}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=24.1)
        self._add_trial("T-0005", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", seed=2025, metrics={"sr": 65.4, "err": 12.2}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=23.9)
        verdict = {
            "schema_version": "1.0",
            "version": "v1.0001",
            "round": 1,
            "candidate_id": "C01",
            "decision": "PASS",
            "verified_decision": "PASS",
            "aggregate_score": 88.5,
            "hard_vetoes": [],
            "hard_vetoes_triggered": [],
        }
        (self.hub / "review_verdict_v1.0001.json").write_text(json.dumps(verdict, indent=2), encoding="utf-8")


class ExpHandoffTests(HandoffTestBase):
    def test_export_happy_path_and_audit_pass(self) -> None:
        self._seed_verified_trials_and_pass()
        res = handoff.export_handoff(self.hub, venue="cvpr", method_name="NavBridge")
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["handoff_version"], "v1.0001")
        # Sole active review_verdict_v1.0001.json MUST NOT be evicted on export
        self.assertTrue((self.hub / "review_verdict_v1.0001.json").is_file())

        hdir = self.hub / "writing_handoff"
        for fname in (
            "experiment_handoff.json",
            "module_registry.json",
            "table_blueprints.json",
            "figure_blueprints.json",
            "cvpr_fig_fact_sheet.md",
            "EXPERIMENT-AUDIT.md",
        ):
            self.assertTrue((hdir / fname).is_file(), f"missing {fname}")
        self.assertTrue((hdir / "tables" / "tab_main_overall.tex").is_file())
        self.assertTrue((hdir / "tables" / "tab_ablation.tex").is_file())
        self.assertTrue((hdir / "csv" / "ablation_main.csv").is_file())
        self.assertTrue((hdir / "csv" / "pareto_efficiency.csv").is_file())

        audit_res = handoff.audit_handoff(self.hub)
        self.assertTrue(audit_res["ok"], audit_res["errors"])

    def test_export_blocks_without_pass_verdict(self) -> None:
        self._seed_verified_trials_and_pass()
        vpath = self.hub / "review_verdict_v1.0001.json"
        vpath.write_text(json.dumps({"candidate_id": "C01", "decision": "TUNE_HYPERPARAMS", "hard_vetoes": []}), encoding="utf-8")
        res = handoff.export_handoff(self.hub, venue="iclr")
        self.assertFalse(res["ok"])
        self.assertEqual(res["error_code"], "VERDICT_NOT_PASS")
        self.assertFalse((self.hub / "writing_handoff").exists())

        vpath.unlink()
        res2 = handoff.export_handoff(self.hub, venue="iclr")
        self.assertFalse(res2["ok"])
        self.assertEqual(res2["error_code"], "MISSING_PASS_VERDICT")

    def test_export_blocks_tampered_ledger_and_dirty_s4(self) -> None:
        self._seed_verified_trials_and_pass()
        # Corrupt ledger entry metric after hashing
        lpath = self.hub / "experiment_ledger.jsonl"
        txt = lpath.read_text(encoding="utf-8").replace("65.4", "99.9")
        lpath.write_text(txt, encoding="utf-8")
        res = handoff.export_handoff(self.hub, venue="neurips")
        self.assertFalse(res["ok"])
        self.assertEqual(res["error_code"], "LEDGER_VERIFICATION_FAILED")

    def test_export_blocks_fabricated_numbers_and_unverified_promotion(self) -> None:
        self._seed_verified_trials_and_pass()
        bad_tb = self.hub / "bad_tb.json"
        bad_tb.write_text(json.dumps({
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:abl",
                "kind": "ablation",
                "protocol_blocks": [{
                    "protocol_id": "p",
                    "columns": [{"key": "method", "label": "Variant", "role": "method"}, {"key": "sr", "label": "SR", "role": "metric"}],
                    "rows": [
                        # Fabricated value diverging from T-0001 (58.0 -> 77.7)
                        {"method": "Backbone", "cells": {"sr": {"value": 77.7, "trial_ids": ["T-0001"], "evidence_state": "measured"}}},
                        # Promoting unrun code with numeric value
                        {"method": "Unrun", "cells": {"sr": {"value": 66.0, "trial_ids": [], "evidence_state": "code_only_unrun"}}},
                        # Unknown trial_id
                        {"method": "Ghost", "cells": {"sr": {"value": 65.4, "trial_ids": ["T-9999"], "evidence_state": "measured"}}},
                    ],
                }],
            }],
        }), encoding="utf-8")
        res = handoff.export_handoff(self.hub, venue="cvpr", table_blueprints_path=bad_tb)
        self.assertFalse(res["ok"])
        self.assertEqual(res["error_code"], "HANDOFF_VALIDATION_FAILED")
        joined = "\n".join(res["errors"])
        self.assertIn("diverges from verified ledger mean", joined)
        self.assertIn("unverified promotion blocked", joined)
        self.assertIn("unknown trial_id 'T-9999'", joined)

    def test_render_tables_booktabs_decimals_ties_and_directions(self) -> None:
        payload = {
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:ranks",
                "kind": "ablation",
                "caption": "Metric ranking and tie check.",
                "protocol_blocks": [{
                    "protocol_id": "p1",
                    "columns": [
                        {"key": "method", "label": "Method", "role": "method"},
                        {"key": "sr", "label": "SR", "role": "metric", "direction": "higher", "decimals": 2},
                        {"key": "err", "label": "Err", "role": "metric", "direction": "lower", "decimals": 3},
                    ],
                    "rows": [
                        {"method": "Alpha", "cells": {"sr": {"value": 60.0}, "err": {"value": 1.25}}},
                        {"method": "Beta", "cells": {"sr": {"value": 65.5}, "err": {"value": 0.9}}},
                        {"method": "Gamma", "cells": {"sr": {"value": 65.5}, "err": {"value": 1.1}}},
                        {"method": "Ours", "is_ours": True, "cells": {"sr": {"value": 64.125}, "err": {"value": 0.9}}},
                    ],
                }],
            }],
        }
        out_dir = self.ws / "rendered"
        res = handoff.render_tables(payload, venue="cvpr", out_dir=out_dir)
        self.assertTrue(res["ok"], res["errors"])
        tex = (out_dir / "tab_ranks.tex").read_text(encoding="utf-8")
        # Pure booktabs, \footnotesize, 0 |, 0 \resizebox
        self.assertIn(r"\toprule", tex)
        self.assertIn(r"\bottomrule", tex)
        self.assertIn(r"\footnotesize", tex)
        self.assertNotIn(r"\resizebox", tex)
        self.assertNotIn("|", tex.split(r"\begin{tabular}")[1].split("\n")[0])
        # Tied rank-1 for SR (higher): both 65.50 bold; rank-2: 64.13 underlined (ROUND_HALF_UP)
        self.assertEqual(tex.count(r"\textbf{65.50}"), 2)
        self.assertIn(r"\underline{64.13}", tex)
        # Tied rank-1 for Err (lower): both 0.900 bold; rank-2: 1.100 underlined
        self.assertEqual(tex.count(r"\textbf{0.900}"), 2)
        self.assertIn(r"\underline{1.100}", tex)

    def test_render_tables_venue_caption_above_vs_below(self) -> None:
        payload = {
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:cap",
                "kind": "ablation",
                "caption": "Venue caption check.",
                "protocol_blocks": [{
                    "protocol_id": "p",
                    "columns": [{"key": "method", "label": "Method", "role": "method"}, {"key": "sr", "label": "SR", "role": "metric", "direction": "higher", "decimals": 1}],
                    "rows": [{"method": "Base", "cells": {"sr": {"value": 50.0}}}, {"method": "Ours", "is_ours": True, "cells": {"sr": {"value": 60.0}}}],
                }],
            }],
        }
        cvpr_dir = self.ws / "cvpr_t"
        acl_dir = self.ws / "acl_t"
        handoff.render_tables(payload, venue="cvpr", out_dir=cvpr_dir)
        handoff.render_tables(payload, venue="acl", out_dir=acl_dir)
        cvpr_tex = (cvpr_dir / "tab_cap.tex").read_text(encoding="utf-8")
        acl_tex = (acl_dir / "tab_cap.tex").read_text(encoding="utf-8")
        self.assertLess(cvpr_tex.index(r"\caption{"), cvpr_tex.index(r"\begin{tabular}"))
        self.assertGreater(acl_tex.index(r"\caption{"), acl_tex.index(r"\end{tabular}"))

    def test_render_tables_dual_panel_and_inline_efficiency(self) -> None:
        payload = {
            "schema_version": "1.0",
            "tables": [
                {
                    "table_id": "tab:dual",
                    "kind": "ablation",
                    "caption": "Dual panel ablation.",
                    "panels": [
                        {
                            "panel_id": "(a) Protocol A",
                            "columns": [{"key": "method", "label": "Var", "role": "method"}, {"key": "sr", "label": "SR", "role": "metric", "direction": "higher", "decimals": 1}],
                            "rows": [{"method": "Base", "cells": {"sr": {"value": 50.0}}}, {"method": "Full", "is_ours": True, "cells": {"sr": {"value": 60.0}}}],
                        },
                        {
                            "panel_id": "(b) Protocol B",
                            "columns": [{"key": "method", "label": "Var", "role": "method"}, {"key": "sr", "label": "SR", "role": "metric", "direction": "higher", "decimals": 1}],
                            "rows": [{"method": "Base", "cells": {"sr": {"value": 40.0}}}, {"method": "Full", "is_ours": True, "cells": {"sr": {"value": 49.0}}}],
                        },
                    ],
                },
                {
                    "table_id": "tab:eff",
                    "kind": "efficiency",
                    "inline_in_prose": True,
                    "prose_summary": "16.5 GiB VRAM and 24.0 ms latency on RTX 4090.",
                    "protocol_blocks": [{"protocol_id": "p", "columns": [], "rows": [{"method": "Base"}, {"method": "Ours"}]}],
                },
            ],
        }
        out_dir = self.ws / "dual_out"
        res = handoff.render_tables(payload, venue="ieee", out_dir=out_dir)
        self.assertTrue(res["ok"], res["errors"])
        self.assertEqual(len(res["rendered_files"]), 1)
        self.assertEqual(len(res["inline_prose_notes"]), 1)
        tex = (out_dir / "tab_dual.tex").read_text(encoding="utf-8")
        self.assertIn(r"\begin{table*}[t]", tex)
        self.assertIn(r"\begin{minipage}", tex)
        self.assertIn("(a) Protocol A", tex)
        self.assertIn("(b) Protocol B", tex)

    def test_cvpr_fig_fact_sheet_phase0_and_tnr_glyph_sanitization(self) -> None:
        self._write_charter(
            candidate_queue=[{
                "candidate_id": "C01",
                "rank": 1,
                "name": "Gate ⊕ Norm ∈ ℝ^d ∇ ⌊x⌋ ✓ ∅ ⊥ ⊙",
                "module_acronym": "GNF",
                "forbidden_aliases": ["legacy_gate"],
                "source_repo_files": ["src/gnf.py"],
                "integration_hook": "stage2",
                "trainable_status": "trainable",
                "status": "passed",
            }]
        )
        self._seed_verified_trials_and_pass()
        res = handoff.export_handoff(self.hub, venue="cvpr", method_name="NavBridge")
        self.assertTrue(res["ok"], res)
        fs_text = (self.hub / "writing_handoff" / "cvpr_fig_fact_sheet.md").read_text(encoding="utf-8")
        for sec in handoff.REQUIRED_FACT_SHEET_SECTIONS:
            self.assertIn(sec, fs_text)
        self.assertIn("figure_symbol_registry", fs_text)
        for bad_glyph in handoff.MACOS_TNR_MISSING_GLYPHS:
            self.assertNotIn(bad_glyph, fs_text, f"glyph '{bad_glyph}' leaked into fact sheet")

    def test_audit_catches_forbidden_alias_tex_hygiene_and_tnr_glyph(self) -> None:
        self._seed_verified_trials_and_pass()
        self.assertTrue(handoff.export_handoff(self.hub, venue="cvpr", method_name="NavBridge")["ok"])

        # Inject forbidden alias, ?, \resizebox, and snake_case into rendered .tex
        tex_path = self.hub / "writing_handoff" / "tables" / "tab_ablation.tex"
        tex_path.write_text(
            tex_path.read_text(encoding="utf-8") + "\n% Note\nold_gate_v0 w_future ? \\resizebox{\\textwidth}{!}{x}\n",
            encoding="utf-8",
        )
        # Inject forbidden macOS TNR glyph into fact sheet
        fs_path = self.hub / "writing_handoff" / "cvpr_fig_fact_sheet.md"
        fs_path.write_text(fs_path.read_text(encoding="utf-8") + "\nBad glyph: ∈\n", encoding="utf-8")

        aud = handoff.audit_handoff(self.hub)
        self.assertFalse(aud["ok"])
        joined = "\n".join(aud["errors"])
        self.assertIn("forbidden module alias 'old_gate_v0'", joined)
        self.assertIn("question mark", joined)
        self.assertIn(r"\resizebox", joined)
        self.assertIn("snake_case", joined)
        self.assertIn("macOS TNR missing glyph '∈'", joined)

    def test_versioning_and_lossless_tmp_archive_with_sha256sums(self) -> None:
        self._seed_verified_trials_and_pass()
        # 1st export starts at v1.0001 and keeps sole review_verdict_v1.0001.json intact!
        r1 = handoff.export_handoff(self.hub, venue="cvpr", method_name="NavBridge")
        self.assertTrue(r1["ok"], r1)
        self.assertEqual(r1["handoff_version"], "v1.0001")
        self.assertTrue((self.hub / "review_verdict_v1.0001.json").is_file())

        # 2nd export --bump minor succeeds WITHOUT recreating verdict and archives v1.0001 writing_handoff
        r2 = handoff.export_handoff(self.hub, venue="cvpr", method_name="NavBridge", bump="minor")
        self.assertTrue(r2["ok"], r2)
        self.assertEqual(r2["handoff_version"], "v1.0002")
        self.assertTrue((self.hub / "review_verdict_v1.0001.json").is_file())
        batch = Path(r2["archive"]["batch_dir"])
        self.assertTrue(batch.is_dir())
        sha_file = batch / "SHA256SUMS.txt"
        self.assertTrue(sha_file.is_file())
        for line in sha_file.read_text(encoding="utf-8").splitlines():
            digest, rel = line.split("  ", 1)
            self.assertEqual(handoff.sha256_file(batch / rel), digest)

        # Adding a newer review_verdict_v1.0002.json archives ONLY older review_verdict_v1.0001.json on major bump -> v2.0000
        (self.hub / "review_verdict_v1.0002.json").write_text(
            json.dumps({"candidate_id": "C01", "decision": "PASS", "hard_vetoes": [], "round": 2}),
            encoding="utf-8",
        )
        r3 = handoff.export_handoff(self.hub, venue="cvpr", method_name="NavBridge", bump="major")
        self.assertTrue(r3["ok"], r3)
        self.assertEqual(r3["handoff_version"], "v2.0000")
        self.assertFalse((self.hub / "review_verdict_v1.0001.json").exists())
        self.assertTrue((self.hub / "review_verdict_v1.0002.json").is_file())
        versions_doc = json.loads((self.hub / "versions.json").read_text(encoding="utf-8"))
        self.assertEqual(versions_doc["latest"], "v2.0000")
        self.assertEqual(versions_doc["versions"], ["v1.0001", "v1.0002", "v2.0000"])

    def test_render_tables_schema_format_panels_and_list_cells(self) -> None:
        payload = {
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:schema_fmt",
                "table_kind": "ablation",
                "caption": "Schema-format list cells table.",
                "caption_position": "above",
                "inline_in_prose": False,
                "panels": [{
                    "panel_id": "(a)",
                    "panel_title": "Ablation",
                    "protocol_id": "default",
                    "columns": [
                        {"header": "Variant", "metric_name": None, "direction": "none", "decimals": None, "unit": ""},
                        {"header": "SR", "metric_name": "sr", "direction": "higher", "decimals": 2, "unit": "%"},
                        {"header": "Err", "metric_name": "err", "direction": "lower", "decimals": 2, "unit": "m"},
                    ],
                    "rows": [
                        {"label": "Backbone", "year": None, "venue": None, "bib_key": None, "source_type": "local_verified", "is_ours": False, "is_intermediate_submodule": False, "trial_ids": ["T-0001"], "cells": ["Backbone", 58.0, 16.0]},
                        {"label": "+ GeoGate", "year": None, "venue": None, "bib_key": None, "source_type": "local_verified", "is_ours": False, "is_intermediate_submodule": True, "trial_ids": ["T-0002"], "cells": ["+ GeoGate", 61.8, 14.2]},
                        {"label": "NavBridge (Full)", "year": None, "venue": None, "bib_key": None, "source_type": "local_verified", "is_ours": True, "is_intermediate_submodule": False, "trial_ids": ["T-0003"], "cells": ["NavBridge (Full)", 65.4, 12.2]},
                    ],
                }],
            }],
        }
        out_dir = self.ws / "schema_tex"
        res = handoff.render_tables(payload, venue="cvpr", out_dir=out_dir)
        self.assertTrue(res["ok"], res["errors"])
        tex = (out_dir / "tab_schema_fmt.tex").read_text(encoding="utf-8")
        self.assertIn(r"\textbf{65.40}", tex)
        self.assertIn(r"\underline{61.80}", tex)
        self.assertIn(r"\textbf{12.20}", tex)
        self.assertIn(r"\underline{14.20}", tex)
        self.assertNotIn(r"\begin{minipage}", tex)

    def test_export_experiment_handoff_strict_schema_parity(self) -> None:
        self._seed_verified_trials_and_pass()
        res = handoff.export_handoff(self.hub, venue="cvpr", method_name="NavBridge")
        self.assertTrue(res["ok"], res)
        schema_path = SCRIPTS.parent / "templates" / "writing-handoff.schema.json"
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
        eh = json.loads((self.hub / "writing_handoff" / "experiment_handoff.json").read_text(encoding="utf-8"))
        # Exact root key parity with writing-handoff.schema.json (additionalProperties: false)
        self.assertEqual(set(eh.keys()), set(schema["required"]))
        # Strict evidence_inventory keys (additionalProperties: false)
        allowed_ev_keys = set(schema["$defs"]["evidence_item"]["properties"].keys())
        req_ev_keys = set(schema["$defs"]["evidence_item"]["required"])
        for item in eh["evidence_inventory"]:
            self.assertTrue(req_ev_keys.issubset(item.keys()), item.keys())
            self.assertTrue(set(item.keys()).issubset(allowed_ev_keys), set(item.keys()) - allowed_ev_keys)
        # Strict cvpr_fig_fact_sheet structure
        fs = eh["cvpr_fig_fact_sheet"]
        self.assertEqual(set(fs.keys()), set(schema["$defs"]["cvpr_fig_fact_sheet"]["required"]))
        self.assertTrue(fs["figures"] and fs["figure_symbol_registry"])
        # Strict figure_blueprints structure (pareto_scatter + font_spec)
        fb_types = {f["chart_type"] for f in eh["figure_blueprints"]}
        self.assertIn("pareto_scatter", fb_types)
        for fb in eh["figure_blueprints"]:
            self.assertTrue(set(schema["$defs"]["figure_blueprint"]["required"]).issubset(fb.keys()), fb.keys())
            self.assertEqual(fb["font_spec"]["pdf_fonttype"], 42)
            self.assertTrue(fb["font_spec"]["zero_cm_fonts"])
        # Strict table_blueprints structure
        for tb in eh["table_blueprints"]:
            self.assertTrue(set(schema["$defs"]["table_blueprint"]["required"]).issubset(tb.keys()), tb.keys())

    def test_archive_subcommand_preserves_keep_version(self) -> None:
        (self.hub / "review_verdict_v1.0001.json").write_text('{"v":1}\n', encoding="utf-8")
        (self.hub / "review_verdict_v1.0002.json").write_text('{"v":2}\n', encoding="utf-8")
        res = handoff.archive_superseded(self.hub, keep_version="v1.0002")
        self.assertTrue(res["ok"])
        self.assertFalse((self.hub / "review_verdict_v1.0001.json").exists())
        self.assertTrue((self.hub / "review_verdict_v1.0002.json").is_file())
        self.assertEqual(len(res["archived_files"]), 1)
        self.assertTrue(Path(res["archived_files"][0]["to"]).is_file())

    def test_cli_subprocess_export_audit_and_bad_input_exit_2(self) -> None:
        self._seed_verified_trials_and_pass()
        p_exp = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_handoff.py"), "export", "--hub", str(self.hub), "--venue", "emnlp", "--method-name", "NavBridge", "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(p_exp.returncode, 0, p_exp.stdout + p_exp.stderr)
        self.assertTrue(json.loads(p_exp.stdout)["ok"])

        p_aud = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_handoff.py"), "audit", "--hub", str(self.hub), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(p_aud.returncode, 0, p_aud.stdout + p_aud.stderr)
        self.assertTrue(json.loads(p_aud.stdout)["ok"])

        p_bad = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_handoff.py"), "archive", "--hub", str(self.hub), "--keep-version", "badver", "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(p_bad.returncode, 2)

    def test_v11_export_and_audit_with_s2_full_ablation_backbones_and_top_venue_readiness(self) -> None:
        self._write_charter(
            experiment_mode="full_train_first",
            backbones=[
                {"backbone_id": "BB-1", "role": "primary", "name": "BaseNav", "paper_ref": "CVPR 2024", "full_train_est_hours": 10.0},
                {"backbone_id": "BB-2", "role": "cross_backbone", "name": "LightNav-4B", "paper_ref": "ICLR 2026", "full_train_est_hours": 4.5},
            ],
        )
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", full_training=True, seed=42, metrics={"sr": 58.0, "err": 16.0}, active_modules=[], latency_p50_ms=21.0)
        self._add_trial("T-0002", candidate_id="C01", stage="S2_full_ablation", trial_role="ablation", full_training=True, seed=42, metrics={"sr": 61.8, "err": 14.2}, active_modules=["GeoGate"], latency_p50_ms=22.5)
        self._add_trial("T-0003", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", full_training=True, seed=42, metrics={"sr": 65.2, "err": 12.4}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=24.0)
        self._add_trial("T-0004", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", full_training=True, seed=1337, metrics={"sr": 65.6, "err": 12.0}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=24.1)
        self._add_trial("T-0005", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", full_training=True, seed=2025, metrics={"sr": 65.4, "err": 12.2}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=23.9)
        verdict = {
            "schema_version": "1.1",
            "review_phase": "post_experiment",
            "version": "v1.0001",
            "round": 1,
            "candidate_id": "C01",
            "decision": "PASS",
            "verified_decision": "PASS",
            "aggregate_score": 89.0,
            "hard_vetoes": [],
            "hard_vetoes_triggered": [],
            "top_venue_readiness": {
                "ready_for_top_venue": True,
                "target_venue": "cvpr",
                "accept_bar_assessment": "Meets CVPR accept bar across both backbones.",
                "remaining_gaps": [],
            },
        }
        (self.hub / "review_verdict_v1.0001.json").write_text(json.dumps(verdict, indent=2), encoding="utf-8")

        res = handoff.export_handoff(self.hub, venue="cvpr", method_name="NavBridge")
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["backbones_count"], 2)
        self.assertTrue(res["top_venue_ready"])

        # Strict root parity with writing-handoff.schema.json preserved!
        schema = json.loads((SCRIPTS.parent / "templates" / "writing-handoff.schema.json").read_text(encoding="utf-8"))
        eh = json.loads((self.hub / "writing_handoff" / "experiment_handoff.json").read_text(encoding="utf-8"))
        self.assertEqual(set(eh.keys()), set(schema["required"]))

        audit_md = (self.hub / "writing_handoff" / "EXPERIMENT-AUDIT.md").read_text(encoding="utf-8")
        self.assertIn("Confirmed Backbones", audit_md)
        self.assertIn("LightNav-4B", audit_md)
        self.assertIn("S2_full_ablation", audit_md)
        self.assertIn("Full Training", audit_md)
        self.assertIn("ready_for_top_venue=True", audit_md)

        fs_md = (self.hub / "writing_handoff" / "cvpr_fig_fact_sheet.md").read_text(encoding="utf-8")
        self.assertIn("LightNav-4B", fs_md)

        aud = handoff.audit_handoff(self.hub)
        self.assertTrue(aud["ok"], aud["errors"])

    def test_v11_export_blocks_pre_experiment_verdict_and_unready_top_venue(self) -> None:
        self._seed_verified_trials_and_pass()
        vpath = self.hub / "review_verdict_v1.0001.json"

        # Pre-experiment verdict cannot unlock writing handoff
        vpath.write_text(json.dumps({
            "schema_version": "1.1",
            "review_phase": "pre_experiment",
            "candidate_id": "C01",
            "decision": "APPROVE_LAUNCH",
        }), encoding="utf-8")
        r_pre = handoff.export_handoff(self.hub, venue="cvpr")
        self.assertFalse(r_pre["ok"])
        self.assertEqual(r_pre["error_code"], "VERDICT_NOT_PASS")

        # Post-experiment verdict with ready_for_top_venue=False must also be blocked
        vpath.write_text(json.dumps({
            "schema_version": "1.1",
            "review_phase": "post_experiment",
            "candidate_id": "C01",
            "decision": "PASS",
            "verified_decision": "PASS",
            "hard_vetoes": [],
            "top_venue_readiness": {
                "ready_for_top_venue": False,
                "target_venue": "cvpr",
                "accept_bar_assessment": "Weak gains",
                "remaining_gaps": ["Need second backbone"],
            },
        }), encoding="utf-8")
        r_tv = handoff.export_handoff(self.hub, venue="cvpr")
        self.assertFalse(r_tv["ok"])
        self.assertEqual(r_tv["error_code"], "VERDICT_NOT_PASS")

    def test_v11_export_auto_skips_pre_experiment_verdict_when_post_pass_exists(self) -> None:
        self._seed_verified_trials_and_pass()
        # Newer version file that is only pre_experiment should not shadow post_experiment PASS
        (self.hub / "review_verdict_v1.0002.json").write_text(json.dumps({
            "schema_version": "1.1",
            "review_phase": "pre_experiment",
            "candidate_id": "C01",
            "decision": "APPROVE_LAUNCH",
        }), encoding="utf-8")
        res = handoff.export_handoff(self.hub, venue="cvpr", method_name="NavBridge")
        self.assertTrue(res["ok"], res)

    def test_v11_verify_and_export_reject_non_full_training_in_full_train_first(self) -> None:
        self._write_charter(experiment_mode="full_train_first")
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", full_training=True, active_modules=[])
        self._add_trial("T-0002", candidate_id="C01", stage="S2_full_ablation", trial_role="ablation", full_training=False, active_modules=["GeoGate"])
        (self.hub / "review_verdict_v1.0001.json").write_text(json.dumps({"candidate_id": "C01", "decision": "PASS", "hard_vetoes": []}), encoding="utf-8")
        res = handoff.export_handoff(self.hub, venue="cvpr")
        self.assertFalse(res["ok"])
        self.assertEqual(res["error_code"], "LEDGER_VERIFICATION_FAILED")
        self.assertTrue(any("FULL_TRAINING_REQUIRED" in e for e in res["errors"]))

    def test_v11_audit_blocks_tampered_verdict_top_venue_not_ready(self) -> None:
        self._seed_verified_trials_and_pass()
        self.assertTrue(handoff.export_handoff(self.hub, venue="cvpr", method_name="NavBridge")["ok"])
        (self.hub / "review_verdict_v1.0001.json").write_text(json.dumps({
            "schema_version": "1.1",
            "review_phase": "post_experiment",
            "candidate_id": "C01",
            "decision": "PASS",
            "top_venue_readiness": {"ready_for_top_venue": False, "target_venue": "cvpr", "accept_bar_assessment": "Not ready", "remaining_gaps": ["Gap"]},
        }), encoding="utf-8")
        aud = handoff.audit_handoff(self.hub)
        self.assertFalse(aud["ok"])
        self.assertTrue(any("ready_for_top_venue=false" in e for e in aud["errors"]))

    # ------------------------------------------------------------------
    # v1.3 Top-Journal Venues, Painpoint Viz Propagation & 3-Questions Audit
    # ------------------------------------------------------------------
    def _seed_v13_hub_and_pass(self) -> None:
        self._write_charter(
            schema_version="1.3",
            experiment_mode="full_train_first",
            backbones=[
                {"backbone_id": "BB-1", "role": "primary", "name": "BaseNav", "paper_ref": "CVPR 2024", "full_train_est_hours": 10.0},
                {"backbone_id": "BB-2", "role": "backup", "name": "BackupNav-4B", "paper_ref": "TPAMI 2025", "full_train_est_hours": 5.0, "fallback_trigger": "Switch if primary saturates"},
            ],
            painpoint_targets=[
                {
                    "painpoint_id": "PP-1",
                    "description": "Long-horizon drift",
                    "painpoint_visualization_plan": [
                        {
                            "viz_id": "VIZ-PP1-ATTN",
                            "viz_type": "attention_heatmap",
                            "title": "Stop-Zone Attention Heatmap Comparison",
                            "what_it_shows": "Before vs after attention weights around stopping boundary",
                            "solves_painpoint_proof": "Proves focused attention peak replaces diffuse drift",
                            "required_data_logs": ["val_attn.pt"],
                        },
                        {
                            "viz_id": "VIZ-SHARED-TRAJ",
                            "viz_type": "trajectory_comparison",
                            "title": "Duplicate Viz Should Deduplicate",
                            "what_it_shows": "Duplicate entry",
                            "solves_painpoint_proof": "Deduplicated by viz_id",
                        },
                    ],
                }
            ],
            painpoint_visualization_plan=[
                {
                    "viz_id": "VIZ-SHARED-TRAJ",
                    "painpoint_id": "PP-1",
                    "viz_type": "trajectory_comparison",
                    "title": "Rescued Trajectory Overlay",
                    "what_it_shows": "Overlay of rescued trajectories vs pure backbone overshoot",
                    "solves_painpoint_proof": "Shows trajectories halting cleanly inside goal radius",
                }
            ],
            candidate_queue=[
                {
                    "candidate_id": "C01",
                    "rank": 1,
                    "name": "Geometric Gate Fusion",
                    "module_acronym": "GGF",
                    "forbidden_aliases": ["old_gate_v0"],
                    "source_repo_files": ["src/models/ggf.py"],
                    "integration_hook": "encoder_stage3",
                    "trainable_status": "trainable",
                    "status": "passed",
                    "design_origin": "self_designed_from_survey_idea",
                    "inspiration_from_survey": "Inspired by spatial priors in Survey2025",
                    "self_designed_architecture": "Action-conditioned residual distance gate",
                    "math_formulation": "h'_t = h_t + sigmoid(W_g[h_t; d_t]) * phi(d_t)",
                }
            ],
        )
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", full_training=True, seed=42, metrics={"sr": 58.0, "err": 16.0}, active_modules=[], latency_p50_ms=21.0)
        self._add_trial("T-0002", candidate_id="C01", stage="S2_full_ablation", trial_role="ablation", full_training=True, seed=42, metrics={"sr": 61.8, "err": 14.2}, active_modules=["GeoGate"], latency_p50_ms=22.5)
        self._add_trial("T-0003", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", full_training=True, seed=42, metrics={"sr": 65.2, "err": 12.4}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=24.0)
        self._add_trial("T-0004", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", full_training=True, seed=1337, metrics={"sr": 65.6, "err": 12.0}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=24.1)
        self._add_trial("T-0005", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", full_training=True, seed=2025, metrics={"sr": 65.4, "err": 12.2}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=23.9)
        verdict = {
            "schema_version": "1.3",
            "review_phase": "post_experiment",
            "version": "v1.0001",
            "round": 1,
            "candidate_id": "C01",
            "decision": "PASS",
            "verified_decision": "PASS",
            "aggregate_score": 90.5,
            "hard_vetoes": [],
            "hard_vetoes_triggered": [],
            "why_effective_and_solves_painpoints": [
                {
                    "painpoint_id": "PP-1",
                    "module_name": "Geometric Gate Fusion",
                    "mechanism_why_effective": "Calibrates long-horizon latent drift via gated residual updates",
                    "math_justification": "h'_t = h_t + sigmoid(W_g[h_t; d_t]) * phi(d_t) bounds drift variance",
                    "why_better_than_prior": "End-to-end differentiable vs heuristic fixed stop thresholds",
                    "why_others_missed_or_failed": "Prior works decoupled perception from stop policy causing gradient instability",
                }
            ],
            "top_venue_readiness": {
                "ready_for_top_venue": True,
                "target_venue": "tpami",
                "venue_type": "top_journal",
                "accept_bar_assessment": "Meets IEEE TPAMI bar with full ablations and visualizations.",
                "remaining_gaps": [],
            },
        }
        (self.hub / "review_verdict_v1.0001.json").write_text(json.dumps(verdict, indent=2), encoding="utf-8")

    def test_v13_render_tables_top_journals_caption_above_vs_acl_below(self) -> None:
        payload = {
            "schema_version": "1.0",
            "tables": [{
                "table_id": "tab:journal",
                "kind": "ablation",
                "caption": "Top journal caption placement check.",
                "protocol_blocks": [{
                    "protocol_id": "p",
                    "columns": [
                        {"key": "method", "label": "Method", "role": "method"},
                        {"key": "sr", "label": "SR", "role": "metric", "direction": "higher", "decimals": 2},
                    ],
                    "rows": [
                        {"method": "Base", "cells": {"sr": {"value": 55.0}}},
                        {"method": "Ours", "is_ours": True, "cells": {"sr": {"value": 64.5}}},
                    ],
                }],
            }],
        }
        for venue in ("tpami", "ijcv", "jmlr", "tro", "ral", "tip", "tnnls", "tmm", "top_journal", "acmmm"):
            out_dir = self.ws / f"t_{venue}"
            res = handoff.render_tables(payload, venue=venue, out_dir=out_dir)
            self.assertTrue(res["ok"], f"{venue}: {res['errors']}")
            self.assertEqual(res["caption_position"], "above", venue)
            tex = (out_dir / "tab_journal.tex").read_text(encoding="utf-8")
            self.assertLess(tex.index(r"\caption{"), tex.index(r"\begin{tabular}"), venue)

        acl_dir = self.ws / "t_emnlp"
        res_acl = handoff.render_tables(payload, venue="emnlp", out_dir=acl_dir)
        self.assertEqual(res_acl["caption_position"], "below")

    def test_v13_export_top_journal_tpami_propagates_painpoint_viz_and_three_questions(self) -> None:
        self._seed_v13_hub_and_pass()
        res = handoff.export_handoff(self.hub, venue="tpami", method_name="NavBridge")
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["venue"], "tpami")
        self.assertEqual(res["backbones_count"], 2)

        hdir = self.hub / "writing_handoff"
        # Root schema parity on experiment_handoff.json preserved!
        schema = json.loads((SCRIPTS.parent / "templates" / "writing-handoff.schema.json").read_text(encoding="utf-8"))
        eh = json.loads((hdir / "experiment_handoff.json").read_text(encoding="utf-8"))
        self.assertEqual(set(eh.keys()), set(schema["required"]))

        # Caption ABOVE in rendered TPAMI table
        main_tex = (hdir / "tables" / "tab_main_overall.tex").read_text(encoding="utf-8")
        self.assertLess(main_tex.index(r"\caption{"), main_tex.index(r"\begin{tabular}"))

        # figure_blueprints.json carries deduplicated painpoint_mechanism_visualizations[]
        fb = json.loads((hdir / "figure_blueprints.json").read_text(encoding="utf-8"))
        self.assertIn("painpoint_mechanism_visualizations", fb)
        viz_list = fb["painpoint_mechanism_visualizations"]
        self.assertEqual([v["viz_id"] for v in viz_list], ["VIZ-SHARED-TRAJ", "VIZ-PP1-ATTN"])
        self.assertEqual(viz_list[1]["painpoint_id"], "PP-1")
        self.assertEqual(viz_list[1]["viz_gap_category"], "feature_or_attention_viz")
        self.assertEqual(viz_list[1]["font_spec"]["pdf_fonttype"], 42)
        self.assertIn("focused attention peak", viz_list[1]["solves_painpoint_proof"])

        # EXPERIMENT-AUDIT.md documents viz series, originality/math, backup trigger, and 3 core questions
        audit_md = (hdir / "EXPERIMENT-AUDIT.md").read_text(encoding="utf-8")
        for expected in (
            "venue_type=`top_journal`",
            "BackupNav-4B",
            "Switch if primary saturates",
            "Painpoint Visualization Series & Reviewer's 3 Core Questions (v1.3)",
            "Self-Designed Originality & Math Mapping",
            "VIZ-PP1-ATTN",
            "VIZ-SHARED-TRAJ",
            "Reviewer's 3 Core Questions Audit",
            "End-to-end differentiable vs heuristic fixed stop thresholds",
            "Prior works decoupled perception from stop policy",
        ):
            self.assertIn(expected, audit_md)

        aud = handoff.audit_handoff(self.hub)
        self.assertTrue(aud["ok"], aud["errors"])

    def test_v13_export_preserves_explicit_figures_and_merges_painpoint_viz(self) -> None:
        self._seed_v13_hub_and_pass()
        exp_figs = self.hub / "curated_figs.json"
        exp_figs.write_text(json.dumps({
            "schema_version": "1.0",
            "figures": [
                {
                    "figure_id": "fig:custom",
                    "viz_gap_category": "scaling_or_convergence",
                    "chart_type": "line",
                    "caption": "Custom convergence curve.",
                    "csv_path": "csv/verified_trials.csv",
                    "x_axis": "Step",
                    "y_axis": "SR",
                    "trial_ids": ["T-0003"],
                    "font_spec": {"family": "Times New Roman", "pdf_fonttype": 42, "zero_cm_fonts": True},
                }
            ],
        }), encoding="utf-8")
        res = handoff.export_handoff(self.hub, venue="ijcv", method_name="NavBridge", figure_blueprints_path=exp_figs)
        self.assertTrue(res["ok"], res)
        fb = json.loads((self.hub / "writing_handoff" / "figure_blueprints.json").read_text(encoding="utf-8"))
        self.assertEqual(fb["figures"][0]["figure_id"], "fig:custom")
        self.assertEqual(len(fb["painpoint_mechanism_visualizations"]), 2)

    def test_v13_verify_ledger_accepts_v13_and_rejects_unknown_schema_version(self) -> None:
        self._seed_v13_hub_and_pass()
        ver_ok = handoff.verify_ledger(self.hub)
        self.assertTrue(ver_ok["ok"], ver_ok["errors"])

        self._write_charter(schema_version="9.9")
        ver_bad = handoff.verify_ledger(self.hub)
        self.assertFalse(ver_bad["ok"])
        self.assertTrue(any("unsupported schema_version" in e for e in ver_bad["errors"]))

    def test_v13_cli_subprocess_export_tpami_and_render_tables_top_journal(self) -> None:
        self._seed_v13_hub_and_pass()
        p_exp = subprocess.run(
            [
                sys.executable, "-B", str(SCRIPTS / "exp_handoff.py"),
                "export", "--hub", str(self.hub), "--venue", "tpami", "--method-name", "NavBridge", "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(p_exp.returncode, 0, p_exp.stdout + p_exp.stderr)
        out_exp = json.loads(p_exp.stdout)
        self.assertTrue(out_exp["ok"])
        self.assertEqual(out_exp["venue"], "tpami")

        p_rt = subprocess.run(
            [
                sys.executable, "-B", str(SCRIPTS / "exp_handoff.py"),
                "render-tables",
                "--tables", str(self.hub / "writing_handoff" / "table_blueprints.json"),
                "--venue", "jmlr",
                "--out-dir", str(self.ws / "jmlr_tables"),
                "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(p_rt.returncode, 0, p_rt.stdout + p_rt.stderr)
        out_rt = json.loads(p_rt.stdout)
        self.assertTrue(out_rt["ok"])
        self.assertEqual(out_rt["caption_position"], "above")

    # ------------------------------------------------------------------
    # v1.4 Dual-Perspective Viz Hooks, Authenticity & Module Diagnosis Audit
    # ------------------------------------------------------------------
    def _seed_v14_hub_and_pass(self, *, with_compromises: bool = True) -> None:
        self._write_charter(
            schema_version="1.4",
            experiment_mode="full_train_first",
            authenticity_vs_efficiency_policy={
                "authenticity_overrides_efficiency": True,
                "efficiency_compromises": (
                    [
                        {
                            "compromise_id": "EC-01",
                            "shortcut_taken": "Pre-extracted feature cache during early smoke debug",
                            "authenticity_risk": "Spatial pooling blurs small distant landmarks",
                            "full_fidelity_resolution": "Replaced with end-to-end full training in S2/S4",
                        }
                    ]
                    if with_compromises
                    else []
                ),
            },
            module_diagnostic_matrix=[
                {
                    "rule_id": "DIAG-01",
                    "component_name": "CandidateProposer",
                    "potential_failure_mode": "Oracle candidate ceiling drops",
                    "diagnostic_probes_and_controls": ["oracle_ceiling", "backbone_cosine"],
                    "expected_result_symptom": "Oracle ceiling < 40%",
                    "identifiability_rule": "Isolates proposer from encoder",
                    "targeted_fix_action": "Increase candidate resolution",
                }
            ],
            painpoint_targets=[
                {
                    "painpoint_id": "PP-1",
                    "description": "Long-horizon drift",
                    "painpoint_visualization_plan": [
                        {
                            "viz_id": "VIZ-PP1-PROC",
                            "viz_type": "attention_heatmap",
                            "viz_perspective": "dataset_processing",
                            "title": "Sample Feature Purification Flow",
                            "what_it_shows": "Raw sample step-by-step feature denoising across encoder and gate",
                            "solves_painpoint_proof": "Proves noisy background cues are suppressed before stopping decision",
                            "required_data_logs": ["val_attn.pt"],
                            "required_logging_hooks": ["hook_encoder_out", "hook_gate_mask"],
                        }
                    ],
                }
            ],
            painpoint_visualization_plan=[
                {
                    "viz_id": "VIZ-PP1-PROG",
                    "painpoint_id": "PP-1",
                    "viz_type": "trajectory_comparison",
                    "viz_perspective": "progressive_improvement",
                    "title": "Progressive Net-Rescue Transition Across Ablations",
                    "what_it_shows": "Step-by-step gain from pure backbone to +GeoGate to full Ours",
                    "solves_painpoint_proof": "Shows monotone net rescue with zero regression on easy episodes",
                    "required_logging_hooks": ["hook_episode_outcome_table"],
                }
            ],
            candidate_queue=[
                {
                    "candidate_id": "C01",
                    "rank": 1,
                    "name": "Geometric Gate Fusion",
                    "module_acronym": "GGF",
                    "forbidden_aliases": ["old_gate_v0"],
                    "source_repo_files": ["src/models/ggf.py"],
                    "integration_hook": "encoder_stage3",
                    "trainable_status": "trainable",
                    "status": "passed",
                    "design_origin": "self_designed_from_survey_idea",
                    "math_formulation": "h'_t = h_t + sigmoid(W_g[h_t; d_t]) * phi(d_t)",
                }
            ],
        )
        self._add_trial("T-0001", candidate_id="baseline", stage="S0_baseline", trial_role="baseline", full_training=True, seed=42, metrics={"sr": 58.0, "err": 16.0}, active_modules=[], latency_p50_ms=21.0)
        self._add_trial("T-0002", candidate_id="C01", stage="S2_full_ablation", trial_role="ablation", full_training=True, seed=42, metrics={"sr": 61.8, "err": 14.2}, active_modules=["GeoGate"], latency_p50_ms=22.5)
        self._add_trial("T-0003", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", full_training=True, seed=42, metrics={"sr": 65.2, "err": 12.4}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=24.0)
        self._add_trial("T-0004", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", full_training=True, seed=1337, metrics={"sr": 65.6, "err": 12.0}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=24.1)
        self._add_trial("T-0005", candidate_id="C01", stage="S4_full_multiseed", trial_role="candidate", full_training=True, seed=2025, metrics={"sr": 65.4, "err": 12.2}, active_modules=["GeoGate", "MemFuse"], latency_p50_ms=23.9)
        verdict = {
            "schema_version": "1.4",
            "review_phase": "post_experiment",
            "version": "v1.0001",
            "round": 1,
            "candidate_id": "C01",
            "decision": "PASS",
            "verified_decision": "PASS",
            "aggregate_score": 91.0,
            "hard_vetoes": [],
            "hard_vetoes_triggered": [],
            "why_effective_and_solves_painpoints": [
                {
                    "painpoint_id": "PP-1",
                    "module_name": "Geometric Gate Fusion",
                    "mechanism_why_effective": "Calibrates long-horizon latent drift via gated residual updates",
                    "math_justification": "h'_t = h_t + sigmoid(W_g[h_t; d_t]) * phi(d_t)",
                    "why_better_than_prior": "End-to-end differentiable coupling",
                    "why_others_missed_or_failed": "Prior works decoupled stop control from perception",
                }
            ],
            "module_fault_diagnosis": [
                {
                    "component_name": "CandidateProposer",
                    "health_status": "HEALTHY",
                    "evidence_trial_ids": ["T-0001", "T-0003"],
                    "matched_rule_id": "DIAG-01",
                    "observed_symptom": "Oracle ceiling 89.1% confirmed healthy across seeds.",
                    "plain_root_cause": "Proposer covers target regions reliably.",
                    "ruled_out_healthy_components": ["CandidateProposer"],
                    "targeted_fix": "No repair required.",
                },
                {
                    "component_name": "StopHead",
                    "health_status": "PARTIAL_FAULT",
                    "evidence_trial_ids": ["T-0002"],
                    "unexpected_clue": True,
                    "observed_symptom": "Simple distance prior matched early stop head before full tuning.",
                    "plain_root_cause": "Early logit calibration lagged behind gate signal.",
                    "targeted_fix": "Added temperature scaling verified in T-0003..T-0005.",
                },
            ],
            "top_venue_readiness": {
                "ready_for_top_venue": True,
                "target_venue": "cvpr",
                "venue_type": "top_conference",
                "accept_bar_assessment": "Exceeds CVPR bar with full evidence-backed diagnostics.",
                "remaining_gaps": [],
            },
        }
        (self.hub / "review_verdict_v1.0001.json").write_text(json.dumps(verdict, indent=2), encoding="utf-8")

    def test_v14_export_propagates_viz_perspective_hooks_and_renders_audit_sections(self) -> None:
        self._seed_v14_hub_and_pass(with_compromises=True)
        res = handoff.export_handoff(self.hub, venue="cvpr", method_name="NavBridge")
        self.assertTrue(res["ok"], res)

        hdir = self.hub / "writing_handoff"
        # Exact root schema parity on experiment_handoff.json preserved!
        schema = json.loads((SCRIPTS.parent / "templates" / "writing-handoff.schema.json").read_text(encoding="utf-8"))
        eh = json.loads((hdir / "experiment_handoff.json").read_text(encoding="utf-8"))
        self.assertEqual(set(eh.keys()), set(schema["required"]))

        # figure_blueprints.json carries viz_perspective + required_logging_hooks
        fb = json.loads((hdir / "figure_blueprints.json").read_text(encoding="utf-8"))
        viz_by_id = {v["viz_id"]: v for v in fb["painpoint_mechanism_visualizations"]}
        self.assertEqual(viz_by_id["VIZ-PP1-PROC"]["viz_perspective"], "dataset_processing")
        self.assertEqual(viz_by_id["VIZ-PP1-PROC"]["required_logging_hooks"], ["hook_encoder_out", "hook_gate_mask"])
        self.assertEqual(viz_by_id["VIZ-PP1-PROG"]["viz_perspective"], "progressive_improvement")
        self.assertEqual(viz_by_id["VIZ-PP1-PROG"]["required_logging_hooks"], ["hook_episode_outcome_table"])

        # EXPERIMENT-AUDIT.md renders Authenticity vs. Efficiency Policy and Module Fault Diagnosis Summary
        audit_md = (hdir / "EXPERIMENT-AUDIT.md").read_text(encoding="utf-8")
        for expected in (
            "## 6. Authenticity vs. Efficiency Policy",
            "Authenticity Overrides Efficiency",
            "Pre-Registered Module Diagnostic Rules",
            "EC-01",
            "Spatial pooling blurs small distant landmarks",
            "## 7. Evidence-Based Module Fault Diagnosis Summary",
            "CandidateProposer",
            "`HEALTHY`",
            "T-0001, T-0003",
            "`DIAG-01`",
            "Ruled out healthy: CandidateProposer",
            "StopHead",
            "`PARTIAL_FAULT`",
            "`unexpected_clue`",
        ):
            self.assertIn(expected, audit_md)

        aud = handoff.audit_handoff(self.hub)
        self.assertTrue(aud["ok"], aud["errors"])

    def test_v14_export_without_compromises_renders_clean_authenticity_section(self) -> None:
        self._seed_v14_hub_and_pass(with_compromises=False)
        res = handoff.export_handoff(self.hub, venue="tpami", method_name="NavBridge")
        self.assertTrue(res["ok"], res)
        audit_md = (self.hub / "writing_handoff" / "EXPERIMENT-AUDIT.md").read_text(encoding="utf-8")
        self.assertIn("## 6. Authenticity vs. Efficiency Policy", audit_md)
        self.assertIn("Efficiency Compromises Logged**: None", audit_md)

    def test_v14_verify_ledger_accepts_v14_schema_version(self) -> None:
        self._seed_v14_hub_and_pass()
        ver = handoff.verify_ledger(self.hub)
        self.assertTrue(ver["ok"], ver["errors"])

    def test_v14_cli_subprocess_export_and_audit(self) -> None:
        self._seed_v14_hub_and_pass()
        p_exp = subprocess.run(
            [
                sys.executable, "-B", str(SCRIPTS / "exp_handoff.py"),
                "export", "--hub", str(self.hub), "--venue", "cvpr", "--method-name", "NavBridge", "--json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(p_exp.returncode, 0, p_exp.stdout + p_exp.stderr)
        self.assertTrue(json.loads(p_exp.stdout)["ok"])

        p_aud = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_handoff.py"), "audit", "--hub", str(self.hub), "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(p_aud.returncode, 0, p_aud.stdout + p_aud.stderr)
        self.assertTrue(json.loads(p_aud.stdout)["ok"])


class OptionalPlotterTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_graceful_skip_when_matplotlib_missing(self) -> None:
        bp = self.root / "figure_blueprints.json"
        bp.write_text(json.dumps({"schema_version": "1.0", "figures": []}), encoding="utf-8")
        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name == "matplotlib" or name.startswith("matplotlib."):
                raise ImportError("simulated missing matplotlib")
            return real_import(name, *args, **kwargs)

        with mock.patch("builtins.__import__", side_effect=fake_import):
            res = plotter.render_figures(bp, self.root / "out")
        self.assertTrue(res["ok"])
        self.assertTrue(res["skipped"])
        self.assertIn("matplotlib", res["reason"])

    def test_compute_pareto_frontier_non_dominated_only(self) -> None:
        pts = [
            (10.0, 60.0, "A"),
            (20.0, 58.0, "DominatedByA"),
            (20.0, 66.0, "B"),
            (25.0, 66.0, "DominatedByB"),
            (30.0, 70.0, "C"),
        ]
        frontier = plotter.compute_pareto_frontier(pts, x_direction="lower", y_direction="higher")
        self.assertEqual([p[2] for p in frontier], ["A", "B", "C"])

    def test_tnr_stix_font_policy_enforced(self) -> None:
        class DummyMpl:
            rcParams: dict = {}

        plotter._configure_tnr_stix_rcparams(DummyMpl)
        self.assertEqual(DummyMpl.rcParams["pdf.fonttype"], 42)
        self.assertEqual(DummyMpl.rcParams["ps.fonttype"], 42)
        self.assertEqual(DummyMpl.rcParams["font.family"], "serif")
        self.assertIn("Times New Roman", DummyMpl.rcParams["font.serif"])
        self.assertEqual(DummyMpl.rcParams["mathtext.fontset"], "stix")

    def test_render_all_chart_types_if_matplotlib_installed_else_skip(self) -> None:
        (self.root / "bar.csv").write_text("variant,sr\nBackbone,58.0\nFull,65.4\n", encoding="utf-8")
        (self.root / "line.csv").write_text("step,sr,std,group\n10,52.0,0.4,Ours\n20,64.0,0.3,Ours\n", encoding="utf-8")
        (self.root / "pareto.csv").write_text("lat,sr,name\n15,60,Base\n20,66,Ours\n25,62,Slow\n", encoding="utf-8")
        (self.root / "heat.csv").write_text("r,c,v\nA,X,61.0\nA,Y,64.0\nB,X,62.0\nB,Y,65.5\n", encoding="utf-8")
        bp = self.root / "figure_blueprints.json"
        bp.write_text(json.dumps({
            "schema_version": "1.0",
            "figures": [
                {"figure_id": "fig:bar", "chart_type": "bar", "csv_path": "bar.csv", "x_col": "variant", "y_col": "sr"},
                {"figure_id": "fig:line", "chart_type": "line", "csv_path": "line.csv", "x_col": "step", "y_col": "sr", "std_col": "std", "group_col": "group"},
                {"figure_id": "fig:pareto", "chart_type": "pareto_scatter", "csv_path": "pareto.csv", "x_col": "lat", "y_col": "sr", "label_col": "name"},
                {"figure_id": "fig:heat", "chart_type": "heatmap", "csv_path": "heat.csv", "row_col": "r", "col_col": "c", "val_col": "v"},
            ],
        }), encoding="utf-8")
        out_dir = self.root / "charts"
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "plot_figures_optional.py"), "render", "--blueprints", str(bp), "--out-dir", str(out_dir), "--formats", "pdf,png", "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        res = json.loads(proc.stdout)
        self.assertTrue(res["ok"])
        if not res["skipped"]:
            self.assertEqual(len(res["rendered"]), 4)
            for name in ("fig_bar.pdf", "fig_line.pdf", "fig_pareto.pdf", "fig_heat.pdf"):
                self.assertTrue((out_dir / name).is_file())

    def test_optional_plotter_bad_formats_returns_exit_2(self) -> None:
        bp = self.root / "bp.json"
        bp.write_text(json.dumps({"schema_version": "1.0", "figures": []}), encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "plot_figures_optional.py"), "render", "--blueprints", str(bp), "--out-dir", str(self.root / "o"), "--formats", "exe", "--json"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
