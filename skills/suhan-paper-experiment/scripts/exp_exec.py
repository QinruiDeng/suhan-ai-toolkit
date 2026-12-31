#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compute backend abstraction, sanity-first planner & OOM/NaN execution wrapper (v1.1).

Pure Python 3.9+ stdlib only. Zero third-party dependencies (never imports PyTorch).
Exit codes: 0 = pass/success, 1 = gate block or runtime/oom/nan/timeout failure, 2 = invalid input.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import select
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from typing import Any

SCHEMA_VERSION = "1.0"
TRIAL_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,80}$")
SANITY_REQUIRED_STAGES = frozenset((
    "S2_full_ablation",
    "S2_falsify",
    "S3_compat",
    "S4_full_multiseed",
    "S5_ablation_stress",
))
FULL_TRAINING_REQUIRED_STAGES = frozenset((
    "S2_full_ablation",
    "S3_compat",
    "S4_full_multiseed",
    "S5_ablation_stress",
))
VALID_STAGES = (
    "S0_baseline",
    "S1_sanity",
    "S2_full_ablation",
    "S2_falsify",
    "S3_compat",
    "S4_full_multiseed",
    "S5_ablation_stress",
)
CKPT_EXTS = frozenset((".pt", ".pth", ".ckpt", ".safetensors", ".bin"))

OOM_RE = re.compile(
    r"CUDA out of memory|torch\.OutOfMemoryError|\bOutOfMemoryError\b|"
    r"CUBLAS_STATUS_ALLOC_FAILED|MPS backend out of memory|"
    r"RuntimeError:[^\n]*out of memory",
    re.I,
)
NAN_RE = re.compile(
    r"(?:loss|grad_?norm|reward|kl|objective)\s*[:=]\s*[+-]?(?:nan|inf(?:inity)?)\b|"
    r"\bdetected\s+(?:nan|inf)\b|\b(?:nan|inf)\s+in\s+(?:loss|gradients?)\b",
    re.I,
)
COMPLETE_RE = re.compile(
    r"\b(?:training\s+complete|evaluation\s+complete|eval\s+complete|finished\s+training|all\s+done)\b",
    re.I,
)
METRIC_KV_RE = re.compile(
    r"\b([a-zA-Z][a-zA-Z0-9_/-]{1,32})\s*[:=]\s*([+-]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?)\b"
)
SCORE_NAME_RE = re.compile(r"(?:score|val|acc|f1|miou|psnr|sr|spl|metric)[_=-]?([0-9]+(?:\.[0-9]+)?)", re.I)


class InputError(ValueError):
    """Raised on bad arguments or schema errors (exit 2)."""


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
    p = Path(arg).expanduser()
    if not p.is_file():
        raise InputError(f"{label} file not found: {p}")
    return strict_json_loads(p.read_text(encoding="utf-8"), label=str(p))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def write_atomic_text(path: Path, content: str, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        if mode is not None:
            os.chmod(tmp_path, mode)
        os.replace(str(tmp_path), str(path))
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def write_atomic_json(path: Path, obj: Any) -> None:
    write_atomic_text(path, json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def _run_probe_cmd(cmd: list[str], timeout: int = 15) -> tuple[int, str, str]:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        return 127, "", str(exc)


def _parse_nvidia_smi(stdout: str, vram_margin_gb: float) -> dict[str, Any] | None:
    gpus: list[tuple[str, float]] = []
    for raw in stdout.splitlines():
        line = raw.strip()
        if not line or "," not in line:
            continue
        name, mem_str = [part.strip() for part in line.split(",", 1)]
        mem_token = mem_str.split()[0]
        try:
            mem_mib = float(mem_token)
        except ValueError:
            continue
        gpus.append((name, mem_mib / 1024.0))
    if not gpus:
        return None
    min_vram_gb = min(m for _, m in gpus)
    safe_ceiling = max(0.0, round(min_vram_gb - vram_margin_gb, 2))
    return {
        "gpu_model": gpus[0][0],
        "num_gpus": len(gpus),
        "vram_per_gpu_gb": round(min_vram_gb, 2),
        "safe_vram_ceiling_gb": safe_ceiling,
        "vram_margin_gb": vram_margin_gb,
        "note": "Single-GPU safe watermark (multi-GPU VRAM is never summed)",
    }


def cmd_probe(args: argparse.Namespace) -> int:
    margin = float(args.vram_margin_gb)
    if not math.isfinite(margin) or margin < 0.0:
        raise InputError("--vram-margin-gb must be a finite number >= 0")

    nvidia_cmd = ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"]
    profile: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "probed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "backend": "local-cpu",
        "hardware": {
            "gpu_model": None,
            "num_gpus": 0,
            "vram_per_gpu_gb": 0.0,
            "safe_vram_ceiling_gb": 0.0,
            "vram_margin_gb": margin,
            "cpu_cores": os.cpu_count() or 1,
        },
        "remote": None,
        "slurm": None,
    }

    if args.slurm:
        sinfo_cmd = ["sinfo", "-h", "-o", "%P|%a|%G|%D"]
        if args.ssh:
            sinfo_cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", args.ssh, " ".join(shlex.quote(c) for c in sinfo_cmd)]
        rc, out, err = _run_probe_cmd(sinfo_cmd)
        if rc != 0:
            res = {"ok": False, "backend": "slurm", "error": err or "sinfo probe failed"}
            _emit(res, args.json, lambda r: f"[FAIL] Slurm probe failed: {r['error']}")
            return 1
        partitions = []
        for ln in out.splitlines():
            parts = [p.strip() for p in ln.split("|")]
            if len(parts) >= 4:
                partitions.append({"partition": parts[0].rstrip("*"), "avail": parts[1], "gres": parts[2], "nodes": parts[3]})
        profile["backend"] = "slurm"
        profile["slurm"] = {"partitions": partitions, "launcher": "sbatch", "distributed_launcher": "torchrun"}
        if args.ssh:
            profile["remote"] = {"host_alias": args.ssh}
        # Best-effort GPU query on login/target host.
        q_cmd = nvidia_cmd if not args.ssh else ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", args.ssh, " ".join(nvidia_cmd)]
        nrc, nout, _ = _run_probe_cmd(q_cmd)
        parsed = _parse_nvidia_smi(nout, margin) if nrc == 0 else None
        if parsed:
            profile["hardware"].update(parsed)
    elif args.ssh:
        ssh_cmd = [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=10",
            args.ssh,
            "nvidia-smi --query-gpu=name,memory.total --format=csv,noheader,nounits",
        ]
        rc, out, err = _run_probe_cmd(ssh_cmd)
        if rc != 0:
            res = {"ok": False, "backend": "ssh-gpu", "host": args.ssh, "error": err or "ssh nvidia-smi probe failed"}
            _emit(res, args.json, lambda r: f"[FAIL] SSH probe failed on {args.ssh}: {r['error']}")
            return 1
        parsed = _parse_nvidia_smi(out, margin)
        if not parsed:
            res = {"ok": False, "backend": "ssh-gpu", "host": args.ssh, "error": "no GPUs parsed from remote nvidia-smi"}
            _emit(res, args.json, lambda r: f"[FAIL] {r['error']}")
            return 1
        profile["backend"] = "ssh-gpu"
        profile["hardware"].update(parsed)
        profile["remote"] = {"host_alias": args.ssh, "ssh_control_master": True}
    else:
        rc, out, _ = _run_probe_cmd(nvidia_cmd)
        parsed = _parse_nvidia_smi(out, margin) if rc == 0 else None
        if parsed:
            profile["backend"] = "local-cuda"
            profile["hardware"].update(parsed)
        elif platform.system() == "Darwin" and platform.machine() == "arm64":
            mem_rc, mem_out, _ = _run_probe_cmd(["sysctl", "-n", "hw.memsize"])
            ram_gb = round(int(mem_out) / (1024 ** 3), 2) if mem_rc == 0 and mem_out.isdigit() else 16.0
            safe_mps = max(0.0, round(min(ram_gb * 0.65, ram_gb - margin), 2))
            profile["backend"] = "local-mps"
            profile["hardware"].update({
                "gpu_model": "Apple Silicon MPS",
                "num_gpus": 1,
                "vram_per_gpu_gb": ram_gb,
                "safe_vram_ceiling_gb": safe_mps,
                "note": "Unified memory MPS conservative watermark",
            })
        else:
            profile["backend"] = "local-cpu"

    if args.out:
        out_path = Path(args.out).expanduser().resolve()
        write_atomic_json(out_path, profile)
        profile["out_path"] = str(out_path)

    result = {"ok": True, **profile}
    _emit(
        result,
        args.json,
        lambda r: (
            f"[OK] Backend={r['backend']} gpu={r['hardware']['gpu_model']} x{r['hardware']['num_gpus']} "
            f"safe_vram_ceiling={r['hardware']['safe_vram_ceiling_gb']} GiB"
        ),
    )
    return 0


def _load_ledger_entries_if_any(hub: Path) -> list[dict[str, Any]]:
    ledger = hub / "experiment_ledger.jsonl"
    if not ledger.is_file():
        return []
    rows = []
    for ln in ledger.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            rows.append(strict_json_loads(ln, label=str(ledger)))
    return rows


def cmd_plan_run(args: argparse.Namespace) -> int:
    hub = Path(args.hub).expanduser().resolve()
    spec = load_json_arg(args.trial_spec, label="trial_spec")
    if not isinstance(spec, dict):
        raise InputError("trial_spec must be a JSON object")

    for req in ("trial_id", "candidate_id", "stage", "command", "seed"):
        if req not in spec:
            raise InputError(f"trial_spec missing required key: {req}")

    trial_id = str(spec["trial_id"])
    if not TRIAL_ID_RE.fullmatch(trial_id):
        raise InputError(f"Unsafe or invalid trial_id: {trial_id!r}")
    stage = str(spec["stage"])
    if stage not in VALID_STAGES:
        raise InputError(f"Invalid stage in trial_spec: {stage!r}")
    seed = spec["seed"]
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise InputError("trial_spec.seed must be an integer")
    split = str(spec.get("split", "val"))
    if split not in ("train", "val", "test"):
        raise InputError(f"Invalid split in trial_spec: {split!r}")
    if "full_training" in spec and spec["full_training"] is not None:
        if not isinstance(spec["full_training"], bool):
            raise InputError("trial_spec.full_training must be a boolean")

    raw_cmd = spec["command"]
    if isinstance(raw_cmd, list) and raw_cmd and all(isinstance(x, str) for x in raw_cmd):
        cmd_argv = list(raw_cmd)
    elif isinstance(raw_cmd, str) and raw_cmd.strip():
        cmd_argv = shlex.split(raw_cmd)
    else:
        raise InputError("trial_spec.command must be a non-empty string or list of strings")

    # Sanity-check-first hard gate before S2+.
    ledger_rows = _load_ledger_entries_if_any(hub)
    if stage in SANITY_REQUIRED_STAGES:
        has_sanity = any(
            r.get("stage") == "S1_sanity"
            and r.get("status") == "ok"
            and r.get("candidate_id") == spec["candidate_id"]
            for r in ledger_rows
        )
        if not has_sanity:
            res = {
                "ok": False,
                "gate_blocked": True,
                "reason": f"Sanity-check-first gate: passing S1_sanity required for candidate {spec['candidate_id']!r} before {stage}",
                "required_stage": "S1_sanity",
                "candidate_id": spec["candidate_id"],
            }
            _emit(res, args.json, lambda r: f"[BLOCKED] {r['reason']}")
            return 1

    # Optional charter-level full_training & test split governance.
    charter_path = hub / "experiment_charter.json"
    state_path = hub / "goal_state.json"
    charter_obj: dict[str, Any] = {}
    if charter_path.is_file():
        loaded_charter = strict_json_loads(charter_path.read_text(encoding="utf-8"), label=str(charter_path))
        if isinstance(loaded_charter, dict):
            charter_obj = loaded_charter

    if spec.get("full_training") is False and stage in FULL_TRAINING_REQUIRED_STAGES:
        exp_mode = charter_obj.get("experiment_mode", "full_train_first")
        if exp_mode == "full_train_first" or stage == "S2_full_ablation":
            res = {
                "ok": False,
                "gate_blocked": True,
                "reason": (
                    f"FULL_TRAINING_REQUIRED: full_training=false is forbidden for stage {stage} "
                    f"under experiment_mode={exp_mode!r}"
                ),
                "stage": stage,
                "candidate_id": spec["candidate_id"],
            }
            _emit(res, args.json, lambda r: f"[BLOCKED] {r['reason']}")
            return 1

    if split == "test" and charter_obj and state_path.is_file():
        charter = charter_obj
        state = strict_json_loads(state_path.read_text(encoding="utf-8"), label=str(state_path))
        max_test = charter["evaluation_protocol"]["max_test_evals"]
        used_test = state["counters"]["test_evals"]
        if used_test >= max_test:
            res = {
                "ok": False,
                "gate_blocked": True,
                "reason": f"Hold-out test eval ceiling reached ({used_test}/{max_test}) (VETO_PHACKING_LIMIT)",
            }
            _emit(res, args.json, lambda r: f"[BLOCKED] {r['reason']}")
            return 1
        if charter["goal_budget"].get("require_human_approval_before_test_unlock", False) and not state.get("test_unlocked", False):
            res = {
                "ok": False,
                "gate_blocked": True,
                "reason": "Hold-out test split requires explicit human unlock (PAUSED_FOR_TEST_UNLOCK)",
            }
            _emit(res, args.json, lambda r: f"[BLOCKED] {r['reason']}")
            return 1

    # Determine backend from compute_profile.json or spec override.
    profile_path = hub / "compute_profile.json"
    profile = strict_json_loads(profile_path.read_text(encoding="utf-8"), label=str(profile_path)) if profile_path.is_file() else {}
    backend = str(spec.get("backend") or profile.get("backend") or "local-cpu")
    work_dir = str(spec.get("work_dir") or hub.parent)
    log_path = str(spec.get("log_path") or (hub / "logs" / f"{trial_id}.log"))

    if "\n" in log_path or "\r" in log_path:
        raise InputError("trial_spec.log_path must not contain newline characters")

    env_map: dict[str, str] = {
        "PYTHONHASHSEED": str(seed),
        "CUBLAS_WORKSPACE_CONFIG": ":4096:8",
        "EXP_TRIAL_ID": trial_id,
        "EXP_SEED": str(seed),
    }
    if spec.get("cuda_visible_devices") is not None:
        env_map["CUDA_VISIBLE_DEVICES"] = str(spec["cuda_visible_devices"])
    for k, v in (spec.get("env") or {}).items():
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", str(k)):
            raise InputError(f"Invalid environment variable name: {k!r}")
        env_map[str(k)] = str(v)

    quoted_cmd = " ".join(shlex.quote(tok) for tok in cmd_argv)
    export_lines = [f"export {k}={shlex.quote(v)}" for k, v in sorted(env_map.items())]

    if backend == "slurm":
        partition = str(spec.get("partition") or "gpu")
        gpus = int(spec.get("gpus") or 1)
        time_limit = str(spec.get("time_limit") or "04:00:00")
        cpus = int(spec.get("cpus_per_task") or 4)
        mem = str(spec.get("mem") or "32G")
        if not re.fullmatch(r"[A-Za-z0-9._-]+", partition):
            raise InputError(f"Invalid Slurm partition: {partition!r}")
        if not re.fullmatch(r"[0-9:-]+", time_limit):
            raise InputError(f"Invalid Slurm time_limit: {time_limit!r}")
        if not re.fullmatch(r"[0-9]+[MGTP]?", mem):
            raise InputError(f"Invalid Slurm mem: {mem!r}")
        script_lines = [
            "#!/usr/bin/env bash",
            f"#SBATCH --job-name={trial_id}",
            f"#SBATCH --partition={partition}",
            f"#SBATCH --gres=gpu:{gpus}",
            f"#SBATCH --cpus-per-task={cpus}",
            f"#SBATCH --mem={mem}",
            f"#SBATCH --time={time_limit}",
            f"#SBATCH --output={log_path}",
            f"#SBATCH --error={log_path}",
            "set -euo pipefail",
            f"cd {shlex.quote(work_dir)}",
            *export_lines,
            quoted_cmd,
        ]
        script_text = "\n".join(script_lines) + "\n"
        launch_hint = f"sbatch --parsable {shlex.quote(args.out_script)}" if args.out_script else "sbatch --parsable <script.sbatch>"
    elif backend == "ssh-gpu":
        host = str(spec.get("ssh_host") or (profile.get("remote") or {}).get("host_alias") or "")
        if not host or not re.fullmatch(r"[A-Za-z0-9._@-]+", host):
            raise InputError(f"Valid ssh_host required for ssh-gpu backend (got {host!r})")
        pid_path = f"{log_path}.pid"
        remote_body = " && ".join([
            f"cd {shlex.quote(work_dir)}",
            *export_lines,
            f"mkdir -p {shlex.quote(str(Path(log_path).parent))}",
            f"nohup {quoted_cmd} > {shlex.quote(log_path)} 2>&1 < /dev/null & echo $! > {shlex.quote(pid_path)}",
        ])
        script_text = "\n".join([
            "#!/usr/bin/env bash",
            "set -euo pipefail",
            f"ssh -o BatchMode=yes {shlex.quote(host)} {shlex.quote(remote_body)}",
        ]) + "\n"
        launch_hint = f"bash {shlex.quote(args.out_script)}" if args.out_script else "bash <script.sh>"
    else:
        script_lines = [
            "#!/usr/bin/env bash",
            "set -euo pipefail",
            f"cd {shlex.quote(work_dir)}",
            *export_lines,
            f"mkdir -p {shlex.quote(str(Path(log_path).parent))}",
            quoted_cmd,
        ]
        script_text = "\n".join(script_lines) + "\n"
        launch_hint = f"bash {shlex.quote(args.out_script)}" if args.out_script else "bash <script.sh>"

    out_script_path = None
    if args.out_script:
        p = Path(args.out_script).expanduser().resolve()
        write_atomic_text(p, script_text, mode=0o755)
        out_script_path = str(p)

    result = {
        "ok": True,
        "gate_blocked": False,
        "trial_id": trial_id,
        "stage": stage,
        "backend": backend,
        "log_path": log_path,
        "out_script": out_script_path,
        "launch_hint": launch_hint,
        "script": script_text,
    }
    _emit(result, args.json, lambda r: f"[OK] Planned {r['trial_id']} ({r['stage']}, backend={r['backend']}) -> {r['launch_hint']}")
    return 0


def _terminate_process_group(proc: subprocess.Popen[str]) -> None:
    if proc.poll() is not None:
        return
    try:
        pgid = os.getpgid(proc.pid)
        os.killpg(pgid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            proc.terminate()
        except OSError:
            pass
    deadline = time.monotonic() + 2.0
    while proc.poll() is None and time.monotonic() < deadline:
        time.sleep(0.05)
    if proc.poll() is None:
        try:
            pgid = os.getpgid(proc.pid)
            os.killpg(pgid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            try:
                proc.kill()
            except OSError:
                pass
        try:
            proc.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            pass


def cmd_wrap_cmd(args: argparse.Namespace) -> int:
    if not TRIAL_ID_RE.fullmatch(args.trial_id):
        raise InputError(f"Invalid --trial-id: {args.trial_id!r}")
    if args.timeout_sec is not None and args.timeout_sec <= 0:
        raise InputError("--timeout-sec must be positive")
    if args.nan_patience < 1:
        raise InputError("--nan-patience must be >= 1")

    log_path = Path(args.log).expanduser().resolve()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    cwd = Path(args.cwd).expanduser().resolve() if args.cwd else None

    start = time.monotonic()
    status = "ok"
    trigger_line: str | None = None
    nan_hits = 0

    proc = subprocess.Popen(
        args.cmd,
        shell=True,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=0,
        start_new_session=True,
    )

    assert proc.stdout is not None
    fd = proc.stdout.fileno()
    buf = ""
    aborted_reason: str | None = None

    try:
        with log_path.open("w", encoding="utf-8") as log_fh:
            while True:
                elapsed = time.monotonic() - start
                if args.timeout_sec is not None and elapsed >= args.timeout_sec:
                    aborted_reason = "timeout"
                    trigger_line = f"wall_time_sec exceeded timeout ({args.timeout_sec}s)"
                    log_fh.write(f"\n[exp_exec] ABORT: {trigger_line}\n")
                    log_fh.flush()
                    _terminate_process_group(proc)
                    break

                wait_slice = 0.2
                if args.timeout_sec is not None:
                    wait_slice = max(0.02, min(0.2, args.timeout_sec - elapsed))

                ready, _, _ = select.select([fd], [], [], wait_slice)
                if ready:
                    chunk = os.read(fd, 4096)
                    if not chunk:
                        break
                    text = chunk.decode("utf-8", errors="replace")
                    log_fh.write(text)
                    log_fh.flush()
                    buf += text
                    while "\n" in buf:
                        line, buf = buf.split("\n", 1)
                        if args.oom_abort and OOM_RE.search(line):
                            aborted_reason = "oom"
                            trigger_line = line.strip()
                            log_fh.write(f"\n[exp_exec] ABORT(oom): {trigger_line}\n")
                            log_fh.flush()
                            _terminate_process_group(proc)
                            break
                        if args.nan_abort and NAN_RE.search(line):
                            nan_hits += 1
                            if nan_hits >= args.nan_patience:
                                aborted_reason = "nan_diverged"
                                trigger_line = line.strip()
                                log_fh.write(f"\n[exp_exec] ABORT(nan_diverged): {trigger_line}\n")
                                log_fh.flush()
                                _terminate_process_group(proc)
                                break
                    if aborted_reason:
                        break
                elif proc.poll() is not None:
                    rest = os.read(fd, 65536)
                    if rest:
                        text = rest.decode("utf-8", errors="replace")
                        log_fh.write(text)
                        log_fh.flush()
                        buf += text
                    break

            if not aborted_reason and buf.strip():
                if args.oom_abort and OOM_RE.search(buf):
                    aborted_reason = "oom"
                    trigger_line = buf.strip()
                elif args.nan_abort and NAN_RE.search(buf):
                    nan_hits += 1
                    if nan_hits >= args.nan_patience:
                        aborted_reason = "nan_diverged"
                        trigger_line = buf.strip()
    finally:
        if proc.stdout is not None:
            proc.stdout.close()
        proc.wait()
    wall_time_sec = round(time.monotonic() - start, 4)
    exit_code = proc.returncode

    if aborted_reason:
        status = aborted_reason
    elif exit_code == 0:
        status = "ok"
    else:
        status = "failed"

    log_sha = sha256_file(log_path)
    result = {
        "ok": status == "ok",
        "trial_id": args.trial_id,
        "status": status,
        "exit_code": exit_code,
        "trigger_line": trigger_line,
        "wall_time_sec": wall_time_sec,
        "log_path": str(log_path),
        "log_sha256": log_sha,
    }
    _emit(
        result,
        args.json,
        lambda r: f"[{r['status'].upper()}] trial={r['trial_id']} rc={r['exit_code']} wall={r['wall_time_sec']}s log={r['log_path']}",
    )
    return 0 if status == "ok" else 1


def _parse_log_signals(text: str, tail_lines: int) -> dict[str, Any]:
    lines = text.splitlines()
    oom_lines = [ln.strip() for ln in lines if OOM_RE.search(ln)]
    nan_lines = [ln.strip() for ln in lines if NAN_RE.search(ln)]
    complete_lines = [ln.strip() for ln in lines if COMPLETE_RE.search(ln)]
    last_metrics: dict[str, float] = {}
    for ln in lines[-max(tail_lines, 50) :]:
        for key, val in METRIC_KV_RE.findall(ln):
            try:
                num = float(val)
            except ValueError:
                continue
            if math.isfinite(num):
                last_metrics[key] = num
    return {
        "line_count": len(lines),
        "oom_lines": oom_lines[-10:],
        "nan_lines": nan_lines[-10:],
        "complete_markers": complete_lines[-5:],
        "last_metrics": last_metrics,
        "tail": lines[-tail_lines:],
    }


def cmd_watch_log(args: argparse.Namespace) -> int:
    if args.tail_lines < 1:
        raise InputError("--tail-lines must be >= 1")

    slurm_state = None
    if args.slurm_job:
        rc, out, _ = _run_probe_cmd(["squeue", "-j", str(args.slurm_job), "-h", "-o", "%T|%M"])
        if rc == 0 and out:
            slurm_state = out.splitlines()[0].split("|", 1)[0].strip()
        else:
            arc, aout, _ = _run_probe_cmd(["sacct", "-j", str(args.slurm_job), "-n", "-o", "State", "-P"])
            if arc == 0 and aout:
                slurm_state = aout.splitlines()[0].strip().split("|", 1)[0]

    if args.ssh:
        remote_cmd = f"tail -n {args.tail_lines} {shlex.quote(args.log)}"
        rc, out, err = _run_probe_cmd(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", args.ssh, remote_cmd])
        if rc != 0:
            raise InputError(f"Failed fetching remote log {args.log} on {args.ssh}: {err}")
        log_text = out
    else:
        log_path = Path(args.log).expanduser().resolve()
        if not log_path.is_file():
            raise InputError(f"Log file not found: {log_path}")
        log_text = log_path.read_text(encoding="utf-8", errors="replace")

    parsed = _parse_log_signals(log_text, args.tail_lines)
    if parsed["oom_lines"]:
        detected = "oom"
    elif parsed["nan_lines"]:
        detected = "nan_diverged"
    elif slurm_state and slurm_state.upper() in ("FAILED", "TIMEOUT", "OUT_OF_MEMORY", "CANCELLED"):
        detected = "oom" if slurm_state.upper() == "OUT_OF_MEMORY" else "failed"
    elif parsed["complete_markers"] or (slurm_state and slurm_state.upper() == "COMPLETED"):
        detected = "completed"
    elif slurm_state and slurm_state.upper() in ("RUNNING", "PENDING", "CONFIGURING"):
        detected = "running"
    else:
        detected = "running" if parsed["line_count"] > 0 else "unknown"

    healthy = detected in ("running", "completed", "unknown")
    result = {
        "ok": healthy,
        "log": args.log,
        "detected_state": detected,
        "slurm_state": slurm_state,
        **parsed,
    }
    _emit(result, args.json, lambda r: f"[{r['detected_state'].upper()}] {r['log']} (lines={r['line_count']})")
    return 0 if healthy else 1


def _ckpt_score(path: Path, metric_re: re.Pattern[str]) -> tuple[int, float, float]:
    m = metric_re.search(path.stem)
    mtime = path.stat().st_mtime
    if m:
        try:
            return (1, float(m.group(1).rstrip(".")), mtime)
        except ValueError:
            pass
    return (0, 0.0, mtime)


def cmd_clean_ckpts(args: argparse.Namespace) -> int:
    if args.dry_run and args.apply:
        raise InputError("Cannot pass both --dry-run and --apply")
    if args.keep_top_k < 0:
        raise InputError("--keep-top-k must be >= 0")

    root = Path(args.dir).expanduser().resolve()
    if not root.is_dir():
        raise InputError(f"Checkpoint directory not found: {root}")

    try:
        metric_re = re.compile(args.metric_pattern, re.I) if args.metric_pattern else SCORE_NAME_RE
    except re.error as exc:
        raise InputError(f"Invalid --metric-pattern regex: {exc}") from exc

    ckpts = sorted(p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in CKPT_EXTS)
    keep_set: set[Path] = set()
    scored_pool: list[Path] = []

    for p in ckpts:
        low = p.name.lower()
        if args.keep_last and any(tok in low for tok in ("last", "latest", "final")):
            keep_set.add(p)
        else:
            scored_pool.append(p)

    scored_pool.sort(key=lambda p: _ckpt_score(p, metric_re), reverse=True)
    for p in scored_pool[: args.keep_top_k]:
        keep_set.add(p)

    prune = [p for p in ckpts if p not in keep_set]
    reclaim_bytes = sum(p.stat().st_size for p in prune)

    deleted: list[str] = []
    applied = bool(args.apply)
    if applied:
        for p in prune:
            p.unlink()
            deleted.append(str(p))

    result = {
        "ok": True,
        "dir": str(root),
        "dry_run": not applied,
        "applied": applied,
        "keep_top_k": args.keep_top_k,
        "keep_last": args.keep_last,
        "keep": [str(p) for p in sorted(keep_set)],
        "prune_candidates": [str(p) for p in sorted(prune)],
        "deleted": deleted,
        "reclaimable_bytes": reclaim_bytes,
    }
    _emit(
        result,
        args.json,
        lambda r: (
            f"[{'APPLIED' if r['applied'] else 'DRY-RUN'}] keep={len(r['keep'])} "
            f"prune={len(r['prune_candidates'])} reclaimable={r['reclaimable_bytes']} bytes"
        ),
    )
    return 0


def _emit(payload: dict[str, Any], as_json: bool, summary_fn: Any) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False))
    else:
        print(summary_fn(payload))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_pr = sub.add_parser("probe", help="Probe local/SSH/Slurm compute backend without importing PyTorch")
    p_pr.add_argument("--ssh", help="Optional remote SSH host alias")
    p_pr.add_argument("--slurm", action="store_true", help="Probe Slurm cluster via sinfo")
    p_pr.add_argument("--vram-margin-gb", type=float, default=3.0)
    p_pr.add_argument("--out", help="Optional output compute_profile.json path")
    p_pr.add_argument("--json", action="store_true")

    p_pl = sub.add_parser("plan-run", help="Enforce sanity-check-first gate and generate shell-safe run script")
    p_pl.add_argument("--hub", required=True)
    p_pl.add_argument("--trial-spec", required=True, help="Trial spec JSON file or inline JSON")
    p_pl.add_argument("--out-script", help="Optional path to write executable launch script")
    p_pl.add_argument("--json", action="store_true")

    p_wr = sub.add_parser("wrap-cmd", help="Run command with live log streaming and OOM/NaN/timeout early abort")
    p_wr.add_argument("--trial-id", required=True)
    p_wr.add_argument("--log", required=True)
    p_wr.add_argument("--cmd", required=True)
    p_wr.add_argument("--cwd", help="Optional working directory")
    p_wr.add_argument("--timeout-sec", type=float)
    p_wr.add_argument("--nan-abort", action="store_true")
    p_wr.add_argument("--oom-abort", action="store_true")
    p_wr.add_argument("--nan-patience", type=int, default=1)
    p_wr.add_argument("--json", action="store_true")

    p_wa = sub.add_parser("watch-log", help="Parse local/SSH/Slurm log tail for OOM, NaN, metrics, and completion")
    p_wa.add_argument("--log", required=True)
    p_wa.add_argument("--ssh", help="Optional SSH host alias")
    p_wa.add_argument("--slurm-job", help="Optional Slurm job ID")
    p_wa.add_argument("--tail-lines", type=int, default=80)
    p_wa.add_argument("--json", action="store_true")

    p_cl = sub.add_parser("clean-ckpts", help="Plan (default dry-run) or apply checkpoint retention")
    p_cl.add_argument("--dir", required=True)
    p_cl.add_argument("--keep-top-k", type=int, default=1)
    p_cl.add_argument("--metric-pattern", help="Optional regex with 1 capture group for checkpoint score")
    p_cl.add_argument("--no-keep-last", dest="keep_last", action="store_false", default=True)
    p_cl.add_argument("--dry-run", action="store_true")
    p_cl.add_argument("--apply", action="store_true", help="Explicitly delete pruned checkpoints (OFF by default)")
    p_cl.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    dispatch = {
        "probe": cmd_probe,
        "plan-run": cmd_plan_run,
        "wrap-cmd": cmd_wrap_cmd,
        "watch-log": cmd_watch_log,
        "clean-ckpts": cmd_clean_ckpts,
    }
    try:
        return dispatch[args.command](args)
    except InputError as exc:
        if getattr(args, "json", False):
            print(json.dumps({"ok": False, "error_type": "input_error", "error": str(exc)}, ensure_ascii=False))
        else:
            sys.stderr.write(f"Input error: {exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
