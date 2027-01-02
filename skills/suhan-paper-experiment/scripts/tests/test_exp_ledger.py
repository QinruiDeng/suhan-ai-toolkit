#!/usr/bin/env python3
"""Unit tests for scripts/exp_ledger.py (pure Python stdlib)."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import exp_ledger as ledger


EVAL_HASH = "a" * 64
GIT_SHA = "1" * 40


def make_charter(repo_root: Path, **overrides) -> dict:
    base = {
        "schema_version": "1.0",
        "charter_id": "CH-001",
        "created_at": "2026-12-30T16:00:00Z",
        "project_name": "demo-vln",
        "repo_root": str(repo_root),
        "upstream_research": {
            "survey_version": "v1.0001",
            "papers_json_path": "papers_v1.0001.json",
            "bib_path": "references_v1.0001.bib",
        },
        "backbone": {
            "name": "NavBackbone",
            "paper_ref": "CVPR2025",
            "local_commit_sha": GIT_SHA,
        },
        "painpoint_targets": [
            {
                "painpoint_id": "PP-1",
                "description": "Long-horizon drift",
                "metric_name": "sr",
                "target_min_gain": 0.03,
            }
        ],
        "candidate_queue": [
            {"candidate_id": "C01", "rank": 1, "name": "GeoGate", "status": "queued"},
            {"candidate_id": "C02", "rank": 2, "name": "MemBridge", "status": "queued"},
        ],
        "metrics_spec": {
            "primary": {
                "name": "sr",
                "direction": "higher",
                "decimals": 2,
                "min_meaningful_delta": 0.02,
                "unit": "%",
            },
            "secondary": [],
            "efficiency": ["peak_vram_gb", "wall_time_sec"],
        },
        "evaluation_protocol": {
            "eval_manifest_sha256": EVAL_HASH,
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
            "max_total_trials": 10,
            "max_candidates_to_try": 2,
            "max_tune_trials_per_candidate": 4,
            "max_compat_cycles_per_candidate": 2,
            "max_redesigns_per_candidate": 2,
            "max_review_rounds_per_candidate": 3,
            "max_global_review_rounds": 4,
            "max_gpu_hours": 8.0,
            "max_wall_hours": 6.0,
            "max_consecutive_failures": 2,
            "sanity_max_steps": 10,
            "vram_safety_margin_gb": 3.0,
            "require_human_approval_before_test_unlock": False,
            "stop_rules": {"pass_requires_review_verdict": "PASS"},
        },
    }
    base.update(overrides)
    return base


def make_entry(log_path: str, **overrides) -> dict:
    entry = {
        "trial_id": "T-0001",
        "parent_trial_id": None,
        "candidate_id": "C01",
        "stage": "S0_baseline",
        "trial_role": "baseline",
        "status": "ok",
        "git": {
            "sha": GIT_SHA,
            "branch": "exp/stage0-baseline",
            "dirty": False,
            "diff_patch_sha256": None,
        },
        "eval_manifest_sha256": EVAL_HASH,
        "hyperparams": {"lr": 1e-4, "batch_size": 16},
        "active_modules": [],
        "split": "val",
        "seed": 42,
        "hardware": {
            "backend": "local-cuda",
            "gpu_model": "RTX 4090",
            "num_gpus": 1,
            "peak_vram_gb": 14.2,
            "wall_time_sec": 360.0,
            "gpu_hours": 0.1,
            "params_m": 42.5,
            "flops_g": 12.1,
            "latency_p50_ms": 18.0,
            "latency_p95_ms": 24.5,
        },
        "metrics": {"sr": 61.5, "spl": 54.2},
        "painpoint_slice_metrics": {"PP-1": {"sr": 42.0, "n": 100}},
        "compat_signals": {"grad_ratio": 0.85},
        "log_path": log_path,
        "notes": "Stage 0 baseline reproduction",
    }
    entry.update(overrides)
    return entry


class ExpLedgerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = Path(tmp.name)
        self.hub = self.ws / "exp_hub"

    def run_cli(self, *cli_args: str) -> tuple[int, dict]:
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_ledger.py"), *cli_args, "--json"],
            capture_output=True,
            text=True,
        )
        data = json.loads(proc.stdout)
        return proc.returncode, data

    def init_hub(self, **charter_overrides) -> None:
        charter = make_charter(self.ws, **charter_overrides)
        cpath = self.ws / "charter_in.json"
        cpath.write_text(json.dumps(charter), encoding="utf-8")
        rc, out = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc, 0, out)
        self.assertTrue(out["ok"])

    def write_log(self, name: str, content: str = "step=1 loss=0.5\n") -> str:
        p = self.hub / "logs" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
        return f"{self.hub.name}/logs/{name}"

    def record_entry(self, entry: dict, *extra_flags: str) -> tuple[int, dict]:
        ep = self.ws / f"entry_{entry.get('trial_id', 'x')}.json"
        ep.write_text(json.dumps(entry), encoding="utf-8")
        return self.run_cli("record", "--hub", str(self.hub), "--entry", str(ep), *extra_flags)

    def test_init_charter_happy_path(self):
        self.init_hub()
        self.assertTrue((self.hub / "experiment_charter.json").is_file())
        self.assertTrue((self.hub / "goal_state.json").is_file())
        self.assertTrue((self.hub / "experiment_ledger.jsonl").is_file())
        state = json.loads((self.hub / "goal_state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["status"], "INIT")
        self.assertEqual(state["stage"], "S0_baseline")
        self.assertEqual(state["active_candidate_id"], "C01")

    def test_init_charter_rejects_invalid_schema_and_test_tuning(self):
        bad = make_charter(self.ws)
        bad["evaluation_protocol"]["test_set_tuning_forbidden"] = False
        cpath = self.ws / "bad.json"
        cpath.write_text(json.dumps(bad), encoding="utf-8")
        rc, out = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc, 2)
        self.assertFalse(out["ok"])
        self.assertIn("test_set_tuning_forbidden", out["error"])

        missing = make_charter(self.ws)
        del missing["metrics_spec"]
        cpath.write_text(json.dumps(missing), encoding="utf-8")
        rc, out = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc, 2)
        self.assertIn("metrics_spec", out["error"])

    def test_hash_manifest_deterministic_and_sensitive(self):
        f1 = self.ws / "eval.py"
        f2 = self.ws / "split.json"
        f1.write_text("print('eval')\n", encoding="utf-8")
        f2.write_text('{"ids":[1,2]}\n', encoding="utf-8")
        rc1, d1 = self.run_cli("hash-manifest", "--paths", f"{f2},{f1}", "--base-dir", str(self.ws))
        rc2, d2 = self.run_cli("hash-manifest", "--paths", f"{f1},{f2}", "--base-dir", str(self.ws))
        self.assertEqual((rc1, rc2), (0, 0))
        self.assertEqual(d1["eval_manifest_sha256"], d2["eval_manifest_sha256"])
        self.assertEqual(len(d1["eval_manifest_sha256"]), 64)

        f1.write_text("print('eval_mod')\n", encoding="utf-8")
        rc3, d3 = self.run_cli("hash-manifest", "--paths", f"{f1},{f2}", "--base-dir", str(self.ws))
        self.assertEqual(rc3, 0)
        self.assertNotEqual(d1["eval_manifest_sha256"], d3["eval_manifest_sha256"])

    def test_record_and_verify_hash_chain(self):
        self.init_hub()
        l1 = self.write_log("T-0001.log", "baseline ok\n")
        l2 = self.write_log("T-0002.log", "sanity ok\n")
        rc1, r1 = self.record_entry(make_entry(l1, trial_id="T-0001"))
        self.assertEqual(rc1, 0, r1)
        self.assertEqual(r1["seq"], 1)
        self.assertEqual(r1["prev_entry_sha256"], ledger.GENESIS_HASH)

        rc2, r2 = self.record_entry(
            make_entry(
                l2,
                trial_id="T-0002",
                parent_trial_id="T-0001",
                stage="S1_sanity",
                trial_role="candidate",
                active_modules=["GeoGate"],
            )
        )
        self.assertEqual(rc2, 0, r2)
        self.assertEqual(r2["seq"], 2)
        self.assertEqual(r2["prev_entry_sha256"], r1["entry_sha256"])

        vrc, vout = self.run_cli("verify", "--hub", str(self.hub))
        self.assertEqual(vrc, 0, vout)
        self.assertTrue(vout["ok"])
        self.assertEqual(vout["entries_checked"], 2)
        self.assertEqual(vout["head_sha256"], r2["entry_sha256"])

    def test_verify_detects_tampered_metric_and_modified_log(self):
        self.init_hub()
        l1 = self.write_log("T-0001.log", "sr=61.5\n")
        rc, _ = self.record_entry(make_entry(l1, trial_id="T-0001"))
        self.assertEqual(rc, 0)

        # Tamper with metric directly in JSONL.
        lp = self.hub / "experiment_ledger.jsonl"
        orig = lp.read_text(encoding="utf-8")
        tampered = orig.replace("61.5", "79.9")
        lp.write_text(tampered, encoding="utf-8")
        vrc, vout = self.run_cli("verify", "--hub", str(self.hub))
        self.assertEqual(vrc, 1)
        self.assertFalse(vout["ok"])
        self.assertTrue(any("entry_sha256 mismatch" in v["message"] for v in vout["violations"]))

        # Restore ledger, then tamper with raw log file.
        lp.write_text(orig, encoding="utf-8")
        (self.hub / "logs" / "T-0001.log").write_text("sr=99.9 fabricated\n", encoding="utf-8")
        vrc2, vout2 = self.run_cli("verify", "--hub", str(self.hub))
        self.assertEqual(vrc2, 1)
        self.assertTrue(any("log_sha256 mismatch" in v["message"] for v in vout2["violations"]))

    def test_verify_detects_deleted_middle_line(self):
        self.init_hub()
        for idx in (1, 2, 3):
            lp = self.write_log(f"T-000{idx}.log", f"run {idx}\n")
            rc, _ = self.record_entry(
                make_entry(lp, trial_id=f"T-000{idx}", seed=40 + idx, parent_trial_id=f"T-000{idx-1}" if idx > 1 else None)
            )
            self.assertEqual(rc, 0)

        ledger_file = self.hub / "experiment_ledger.jsonl"
        lines = ledger_file.read_text(encoding="utf-8").splitlines()
        ledger_file.write_text("\n".join([lines[0], lines[2]]) + "\n", encoding="utf-8")
        vrc, vout = self.run_cli("verify", "--hub", str(self.hub))
        self.assertEqual(vrc, 1)
        self.assertGreaterEqual(vout["violation_count"], 2)

    def test_dirty_git_allowed_on_sanity_but_forbidden_on_s4_s5(self):
        self.init_hub()
        l1 = self.write_log("s1.log")
        dirty_git = {"sha": GIT_SHA, "branch": "exp/c01", "dirty": True, "diff_patch_sha256": None}
        rc_s1, out_s1 = self.record_entry(
            make_entry(l1, trial_id="T-S1", stage="S1_sanity", trial_role="candidate", git=dirty_git)
        )
        self.assertEqual(rc_s1, 0, out_s1)

        for st in ("S4_full_multiseed", "S5_ablation_stress"):
            lx = self.write_log(f"{st}.log")
            rc, out = self.record_entry(
                make_entry(lx, trial_id=f"T-{st}", stage=st, trial_role="candidate", git=dirty_git)
            )
            self.assertEqual(rc, 1, out)
            self.assertIn("git.dirty=true is FORBIDDEN", out["error"])

    def test_eval_manifest_mismatch_and_missing_log_blocked(self):
        self.init_hub()
        l1 = self.write_log("t1.log")
        rc, out = self.record_entry(make_entry(l1, eval_manifest_sha256="b" * 64))
        self.assertEqual(rc, 1)
        self.assertIn("eval_manifest_sha256 mismatch", out["error"])

        rc2, out2 = self.record_entry(make_entry("exp_hub/logs/does_not_exist.log"))
        self.assertEqual(rc2, 1)
        self.assertIn("does not exist", out2["error"])

    def test_duplicate_config_signature_blocked_unless_allowed(self):
        self.init_hub()
        l1 = self.write_log("d1.log")
        l2 = self.write_log("d2.log")
        rc1, _ = self.record_entry(make_entry(l1, trial_id="T-D1"))
        self.assertEqual(rc1, 0)
        rc2, out2 = self.record_entry(make_entry(l2, trial_id="T-D2"))
        self.assertEqual(rc2, 1)
        self.assertIn("Duplicate config_signature", out2["error"])
        rc3, out3 = self.record_entry(make_entry(l2, trial_id="T-D2"), "--allow-duplicate")
        self.assertEqual(rc3, 0, out3)

    def test_nan_metric_rejected_with_exit_2(self):
        self.init_hub()
        l1 = self.write_log("nan.log")
        ep = self.ws / "nan_entry.json"
        raw = json.dumps(make_entry(l1, trial_id="T-NAN")).replace("61.5", "NaN")
        ep.write_text(raw, encoding="utf-8")
        rc, out = self.run_cli("record", "--hub", str(self.hub), "--entry", str(ep))
        self.assertEqual(rc, 2)
        self.assertIn("Non-finite", out["error"])

    def test_live_check_git_matches_real_temp_repo(self):
        subprocess.run(["git", "init", "-q"], cwd=str(self.ws), check=True)
        subprocess.run(["git", "config", "user.email", "t@example.com"], cwd=str(self.ws), check=True)
        subprocess.run(["git", "config", "user.name", "Tester"], cwd=str(self.ws), check=True)
        (self.ws / "model.py").write_text("x = 1\n", encoding="utf-8")
        subprocess.run(["git", "add", "model.py"], cwd=str(self.ws), check=True)
        subprocess.run(["git", "commit", "-q", "-m", "init"], cwd=str(self.ws), check=True)
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(self.ws), text=True).strip()
        branch = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=str(self.ws), text=True).strip()

        self.init_hub()
        l1 = self.write_log("g1.log")
        # Untracked exp_hub/ makes porcelain non-empty -> dirty=True
        rc_fail, _ = self.record_entry(
            make_entry(l1, trial_id="T-G1", git={"sha": head, "branch": branch, "dirty": False, "diff_patch_sha256": None}),
            "--check-git",
        )
        self.assertEqual(rc_fail, 1)
        rc_ok, _ = self.record_entry(
            make_entry(l1, trial_id="T-G1", git={"sha": head, "branch": branch, "dirty": True, "diff_patch_sha256": None}),
            "--check-git",
        )
        self.assertEqual(rc_ok, 0)

    def test_budget_exhaustion_and_consecutive_failure_escalation(self):
        self.init_hub()
        # 2 consecutive failures -> ESCALATED_TO_USER (limit=2)
        for i in (1, 2):
            lp = self.write_log(f"f{i}.log")
            rc, out = self.record_entry(
                make_entry(lp, trial_id=f"T-F{i}", status="oom", seed=i, stage="S1_sanity", trial_role="candidate")
            )
            self.assertEqual(rc, 0, out)
        self.assertEqual(out["goal_status"], "ESCALATED_TO_USER")

        # Separate hub testing GPU-hour budget safe stop.
        self.hub = self.ws / "exp_hub_budget"
        self.init_hub()
        lp = self.write_log("big.log")
        hw = make_entry(lp)["hardware"]
        hw["gpu_hours"] = 8.5
        rc, out = self.record_entry(make_entry(lp, trial_id="T-BIG", hardware=hw))
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["goal_status"], "BUDGET_EXHAUSTED_SAFE_STOP")

        src, sout = self.run_cli("state", "--hub", str(self.hub), "--write-checkpoint")
        self.assertEqual(src, 0)
        self.assertFalse(sout["can_continue"])
        cp = Path(sout["checkpoint_path"])
        self.assertTrue(cp.is_file())
        self.assertLess(len(cp.read_text(encoding="utf-8").splitlines()), 150)

    def test_test_split_ceiling_and_human_unlock_pause(self):
        charter = make_charter(self.ws)
        charter["goal_budget"]["require_human_approval_before_test_unlock"] = True
        self.init_hub(goal_budget=charter["goal_budget"])

        # Moving to S4 triggers PAUSED_FOR_TEST_UNLOCK
        rc, sout = self.run_cli("state", "--hub", str(self.hub), "--update", '{"stage":"S4_full_multiseed","status":"RUNNING"}')
        self.assertEqual(rc, 0)
        self.assertEqual(sout["status"], "PAUSED_FOR_TEST_UNLOCK")

        # Attempting test record before unlock is blocked.
        l1 = self.write_log("test1.log")
        rc_b, out_b = self.record_entry(make_entry(l1, trial_id="T-TEST1", stage="S4_full_multiseed", split="test"))
        self.assertEqual(rc_b, 1)
        self.assertIn("PAUSED_FOR_TEST_UNLOCK", out_b["error"])

        # Explicit human unlock resumes RUNNING, and max_test_evals=2 is enforced.
        rc_u, sout_u = self.run_cli("state", "--hub", str(self.hub), "--update", '{"test_unlocked":true}')
        self.assertEqual(rc_u, 0)
        self.assertEqual(sout_u["status"], "RUNNING")

        for idx in (1, 2):
            lx = self.write_log(f"test_{idx}.log")
            rc_t, _ = self.record_entry(
                make_entry(lx, trial_id=f"T-TEST-{idx}", stage="S4_full_multiseed", split="test", seed=idx)
            )
            self.assertEqual(rc_t, 0)

        l3 = self.write_log("test_3.log")
        rc_over, out_over = self.record_entry(
            make_entry(l3, trial_id="T-TEST-3", stage="S4_full_multiseed", split="test", seed=3)
        )
        self.assertEqual(rc_over, 1)
        self.assertIn("VETO_PHACKING_LIMIT", out_over["error"])

    def test_queue_next_advances_resets_counters_and_escalates_on_exhaustion(self):
        self.init_hub()
        # Activate C01
        rc1, q1 = self.run_cli("queue-next", "--hub", str(self.hub))
        self.assertEqual(rc1, 0, q1)
        self.assertEqual(q1["candidate"]["candidate_id"], "C01")
        # Simulate tune counter bump
        self.run_cli("state", "--hub", str(self.hub), "--update", '{"counters":{"tune_trials":3}}')
        # Mark C01 pivoted -> advances to C02 & resets tune_trials
        rc2, q2 = self.run_cli("queue-next", "--hub", str(self.hub), "--mark-current", "pivoted")
        self.assertEqual(rc2, 0, q2)
        self.assertEqual(q2["candidate"]["candidate_id"], "C02")
        state = json.loads((self.hub / "goal_state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["counters"]["tune_trials"], 0)

        # Mark C02 failed -> queue exhausted -> ESCALATE_USER (exit 1)
        rc3, q3 = self.run_cli("queue-next", "--hub", str(self.hub), "--mark-current", "failed")
        self.assertEqual(rc3, 1, q3)
        self.assertEqual(q3["action"], "ESCALATE_USER")
        self.assertEqual(q3["goal_status"], "ESCALATED_TO_USER")

    def test_queue_next_passed_transitions_to_handoff_ready(self):
        self.init_hub()
        self.run_cli("queue-next", "--hub", str(self.hub))
        rc, out = self.run_cli("queue-next", "--hub", str(self.hub), "--mark-current", "passed")
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["goal_status"], "HANDOFF_READY")

    def test_parent_trial_id_unknown_and_log_sha_mismatch_blocked(self):
        self.init_hub()
        l1 = self.write_log("p1.log", "hello\n")
        rc, out = self.record_entry(make_entry(l1, trial_id="T-P1", parent_trial_id="T-MISSING"))
        self.assertEqual(rc, 1)
        self.assertIn("parent_trial_id not found", out["error"])

        rc2, out2 = self.record_entry(make_entry(l1, trial_id="T-P2", log_sha256="c" * 64))
        self.assertEqual(rc2, 1)
        self.assertIn("log_sha256 mismatch", out2["error"])

    def test_verify_empty_ledger_passes(self):
        self.init_hub()
        rc, out = self.run_cli("verify", "--hub", str(self.hub))
        self.assertEqual(rc, 0, out)
        self.assertTrue(out["ok"])
        self.assertEqual(out["entries_checked"], 0)
        self.assertEqual(out["head_sha256"], ledger.GENESIS_HASH)

    def test_max_total_trials_and_wall_hours_safe_stop(self):
        gb = make_charter(self.ws)["goal_budget"]
        gb["max_total_trials"] = 2
        self.init_hub(goal_budget=gb)
        for i in (1, 2):
            lp = self.write_log(f"m{i}.log")
            rc, out = self.record_entry(make_entry(lp, trial_id=f"T-M{i}", seed=i))
            self.assertEqual(rc, 0, out)
        self.assertEqual(out["goal_status"], "BUDGET_EXHAUSTED_SAFE_STOP")

        # Separate hub checking wall_hours limit
        self.hub = self.ws / "exp_hub_wall"
        gb2 = make_charter(self.ws)["goal_budget"]
        gb2["max_wall_hours"] = 1.0
        self.init_hub(goal_budget=gb2)
        lp = self.write_log("w1.log")
        hw = make_entry(lp)["hardware"]
        hw["wall_time_sec"] = 4000.0
        rc_w, out_w = self.record_entry(make_entry(lp, trial_id="T-W1", hardware=hw))
        self.assertEqual(rc_w, 0, out_w)
        self.assertEqual(out_w["goal_status"], "BUDGET_EXHAUSTED_SAFE_STOP")

    def test_max_global_review_rounds_triggers_escalation(self):
        self.init_hub()
        rc, out = self.run_cli(
            "state",
            "--hub",
            str(self.hub),
            "--update",
            '{"status":"RUNNING","counters":{"review_rounds_global":4}}',
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["status"], "ESCALATED_TO_USER")
        self.assertIn("max_global_review_rounds", out["halt_reason"])

    def test_hash_manifest_directory_expansion_and_out_file(self):
        eval_dir = self.ws / "eval_pkg"
        (eval_dir / "__pycache__").mkdir(parents=True)
        (eval_dir / "score.py").write_text("def score(): return 1\n", encoding="utf-8")
        (eval_dir / "__pycache__" / "score.pyc").write_bytes(b"\x00\x01")
        (eval_dir / ".DS_Store").write_bytes(b"junk")
        out_manifest = self.ws / "manifest.json"
        rc, out = self.run_cli(
            "hash-manifest",
            "--paths",
            str(eval_dir),
            "--base-dir",
            str(self.ws),
            "--out",
            str(out_manifest),
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["file_count"], 1)
        self.assertEqual(out["files"][0]["path"], "eval_pkg/score.py")
        self.assertTrue(out_manifest.is_file())

    def test_v11_init_charter_full_train_first_and_rich_fields(self):
        self.init_hub(
            schema_version="1.1",
            experiment_mode="full_train_first",
            backbones=[
                {"backbone_id": "BB-1", "role": "primary", "name": "NavBackbone-7B", "full_train_est_hours": 12.0, "est_vram_gb": 18.5},
                {"backbone_id": "BB-2", "role": "cross_backbone", "name": "NavBackbone-4B", "full_train_est_hours": 6.0},
            ],
            painpoint_targets=[
                {
                    "painpoint_id": "PP-1",
                    "description": "Long-horizon drift",
                    "one_sentence_summary": "长程导航容易跑偏且终点不刹车。",
                    "primary_method": {"name": "GeoGate", "acronym": "GG", "plain_intuition": "引入局部几何门控校准"},
                    "backup_methods": [
                        {"name": "MemBridge", "acronym": "MB"},
                        "RuleStopFallback",
                    ],
                    "metric_name": "sr",
                    "target_min_gain": 0.03,
                }
            ],
            combination_plan={
                "assembled_name": "NavBridge-Full",
                "backbone_ids": ["BB-1", "BB-2"],
                "module_ids": ["GeoGate"],
                "full_training_ablation_steps": [
                    {"step_id": "A0", "label": "Pure Backbone", "stage": "S0_baseline", "full_training": True},
                    {"step_id": "A1", "label": "+ GeoGate", "stage": "S2_full_ablation", "full_training": True},
                ],
                "backup_combinations": [{"name": "Backup-MemBridge"}],
            },
            pre_experiment_review={
                "review_phase": "pre_experiment",
                "why_effective_summary": "GeoGate 直接针对局部停机与偏移痛点。",
                "per_painpoint_rationale": [{"painpoint_id": "PP-1", "mechanism_why_effective": "通过空间门控消除漂移"}],
                "compatibility_risks": [{"description": "梯度幅值差异", "mitigation": "Pre-Norm 对齐"}],
                "top_venue_attack_rebuttals": [{"attack": "是否仅靠加参数", "rebuttal": "做全量等参对照"}],
                "verdict": "APPROVE_LAUNCH",
                "plain_language_summary": "方案逻辑自洽，批准启动完整全量训练。",
            },
        )
        saved = json.loads((self.hub / "experiment_charter.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["experiment_mode"], "full_train_first")
        self.assertEqual(len(saved["backbones"]), 2)
        state = json.loads((self.hub / "goal_state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["experiment_mode"], "full_train_first")

    def test_v11_init_charter_rejects_invalid_v11_fields(self):
        cpath = self.ws / "bad_v11.json"

        bad_mode = make_charter(self.ws, experiment_mode="magic_mode")
        cpath.write_text(json.dumps(bad_mode), encoding="utf-8")
        rc1, out1 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc1, 2)
        self.assertIn("experiment_mode", out1["error"])

        dup_bb = make_charter(
            self.ws,
            backbones=[
                {"backbone_id": "BB-1", "role": "primary", "name": "A"},
                {"backbone_id": "BB-1", "role": "secondary", "name": "B"},
            ],
        )
        cpath.write_text(json.dumps(dup_bb), encoding="utf-8")
        rc2, out2 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc2, 2)
        self.assertIn("Duplicate backbone_id", out2["error"])

        bad_pr = make_charter(self.ws, pre_experiment_review={"review_phase": "pre_experiment", "verdict": "PASS"})
        cpath.write_text(json.dumps(bad_pr), encoding="utf-8")
        rc3, out3 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc3, 2)
        self.assertIn("pre_experiment_review.verdict", out3["error"])

    def test_v11_s2_full_ablation_and_full_training_true_record_and_verify(self):
        self.init_hub(experiment_mode="full_train_first")
        l1 = self.write_log("s1.log", "smoke ok\n")
        l2 = self.write_log("s2_full.log", "full ablation ok\n")
        rc1, _ = self.record_entry(
            make_entry(l1, trial_id="T-S1", stage="S1_sanity", trial_role="candidate", split="train", full_training=False)
        )
        self.assertEqual(rc1, 0)
        rc2, r2 = self.record_entry(
            make_entry(
                l2,
                trial_id="T-S2F",
                parent_trial_id="T-S1",
                stage="S2_full_ablation",
                trial_role="ablation",
                active_modules=["GeoGate"],
                full_training=True,
            )
        )
        self.assertEqual(rc2, 0, r2)
        vrc, vout = self.run_cli("verify", "--hub", str(self.hub))
        self.assertEqual(vrc, 0, vout)
        self.assertTrue(vout["ok"])

    def test_v11_full_training_false_rejected_on_core_stages_in_record_and_verify(self):
        self.init_hub(experiment_mode="full_train_first")
        for st in ("S2_full_ablation", "S3_compat", "S4_full_multiseed", "S5_ablation_stress"):
            lp = self.write_log(f"bad_{st}.log")
            rc, out = self.record_entry(
                make_entry(lp, trial_id=f"T-{st}", stage=st, trial_role="candidate", full_training=False)
            )
            self.assertEqual(rc, 1, out)
            self.assertIn("FULL_TRAINING_REQUIRED", out["error"])

        # Direct tampered/bypassed JSONL entry with full_training=False must also be caught by verify
        lp_ok = self.write_log("bypass.log")
        raw = make_entry(lp_ok, trial_id="T-BAD-VER", stage="S2_full_ablation", trial_role="ablation", full_training=False)
        raw["schema_version"] = "1.0"
        raw["seq"] = 1
        raw["prev_entry_sha256"] = ledger.GENESIS_HASH
        raw["timestamp_utc"] = "2026-12-31T00:00:00Z"
        raw["log_sha256"] = ledger.sha256_file(self.hub / "logs" / "bypass.log")
        raw["hyperparams_hash"] = ledger.sha256_bytes(ledger.canonical_json_bytes(raw["hyperparams"]))
        raw["config_signature"] = ledger.compute_config_signature(raw, raw["hyperparams_hash"])
        raw["entry_sha256"] = ledger.compute_entry_sha256(raw)
        (self.hub / "experiment_ledger.jsonl").write_text(
            ledger.canonical_json_bytes(raw).decode("utf-8") + "\n", encoding="utf-8"
        )
        vrc, vout = self.run_cli("verify", "--hub", str(self.hub))
        self.assertEqual(vrc, 1)
        self.assertTrue(any(v["code"] == "FULL_TRAINING_REQUIRED" for v in vout["violations"]), vout)

    def test_v11_proxy_then_full_mode_allows_s2_falsify_non_full_but_rejects_s2_full_ablation_non_full(self):
        self.init_hub(experiment_mode="proxy_then_full")
        l1 = self.write_log("falsify.log")
        rc_ok, out_ok = self.record_entry(
            make_entry(l1, trial_id="T-FALS", stage="S2_falsify", trial_role="candidate", full_training=False)
        )
        self.assertEqual(rc_ok, 0, out_ok)

        l2 = self.write_log("s2_bad.log")
        rc_bad, out_bad = self.record_entry(
            make_entry(l2, trial_id="T-S2BAD", stage="S2_full_ablation", trial_role="ablation", full_training=False)
        )
        self.assertEqual(rc_bad, 1, out_bad)
        self.assertIn("FULL_TRAINING_REQUIRED", out_bad["error"])

    def test_v11_goal_checkpoint_plain_chinese_and_zero_jargon_leak(self):
        gb = make_charter(self.ws)["goal_budget"]
        gb["require_human_approval_before_test_unlock"] = True
        self.init_hub(
            experiment_mode="full_train_first",
            backbones=[
                {"backbone_id": "BB-1", "role": "primary", "name": "NavBackbone-7B"},
                {"backbone_id": "BB-2", "role": "cross_backbone", "name": "NavBackbone-4B"},
            ],
            combination_plan={"assembled_name": "NavBridge-Full", "backbone_ids": ["BB-1"], "module_ids": ["GeoGate"]},
            goal_budget=gb,
        )
        rc, out = self.run_cli(
            "state",
            "--hub",
            str(self.hub),
            "--update",
            '{"stage":"S4_full_multiseed","status":"RUNNING","last_verdict":"TUNE_HYPERPARAMS"}',
            "--write-checkpoint",
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["status"], "PAUSED_FOR_TEST_UNLOCK")
        cp_text = Path(out["checkpoint_path"]).read_text(encoding="utf-8")
        self.assertLess(len(cp_text.splitlines()), 150)
        for required_zh in ("实验进度简报", "当前进度", "正在验证的基座与创新组合", "已消耗预算", "最新审稿结论", "下一步动作", "NavBackbone-7B", "NavBridge-Full"):
            self.assertIn(required_zh, cp_text)
        for banned_jargon in (
            "PAUSED_FOR_TEST_UNLOCK",
            "BUDGET_EXHAUSTED_SAFE_STOP",
            "eval_manifest_sha256",
            "VETO_",
            "tried_signatures",
            "S2_falsify",
            "S4_full_multiseed",
        ):
            self.assertNotIn(banned_jargon, cp_text, f"internal jargon '{banned_jargon}' leaked into goal_checkpoint.md")

    def test_v11_legacy_v10_omitted_full_training_remains_valid(self):
        self.init_hub()
        lp = self.write_log("legacy_s3.log")
        entry = make_entry(lp, trial_id="T-LEG", stage="S3_compat", trial_role="candidate")
        self.assertNotIn("full_training", entry)
        rc, out = self.record_entry(entry)
        self.assertEqual(rc, 0, out)
        vrc, vout = self.run_cli("verify", "--hub", str(self.hub))
        self.assertEqual(vrc, 0, vout)

    # ------------------------------------------------------------------
    # v1.3 Dual-Backup, Self-Designed Originality, Math/Viz & Survey Pool
    # ------------------------------------------------------------------
    def _v13_charter_overrides(self) -> dict:
        return {
            "schema_version": "1.3",
            "experiment_mode": "full_train_first",
            "upstream_research": {
                "survey_version": "v1.0002",
                "survey_report_path": "survey_report_v1.0002.md",
                "focus_brief_path": "focus_brief_v1.0002.md",
                "papers_json_path": "papers_v1.0002.json",
                "bib_path": "references_v1.0002.bib",
            },
            "backbones": [
                {
                    "backbone_id": "BB-1",
                    "role": "primary",
                    "name": "NavBackbone-7B",
                    "full_train_est_hours": 10.0,
                    "est_vram_gb": 19.0,
                },
                {
                    "backbone_id": "BB-2",
                    "role": "backup",
                    "name": "BackupNav-4B",
                    "fallback_trigger": "Switch when primary backbone saturates or VRAM exceeds 21 GiB",
                    "full_train_est_hours": 5.5,
                    "est_vram_gb": 12.5,
                },
            ],
            "painpoint_targets": [
                {
                    "painpoint_id": "PP-1",
                    "description": "Long-horizon drift",
                    "one_sentence_summary": "长程导航容易跑偏且终点不刹车。",
                    "primary_method": {
                        "name": "GeoGate",
                        "acronym": "GG",
                        "design_origin": "self_designed_from_survey_idea",
                        "inspiration_from_survey": "Inspired by spatial memory insight in SurveyPaper2025",
                        "self_designed_architecture": "Action-conditioned residual geometric gate coupled into policy loss",
                        "math_formulation": "g_t = sigmoid(W_g [h_t; d_t]), h'_t = h_t + g_t * phi(d_t)",
                        "math_plain_explanation": "用可学习的距离门控动态放大终点前后的位置校正信号。",
                        "survey_md_ref": "survey_report_v1.0002.md#sec-3.2",
                    },
                    "backup_methods": [
                        {
                            "name": "TopoMemory",
                            "acronym": "TM",
                            "design_origin": "novel_from_scratch",
                            "self_designed_architecture": "Bounded topological anchor buffer",
                            "math_formulation": "m_t = sum_k alpha_k v_k",
                        }
                    ],
                    "painpoint_visualization_plan": [
                        {
                            "viz_id": "VIZ-PP1-ATTN",
                            "viz_type": "attention_heatmap",
                            "title": "Before vs After Stop-Region Attention Map",
                            "what_it_shows": "Spatial attention focus near goal region across trajectories",
                            "solves_painpoint_proof": "Demonstrates sharp attention peak at target stopping zone vs diffuse drift in pure backbone",
                            "required_data_logs": ["val_attn_maps.pt"],
                        }
                    ],
                    "metric_name": "sr",
                    "target_min_gain": 0.03,
                }
            ],
            "painpoint_visualization_plan": [
                {
                    "viz_id": "VIZ-GLOBAL-TRAJ",
                    "viz_type": "trajectory_comparison",
                    "title": "Rescued Failure Trajectory Overlay",
                    "what_it_shows": "Side-by-side baseline overshoot vs GeoGate stop trajectories",
                    "solves_painpoint_proof": "Directly proves failure trajectories halt within 1.5m goal radius",
                }
            ],
            "candidate_queue": [
                {
                    "candidate_id": "C01",
                    "rank": 1,
                    "name": "GeoGate",
                    "status": "queued",
                    "design_origin": "self_designed_from_survey_idea",
                    "inspiration_from_survey": "SurveyPaper2025 geometric prior",
                    "self_designed_architecture": "Original residual distance-conditioned gate",
                    "math_formulation": "g_t = sigmoid(W_g [h_t; d_t])",
                    "math_plain_explanation": "距离门控按目标远近自适应调节隐状态更新幅度。",
                    "survey_md_ref": "survey_report_v1.0002.md#sec-3.2",
                },
                {
                    "candidate_id": "C02",
                    "rank": 2,
                    "name": "TopoMemory",
                    "status": "queued",
                    "design_origin": "novel_from_scratch",
                },
            ],
        }

    def test_v13_init_charter_backup_backbone_self_design_and_viz_plan(self):
        self.init_hub(**self._v13_charter_overrides())
        saved = json.loads((self.hub / "experiment_charter.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["schema_version"], "1.3")
        self.assertEqual(saved["backbones"][1]["role"], "backup")
        self.assertIn("VRAM", saved["backbones"][1]["fallback_trigger"])
        state = json.loads((self.hub / "goal_state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["schema_version"], "1.3")

        lp = self.write_log("v13_s2.log", "sr=66.2\n")
        rc, out = self.record_entry(
            make_entry(
                lp,
                trial_id="T-V13-1",
                stage="S2_full_ablation",
                trial_role="candidate",
                full_training=True,
                active_modules=["GeoGate"],
                schema_version="1.3",
            )
        )
        self.assertEqual(rc, 0, out)
        vrc, vout = self.run_cli("verify", "--hub", str(self.hub))
        self.assertEqual(vrc, 0, vout)
        self.assertTrue(vout["ok"])

    def test_v13_init_charter_rejects_direct_port_forbidden_everywhere(self):
        cpath = self.ws / "bad_port.json"

        # 1. candidate_queue direct_port_forbidden
        ch1 = make_charter(self.ws, **self._v13_charter_overrides())
        ch1["candidate_queue"][0]["design_origin"] = "direct_port_forbidden"
        cpath.write_text(json.dumps(ch1), encoding="utf-8")
        rc1, out1 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc1, 2)
        self.assertIn("DIRECT_PORT_FORBIDDEN", out1["error"])

        # 2. painpoint_targets[].primary_method direct_port_forbidden
        ch2 = make_charter(self.ws, **self._v13_charter_overrides())
        ch2["painpoint_targets"][0]["primary_method"]["design_origin"] = "direct_port_forbidden"
        cpath.write_text(json.dumps(ch2), encoding="utf-8")
        rc2, out2 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc2, 2)
        self.assertIn("DIRECT_PORT_FORBIDDEN", out2["error"])

        # 3. painpoint_targets[].backup_methods[] direct_port_forbidden
        ch3 = make_charter(self.ws, **self._v13_charter_overrides())
        ch3["painpoint_targets"][0]["backup_methods"][0]["design_origin"] = "direct_port_forbidden"
        cpath.write_text(json.dumps(ch3), encoding="utf-8")
        rc3, out3 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc3, 2)
        self.assertIn("DIRECT_PORT_FORBIDDEN", out3["error"])

        # 4. Unknown design_origin rejected
        ch4 = make_charter(self.ws, **self._v13_charter_overrides())
        ch4["candidate_queue"][0]["design_origin"] = "copied_from_github"
        cpath.write_text(json.dumps(ch4), encoding="utf-8")
        rc4, out4 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc4, 2)
        self.assertIn("design_origin", out4["error"])

    def test_v13_init_charter_validates_fallback_trigger_and_painpoint_viz_plan(self):
        cpath = self.ws / "bad_v13_fields.json"

        # Invalid non-string fallback_trigger
        ch_ft = make_charter(self.ws, **self._v13_charter_overrides())
        ch_ft["backbones"][1]["fallback_trigger"] = 123
        cpath.write_text(json.dumps(ch_ft), encoding="utf-8")
        rc1, out1 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc1, 2)
        self.assertIn("fallback_trigger", out1["error"])

        # Null fallback_trigger is valid
        ch_ft["backbones"][1]["fallback_trigger"] = None
        cpath.write_text(json.dumps(ch_ft), encoding="utf-8")
        rc_ok, out_ok = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc_ok, 0, out_ok)

        # Missing solves_painpoint_proof in root painpoint_visualization_plan
        ch_viz = make_charter(self.ws, **self._v13_charter_overrides())
        del ch_viz["painpoint_visualization_plan"][0]["solves_painpoint_proof"]
        cpath.write_text(json.dumps(ch_viz), encoding="utf-8")
        rc2, out2 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc2, 2)
        self.assertIn("solves_painpoint_proof", out2["error"])

        # Malformed painpoint_targets[].painpoint_visualization_plan (non-list)
        ch_viz2 = make_charter(self.ws, **self._v13_charter_overrides())
        ch_viz2["painpoint_targets"][0]["painpoint_visualization_plan"] = "not-a-list"
        cpath.write_text(json.dumps(ch_viz2), encoding="utf-8")
        rc3, out3 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc3, 2)
        self.assertIn("painpoint_visualization_plan", out3["error"])

    def test_v13_queue_next_surfaces_backup_backbones_and_survey_sources_on_advance_and_exhaustion(self):
        self.init_hub(**self._v13_charter_overrides())

        # Advance to C01 -> surfaces backup_backbones + upstream_survey_sources + next_step_guidance
        rc1, q1 = self.run_cli("queue-next", "--hub", str(self.hub))
        self.assertEqual(rc1, 0, q1)
        self.assertEqual(q1["candidate"]["candidate_id"], "C01")
        self.assertEqual(len(q1["backup_backbones"]), 1)
        self.assertEqual(q1["backup_backbones"][0]["name"], "BackupNav-4B")
        self.assertEqual(q1["upstream_survey_sources"]["survey_report_path"], "survey_report_v1.0002.md")
        self.assertEqual(q1["upstream_survey_sources"]["focus_brief_path"], "focus_brief_v1.0002.md")
        self.assertEqual(q1["upstream_survey_sources"]["papers_json_path"], "papers_v1.0002.json")
        self.assertTrue(q1["next_step_guidance"])

        # Advance to C02
        rc2, q2 = self.run_cli("queue-next", "--hub", str(self.hub), "--mark-current", "pivoted")
        self.assertEqual(rc2, 0, q2)
        self.assertEqual(q2["candidate"]["candidate_id"], "C02")

        # Exhaust queue -> exit 1 with explicit survey-mining & backup-backbone guidance
        rc3, q3 = self.run_cli("queue-next", "--hub", str(self.hub), "--mark-current", "failed")
        self.assertEqual(rc3, 1, q3)
        self.assertEqual(q3["action"], "ESCALATE_USER")
        self.assertEqual(len(q3["backup_backbones"]), 1)
        self.assertEqual(q3["upstream_survey_sources"]["survey_report_path"], "survey_report_v1.0002.md")
        self.assertIn("survey_report_v1.0002.md", q3["next_step_guidance"])
        self.assertIn("focus_brief_v1.0002.md", q3["next_step_guidance"])
        self.assertIn("BackupNav-4B", q3["next_step_guidance"])

    def test_v13_queue_next_passed_includes_v13_guidance_and_sources(self):
        self.init_hub(**self._v13_charter_overrides())
        self.run_cli("queue-next", "--hub", str(self.hub))
        rc, out = self.run_cli("queue-next", "--hub", str(self.hub), "--mark-current", "passed")
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["goal_status"], "HANDOFF_READY")
        self.assertEqual(len(out["backup_backbones"]), 1)
        self.assertEqual(out["upstream_survey_sources"]["survey_report_path"], "survey_report_v1.0002.md")
        self.assertIn("writing_handoff", out["next_step_guidance"])

    def test_v13_goal_checkpoint_displays_backup_backbone_self_design_and_survey_pool_cleanly(self):
        self.init_hub(**self._v13_charter_overrides())
        rc, out = self.run_cli("state", "--hub", str(self.hub), "--write-checkpoint")
        self.assertEqual(rc, 0, out)
        cp_text = Path(out["checkpoint_path"]).read_text(encoding="utf-8")
        self.assertLess(len(cp_text.splitlines()), 150)
        for required_zh in (
            "NavBackbone-7B（主基座）",
            "BackupNav-4B（备选基座）",
            "备选基座概况",
            "自研模块与数学/可视化状态",
            "灵感源于调研论文 · 模块自研原创",
            "数学机理解释：已登记",
            "痛点可视化规划：已登记",
            "上游调研备选池路径",
            "survey_report_v1.0002.md",
            "focus_brief_v1.0002.md",
        ):
            self.assertIn(required_zh, cp_text)
        for banned in ("PAUSED_FOR_TEST_UNLOCK", "eval_manifest_sha256", "VETO_", "S2_falsify", "direct_port_forbidden"):
            self.assertNotIn(banned, cp_text)

    # ------------------------------------------------------------------
    # v1.4 Authenticity Policy, Module Diagnostic Matrix & Dual-Viz Tests
    # ------------------------------------------------------------------
    def _v14_charter_overrides(self) -> dict:
        base = self._v13_charter_overrides()
        base["schema_version"] = "1.4"
        base["authenticity_vs_efficiency_policy"] = {
            "authenticity_overrides_efficiency": True,
            "efficiency_compromises": [
                {
                    "compromise_id": "EC-01",
                    "shortcut_taken": "Cached spatial features during S1 smoke debugging",
                    "authenticity_risk": "Mean-pooled cache loses fine-grained obstacle boundaries",
                    "full_fidelity_resolution": "Run end-to-end uncached full training in S2/S4 before any claim",
                }
            ],
        }
        base["module_diagnostic_matrix"] = [
            {
                "rule_id": "DIAG-01",
                "component_name": "CandidateProposer",
                "potential_failure_mode": "Candidate waypoints miss target region",
                "diagnostic_probes_and_controls": ["oracle_candidate_ceiling", "action_scramble"],
                "expected_result_symptom": "Oracle ceiling drops below 40% while backbone cosine stays > 0.85",
                "identifiability_rule": "Low oracle ceiling with healthy backbone cosine uniquely isolates proposer vs encoder",
                "disambiguates_from": ["FeatureEncoder", "GeoGate"],
                "targeted_fix_action": "Increase candidate sampling resolution and re-check ceiling",
            },
            {
                "rule_id": "DIAG-02",
                "component_name": "GeoGate",
                "potential_failure_mode": "Gate collapses shut during training",
                "diagnostic_probes_and_controls": "bypass_test + gate_open_ratio histogram",
                "expected_result_symptom": "delta_bypass <= 0 and gate_open_ratio < 0.01",
                "identifiability_rule": "Bypass equivalence plus dead gate distinguishes dead module from proposer bottleneck",
                "targeted_fix_action": "Apply Pre-Norm and non-zero bias initialization on gate projection",
            },
        ]
        base["painpoint_targets"][0]["painpoint_visualization_plan"][0]["viz_perspective"] = "dataset_processing"
        base["painpoint_targets"][0]["painpoint_visualization_plan"][0]["required_logging_hooks"] = [
            "hook_pre_gate_attn",
            "hook_post_gate_attn",
        ]
        base["painpoint_visualization_plan"][0]["viz_perspective"] = "progressive_improvement"
        base["painpoint_visualization_plan"][0]["required_logging_hooks"] = [
            "hook_per_episode_rescue_trace",
        ]
        return base

    def test_v14_init_charter_accepts_authenticity_policy_diagnostic_matrix_and_dual_viz(self):
        self.init_hub(**self._v14_charter_overrides())
        saved = json.loads((self.hub / "experiment_charter.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["schema_version"], "1.4")
        self.assertTrue(saved["authenticity_vs_efficiency_policy"]["authenticity_overrides_efficiency"])
        self.assertEqual(len(saved["module_diagnostic_matrix"]), 2)
        self.assertEqual(
            saved["painpoint_targets"][0]["painpoint_visualization_plan"][0]["viz_perspective"],
            "dataset_processing",
        )
        self.assertEqual(
            saved["painpoint_visualization_plan"][0]["viz_perspective"],
            "progressive_improvement",
        )
        # Also accept viz_perspective="both"
        ov_both = self._v14_charter_overrides()
        ov_both["painpoint_visualization_plan"][0]["viz_perspective"] = "both"
        self.hub = self.ws / "exp_hub_both"
        self.init_hub(**ov_both)

    def test_v14_init_charter_rejects_authenticity_policy_false_and_malformed_compromises(self):
        cpath = self.ws / "bad_v14_auth.json"

        ch1 = make_charter(self.ws, **self._v14_charter_overrides())
        ch1["authenticity_vs_efficiency_policy"]["authenticity_overrides_efficiency"] = False
        cpath.write_text(json.dumps(ch1), encoding="utf-8")
        rc1, out1 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc1, 2)
        self.assertIn("AUTHENTICITY_POLICY_VIOLATION", out1["error"])

        ch2 = make_charter(self.ws, **self._v14_charter_overrides())
        ch2["authenticity_vs_efficiency_policy"]["authenticity_overrides_efficiency"] = "yes"
        cpath.write_text(json.dumps(ch2), encoding="utf-8")
        rc2, out2 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc2, 2)
        self.assertIn("must be a boolean", out2["error"])

        ch3 = make_charter(self.ws, **self._v14_charter_overrides())
        del ch3["authenticity_vs_efficiency_policy"]["efficiency_compromises"][0]["full_fidelity_resolution"]
        cpath.write_text(json.dumps(ch3), encoding="utf-8")
        rc3, out3 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc3, 2)
        self.assertIn("full_fidelity_resolution", out3["error"])

    def test_v14_init_charter_rejects_duplicate_rule_id_and_incomplete_diagnostic_matrix(self):
        cpath = self.ws / "bad_v14_diag.json"

        ch_dup = make_charter(self.ws, **self._v14_charter_overrides())
        ch_dup["module_diagnostic_matrix"][1]["rule_id"] = "DIAG-01"
        cpath.write_text(json.dumps(ch_dup), encoding="utf-8")
        rc1, out1 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc1, 2)
        self.assertIn("Duplicate rule_id", out1["error"])

        ch_no_id = make_charter(self.ws, **self._v14_charter_overrides())
        ch_no_id["module_diagnostic_matrix"][0]["identifiability_rule"] = "   "
        cpath.write_text(json.dumps(ch_no_id), encoding="utf-8")
        rc2, out2 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc2, 2)
        self.assertIn("identifiability_rule", out2["error"])

        ch_empty_probes = make_charter(self.ws, **self._v14_charter_overrides())
        ch_empty_probes["module_diagnostic_matrix"][0]["diagnostic_probes_and_controls"] = []
        cpath.write_text(json.dumps(ch_empty_probes), encoding="utf-8")
        rc3, out3 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc3, 2)
        self.assertIn("diagnostic_probes_and_controls", out3["error"])

    def test_v14_init_charter_validates_viz_perspective_and_required_logging_hooks(self):
        cpath = self.ws / "bad_v14_viz.json"

        ch_vp = make_charter(self.ws, **self._v14_charter_overrides())
        ch_vp["painpoint_visualization_plan"][0]["viz_perspective"] = "unknown_view"
        cpath.write_text(json.dumps(ch_vp), encoding="utf-8")
        rc1, out1 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc1, 2)
        self.assertIn("viz_perspective", out1["error"])

        ch_hooks = make_charter(self.ws, **self._v14_charter_overrides())
        ch_hooks["painpoint_targets"][0]["painpoint_visualization_plan"][0]["required_logging_hooks"] = ["ok", ""]
        cpath.write_text(json.dumps(ch_hooks), encoding="utf-8")
        rc2, out2 = self.run_cli("init-charter", "--charter", str(cpath), "--hub", str(self.hub))
        self.assertEqual(rc2, 2)
        self.assertIn("required_logging_hooks", out2["error"])

    def test_v14_record_and_verify_accept_schema_version_14(self):
        self.init_hub(**self._v14_charter_overrides())
        state = json.loads((self.hub / "goal_state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["schema_version"], "1.4")

        lp = self.write_log("v14_s2.log", "sr=67.1\n")
        rc, out = self.record_entry(
            make_entry(
                lp,
                trial_id="T-V14-1",
                stage="S2_full_ablation",
                trial_role="candidate",
                full_training=True,
                active_modules=["GeoGate"],
                schema_version="1.4",
            )
        )
        self.assertEqual(rc, 0, out)
        vrc, vout = self.run_cli("verify", "--hub", str(self.hub))
        self.assertEqual(vrc, 0, vout)
        self.assertTrue(vout["ok"])

    def test_v14_goal_checkpoint_displays_diagnostic_rules_authenticity_and_zero_jargon(self):
        self.init_hub(**self._v14_charter_overrides())
        rc, out = self.run_cli(
            "state",
            "--hub",
            str(self.hub),
            "--update",
            json.dumps({
                "latest_module_diagnosis": [
                    {"component_name": "FeatureEncoder", "health_status": "HEALTHY"},
                    {"component_name": "GeoGate", "health_status": "PARTIAL_FAULT"},
                ]
            }),
            "--write-checkpoint",
        )
        self.assertEqual(rc, 0, out)
        cp_text = Path(out["checkpoint_path"]).read_text(encoding="utf-8")
        self.assertLess(len(cp_text.splitlines()), 150)
        for required_zh in (
            "事前模块故障诊断规则",
            "2 条",
            "真实性与效率原则",
            "真实性第一",
            "最近实证模块健康诊断",
            "FeatureEncoder（健康正常）",
            "GeoGate（部分异常）",
        ):
            self.assertIn(required_zh, cp_text)
        for banned in (
            "PAUSED_FOR_TEST_UNLOCK",
            "eval_manifest_sha256",
            "VETO_",
            "FAULT_CONFIRMED",
            "PARTIAL_FAULT",
            "INCONCLUSIVE",
            "module_diagnostic_matrix",
            "authenticity_vs_efficiency_policy",
        ):
            self.assertNotIn(banned, cp_text)


if __name__ == "__main__":
    unittest.main()
