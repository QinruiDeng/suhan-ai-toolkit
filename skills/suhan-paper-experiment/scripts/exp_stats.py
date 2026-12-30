#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zero-dependency pure-stdlib statistical & forensics engine for suhan-paper-experiment (v1.0).

Implements:
- Summary aggregation (mean, std, median, IQR, continuous-mass IQM, min, max, seeds)
- Seeded paired bootstrap 95% CI + Phipson-Smyth two-sided p-value
- Welch two-sample t-test (Welch-Satterthwaite df + regularized incomplete beta via Lentz CF)
- Wilcoxon signed-rank test (exact DP for n<=20 without ties; continuity + tie-corrected erfc otherwise)
- Effect sizes (Cohen's d, Cliff's delta), absolute / percentage-point / safe relative gain
- Holm-Bonferroni step-down multiple-comparison adjustment
- Per-sample baseline forensics (fixed, broken, net_rescue = fixed - broken, controllable upper bound)

Exit codes: 0 = pass, 1 = statistical/gate fail (unused unless requested), 2 = invalid input / NaN / Inf.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import random
import statistics
import sys
from typing import Any

SCHEMA_VERSION = "1.0"


class InputError(ValueError):
    """Raised on bad input, NaN/Inf values, or malformed CLI args (exit 2)."""


def _reject_nan_constant(token: str) -> Any:
    raise InputError(f"Non-finite JSON constant not allowed: {token}")


def strict_json_loads(text: str, label: str = "JSON") -> Any:
    try:
        return json.loads(text, parse_constant=_reject_nan_constant)
    except InputError:
        raise
    except json.JSONDecodeError as exc:
        raise InputError(f"Invalid {label}: {exc}") from exc


def parse_finite_float(value: Any, label: str = "value") -> float:
    if isinstance(value, bool):
        raise InputError(f"{label} must be a finite number, not bool")
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise InputError(f"{label} is not a valid number: {value!r}") from exc
    if not math.isfinite(num):
        raise InputError(f"{label} must be finite (got {value!r})")
    return num


def parse_float_csv(raw: str, label: str) -> list[float]:
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if not parts:
        raise InputError(f"{label} must contain at least one number")
    return [parse_finite_float(p, f"{label}[{i}]") for i, p in enumerate(parts)]


def percentile(sorted_vals: list[float], q: float) -> float:
    """Linear-interpolated quantile q in [0, 1] on a non-empty sorted list."""
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    pos = q * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def interquartile_mean(values: list[float]) -> float:
    """Exact continuous-mass IQM (Agarwal et al., RLiable): average over middle [0.25, 0.75] mass."""
    if not values:
        raise InputError("Cannot compute IQM of empty sequence")
    xs = sorted(values)
    n = len(xs)
    total = 0.0
    weight_sum = 0.0
    for idx, x in enumerate(xs):
        left = idx / n
        right = (idx + 1) / n
        overlap = max(0.0, min(right, 0.75) - max(left, 0.25))
        if overlap > 0.0:
            total += overlap * x
            weight_sum += overlap
    return total / weight_sum


def summarize(values: list[float]) -> dict[str, Any]:
    if not values:
        raise InputError("Cannot summarize empty values")
    xs = sorted(parse_finite_float(v, "metric") for v in values)
    n = len(xs)
    q25 = percentile(xs, 0.25)
    q75 = percentile(xs, 0.75)
    return {
        "n": n,
        "mean": statistics.fmean(xs),
        "std": statistics.stdev(xs) if n >= 2 else None,
        "median": statistics.median(xs),
        "q25": q25,
        "q75": q75,
        "iqr": q75 - q25,
        "iqm": interquartile_mean(xs),
        "min": xs[0],
        "max": xs[-1],
    }


def _betacf(a: float, b: float, x: float) -> float:
    """Modified Lentz's continued fraction for incomplete beta I_x(a, b)."""
    max_iter = 300
    eps = 3.0e-12
    fpmin = 1.0e-300

    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d

    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c

        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def regularized_incomplete_beta(a: float, b: float, x: float) -> float:
    """Compute regularized incomplete beta function I_x(a, b) for a>0, b>0, x in [0,1]."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    log_bt = (
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log(1.0 - x)
    )
    bt = math.exp(log_bt)
    if x < (a + 1.0) / (a + b + 2.0):
        val = bt * _betacf(a, b, x) / a
    else:
        val = 1.0 - bt * _betacf(b, a, 1.0 - x) / b
    return min(1.0, max(0.0, val))


def student_t_two_sided_p(t_stat: float, df: float) -> float:
    if df <= 0.0:
        raise InputError(f"Degrees of freedom must be positive (got {df})")
    if t_stat == 0.0:
        return 1.0
    x = df / (df + t_stat * t_stat)
    return regularized_incomplete_beta(0.5 * df, 0.5, x)


def welch_t_test(base: list[float], cand: list[float]) -> dict[str, Any]:
    n1, n2 = len(base), len(cand)
    if n1 < 2 or n2 < 2:
        return {
            "applicable": False,
            "t_stat": None,
            "df": None,
            "p_value": None,
            "warning": "Welch t-test requires >= 2 samples per group",
        }
    m1 = statistics.fmean(base)
    m2 = statistics.fmean(cand)
    v1 = statistics.variance(base)
    v2 = statistics.variance(cand)
    se1 = v1 / n1
    se2 = v2 / n2
    se_sq = se1 + se2
    diff = m2 - m1
    if se_sq == 0.0:
        if diff == 0.0:
            return {
                "applicable": True,
                "t_stat": 0.0,
                "df": float(n1 + n2 - 2),
                "p_value": 1.0,
                "warning": "zero within-group variance and identical means",
            }
        return {
            "applicable": True,
            "t_stat": None,
            "df": float(n1 + n2 - 2),
            "p_value": 0.0,
            "warning": "zero within-group variance with nonzero mean difference",
        }
    t_stat = diff / math.sqrt(se_sq)
    denom = (se1 * se1) / (n1 - 1) + (se2 * se2) / (n2 - 1)
    df = (se_sq * se_sq) / denom
    p_val = student_t_two_sided_p(t_stat, df)
    return {
        "applicable": True,
        "t_stat": t_stat,
        "df": df,
        "p_value": p_val,
        "warning": None,
    }


def paired_bootstrap(
    base: list[float],
    cand: list[float],
    seed: int = 42,
    resamples: int = 10000,
    alpha: float = 0.05,
) -> dict[str, Any]:
    if len(base) != len(cand):
        raise InputError(f"Paired bootstrap requires equal lengths ({len(base)} != {len(cand)})")
    if resamples < 100:
        raise InputError(f"resamples must be >= 100 (got {resamples})")
    if not (0.0 < alpha < 1.0):
        raise InputError(f"alpha must be in (0, 1) (got {alpha})")
    n = len(base)
    if n < 2:
        return {
            "applicable": False,
            "observed_mean_diff": cand[0] - base[0] if n == 1 else None,
            "ci_low": None,
            "ci_high": None,
            "p_value": None,
            "seed": seed,
            "resamples": resamples,
            "warning": "Paired bootstrap requires >= 2 paired observations",
        }

    diffs = [c - b for b, c in zip(base, cand)]
    obs_mean = statistics.fmean(diffs)
    rng = random.Random(seed)

    boot_means: list[float] = []
    inv_n = 1.0 / n
    for _ in range(resamples):
        acc = 0.0
        for _ in range(n):
            acc += diffs[rng.randrange(n)]
        boot_means.append(acc * inv_n)

    boot_means.sort()
    ci_low = percentile(boot_means, alpha / 2.0)
    ci_high = percentile(boot_means, 1.0 - alpha / 2.0)
    ge_zero = sum(1 for m in boot_means if m >= 0.0)
    le_zero = sum(1 for m in boot_means if m <= 0.0)
    # Phipson-Smyth small-sample-safe two-sided bootstrap p-value.
    p_val = min(1.0, (2.0 * min(ge_zero, le_zero) + 1.0) / (resamples + 1.0))

    warning = None
    if all(d == diffs[0] for d in diffs):
        warning = "zero variance across paired differences"
    return {
        "applicable": True,
        "observed_mean_diff": obs_mean,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "ci_level": round(1.0 - alpha, 6),
        "p_value": p_val,
        "seed": seed,
        "resamples": resamples,
        "warning": warning,
    }


def _wilcoxon_exact_two_sided_p(n: int, w_stat: int) -> float:
    """Exact two-sided p-value for Wilcoxon signed-rank statistic (n<=20, no ties)."""
    max_sum = n * (n + 1) // 2
    dp = [0] * (max_sum + 1)
    dp[0] = 1
    for k in range(1, n + 1):
        for s in range(max_sum, k - 1, -1):
            dp[s] += dp[s - k]
    tail = sum(dp[: w_stat + 1])
    return min(1.0, 2.0 * tail / (1 << n))


def wilcoxon_signed_rank(base: list[float], cand: list[float]) -> dict[str, Any]:
    if len(base) != len(cand):
        raise InputError(f"Wilcoxon signed-rank requires equal lengths ({len(base)} != {len(cand)})")
    diffs = [c - b for b, c in zip(base, cand)]
    nz = [d for d in diffs if d != 0.0]
    n = len(nz)
    zeros_dropped = len(diffs) - n
    if n == 0:
        return {
            "applicable": True,
            "statistic": 0.0,
            "w_plus": 0.0,
            "w_minus": 0.0,
            "n_effective": 0,
            "zeros_dropped": zeros_dropped,
            "p_value": 1.0,
            "method": "degenerate_all_zero",
            "warning": "all paired differences are zero",
        }

    indexed = sorted((abs(d), idx) for idx, d in enumerate(nz))
    ranks = [0.0] * n
    tie_sizes: list[int] = []
    i = 0
    while i < n:
        j = i + 1
        while j < n and indexed[j][0] == indexed[i][0]:
            j += 1
        avg_rank = 0.5 * ((i + 1) + j)
        for k in range(i, j):
            ranks[indexed[k][1]] = avg_rank
        if j - i > 1:
            tie_sizes.append(j - i)
        i = j

    w_plus = sum(r for d, r in zip(nz, ranks) if d > 0.0)
    w_minus = sum(r for d, r in zip(nz, ranks) if d < 0.0)
    w_stat = min(w_plus, w_minus)

    warnings: list[str] = []
    if n < 3:
        warnings.append(f"n_effective={n} < 3: insufficient non-zero pairs for statistical power")

    has_ties = bool(tie_sizes)
    if n <= 20 and not has_ties:
        method = "exact_dp"
        p_val = _wilcoxon_exact_two_sided_p(n, int(round(w_stat)))
    else:
        method = "normal_approx_tie_corrected"
        mean_w = n * (n + 1) / 4.0
        tie_corr = sum(t * (t * t - 1) for t in tie_sizes) / 48.0
        var_w = n * (n + 1) * (2 * n + 1) / 24.0 - tie_corr
        if var_w <= 0.0:
            p_val = 1.0
            warnings.append("degenerate zero variance in tie-corrected Wilcoxon approximation")
        else:
            z = max(0.0, abs(w_stat - mean_w) - 0.5) / math.sqrt(var_w)
            p_val = min(1.0, math.erfc(z / math.sqrt(2.0)))

    return {
        "applicable": n >= 3,
        "statistic": w_stat,
        "w_plus": w_plus,
        "w_minus": w_minus,
        "n_effective": n,
        "zeros_dropped": zeros_dropped,
        "has_ties": has_ties,
        "p_value": p_val,
        "method": method,
        "warning": "; ".join(warnings) if warnings else None,
    }


def cohens_d(base: list[float], cand: list[float], paired: bool) -> tuple[float | None, str | None]:
    if paired and len(base) == len(cand) >= 2:
        diffs = [c - b for b, c in zip(base, cand)]
        sd = statistics.stdev(diffs)
        m = statistics.fmean(diffs)
        if sd == 0.0:
            return (0.0, None) if m == 0.0 else (None, "zero std of paired diffs; Cohen's d undefined")
        return m / sd, None
    n1, n2 = len(base), len(cand)
    if n1 < 2 or n2 < 2:
        return None, "Cohen's d requires >= 2 samples per group"
    v1 = statistics.variance(base)
    v2 = statistics.variance(cand)
    sp_sq = ((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2)
    diff = statistics.fmean(cand) - statistics.fmean(base)
    if sp_sq == 0.0:
        return (0.0, None) if diff == 0.0 else (None, "zero pooled std; Cohen's d undefined")
    return diff / math.sqrt(sp_sq), None


def cliffs_delta(base: list[float], cand: list[float]) -> float:
    gt = 0
    lt = 0
    for c in cand:
        for b in base:
            if c > b:
                gt += 1
            elif c < b:
                lt += 1
    return (gt - lt) / (len(base) * len(cand))


def holm_bonferroni(p_items: list[tuple[str, float]], alpha: float = 0.05) -> list[dict[str, Any]]:
    if not p_items:
        raise InputError("p-value list must not be empty")
    if not (0.0 < alpha < 1.0):
        raise InputError(f"alpha must be in (0, 1) (got {alpha})")

    validated: list[tuple[int, str, float]] = []
    for idx, (label, raw_p) in enumerate(p_items):
        p = parse_finite_float(raw_p, f"pvalues[{label}]")
        if p < 0.0 or p > 1.0:
            raise InputError(f"p-value for {label!r} out of [0, 1]: {p}")
        validated.append((idx, label, p))

    m = len(validated)
    ordered = sorted(validated, key=lambda item: (item[2], item[0]))
    adjusted_by_idx: dict[int, float] = {}
    running_max = 0.0
    for rank, (orig_idx, _, p) in enumerate(ordered):
        adj = min(1.0, max(running_max, (m - rank) * p))
        running_max = adj
        adjusted_by_idx[orig_idx] = adj

    results = []
    for orig_idx, label, p in validated:
        adj = adjusted_by_idx[orig_idx]
        results.append({
            "label": label,
            "raw_p": p,
            "adjusted_p": adj,
            "rejected": adj < alpha,
        })
    return results


def _load_ledger(hub: Path) -> list[dict[str, Any]]:
    ledger_path = hub / "experiment_ledger.jsonl"
    if not ledger_path.is_file():
        raise InputError(f"Ledger not found: {ledger_path}")
    entries: list[dict[str, Any]] = []
    for line_no, raw in enumerate(ledger_path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        obj = strict_json_loads(line, label=f"{ledger_path}:L{line_no}")
        if not isinstance(obj, dict):
            raise InputError(f"Ledger line {line_no} is not a JSON object")
        entries.append(obj)
    return entries


def _extract_metric(entry: dict[str, Any], metric: str) -> float:
    metrics = entry.get("metrics")
    if not isinstance(metrics, dict) or metric not in metrics:
        raise InputError(f"Metric {metric!r} missing in trial {entry.get('trial_id')!r}")
    return parse_finite_float(metrics[metric], f"{entry.get('trial_id')}.metrics.{metric}")


def _group_field_value(entry: dict[str, Any], col: str) -> str:
    val = entry.get(col)
    if isinstance(val, list):
        return "+".join(str(x) for x in val) if val else "none"
    return "null" if val is None else str(val)


def cmd_aggregate(args: argparse.Namespace) -> int:
    hub = Path(args.hub).expanduser().resolve()
    entries = _load_ledger(hub)
    group_cols = [c.strip() for c in args.group_by.split(",") if c.strip()]
    if not group_cols:
        raise InputError("--group-by must specify at least one column")

    buckets: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
    for entry in entries:
        if args.status and entry.get("status") != args.status:
            continue
        if args.split and entry.get("split") != args.split:
            continue
        if args.metric not in (entry.get("metrics") or {}):
            continue
        key = tuple(_group_field_value(entry, c) for c in group_cols)
        buckets[key].append(entry)

    groups = []
    for key in sorted(buckets):
        rows = buckets[key]
        vals = [_extract_metric(r, args.metric) for r in rows]
        stats = summarize(vals)
        seeds = [r.get("seed") for r in rows]
        trial_ids = [r.get("trial_id") for r in rows]
        groups.append({
            "group": dict(zip(group_cols, key)),
            **stats,
            "seeds": seeds,
            "trial_ids": trial_ids,
        })

    result = {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        "metric": args.metric,
        "split": args.split,
        "group_by": group_cols,
        "group_count": len(groups),
        "groups": groups,
    }
    _emit(
        result,
        args.json,
        lambda r: f"[OK] Aggregated {r['group_count']} group(s) on metric={r['metric']}",
    )
    return 0


def cmd_compare(args: argparse.Namespace) -> int:
    warnings: list[str] = []
    if args.base_values is not None or args.cand_values is not None:
        if args.base_values is None or args.cand_values is None:
            raise InputError("Provide both --base-values and --cand-values")
        base_vals = parse_float_csv(args.base_values, "base_values")
        cand_vals = parse_float_csv(args.cand_values, "cand_values")
        base_ids: list[str] = []
        cand_ids: list[str] = []
        paired_by_seed = len(base_vals) == len(cand_vals)
    else:
        if not (args.hub and args.base_ids and args.cand_ids and args.metric):
            raise InputError("Provide either (--hub, --base-ids, --cand-ids, --metric) or (--base-values, --cand-values)")
        hub = Path(args.hub).expanduser().resolve()
        entries = _load_ledger(hub)
        by_id = {e["trial_id"]: e for e in entries}
        base_ids = [t.strip() for t in args.base_ids.split(",") if t.strip()]
        cand_ids = [t.strip() for t in args.cand_ids.split(",") if t.strip()]
        if not base_ids or not cand_ids:
            raise InputError("--base-ids and --cand-ids must be non-empty")
        for tid in base_ids + cand_ids:
            if tid not in by_id:
                raise InputError(f"trial_id not found in ledger: {tid}")
        base_rows = [by_id[tid] for tid in base_ids]
        cand_rows = [by_id[tid] for tid in cand_ids]
        paired_by_seed = False
        if len(base_rows) == len(cand_rows):
            b_seeds = [r.get("seed") for r in base_rows]
            c_seeds = [r.get("seed") for r in cand_rows]
            if len(set(b_seeds)) == len(b_seeds) and set(b_seeds) == set(c_seeds):
                base_rows.sort(key=lambda r: r["seed"])
                cand_rows.sort(key=lambda r: r["seed"])
                base_ids = [r["trial_id"] for r in base_rows]
                cand_ids = [r["trial_id"] for r in cand_rows]
                paired_by_seed = True
            else:
                warnings.append("Base and candidate seeds do not form a 1:1 matched set; pairing in provided order")
        base_vals = [_extract_metric(r, args.metric) for r in base_rows]
        cand_vals = [_extract_metric(r, args.metric) for r in cand_rows]

    paired = len(base_vals) == len(cand_vals)
    if args.test in ("bootstrap", "wilcoxon") and not paired:
        raise InputError(f"Test {args.test!r} requires equal sample counts ({len(base_vals)} != {len(cand_vals)})")

    base_summary = summarize(base_vals)
    cand_summary = summarize(cand_vals)

    abs_gain = cand_summary["mean"] - base_summary["mean"]
    pp_gain = abs_gain if args.unit == "%" else None
    if abs(base_summary["mean"]) <= 1e-12:
        rel_gain_pct = None
        warnings.append("baseline mean is zero; relative gain is undefined (null)")
    else:
        rel_gain_pct = (abs_gain / abs(base_summary["mean"])) * 100.0

    tests: dict[str, Any] = {
        "welch": welch_t_test(base_vals, cand_vals),
    }
    if paired:
        tests["bootstrap"] = paired_bootstrap(
            base_vals,
            cand_vals,
            seed=args.seed,
            resamples=args.resamples,
            alpha=args.alpha,
        )
        tests["wilcoxon"] = wilcoxon_signed_rank(base_vals, cand_vals)

    if args.test == "auto":
        primary_test = "bootstrap" if paired and len(base_vals) >= 2 else "welch"
    else:
        primary_test = args.test

    d_val, d_warn = cohens_d(base_vals, cand_vals, paired=paired)
    if d_warn:
        warnings.append(d_warn)
    cliff = cliffs_delta(base_vals, cand_vals)

    primary_res = tests[primary_test]
    if primary_res.get("warning"):
        warnings.append(f"{primary_test}: {primary_res['warning']}")

    p_value = primary_res.get("p_value")
    direction = args.direction
    favorable = (abs_gain > 0.0) if direction == "higher" else (abs_gain < 0.0)
    stat_sig = bool(p_value is not None and p_value < args.alpha and favorable)
    if primary_test == "bootstrap" and primary_res.get("applicable"):
        ci_lo, ci_hi = primary_res["ci_low"], primary_res["ci_high"]
        ci_excludes_zero = (ci_lo > 0.0) if direction == "higher" else (ci_hi < 0.0)
    else:
        ci_excludes_zero = None

    result = {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        "metric": args.metric or "custom",
        "direction": direction,
        "alpha": args.alpha,
        "paired": paired,
        "paired_by_seed": paired_by_seed,
        "base_ids": base_ids,
        "cand_ids": cand_ids,
        "base_summary": base_summary,
        "cand_summary": cand_summary,
        "abs_gain": abs_gain,
        "pp_gain": pp_gain,
        "rel_gain_pct": rel_gain_pct,
        "effect_sizes": {
            "cohens_d": d_val,
            "cliffs_delta": cliff,
        },
        "primary_test": primary_test,
        "p_value": p_value,
        "ci_excludes_zero_favorable": ci_excludes_zero,
        "statistically_significant_favorable": stat_sig,
        "tests": tests,
        "warnings": warnings,
    }
    _emit(
        result,
        args.json,
        lambda r: (
            f"[OK] {r['metric']}: base={r['base_summary']['mean']:.4f} cand={r['cand_summary']['mean']:.4f} "
            f"delta={r['abs_gain']:+.4f} test={r['primary_test']} p={r['p_value']}"
        ),
    )
    return 0


def cmd_holm(args: argparse.Namespace) -> int:
    raw_arg = args.pvalues.strip()
    if raw_arg.startswith(("{", "[")):
        data = strict_json_loads(raw_arg, label="pvalues")
    else:
        p = Path(raw_arg).expanduser()
        if not p.is_file():
            raise InputError(f"pvalues file not found: {p}")
        data = strict_json_loads(p.read_text(encoding="utf-8"), label=str(p))

    if isinstance(data, list):
        items = [(f"h{i}", v) for i, v in enumerate(data)]
    elif isinstance(data, dict):
        items = [(str(k), v) for k, v in data.items()]
    else:
        raise InputError("--pvalues must be a JSON list or object")

    adjusted = holm_bonferroni(items, alpha=args.alpha)
    result = {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        "alpha": args.alpha,
        "count": len(adjusted),
        "rejected_count": sum(1 for r in adjusted if r["rejected"]),
        "results": adjusted,
    }
    _emit(result, args.json, lambda r: f"[OK] Holm-Bonferroni: {r['rejected_count']}/{r['count']} rejected at alpha={r['alpha']}")
    return 0


def _load_records_jsonl(path: Path, id_key: str) -> dict[str, dict[str, Any]]:
    if not path.is_file():
        raise InputError(f"Records file not found: {path}")
    records: dict[str, dict[str, Any]] = {}
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        obj = strict_json_loads(line, label=f"{path}:L{line_no}")
        if not isinstance(obj, dict):
            raise InputError(f"{path}:L{line_no} is not a JSON object")
        if id_key not in obj:
            raise InputError(f"{path}:L{line_no} missing id_key {id_key!r}")
        key = str(obj[id_key])
        if key in records:
            raise InputError(f"Duplicate id {key!r} in {path}")
        records[key] = obj
    return records


def _as_bool_outcome(val: Any, label: str) -> bool:
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        if not math.isfinite(float(val)):
            raise InputError(f"Non-finite outcome at {label}")
        if val in (0, 1, 0.0, 1.0):
            return bool(val)
    raise InputError(f"Outcome at {label} must be boolean or 0/1 (got {val!r})")


def _summarize_forensics_pairs(
    pairs: list[tuple[bool, bool, bool]],
) -> dict[str, Any]:
    total = len(pairs)
    both_pass = sum(1 for b, c, _ in pairs if b and c)
    both_fail = sum(1 for b, c, _ in pairs if not b and not c)
    fixed = sum(1 for b, c, _ in pairs if not b and c)
    broken = sum(1 for b, c, _ in pairs if b and not c)
    net_rescue = fixed - broken
    hard_unreachable = sum(1 for b, _, u in pairs if (not b) and u)
    base_pass = both_pass + broken
    cand_pass = both_pass + fixed
    base_fail = both_fail + fixed
    controllable_failures = max(0, base_fail - hard_unreachable)
    return {
        "total_matched": total,
        "base_pass": base_pass,
        "cand_pass": cand_pass,
        "base_rate": (base_pass / total) if total else 0.0,
        "cand_rate": (cand_pass / total) if total else 0.0,
        "both_pass": both_pass,
        "both_fail": both_fail,
        "fixed": fixed,
        "broken": broken,
        "net_rescue": net_rescue,
        "hard_unreachable": hard_unreachable,
        "controllable_failures": controllable_failures,
        "controllable_upper_bound": ((base_pass + controllable_failures) / total) if total else 0.0,
    }


def cmd_forensics(args: argparse.Namespace) -> int:
    base_rec = _load_records_jsonl(Path(args.base_records).expanduser().resolve(), args.id_key)
    cand_rec = _load_records_jsonl(Path(args.cand_records).expanduser().resolve(), args.id_key)

    base_keys = set(base_rec)
    cand_keys = set(cand_rec)
    matched_ids = sorted(base_keys & cand_keys)
    if not matched_ids:
        raise InputError("No matching sample IDs between base_records and cand_records")

    warnings: list[str] = []
    only_base = sorted(base_keys - cand_keys)
    only_cand = sorted(cand_keys - base_keys)
    if only_base:
        warnings.append(f"{len(only_base)} IDs only in base_records")
    if only_cand:
        warnings.append(f"{len(only_cand)} IDs only in cand_records")

    all_pairs: list[tuple[bool, bool, bool]] = []
    slice_pairs: dict[str, list[tuple[bool, bool, bool]]] = defaultdict(list)

    for sid in matched_ids:
        b_row = base_rec[sid]
        c_row = cand_rec[sid]
        if args.outcome_key not in b_row:
            raise InputError(f"base record {sid!r} missing outcome_key {args.outcome_key!r}")
        if args.outcome_key not in c_row:
            raise InputError(f"cand record {sid!r} missing outcome_key {args.outcome_key!r}")
        b_ok = _as_bool_outcome(b_row[args.outcome_key], f"base[{sid}].{args.outcome_key}")
        c_ok = _as_bool_outcome(c_row[args.outcome_key], f"cand[{sid}].{args.outcome_key}")
        unreach = False
        if args.unreachable_key:
            unreach = bool(b_row.get(args.unreachable_key, False))
        pair = (b_ok, c_ok, unreach)
        all_pairs.append(pair)
        if args.slice_key:
            sval = str(b_row.get(args.slice_key, "unknown"))
            slice_pairs[sval].append(pair)

    overall = _summarize_forensics_pairs(all_pairs)
    per_slice = {k: _summarize_forensics_pairs(v) for k, v in sorted(slice_pairs.items())} if args.slice_key else {}

    result = {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        **overall,
        "unmatched_base_count": len(only_base),
        "unmatched_cand_count": len(only_cand),
        "per_slice": per_slice,
        "warnings": warnings,
    }
    _emit(
        result,
        args.json,
        lambda r: (
            f"[OK] Forensics n={r['total_matched']}: fixed={r['fixed']} broken={r['broken']} "
            f"net_rescue={r['net_rescue']:+d} controllable_upper_bound={r['controllable_upper_bound']:.4f}"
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

    p_agg = sub.add_parser("aggregate", help="Aggregate ledger metrics by group columns")
    p_agg.add_argument("--hub", required=True)
    p_agg.add_argument("--group-by", required=True, help="Comma-separated ledger columns")
    p_agg.add_argument("--metric", required=True)
    p_agg.add_argument("--split", choices=("train", "val", "test"))
    p_agg.add_argument("--status", default="ok", help="Filter by trial status (default: ok; empty to include all)")
    p_agg.add_argument("--json", action="store_true")

    p_cmp = sub.add_parser("compare", help="Compare baseline vs candidate trials statistically")
    p_cmp.add_argument("--hub", help="Path to exp_hub directory")
    p_cmp.add_argument("--base-ids", help="Comma-separated baseline trial_ids")
    p_cmp.add_argument("--cand-ids", help="Comma-separated candidate trial_ids")
    p_cmp.add_argument("--metric", help="Metric name in ledger entries")
    p_cmp.add_argument("--base-values", help="Direct comma-separated baseline floats (offline shortcut)")
    p_cmp.add_argument("--cand-values", help="Direct comma-separated candidate floats (offline shortcut)")
    p_cmp.add_argument("--test", choices=("auto", "bootstrap", "wilcoxon", "welch"), default="auto")
    p_cmp.add_argument("--seed", type=int, default=42)
    p_cmp.add_argument("--resamples", type=int, default=10000)
    p_cmp.add_argument("--alpha", type=float, default=0.05)
    p_cmp.add_argument("--direction", choices=("higher", "lower"), default="higher")
    p_cmp.add_argument("--unit", default="")
    p_cmp.add_argument("--json", action="store_true")

    p_holm = sub.add_parser("holm", help="Holm-Bonferroni step-down multiple-comparison adjustment")
    p_holm.add_argument("--pvalues", required=True, help="JSON list/object string or file path")
    p_holm.add_argument("--alpha", type=float, default=0.05)
    p_holm.add_argument("--json", action="store_true")

    p_for = sub.add_parser("forensics", help="Per-sample baseline vs candidate failure-pool forensics")
    p_for.add_argument("--base-records", required=True, help="Baseline per-sample JSONL")
    p_for.add_argument("--cand-records", required=True, help="Candidate per-sample JSONL")
    p_for.add_argument("--id-key", required=True, help="Sample identifier key")
    p_for.add_argument("--outcome-key", required=True, help="Boolean or 0/1 outcome key")
    p_for.add_argument("--slice-key", help="Optional painpoint/slice grouping key")
    p_for.add_argument("--unreachable-key", help="Optional boolean key marking protocol/geometry hard-unreachable failures")
    p_for.add_argument("--json", action="store_true")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    dispatch = {
        "aggregate": cmd_aggregate,
        "compare": cmd_compare,
        "holm": cmd_holm,
        "forensics": cmd_forensics,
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
