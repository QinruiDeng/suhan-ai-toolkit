#!/usr/bin/env python3
"""Unit tests for scripts/exp_exec.py (pure Python stdlib, mocked probes)."""
from __future__ import annotations

import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import exp_exec as exec_mod


class ExpExecTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = Path(tmp.name)
        self.hub = self.ws / "exp_hub"
        (self.hub / "logs").mkdir(parents=True, exist_ok=True)

    def run_cli(self, *cli_args: str) -> tuple[int, dict]:
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_exec.py"), *cli_args, "--json"],
            capture_output=True,
            text=True,
        )
        return proc.returncode, json.loads(proc.stdout)

    def run_inproc(self, *cli_args: str) -> tuple[int, dict]:
        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            rc = exec_mod.main([*cli_args, "--json"])
        return rc, json.loads(buf.getvalue())

    def test_probe_local_cuda_single_gpu_watermark_never_summed(self):
        out_file = self.hub / "compute_profile.json"
        fake_smi = "NVIDIA GeForce RTX 4090, 24576\nNVIDIA GeForce RTX 4090, 24576\n"
        with mock.patch.object(exec_mod, "_run_probe_cmd", return_value=(0, fake_smi, "")):
            rc, res = self.run_inproc("probe", "--vram-margin-gb", "3.0", "--out", str(out_file))
        self.assertEqual(rc, 0, res)
        self.assertEqual(res["backend"], "local-cuda")
        self.assertEqual(res["hardware"]["num_gpus"], 2)
        self.assertAlmostEqual(res["hardware"]["vram_per_gpu_gb"], 24.0, places=2)
        # Single-GPU safe ceiling must be 21.0 GiB (NOT 45.0 GiB!)
        self.assertAlmostEqual(res["hardware"]["safe_vram_ceiling_gb"], 21.0, places=2)
        self.assertTrue(out_file.is_file())

    def test_probe_local_mps_and_cpu_fallback(self):
        def fake_mps(cmd, timeout=15):
            if cmd[0] == "nvidia-smi":
                return 127, "", "not found"
            if cmd[0] == "sysctl":
                return 0, str(32 * (1024 ** 3)), ""
            return 1, "", ""

        with mock.patch.object(exec_mod, "_run_probe_cmd", side_effect=fake_mps), \
             mock.patch.object(exec_mod.platform, "system", return_value="Darwin"), \
             mock.patch.object(exec_mod.platform, "machine", return_value="arm64"):
            rc, res = self.run_inproc("probe", "--vram-margin-gb", "3.0")
        self.assertEqual(rc, 0)
        self.assertEqual(res["backend"], "local-mps")
        self.assertAlmostEqual(res["hardware"]["safe_vram_ceiling_gb"], 20.8, places=2)

        with mock.patch.object(exec_mod, "_run_probe_cmd", return_value=(127, "", "no gpu")), \
             mock.patch.object(exec_mod.platform, "system", return_value="Linux"):
            rc2, res2 = self.run_inproc("probe")
        self.assertEqual(rc2, 0)
        self.assertEqual(res2["backend"], "local-cpu")

    def test_probe_ssh_and_slurm_mocked(self):
        with mock.patch.object(exec_mod, "_run_probe_cmd", return_value=(0, "NVIDIA A100-SXM4-80GB, 81920\n", "")):
            rc, res = self.run_inproc("probe", "--ssh", "gpu-box", "--vram-margin-gb", "3.0")
        self.assertEqual(rc, 0)
        self.assertEqual(res["backend"], "ssh-gpu")
        self.assertAlmostEqual(res["hardware"]["safe_vram_ceiling_gb"], 77.0, places=2)

        def fake_slurm(cmd, timeout=15):
            if cmd[0] == "sinfo":
                return 0, "gpu*|up|gpu:a100:8|4\n", ""
            return 1, "", ""

        with mock.patch.object(exec_mod, "_run_probe_cmd", side_effect=fake_slurm):
            rc2, res2 = self.run_inproc("probe", "--slurm")
        self.assertEqual(rc2, 0)
        self.assertEqual(res2["backend"], "slurm")
        self.assertEqual(res2["slurm"]["partitions"][0]["partition"], "gpu")

    def test_plan_run_enforces_sanity_first_gate(self):
        spec = {
            "trial_id": "T-0002",
            "candidate_id": "C01",
            "stage": "S2_falsify",
            "command": ["python3", "train.py", "--lr", "1e-4"],
            "seed": 42,
            "split": "val",
        }
        sp = self.ws / "spec.json"
        sp.write_text(json.dumps(spec), encoding="utf-8")

        # Without passing S1_sanity in ledger -> BLOCKED (exit 1)
        rc_blk, out_blk = self.run_cli("plan-run", "--hub", str(self.hub), "--trial-spec", str(sp))
        self.assertEqual(rc_blk, 1, out_blk)
        self.assertTrue(out_blk["gate_blocked"])
        self.assertIn("S1_sanity", out_blk["reason"])

        # Add passing S1_sanity entry for C01 -> ALLOWED (exit 0)
        (self.hub / "experiment_ledger.jsonl").write_text(
            json.dumps({"trial_id": "T-0001", "candidate_id": "C01", "stage": "S1_sanity", "status": "ok"}) + "\n",
            encoding="utf-8",
        )
        out_sh = self.ws / "run_t2.sh"
        rc_ok, out_ok = self.run_cli("plan-run", "--hub", str(self.hub), "--trial-spec", str(sp), "--out-script", str(out_sh))
        self.assertEqual(rc_ok, 0, out_ok)
        self.assertTrue(out_sh.is_file())
        self.assertIn("PYTHONHASHSEED=42", out_sh.read_text(encoding="utf-8"))

    def test_plan_run_shell_injection_quoting_and_slurm_sbatch(self):
        (self.hub / "experiment_ledger.jsonl").write_text(
            json.dumps({"trial_id": "T-S1", "candidate_id": "C01", "stage": "S1_sanity", "status": "ok"}) + "\n",
            encoding="utf-8",
        )
        spec = {
            "trial_id": "T-SLURM-1",
            "candidate_id": "C01",
            "stage": "S4_full_multiseed",
            "backend": "slurm",
            "partition": "gpu_a100",
            "gpus": 2,
            "time_limit": "02:00:00",
            "seed": 1337,
            "command": ["python3", "train.py", "--note", "a; rm -rf /; $(whoami)"],
            "env": {"DATA_TAG": "val; echo hacked"},
        }
        sp = self.ws / "slurm_spec.json"
        sp.write_text(json.dumps(spec), encoding="utf-8")
        sbatch_out = self.ws / "job.sbatch"
        rc, res = self.run_cli("plan-run", "--hub", str(self.hub), "--trial-spec", str(sp), "--out-script", str(sbatch_out))
        self.assertEqual(rc, 0, res)
        script = sbatch_out.read_text(encoding="utf-8")
        self.assertIn("#SBATCH --gres=gpu:2", script)
        self.assertIn("#SBATCH --partition=gpu_a100", script)
        # Dangerous metacharacters MUST be single-quoted safely by shlex.quote.
        self.assertIn("'a; rm -rf /; $(whoami)'", script)
        self.assertIn("export DATA_TAG='val; echo hacked'", script)

        # Unsafe trial_id rejected with exit 2.
        bad_spec = dict(spec, trial_id="T1; rm -rf /")
        sp.write_text(json.dumps(bad_spec), encoding="utf-8")
        rc_bad, _ = self.run_cli("plan-run", "--hub", str(self.hub), "--trial-spec", str(sp))
        self.assertEqual(rc_bad, 2)

    def test_wrap_cmd_ok_oom_nan_and_timeout(self):
        py = sys.executable

        # 1. Clean success
        log_ok = self.hub / "logs" / "ok.log"
        rc_ok, out_ok = self.run_cli(
            "wrap-cmd",
            "--trial-id",
            "T-OK",
            "--log",
            str(log_ok),
            "--cmd",
            f'{py} -c "print(\'step=1 loss=0.42\'); print(\'Training complete\')"',
            "--nan-abort",
            "--oom-abort",
        )
        self.assertEqual(rc_ok, 0, out_ok)
        self.assertEqual(out_ok["status"], "ok")
        self.assertEqual(len(out_ok["log_sha256"]), 64)

        # 2. Live CUDA OOM early abort (child tries to sleep 30s after OOM; must abort quickly!)
        log_oom = self.hub / "logs" / "oom.log"
        rc_oom, out_oom = self.run_cli(
            "wrap-cmd",
            "--trial-id",
            "T-OOM",
            "--log",
            str(log_oom),
            "--cmd",
            f'{py} -u -c "import time; print(\'RuntimeError: CUDA out of memory.\', flush=True); time.sleep(30)"',
            "--oom-abort",
        )
        self.assertEqual(rc_oom, 1, out_oom)
        self.assertEqual(out_oom["status"], "oom")
        self.assertLess(out_oom["wall_time_sec"], 5.0)

        # 3. Live NaN early abort
        log_nan = self.hub / "logs" / "nan.log"
        rc_nan, out_nan = self.run_cli(
            "wrap-cmd",
            "--trial-id",
            "T-NAN",
            "--log",
            str(log_nan),
            "--cmd",
            f'{py} -u -c "import time; print(\'step=5 loss=nan\', flush=True); time.sleep(30)"',
            "--nan-abort",
        )
        self.assertEqual(rc_nan, 1, out_nan)
        self.assertEqual(out_nan["status"], "nan_diverged")
        self.assertLess(out_nan["wall_time_sec"], 5.0)

        # 4. Wall-clock timeout early abort
        log_to = self.hub / "logs" / "to.log"
        rc_to, out_to = self.run_cli(
            "wrap-cmd",
            "--trial-id",
            "T-TO",
            "--log",
            str(log_to),
            "--cmd",
            f'{py} -u -c "import time; time.sleep(30)"',
            "--timeout-sec",
            "0.5",
        )
        self.assertEqual(rc_to, 1, out_to)
        self.assertEqual(out_to["status"], "timeout")
        self.assertLess(out_to["wall_time_sec"], 4.0)

    def test_watch_log_parses_metrics_oom_nan_and_completion(self):
        good_log = self.hub / "logs" / "good.log"
        good_log.write_text("epoch=1 loss=0.31 val_sr=64.25\nTraining complete\n", encoding="utf-8")
        rc, out = self.run_cli("watch-log", "--log", str(good_log))
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["detected_state"], "completed")
        self.assertAlmostEqual(out["last_metrics"]["val_sr"], 64.25, places=4)

        bad_log = self.hub / "logs" / "bad_mps.log"
        bad_log.write_text("step=1\nRuntimeError: MPS backend out of memory\n", encoding="utf-8")
        rc2, out2 = self.run_cli("watch-log", "--log", str(bad_log))
        self.assertEqual(rc2, 1, out2)
        self.assertEqual(out2["detected_state"], "oom")

    def test_clean_ckpts_defaults_to_dry_run_and_never_deletes_without_apply(self):
        ckpt_dir = self.ws / "ckpts"
        ckpt_dir.mkdir()
        files = {
            "epoch1_val_0.61.pt": b"a" * 100,
            "epoch2_val_0.75.pt": b"b" * 200,
            "epoch3_val_0.68.pt": b"c" * 150,
            "last.pt": b"d" * 120,
        }
        for name, data in files.items():
            (ckpt_dir / name).write_bytes(data)

        # Default (even without --dry-run) MUST NOT delete any files!
        rc, out = self.run_cli("clean-ckpts", "--dir", str(ckpt_dir), "--keep-top-k", "1")
        self.assertEqual(rc, 0, out)
        self.assertTrue(out["dry_run"])
        self.assertFalse(out["applied"])
        self.assertEqual(out["deleted"], [])
        self.assertEqual(len(out["keep"]), 2)  # best (0.75) + last.pt
        self.assertEqual(len(out["prune_candidates"]), 2)
        for name in files:
            self.assertTrue((ckpt_dir / name).is_file())

        # Conflicting flags --dry-run --apply rejected with exit 2
        rc_bad, _ = self.run_cli("clean-ckpts", "--dir", str(ckpt_dir), "--dry-run", "--apply")
        self.assertEqual(rc_bad, 2)

        # Explicit --apply deletes only pruned checkpoints
        rc_ap, out_ap = self.run_cli("clean-ckpts", "--dir", str(ckpt_dir), "--keep-top-k", "1", "--apply")
        self.assertEqual(rc_ap, 0, out_ap)
        self.assertTrue(out_ap["applied"])
        self.assertEqual(len(out_ap["deleted"]), 2)
        self.assertTrue((ckpt_dir / "epoch2_val_0.75.pt").is_file())
        self.assertTrue((ckpt_dir / "last.pt").is_file())
        self.assertFalse((ckpt_dir / "epoch1_val_0.61.pt").is_file())

    def test_plan_run_ssh_gpu_detached_and_test_limit_gate(self):
        (self.hub / "experiment_ledger.jsonl").write_text(
            json.dumps({"trial_id": "T-S1", "candidate_id": "C01", "stage": "S1_sanity", "status": "ok"}) + "\n",
            encoding="utf-8",
        )
        (self.hub / "experiment_charter.json").write_text(
            json.dumps({
                "evaluation_protocol": {"max_test_evals": 1},
                "goal_budget": {"require_human_approval_before_test_unlock": False},
            }),
            encoding="utf-8",
        )
        (self.hub / "goal_state.json").write_text(
            json.dumps({"counters": {"test_evals": 1}}),
            encoding="utf-8",
        )
        spec_test = {
            "trial_id": "T-SSH-TEST",
            "candidate_id": "C01",
            "stage": "S4_full_multiseed",
            "backend": "ssh-gpu",
            "ssh_host": "gpu-node",
            "seed": 42,
            "split": "test",
            "command": ["python3", "eval.py"],
        }
        sp = self.ws / "ssh_spec.json"
        sp.write_text(json.dumps(spec_test), encoding="utf-8")
        rc_blk, out_blk = self.run_cli("plan-run", "--hub", str(self.hub), "--trial-spec", str(sp))
        self.assertEqual(rc_blk, 1)
        self.assertIn("VETO_PHACKING_LIMIT", out_blk["reason"])

        # Switch to val split -> generates detached SSH nohup script
        spec_val = dict(spec_test, split="val", trial_id="T-SSH-VAL")
        sp.write_text(json.dumps(spec_val), encoding="utf-8")
        rc_ok, out_ok = self.run_cli("plan-run", "--hub", str(self.hub), "--trial-spec", str(sp))
        self.assertEqual(rc_ok, 0, out_ok)
        self.assertIn("ssh -o BatchMode=yes gpu-node", out_ok["script"])
        self.assertIn("nohup", out_ok["script"])

    def test_wrap_cmd_nan_patience_and_failed_exit_status(self):
        py = sys.executable
        log_p = self.hub / "logs" / "pat.log"
        # Single transient NaN tolerated when --nan-patience 2
        rc_ok, out_ok = self.run_cli(
            "wrap-cmd",
            "--trial-id",
            "T-PAT",
            "--log",
            str(log_p),
            "--cmd",
            f'{py} -c "print(\'step=1 loss=nan\'); print(\'step=2 loss=0.35\')"',
            "--nan-abort",
            "--nan-patience",
            "2",
        )
        self.assertEqual(rc_ok, 0, out_ok)
        self.assertEqual(out_ok["status"], "ok")

        # Non-zero exit without OOM/NaN -> status="failed"
        log_f = self.hub / "logs" / "fail.log"
        rc_f, out_f = self.run_cli(
            "wrap-cmd",
            "--trial-id",
            "T-FAIL",
            "--log",
            str(log_f),
            "--cmd",
            f'{py} -c "import sys; print(\'ValueError: bad shape\'); sys.exit(3)"',
            "--nan-abort",
            "--oom-abort",
        )
        self.assertEqual(rc_f, 1, out_f)
        self.assertEqual(out_f["status"], "failed")
        self.assertEqual(out_f["exit_code"], 3)

    def test_watch_log_ssh_and_slurm_mocked(self):
        def fake_remote(cmd, timeout=15):
            if cmd[0] == "squeue":
                return 0, "", ""
            if cmd[0] == "sacct":
                return 0, "COMPLETED|\n", ""
            if cmd[0] == "ssh":
                return 0, "epoch=10 val_sr=68.4\n", ""
            return 1, "", "err"

        with mock.patch.object(exec_mod, "_run_probe_cmd", side_effect=fake_remote):
            rc, res = self.run_inproc("watch-log", "--log", "/remote/run.log", "--ssh", "gpu-node", "--slurm-job", "12345")
        self.assertEqual(rc, 0, res)
        self.assertEqual(res["detected_state"], "completed")
        self.assertEqual(res["slurm_state"], "COMPLETED")
        self.assertAlmostEqual(res["last_metrics"]["val_sr"], 68.4, places=3)

        def fake_slurm_oom(cmd, timeout=15):
            if cmd[0] == "squeue":
                return 0, "", ""
            if cmd[0] == "sacct":
                return 0, "OUT_OF_MEMORY|\n", ""
            return 0, "epoch=1 loss=0.5\n", ""

        local_log = self.hub / "logs" / "slurm_oom.log"
        local_log.write_text("epoch=1 loss=0.5\n", encoding="utf-8")
        with mock.patch.object(exec_mod, "_run_probe_cmd", side_effect=fake_slurm_oom):
            rc2, res2 = self.run_inproc("watch-log", "--log", str(local_log), "--slurm-job", "99999")
        self.assertEqual(rc2, 1, res2)
        self.assertEqual(res2["detected_state"], "oom")

    def test_probe_invalid_margin_and_ssh_failure(self):
        rc_neg, _ = self.run_cli("probe", "--vram-margin-gb", "-1.0")
        self.assertEqual(rc_neg, 2)

        with mock.patch.object(exec_mod, "_run_probe_cmd", return_value=(255, "", "Permission denied")):
            rc_ssh, res_ssh = self.run_inproc("probe", "--ssh", "dead-host")
        self.assertEqual(rc_ssh, 1)
        self.assertFalse(res_ssh["ok"])

    def test_clean_ckpts_custom_metric_pattern_no_keep_last_and_missing_dir(self):
        d = self.ws / "ckpts_custom"
        d.mkdir()
        (d / "model_ep1_fid=12.4.pth").write_bytes(b"1" * 50)
        (d / "model_ep2_fid=18.9.pth").write_bytes(b"2" * 50)
        (d / "last.pth").write_bytes(b"3" * 50)
        rc, out = self.run_cli(
            "clean-ckpts",
            "--dir",
            str(d),
            "--keep-top-k",
            "1",
            "--metric-pattern",
            r"fid=([0-9.]+)",
            "--no-keep-last",
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(out["keep"]), 1)
        self.assertTrue(out["keep"][0].endswith("model_ep2_fid=18.9.pth"))
        self.assertEqual(len(out["prune_candidates"]), 2)

        rc_miss, _ = self.run_cli("clean-ckpts", "--dir", str(self.ws / "nonexistent_dir"))
        self.assertEqual(rc_miss, 2)

    def test_v11_plan_run_s2_full_ablation_enforces_s1_sanity_first(self):
        spec = {
            "trial_id": "T-S2FULL-1",
            "candidate_id": "C01",
            "stage": "S2_full_ablation",
            "full_training": True,
            "command": ["python3", "train_full.py", "--ablation", "modA"],
            "seed": 42,
            "split": "val",
        }
        sp = self.ws / "s2_full_spec.json"
        sp.write_text(json.dumps(spec), encoding="utf-8")

        # Blocked before passing S1_sanity smoke check
        rc_blk, out_blk = self.run_cli("plan-run", "--hub", str(self.hub), "--trial-spec", str(sp))
        self.assertEqual(rc_blk, 1, out_blk)
        self.assertTrue(out_blk["gate_blocked"])
        self.assertIn("S1_sanity", out_blk["reason"])

        # Allowed immediately after passing S1_sanity smoke check
        (self.hub / "experiment_ledger.jsonl").write_text(
            json.dumps({"trial_id": "T-S1", "candidate_id": "C01", "stage": "S1_sanity", "status": "ok", "full_training": False}) + "\n",
            encoding="utf-8",
        )
        rc_ok, out_ok = self.run_cli("plan-run", "--hub", str(self.hub), "--trial-spec", str(sp))
        self.assertEqual(rc_ok, 0, out_ok)
        self.assertEqual(out_ok["stage"], "S2_full_ablation")
        self.assertIn("train_full.py", out_ok["script"])

    def test_v11_plan_run_blocks_full_training_false_under_full_train_first(self):
        (self.hub / "experiment_ledger.jsonl").write_text(
            json.dumps({"trial_id": "T-S1", "candidate_id": "C01", "stage": "S1_sanity", "status": "ok"}) + "\n",
            encoding="utf-8",
        )
        (self.hub / "experiment_charter.json").write_text(
            json.dumps({"experiment_mode": "full_train_first"}),
            encoding="utf-8",
        )
        sp = self.ws / "nonfull.json"
        sp.write_text(
            json.dumps({
                "trial_id": "T-NONFULL",
                "candidate_id": "C01",
                "stage": "S2_full_ablation",
                "full_training": False,
                "command": ["python3", "train_proxy.py"],
                "seed": 42,
            }),
            encoding="utf-8",
        )
        rc_blk, out_blk = self.run_cli("plan-run", "--hub", str(self.hub), "--trial-spec", str(sp))
        self.assertEqual(rc_blk, 1, out_blk)
        self.assertIn("FULL_TRAINING_REQUIRED", out_blk["reason"])

        # Invalid non-bool full_training -> exit 2
        sp.write_text(
            json.dumps({
                "trial_id": "T-BADBOOL",
                "candidate_id": "C01",
                "stage": "S2_full_ablation",
                "full_training": "yes",
                "command": ["python3", "train.py"],
                "seed": 42,
            }),
            encoding="utf-8",
        )
        rc_bad, _ = self.run_cli("plan-run", "--hub", str(self.hub), "--trial-spec", str(sp))
        self.assertEqual(rc_bad, 2)

    def test_v11_plan_run_proxy_then_full_allows_s2_falsify_non_full(self):
        (self.hub / "experiment_ledger.jsonl").write_text(
            json.dumps({"trial_id": "T-S1", "candidate_id": "C01", "stage": "S1_sanity", "status": "ok"}) + "\n",
            encoding="utf-8",
        )
        (self.hub / "experiment_charter.json").write_text(
            json.dumps({"experiment_mode": "proxy_then_full"}),
            encoding="utf-8",
        )
        sp = self.ws / "proxy_spec.json"
        sp.write_text(
            json.dumps({
                "trial_id": "T-PROXY",
                "candidate_id": "C01",
                "stage": "S2_falsify",
                "full_training": False,
                "command": ["python3", "train_proxy.py"],
                "seed": 42,
            }),
            encoding="utf-8",
        )
        rc_ok, out_ok = self.run_cli("plan-run", "--hub", str(self.hub), "--trial-spec", str(sp))
        self.assertEqual(rc_ok, 0, out_ok)
        self.assertEqual(out_ok["stage"], "S2_falsify")


if __name__ == "__main__":
    unittest.main()
