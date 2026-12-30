#!/usr/bin/env python3
"""Unit tests for scripts/exp_stats.py (pure Python stdlib)."""
from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import exp_stats as stats


class ExpStatsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ws = Path(tmp.name)
        self.hub = self.ws / "exp_hub"
        self.hub.mkdir(parents=True, exist_ok=True)

    def run_cli(self, *cli_args: str) -> tuple[int, dict]:
        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "exp_stats.py"), *cli_args, "--json"],
            capture_output=True,
            text=True,
        )
        return proc.returncode, json.loads(proc.stdout)

    def write_ledger(self, rows: list[dict]) -> None:
        text = "\n".join(json.dumps(r) for r in rows) + "\n"
        (self.hub / "experiment_ledger.jsonl").write_text(text, encoding="utf-8")

    def test_iqm_and_summarize_exact(self):
        # 4 values: middle 50% is exact average of middle two: (20+30)/2 = 25.0
        s4 = stats.summarize([10.0, 20.0, 30.0, 100.0])
        self.assertAlmostEqual(s4["iqm"], 25.0, places=9)
        self.assertAlmostEqual(s4["median"], 25.0, places=9)
        self.assertEqual(s4["n"], 4)
        self.assertAlmostEqual(s4["mean"], 40.0, places=9)

        # 5 values: continuous-mass weights on [0.25, 0.75] -> 0.15*b + 0.20*c + 0.15*d divided by 0.5
        s5 = stats.summarize([0.0, 10.0, 20.0, 30.0, 1000.0])
        expected_iqm = (0.15 * 10.0 + 0.20 * 20.0 + 0.15 * 30.0) / 0.5
        self.assertAlmostEqual(s5["iqm"], expected_iqm, places=9)

        # Single value has std=None
        s1 = stats.summarize([42.0])
        self.assertIsNone(s1["std"])
        self.assertEqual(s1["iqm"], 42.0)

    def test_student_t_and_welch_against_exact_tabulated_values(self):
        # Cauchy (df=1), t=1 -> exact two-sided p = 0.5
        self.assertAlmostEqual(stats.student_t_two_sided_p(1.0, 1.0), 0.5, places=9)
        # df=10, t=2.2281388519649385 -> exact two-sided p = 0.05
        self.assertAlmostEqual(stats.student_t_two_sided_p(2.2281388519649385, 10.0), 0.05, places=7)
        # df=20, t=2.845339709776814 -> exact two-sided p = 0.01
        self.assertAlmostEqual(stats.student_t_two_sided_p(2.845339709776814, 20.0), 0.01, places=7)

        # Welch unequal variance example: base=[1,2,3], cand=[10,12,14,16]
        res = stats.welch_t_test([1.0, 2.0, 3.0], [10.0, 12.0, 14.0, 16.0])
        self.assertTrue(res["applicable"])
        # mean1=2, var1=1 (se1=1/3); mean2=13, var2=20/3 (se2=5/3) -> se_sq=2.0, t=11/sqrt(2)
        self.assertAlmostEqual(res["t_stat"], 11.0 / math.sqrt(2.0), places=9)
        # df = 4 / ((1/9)/2 + (25/9)/3) = 4 / (1/18 + 25/27) = 4 / (53/54) = 216/53
        self.assertAlmostEqual(res["df"], 216.0 / 53.0, places=9)
        self.assertLess(res["p_value"], 0.002)

    def test_welch_degenerate_zero_variance(self):
        same = stats.welch_t_test([5.0, 5.0, 5.0], [5.0, 5.0, 5.0])
        self.assertEqual(same["p_value"], 1.0)
        self.assertEqual(same["t_stat"], 0.0)

        diff = stats.welch_t_test([5.0, 5.0, 5.0], [6.0, 6.0, 6.0])
        self.assertEqual(diff["p_value"], 0.0)
        self.assertIsNone(diff["t_stat"])  # Never emits Inf!
        self.assertIn("zero within-group variance", diff["warning"])

    def test_paired_bootstrap_deterministic_and_zero_diff(self):
        base = [60.0, 61.0, 59.5, 60.5, 61.2]
        cand = [64.0, 65.2, 63.8, 64.9, 65.5]
        r1 = stats.paired_bootstrap(base, cand, seed=42, resamples=2000)
        r2 = stats.paired_bootstrap(base, cand, seed=42, resamples=2000)
        self.assertEqual(r1, r2)
        self.assertGreater(r1["ci_low"], 3.0)
        self.assertAlmostEqual(r1["p_value"], 1.0 / 2001.0, places=9)

        # Identical values -> p_value == 1.0, CI == [0, 0]
        r_zero = stats.paired_bootstrap([1.0, 2.0, 3.0], [1.0, 2.0, 3.0], seed=42, resamples=500)
        self.assertEqual(r_zero["ci_low"], 0.0)
        self.assertEqual(r_zero["ci_high"], 0.0)
        self.assertEqual(r_zero["p_value"], 1.0)

    def test_wilcoxon_exact_dp_ties_zeros_and_small_n(self):
        # n=6 all positive -> exact two-sided p = 2 / 2^6 = 0.03125
        r6 = stats.wilcoxon_signed_rank([1, 2, 3, 4, 5, 6], [2, 4, 6, 8, 10, 12])
        self.assertEqual(r6["method"], "exact_dp")
        self.assertAlmostEqual(r6["p_value"], 0.03125, places=9)
        self.assertTrue(r6["applicable"])

        # n=5 all positive -> exact two-sided p = 2 / 32 = 0.0625
        r5 = stats.wilcoxon_signed_rank([1, 2, 3, 4, 5], [2, 4, 6, 8, 10])
        self.assertAlmostEqual(r5["p_value"], 0.0625, places=9)

        # Zero diffs dropped cleanly
        rz = stats.wilcoxon_signed_rank([1.0, 2.0, 3.0], [1.0, 2.0, 3.0])
        self.assertEqual(rz["n_effective"], 0)
        self.assertEqual(rz["p_value"], 1.0)

        # Ties use tie-corrected normal approx
        rt = stats.wilcoxon_signed_rank([0, 0, 0, 0, 0, 0], [1, 1, 1, 1, 1, 1])
        self.assertEqual(rt["method"], "normal_approx_tie_corrected")
        self.assertTrue(rt["has_ties"])
        self.assertLess(rt["p_value"], 0.05)

        # n < 3 flagged not applicable with warning
        r2 = stats.wilcoxon_signed_rank([1.0, 2.0], [3.0, 5.0])
        self.assertFalse(r2["applicable"])
        self.assertIn("n_effective=2 < 3", r2["warning"])

    def test_holm_bonferroni_monotone_clamped_and_rejects_invalid(self):
        rc, out = self.run_cli("holm", "--pvalues", '{"a": 0.01, "b": 0.04, "c": 0.03, "d": 0.6}', "--alpha", "0.05")
        self.assertEqual(rc, 0, out)
        by_lbl = {r["label"]: r for r in out["results"]}
        # Sorted: a(0.01)*4=0.04, c(0.03)*3=0.09, b(0.04)*2=0.08 -> monotone max=0.09, d(0.6)*1=0.6
        self.assertAlmostEqual(by_lbl["a"]["adjusted_p"], 0.04, places=9)
        self.assertAlmostEqual(by_lbl["c"]["adjusted_p"], 0.09, places=9)
        self.assertAlmostEqual(by_lbl["b"]["adjusted_p"], 0.09, places=9)
        self.assertAlmostEqual(by_lbl["d"]["adjusted_p"], 0.6, places=9)
        self.assertTrue(by_lbl["a"]["rejected"])
        self.assertFalse(by_lbl["b"]["rejected"])

        # Out-of-range p-value rejected with exit 2
        rc_bad, _ = self.run_cli("holm", "--pvalues", "[0.01, 1.5]")
        self.assertEqual(rc_bad, 2)

    def test_compare_baseline_zero_relative_gain_null_and_nan_rejected(self):
        rc, out = self.run_cli(
            "compare",
            "--base-values",
            "0.0,0.0,0.0",
            "--cand-values",
            "0.2,0.3,0.4",
            "--unit",
            "%",
            "--resamples",
            "500",
        )
        self.assertEqual(rc, 0, out)
        self.assertIsNone(out["rel_gain_pct"])
        self.assertAlmostEqual(out["pp_gain"], 0.3, places=9)
        self.assertTrue(any("baseline mean is zero" in w for w in out["warnings"]))
        self.assertEqual(out["effect_sizes"]["cliffs_delta"], 1.0)

        rc_nan, out_nan = self.run_cli("compare", "--base-values", "1.0,nan,3.0", "--cand-values", "2.0,3.0,4.0")
        self.assertEqual(rc_nan, 2)
        self.assertFalse(out_nan["ok"])

        rc_inf, _ = self.run_cli("compare", "--base-values", "1.0,inf,3.0", "--cand-values", "2.0,3.0,4.0")
        self.assertEqual(rc_inf, 2)

    def test_compare_from_ledger_pairs_by_seed_and_aggregate(self):
        self.write_ledger([
            {"trial_id": "B1", "candidate_id": "base", "stage": "S4_full_multiseed", "status": "ok", "split": "val", "seed": 2025, "metrics": {"sr": 61.0}},
            {"trial_id": "B2", "candidate_id": "base", "stage": "S4_full_multiseed", "status": "ok", "split": "val", "seed": 42, "metrics": {"sr": 60.0}},
            {"trial_id": "B3", "candidate_id": "base", "stage": "S4_full_multiseed", "status": "ok", "split": "val", "seed": 1337, "metrics": {"sr": 62.0}},
            {"trial_id": "C1", "candidate_id": "C01", "stage": "S4_full_multiseed", "status": "ok", "split": "val", "seed": 42, "metrics": {"sr": 65.0}},
            {"trial_id": "C2", "candidate_id": "C01", "stage": "S4_full_multiseed", "status": "ok", "split": "val", "seed": 1337, "metrics": {"sr": 67.0}},
            {"trial_id": "C3", "candidate_id": "C01", "stage": "S4_full_multiseed", "status": "ok", "split": "val", "seed": 2025, "metrics": {"sr": 66.0}},
            {"trial_id": "FAIL1", "candidate_id": "C01", "stage": "S4_full_multiseed", "status": "oom", "split": "val", "seed": 99, "metrics": {"sr": 0.0}},
        ])
        rc_a, agg = self.run_cli("aggregate", "--hub", str(self.hub), "--group-by", "candidate_id,stage", "--metric", "sr", "--split", "val")
        self.assertEqual(rc_a, 0, agg)
        self.assertEqual(agg["group_count"], 2)
        c01 = next(g for g in agg["groups"] if g["group"]["candidate_id"] == "C01")
        self.assertEqual(c01["n"], 3)  # OOM excluded by default status=ok
        self.assertAlmostEqual(c01["mean"], 66.0, places=9)

        rc_c, cmp_out = self.run_cli(
            "compare",
            "--hub",
            str(self.hub),
            "--base-ids",
            "B1,B2,B3",
            "--cand-ids",
            "C1,C2,C3",
            "--metric",
            "sr",
            "--resamples",
            "1000",
        )
        self.assertEqual(rc_c, 0, cmp_out)
        self.assertTrue(cmp_out["paired_by_seed"])
        # Sorted by seed (42,1337,2025): diffs are exactly +5,+5,+5!
        self.assertEqual(cmp_out["base_ids"], ["B2", "B3", "B1"])
        self.assertEqual(cmp_out["cand_ids"], ["C1", "C2", "C3"])
        self.assertAlmostEqual(cmp_out["abs_gain"], 5.0, places=9)
        self.assertTrue(cmp_out["ci_excludes_zero_favorable"])
        self.assertTrue(cmp_out["statistically_significant_favorable"])

    def test_compare_unequal_lengths_uses_welch_and_blocks_paired_tests(self):
        rc_auto, out = self.run_cli(
            "compare", "--base-values", "1.0,2.0,3.0", "--cand-values", "10.0,11.0,12.0,13.0", "--test", "auto"
        )
        self.assertEqual(rc_auto, 0, out)
        self.assertEqual(out["primary_test"], "welch")
        self.assertFalse(out["paired"])

        rc_err, _ = self.run_cli(
            "compare", "--base-values", "1.0,2.0,3.0", "--cand-values", "10.0,11.0", "--test", "wilcoxon"
        )
        self.assertEqual(rc_err, 2)

    def test_forensics_net_rescue_controllable_pool_and_slices(self):
        base_f = self.ws / "base_rec.jsonl"
        cand_f = self.ws / "cand_rec.jsonl"
        base_rows = [
            {"id": "ep1", "ok": 1, "slice": "short", "unreachable": False},
            {"id": "ep2", "ok": 0, "slice": "long", "unreachable": False},
            {"id": "ep3", "ok": 0, "slice": "long", "unreachable": False},
            {"id": "ep4", "ok": 1, "slice": "long", "unreachable": False},
            {"id": "ep5", "ok": 0, "slice": "long", "unreachable": True},
        ]
        cand_rows = [
            {"id": "ep1", "ok": 1, "slice": "short"},
            {"id": "ep2", "ok": 1, "slice": "long"},  # fixed
            {"id": "ep3", "ok": 1, "slice": "long"},  # fixed
            {"id": "ep4", "ok": 0, "slice": "long"},  # broken
            {"id": "ep5", "ok": 0, "slice": "long"},  # both_fail (hard unreachable)
        ]
        base_f.write_text("\n".join(json.dumps(r) for r in base_rows) + "\n", encoding="utf-8")
        cand_f.write_text("\n".join(json.dumps(r) for r in cand_rows) + "\n", encoding="utf-8")

        rc, out = self.run_cli(
            "forensics",
            "--base-records",
            str(base_f),
            "--cand-records",
            str(cand_f),
            "--id-key",
            "id",
            "--outcome-key",
            "ok",
            "--slice-key",
            "slice",
            "--unreachable-key",
            "unreachable",
        )
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["fixed"], 2)
        self.assertEqual(out["broken"], 1)
        self.assertEqual(out["net_rescue"], 1)
        self.assertEqual(out["hard_unreachable"], 1)
        self.assertEqual(out["controllable_failures"], 2)
        self.assertAlmostEqual(out["controllable_upper_bound"], 0.8, places=9)
        self.assertEqual(out["per_slice"]["long"]["net_rescue"], 1)
        self.assertEqual(out["per_slice"]["short"]["both_pass"], 1)

    def test_direction_lower_is_better_significance(self):
        # Lower FID is better: cand (10.x) < base (15.x)
        rc, out = self.run_cli(
            "compare",
            "--base-values",
            "15.2,15.5,14.9,15.1",
            "--cand-values",
            "10.1,10.3,9.8,10.0",
            "--direction",
            "lower",
            "--resamples",
            "1000",
        )
        self.assertEqual(rc, 0, out)
        self.assertLess(out["abs_gain"], 0.0)
        self.assertTrue(out["ci_excludes_zero_favorable"])
        self.assertTrue(out["statistically_significant_favorable"])

        # Reversed: cand worse (higher) than base when lower is better -> NOT favorable
        rc2, out2 = self.run_cli(
            "compare",
            "--base-values",
            "10.1,10.3,9.8,10.0",
            "--cand-values",
            "15.2,15.5,14.9,15.1",
            "--direction",
            "lower",
            "--resamples",
            "1000",
        )
        self.assertEqual(rc2, 0, out2)
        self.assertFalse(out2["ci_excludes_zero_favorable"])
        self.assertFalse(out2["statistically_significant_favorable"])

    def test_cohens_d_paired_independent_and_constant(self):
        d_paired, w1 = stats.cohens_d([1.0, 2.0, 3.0], [2.0, 4.0, 6.0], paired=True)
        # diffs = [1, 2, 3], mean=2, sd=1 -> d=2.0
        self.assertIsNone(w1)
        self.assertAlmostEqual(d_paired, 2.0, places=9)

        d_ind, w2 = stats.cohens_d([1.0, 2.0, 3.0], [4.0, 5.0, 6.0, 7.0], paired=False)
        self.assertIsNone(w2)
        self.assertGreater(d_ind, 2.0)

        d_const, w3 = stats.cohens_d([1.0, 2.0, 3.0], [2.0, 3.0, 4.0], paired=True)
        self.assertIsNone(d_const)
        self.assertIn("zero std", w3)

    def test_wilcoxon_large_n_normal_approx(self):
        base = [float(i) for i in range(25)]
        cand = [float(i) + 1.0 + 0.01 * i for i in range(25)]
        res = stats.wilcoxon_signed_rank(base, cand)
        self.assertEqual(res["method"], "normal_approx_tie_corrected")
        self.assertTrue(res["applicable"])
        self.assertLess(res["p_value"], 1e-4)

    def test_holm_from_json_file_and_list_clamping(self):
        pf = self.ws / "pvals.json"
        pf.write_text("[0.005, 0.8, 0.9]", encoding="utf-8")
        rc, out = self.run_cli("holm", "--pvalues", str(pf), "--alpha", "0.05")
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["rejected_count"], 1)
        self.assertAlmostEqual(out["results"][0]["adjusted_p"], 0.015, places=9)
        self.assertEqual(out["results"][1]["adjusted_p"], 1.0)
        self.assertEqual(out["results"][2]["adjusted_p"], 1.0)

    def test_forensics_unmatched_ids_bool_outcomes_and_bad_outcome(self):
        bf = self.ws / "b.jsonl"
        cf = self.ws / "c.jsonl"
        bf.write_text('{"id":"1","ok":false}\n{"id":"2","ok":true}\n{"id":"only_b","ok":false}\n', encoding="utf-8")
        cf.write_text('{"id":"1","ok":true}\n{"id":"2","ok":true}\n{"id":"only_c","ok":true}\n', encoding="utf-8")
        rc, out = self.run_cli("forensics", "--base-records", str(bf), "--cand-records", str(cf), "--id-key", "id", "--outcome-key", "ok")
        self.assertEqual(rc, 0, out)
        self.assertEqual((out["fixed"], out["broken"], out["net_rescue"]), (1, 0, 1))
        self.assertEqual((out["unmatched_base_count"], out["unmatched_cand_count"]), (1, 1))

        bad_f = self.ws / "bad.jsonl"
        bad_f.write_text('{"id":"1","ok":"maybe"}\n', encoding="utf-8")
        rc_bad, _ = self.run_cli("forensics", "--base-records", str(bad_f), "--cand-records", str(cf), "--id-key", "id", "--outcome-key", "ok")
        self.assertEqual(rc_bad, 2)

    def test_aggregate_list_column_active_modules(self):
        self.write_ledger([
            {"trial_id": "A1", "candidate_id": "C01", "active_modules": ["M1", "M2"], "status": "ok", "split": "val", "seed": 1, "metrics": {"f1": 0.80}},
            {"trial_id": "A2", "candidate_id": "C01", "active_modules": ["M1", "M2"], "status": "ok", "split": "val", "seed": 2, "metrics": {"f1": 0.84}},
            {"trial_id": "A3", "candidate_id": "base", "active_modules": [], "status": "ok", "split": "val", "seed": 1, "metrics": {"f1": 0.72}},
        ])
        rc, out = self.run_cli("aggregate", "--hub", str(self.hub), "--group-by", "active_modules", "--metric", "f1")
        self.assertEqual(rc, 0, out)
        by_mod = {g["group"]["active_modules"]: g for g in out["groups"]}
        self.assertAlmostEqual(by_mod["M1+M2"]["mean"], 0.82, places=9)
        self.assertAlmostEqual(by_mod["none"]["mean"], 0.72, places=9)


if __name__ == "__main__":
    unittest.main()
