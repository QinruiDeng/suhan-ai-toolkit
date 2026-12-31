"""Offline CLI regression tests for suhan-paper-research v1.6."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1]
GATE = "research_gate.py"
SCOUT = "paper_scout.py"
AUDIT = "audit_workspace_deliverables.py"
READY = "READY_FOR_TOP_VENUE"
REFRAME = "NEEDS_REFRAMING_OR_EVIDENCE"
INSUFFICIENT = "INSUFFICIENT_FOR_TOP_VENUE"
SUPPORT = "VETO_NO_2026_FORMAL_SUPPORT"
SIGNIFICANCE = "VETO_INSUFFICIENT_TOP_VENUE_SIGNIFICANCE"
CURRENT = "supporting_2026_formal_papers"
PRIOR = "supporting_prior_formal_papers"
SURVEY = """# 选题调研
## 30 秒一页纸总览
## 2026 年痛点与白话总结
PP-01：雨天很难看清路标。
## 2026 年论文支撑与未解决反证
## 审稿人顶会充分性评判
## 开源方案和切入方向
"""
REVIEW = """# 评估
## 直接结论（够不够发顶会）
## 逐条痛点 2026 去留
雨天路标识别失败
## 审稿人多视角意见
## 故事线或下一步建议
"""


def paper(pid, year=2026, venue="CVPR", tier="CCF-A", title=None, url=None):
    return dict(
        paper_id=pid,
        title=title or f"Study {pid}",
        year=year,
        venue=venue,
        venue_tier=tier,
        official_url=url or f"https://publisher.example/{pid}",
        evidence_location="Table 4",
    )


def fixture():
    roles = ["R1_2026_freshness", "R2_top_venue_significance",
             "R3_novelty_anti_scoop", "R4_feasibility_falsifiability"]
    return dict(
        schema_version="1.6", version="v1.0001", topic="雨天识别", reviewed_at="2026-05-12T10:00:00Z",
        anchor_year=2026, target_venue_tier="CCF-A", target_venues=["CVPR"],
        painpoint_verdicts=[dict(
            painpoint_id="PP-01", title="雨天路标识别失败",
            one_sentence_plain_summary="雨天很难辨认远处的路标。",
            supporting_2026_formal_papers=[paper("P01", venue="CVPR"), paper("P02", venue="ACL")],
            still_alive_in_2026=True, anti_solved_summary="已有工作仍然无法处理夜晚的暴雨。",
            publishable_in_top_venue=True, intro_hook_en="Rain obscures distant signs.",
            significance_rating=9, item_decision="KEEP_CORE", rationale_plain="雨天漏检会影响行车安全，值得研究。")],
        specialists=[dict(role=role, summary_plain="暴雨条件下的漏检仍然很常见。",
                          key_findings=["暴雨中识别率下降"], blocking_concerns=[]) for role in roles],
        dimension_scores=dict(freshness_2026_evidence=8, top_venue_significance_story=8,
                              novelty_anti_scoop_boundary=8, falsifiability_oss_feasibility=8,
                              narrative_evidence_completeness=8),
        aggregate_score=80, hard_vetoes_triggered=[],
        top_venue_sufficiency=dict(
            sufficient_for_top_venue=True, recommended_tier="CCF_A_TOP_VENUE", decision=READY,
            storyline_advice="从暴雨时路标为何容易漏检讲起，再展示改进效果。",
            plain_language_verdict="有充分的失败案例和可复现的公开数据支撑本方向。",
            next_actions=["复现暴雨时的错误样例"]))


class OfflineCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "outputs"
        self.project.mkdir()
        self.verdict = self.root / "verdict.json"
        self.papers = self.root / "papers.json"
        self.report = self.project / "survey_report_v1.0001.md"
        self.data = fixture()
        self.item = self.data["painpoint_verdicts"][0]
        self.top = self.data["top_venue_sufficiency"]
        self.rows = [
            dict(id="P01", title="Study P01", year=2026, venue="CVPR"),
            dict(id="P02", title="Study P02", year=2026, venue="ACL"),
        ]
        self.save(self.papers, {"papers": self.rows})

    def save(self, path, obj):
        path.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")

    def cli(self, expected, script, *args):
        proc = subprocess.run([sys.executable, "-B", str(SCRIPTS / script), *map(str, args)],
                              cwd=self.root, capture_output=True, encoding="utf-8", timeout=20)
        self.assertEqual(proc.returncode, expected, proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        if "--json" in args:
            result = json.loads(proc.stdout)
            self.assertIs(result["ok"], expected == 0)
            return result
        return proc.stdout

    def evaluate(self, expected=0, *args):
        self.save(self.verdict, self.data)
        return self.cli(expected, GATE, "evaluate-review", "--verdict", self.verdict, *args, "--json")

    def check(self, content, expected=0, *args):
        self.save(self.verdict, self.data)
        self.report.write_text(content, encoding="utf-8")
        return self.cli(expected, GATE, "check-report", "--report", self.report, *args, "--json")

    def audit(self, expected=0, *args):
        self.save(self.verdict, self.data)
        return self.cli(expected, AUDIT, "--project-dir", self.project, *args, "--json")


class ReviewTests(OfflineCase):
    def test_ready_with_catalog(self):
        result = self.evaluate(0, "--papers-json", self.papers)
        self.assertEqual(result["effective_decision"], READY)
        self.assertEqual(result["aggregate_score"], 80)
        self.assertEqual(result["errors"], [])

    def test_strict_threshold(self):
        self.assertEqual(self.evaluate(1, "--strict-ccf-a")["effective_decision"], REFRAME)
        self.data["dimension_scores"]["freshness_2026_evidence"] = 10
        self.data["aggregate_score"] = 85
        self.assertEqual(self.evaluate(0, "--strict-ccf-a")["aggregate_score"], 85)

    def test_no_evidence_veto(self):
        self.item[CURRENT] = []
        result = self.evaluate(1)
        self.assertIn(SUPPORT, result["hard_vetoes_triggered"])
        self.assertEqual(result["effective_decision"], INSUFFICIENT)

    def test_one_formal_paper_without_exemption_triggers_veto(self):
        self.item[CURRENT] = [paper("P01")]
        result = self.evaluate(1)
        self.assertIn(SUPPORT, result["hard_vetoes_triggered"])
        self.assertEqual(result["effective_decision"], INSUFFICIENT)

    def test_preprints_and_non_main_track_blocked(self):
        for name in ("arXiv", "CoRR", "CVPR preprint", "under review", "Submitted", "bioRxiv", "medRxiv",
                     "CVPR 在审", "ICLR 预印本", "CVPR Workshop", "ACL Findings",
                     "CVPR Workshop论文", "ACL Findings论文", "ACL Rolling Review"):
            with self.subTest(venue=name):
                self.item[CURRENT] = [paper("P01", venue=name), paper("P02", venue="ACL")]
                self.assertIn(SUPPORT, self.evaluate(1)["hard_vetoes_triggered"])

    def test_other_tier_blocked(self):
        self.item[CURRENT] = [paper("P01", tier="Other"), paper("P02", tier="Other")]
        result = self.evaluate(1)
        self.assertIn(SUPPORT, result["hard_vetoes_triggered"])
        self.assertEqual(result["effective_decision"], INSUFFICIENT)

    def test_fake_publisher_url_and_arxiv_doi_blocked(self):
        for url in ("https://arxiv.org/abs/2605.00001", "http://EXPORT.ARXIV.ORG.:80/a",
                    "https://doi.org/10.48550/arXiv.2605.00001",
                    "https://doi.org/10.48550%2FarXiv.2605.00001",
                    "https://doi.org/10.48550%252FarXiv.2605.00001",
                    "https://www.biorxiv.org/content/10.1101/1",
                    "ftp://site.example", "https:///bad", "https://site.example:bad", "https://arxiv.org@site.example"):
            with self.subTest(url=url):
                self.item[CURRENT] = [paper("P01", url=url), paper("P02")]
                self.assertIn(SUPPORT, self.evaluate(1)["hard_vetoes_triggered"])

    def test_duplicate_paper_by_id_title_or_url_blocked(self):
        # Same ID
        self.item[CURRENT] = [paper("P01"), paper("P01")]
        self.assertIn(SUPPORT, self.evaluate(1)["hard_vetoes_triggered"])
        # Different ID, identical title
        self.item[CURRENT] = [paper("P01", title="Same Work"), paper("P02", title="Same   Work!")]
        self.assertIn(SUPPORT, self.evaluate(1)["hard_vetoes_triggered"])
        # Different ID & title, identical official_url (including trailing #fragment)
        self.item[CURRENT] = [paper("P01", url="https://openaccess.thecvf.com/p1"),
                              paper("P02", url="https://openaccess.thecvf.com/p1/#page=4")]
        self.assertIn(SUPPORT, self.evaluate(1)["hard_vetoes_triggered"])

    def test_duplicate_painpoint_id_rejected(self):
        dup = copy.deepcopy(self.item)
        dup["title"] = "另一条痛点却复用编号"
        self.data["painpoint_verdicts"].append(dup)
        self.evaluate(2)

    def test_decimal_half_up_boundary_no_float_drift(self):
        self.data["dimension_scores"].update(
            freshness_2026_evidence=6.33,
            top_venue_significance_story=6.5,
            novelty_anti_scoop_boundary=6.5,
            falsifiability_oss_feasibility=6.78,
            narrative_evidence_completeness=6.5,
        )
        self.data["aggregate_score"] = 65.0
        result = self.evaluate(1)
        self.assertEqual(result["aggregate_score"], 65.0)
        self.assertEqual(result["effective_decision"], REFRAME)

    def test_min_2026_formal_below_2_rejected(self):
        self.save(self.verdict, self.data)
        self.cli(2, GATE, "evaluate-review", "--verdict", self.verdict, "--min-2026-formal", 1)

    def test_every_core_checked_separately(self):
        other = dict(copy.deepcopy(self.item), painpoint_id="PP-02")
        other[CURRENT] = []
        self.data["painpoint_verdicts"].append(other)
        self.assertIn("PP-02", str(self.evaluate(1)["errors"]))
        other["item_decision"] = "DROP"
        self.evaluate()

    def niche(self, ids=("PP-01",)):
        self.data["niche_subfield_exemption"] = dict(
            enabled=True,
            justification="该极小众细分方向截至检索日 2026 年全年正式顶会仅录用 1 篇。",
            applicable_painpoint_ids=list(ids),
        )
        self.item[CURRENT] = [paper("P01")]
        self.item[PRIOR] = [paper("P03", 2025)]

    def test_niche_exemption(self):
        self.niche()
        self.evaluate()
        self.save(self.papers, self.rows + [dict(id="P03", title="Study P03", year=2025, venue="CVPR")])
        self.evaluate(0, "--papers-json", self.papers)

    def test_niche_exemption_scoped_per_painpoint(self):
        self.niche(ids=("PP-01",))
        other = copy.deepcopy(self.item)
        other["painpoint_id"] = "PP-02"
        other["title"] = "强眩光漏检"
        other[CURRENT] = [paper("P02", venue="ACL")]
        other[PRIOR] = [paper("P04", 2025, venue="ICLR")]
        self.data["painpoint_verdicts"].append(other)
        # PP-02 is NOT in applicable_painpoint_ids -> must fail!
        result = self.evaluate(1)
        self.assertIn(SUPPORT, result["hard_vetoes_triggered"])
        self.assertIn("PP-02", str(result["errors"]))
        # Adding PP-02 explicitly allows both
        self.data["niche_subfield_exemption"]["applicable_painpoint_ids"].append("PP-02")
        self.evaluate(0)

    def test_niche_cannot_replace_current(self):
        self.niche()
        self.item[CURRENT] = []
        self.assertIn(SUPPORT, self.evaluate(1)["hard_vetoes_triggered"])

    def test_niche_requires_real_prior_year(self):
        self.niche()
        self.evaluate(1, "--papers-json", self.papers)
        for ref in (paper("P03", 2024), paper("P03", 2025, "arxiv"), paper("P01", 2025),
                    paper("P03", 2025, tier="Other")):
            self.item[PRIOR] = [ref]
            self.evaluate(1)

    def test_niche_requires_justification_and_ids(self):
        self.niche()
        self.data["niche_subfield_exemption"]["justification"] = "很小众          "
        self.assertIn(SUPPORT, self.evaluate(1)["hard_vetoes_triggered"])
        self.niche(ids=())
        self.assertIn(SUPPORT, self.evaluate(1)["hard_vetoes_triggered"])

    def test_cross_check_id_year_title_and_venue(self):
        for change in (dict(id="P09"), dict(year=2025), dict(venue="CVPR submitted"),
                       dict(venue="ACL Rolling Review"), dict(venue="ICLR"),
                       dict(title=""), dict(title="Completely Different Title")):
            with self.subTest(change=change):
                self.save(self.papers, [dict(self.rows[0], **change), self.rows[1]])
                result = self.evaluate(1, "--papers-json", self.papers)
                self.assertIn("P01", str(result["errors"]))

    def test_solved_veto(self):
        self.item["still_alive_in_2026"] = False
        self.assertIn("VETO_SOLVED_OR_SCOOPED_IN_2026", self.evaluate(1)["hard_vetoes_triggered"])

    def test_no_core_or_unpublishable(self):
        self.item["publishable_in_top_venue"] = False
        self.assertIn(SIGNIFICANCE, self.evaluate(1)["hard_vetoes_triggered"])
        self.item.update(item_decision="DOWNGRADE_OR_MERGE", publishable_in_top_venue=True)
        self.assertIn(SIGNIFICANCE, self.evaluate(1)["hard_vetoes_triggered"])

    def test_ready_cannot_override_veto(self):
        self.data["hard_vetoes_triggered"] = ["VETO_DISCONNECTED_PAINPOINTS"]
        self.assertEqual(self.evaluate(1)["effective_decision"], INSUFFICIENT)

    def test_declared_insufficient_preserved_and_top_fields_enforced(self):
        self.top["decision"] = INSUFFICIENT
        self.assertEqual(self.evaluate(1)["effective_decision"], INSUFFICIENT)
        self.top["decision"] = READY
        for key, value in (("sufficient_for_top_venue", False), ("recommended_tier", "NOT_READY_FOR_TOP_VENUE"),
                           ("decision", REFRAME)):
            original = self.top[key]
            self.top[key] = value
            self.assertEqual(self.evaluate(1)["effective_decision"], REFRAME)
            self.top[key] = original

    def test_score_tolerance_and_recalculation(self):
        self.data["aggregate_score"] = 80.5
        self.evaluate()
        self.data["aggregate_score"] = 80.51
        self.assertEqual(self.evaluate(1)["aggregate_score"], 80)
        self.data["dimension_scores"] = dict.fromkeys(self.data["dimension_scores"], 6)
        self.assertEqual(self.evaluate(1)["effective_decision"], INSUFFICIENT)

    def test_dimension_floor_even_with_high_total(self):
        self.data["dimension_scores"].update(top_venue_significance_story=9, narrative_evidence_completeness=6)
        self.data["aggregate_score"] = 81
        self.assertEqual(self.evaluate(1)["effective_decision"], REFRAME)

    def test_weighted_score_at_lower_decision_boundary(self):
        self.data["dimension_scores"].update(freshness_2026_evidence=6, top_venue_significance_story=6,
                                             novelty_anti_scoop_boundary=7, falsifiability_oss_feasibility=8,
                                             narrative_evidence_completeness=6)
        self.data["aggregate_score"] = 65
        result = self.evaluate(1)
        self.assertEqual(result["aggregate_score"], 65)
        self.assertEqual(result["effective_decision"], REFRAME)

    def test_anchor_year_required_and_cannot_bypass_2026(self):
        del self.data["anchor_year"]
        self.evaluate(2)
        self.data["anchor_year"] = 2025
        self.evaluate(2)
        self.data["anchor_year"] = 2026
        self.save(self.verdict, self.data)
        self.cli(2, GATE, "evaluate-review", "--verdict", self.verdict, "--anchor-year", 2025)
        # Mismatch between verdict.anchor_year=2027 and default --anchor-year 2026
        self.data["anchor_year"] = 2027
        self.assertIn(SUPPORT, self.evaluate(1)["hard_vetoes_triggered"])

    def test_malformed_fields(self):
        for obj, key, bad in ((self.data, "schema_version", 1.6), (self.data, "version", "v0.0001"),
                              (self.data, "target_venues", []), (self.data, "hard_vetoes_triggered", ["FAKE"]),
                              (self.item, "one_sentence_plain_summary", "短"), (self.item, "item_decision", "PASS"),
                              (self.item, "significance_rating", True), (self.item, "still_alive_in_2026", 1),
                              (self.item[CURRENT][0], "year", "2026"), (self.top, "decision", []),
                              (self.item[CURRENT][0], "venue_tier", "unknown"),
                              (self.data["specialists"][0], "role", "R2_top_venue_significance")):
            with self.subTest(key=key):
                old = obj[key]
                obj[key] = bad
                self.evaluate(2)
                obj[key] = old

    def test_missing_nested_field(self):
        del self.item[CURRENT][0]["evidence_location"]
        self.assertIn("evidence_location", str(self.evaluate(2)["errors"]))

    def test_invalid_files_and_arguments(self):
        self.cli(2, GATE, "evaluate-review", "--verdict", self.verdict, "--json")
        self.verdict.write_text("{", encoding="utf-8")
        self.cli(2, GATE, "evaluate-review", "--verdict", self.verdict, "--json")
        self.cli(2, GATE, "evaluate-review", "--verdict", self.verdict, "--min-2026-formal", 0)
        self.cli(2, GATE, "check-report", "--report", self.report, "--json")


class ReportTests(OfflineCase):
    def test_survey_brief_review(self):
        self.assertEqual(self.check(SURVEY)["report_type"], "survey")
        self.report = self.project / "focus_direction_brief_v1.0001.md"
        self.assertEqual(self.check(SURVEY)["report_type"], "brief")
        self.report = self.project / "painpoint_review_report_v1.0001.md"
        self.assertEqual(self.check(REVIEW, 0, "--verdict", self.verdict)["report_type"], "review")

    def test_json_limit_unclosed_and_unlabelled_fence(self):
        block = SURVEY + "```json\n" + "{}\n" * 25
        self.check(block + "```\n")
        for end in ("", "```\n"):
            self.assertIn("raw_json_dump", str(self.check(block + "{}\n" + end, 1)["errors"]))
        # Unlabelled JSON block > 25 lines caught (both object and numeric array)
        unlabelled = SURVEY + "```\n{\n" + '  "k": 1,\n' * 25 + "}\n```\n"
        self.assertIn("raw_json_dump", str(self.check(unlabelled, 1)["errors"]))
        unlabelled_arr = SURVEY + "```\n[1,\n" + "  2,\n" * 25 + "]\n```\n"
        self.assertIn("raw_json_dump", str(self.check(unlabelled_arr, 1)["errors"]))

    def test_fence_delimiter_and_language(self):
        block = SURVEY + "~~~~JSON\n" + "{}\n" * 24 + "~~~\n```\n~~~~"
        self.assertIn("raw_json_dump", str(self.check(block, 1)["errors"]))
        self.check(SURVEY + "```python\nKEEP_CORE\n$$x$$\n" + "x\n" * 40 + "```")

    def test_jargon_in_prose_and_heading(self):
        content = SURVEY + "## 状态KEEP_CORE\n裁决为VETO_NO_2026_FORMAL_SUPPORT，见 `dimension_scores`、`aggregate_score`、DROP。"
        errors = self.check(content, 1)["errors"]
        for token in ("internal_jargon_leak", "KEEP_CORE", SUPPORT, "dimension_scores", "aggregate_score", "DROP"):
            self.assertIn(token, str(errors))
        # Lowercase English 'drop' should NOT false-positive
        self.check(SURVEY + "Rain causes a sharp drop in recall.")

    def test_appendices_and_return_to_main(self):
        for heading in ("附录", "Appendix", "技术对照", "术语对照"):
            block = SURVEY + f"## {heading}\n### 附录细节\nKEEP_CORE\n$$x$$\n```json\n" + "{}\n" * 26
            block += "```\n### 子章节\nR1_2026_freshness\n"
            self.check(block)
            self.check(block + "## 正文\n审稿状态为READY_FOR_TOP_VENUE", 1)

    def test_formula_requires_individual_and_non_negated_explanation(self):
        for formula in ("$$x=y$$", "$$\nx=y\n$$"):
            errors = self.check(SURVEY + formula + "\n这里只写变量名。", 1)["errors"]
            self.assertIn("formula_plain_translation", str(errors))
            self.check(SURVEY + formula + "\n\n大白话解释：两个值一样。")
        # Negated plain phrase must NOT satisfy formula check
        for bad_line in ("这里没有白话翻译。", "白话解释缺失。", "此处不提供大白话翻译。"):
            self.assertIn("formula_plain_translation",
                          str(self.check(SURVEY + "$$x=y$$\n" + bad_line, 1)["errors"]))
        # Two formulas cannot share one single explanation
        self.assertIn("formula_plain_translation",
                      str(self.check(SURVEY + "$$a=1$$\n$$b=2$$\n大白话解释：只解释了一个。", 1)["errors"]))
        self.check(SURVEY + "$$a=1$$\n大白话解释：甲等于一。\n$$b=2$$\n通俗来说：乙等于二。")

    def test_formula_window_counts_nonempty_prose(self):
        content = SURVEY + "$$x$$\n\n```txt\n通俗\n```\n" + "数据。\n\n" * 5
        self.check(content + "直观理解，数值越大越好。")
        self.check(content + "数据。\n直观理解，数值越大越好。", 1)

    def test_required_headings_not_from_appendix_or_fence(self):
        for text, kind in ((SURVEY, "survey"), (SURVEY, "brief"), (REVIEW, "review")):
            for line in text.splitlines():
                if line.startswith("## "):
                    invalid = text.replace(line, "") + f"```\n{line}\n```\n# 附录\n{line}"
                    errors = self.check(invalid, 1, "--report-type", kind)["errors"]
                    self.assertIn("required_plain_sections", str(errors))

    def test_alignment_all_ids_and_exact_match(self):
        self.data["painpoint_verdicts"].append(dict(self.item, painpoint_id="PP-02", title="光线太暗"))
        self.check(SURVEY + "PP-020\n## 附录\nPP-02", 1, "--verdict", self.verdict)
        self.check(SURVEY + "光线太暗", 0, "--verdict", self.verdict)

    def test_bidirectional_verdict_alignment(self):
        # Verdict NOT ready, report claims ready -> fail
        self.top["sufficient_for_top_venue"] = False
        for claim in ("最终裁决：足以支撑发顶会（直接放行）", "足以支撑发一篇顶会论文，建议进入实验阶段"):
            result = self.check(SURVEY + claim, 1, "--verdict", self.verdict)
            self.assertIn("verdict_alignment", str(result["errors"]))
        self.check(SURVEY + "证据不足以支撑发顶会，不建议直接放行。", 0, "--verdict", self.verdict)
        self.check(REVIEW + "目前不能放行。", 0, "--report-type", "review", "--verdict", self.verdict)
        # Verdict READY, report claims insufficient/reject -> fail!
        self.top["sufficient_for_top_venue"] = True
        for bad in ("最终结论：不足以支撑发顶会，建议打回重挖。", "最终裁决：暂不放行。"):
            result2 = self.check(SURVEY + bad, 1, "--verdict", self.verdict)
            self.assertIn("verdict_alignment", str(result2["errors"]))
        # Conditional wording when READY is allowed
        self.check(SURVEY + "如果证据不足以支撑发顶会，则重新检索。")

    def test_check_report_cross_checks_papers_json_prior_and_anchor_year(self):
        self.check(SURVEY, 0, "--verdict", self.verdict, "--papers-json", self.papers)
        empty_catalog = self.root / "empty_papers.json"
        self.save(empty_catalog, {"papers": []})
        res = self.check(SURVEY, 1, "--verdict", self.verdict, "--papers-json", empty_catalog)
        self.assertIn("verdict_papers_mismatch", str(res["errors"]))
        # Missing 2025 prior paper in catalog caught
        self.item[PRIOR] = [paper("P99", 2025)]
        res_prior = self.check(SURVEY, 1, "--verdict", self.verdict, "--papers-json", self.papers)
        self.assertIn("P99", str(res_prior["errors"]))
        del self.item[PRIOR]
        # Mismatched anchor_year caught
        self.data["anchor_year"] = 2027
        res_year = self.check(SURVEY, 1, "--verdict", self.verdict, "--anchor-year", 2026)
        self.assertIn("anchor_year", str(res_year["errors"]))

    def test_missing_paper_catalog(self):
        self.check(SURVEY, 2, "--papers-json", self.root / "missing.json")


class ScoutTests(OfflineCase):
    def scout(self, *args):
        rows = [
            paper("A"),
            paper("B", venue="Journal of Ecology"),
            paper("C", venue="ICML under review"),
            paper("D", 2025),
            paper("E", 2024, "arXiv"),
            paper("F", 2027),
            paper("G", venue="CVPR Workshop"),
            paper("H", venue="CVPR 在审"),
            paper("A"),
        ]
        self.save(self.papers, rows)
        self.cli(0, SCOUT, "--offline-input", self.papers, "--out", self.project, *args)
        path, = self.project.glob("papers_v*.json")
        return json.loads(path.read_text(encoding="utf-8"))

    def test_offline_stats_flags_and_legacy_fields(self):
        data = self.scout()
        self.assertEqual(data["anchor_year"], 2026)
        # Formal 2026: A (CVPR top), B (Journal of Ecology), G (CVPR Workshop -> formal but NOT top main track)
        # Preprint 2026: C (ICML under review), H (CVPR 在审)
        self.assertEqual(data["anchor_year_stats"], dict(
            formal_anchor_year=3, formal_top_venue_anchor_year=1,
            preprint_anchor_year=2, formal_prior_years=1, preprint_prior_years=1
        ))
        self.assertEqual((data["retrieved"], data["eligible"]), (9, 8))
        for p in data["papers"]:
            self.assertIs(p["is_formal_venue"], p["title"] not in ("Study C", "Study E", "Study H"))
            self.assertIs(p["is_anchor_year_formal"], p["title"] in ("Study A", "Study B", "Study G"))
            self.assertIn("score_components", p)
            self.assertTrue(p.get("id"))
            self.assertTrue(p.get("bibtex_key"))

    def test_markdown_passes(self):
        self.scout()
        text = self.report.read_text(encoding="utf-8")
        for part in ("30 秒一页纸总览", "论文覆盖与核验统计", "方向地图", "论文通俗档案卡", "真实痛点", "顶会审稿人"):
            self.assertIn(part, text)
        self.check(text)

    def test_scout_auto_assigns_ids_and_passes_full_audit_without_preassigned_ids(self):
        # Raw papers WITHOUT pre-assigned id/paper_id (exact online-recall shape!)
        raw = [
            dict(title="RainVision One", authors=["Alice Lin"], year=2026, venue="CVPR",
                 abstract="We propose rain sign detection.", paper_url="https://openaccess.thecvf.com/p1"),
            dict(title="RainVision Two", authors=["Bob Wu"], year=2026, venue="ICLR",
                 abstract="We study storm sign recognition.", paper_url="https://openreview.net/forum?id=p2"),
        ]
        self.save(self.papers, raw)
        self.cli(0, SCOUT, "--offline-input", self.papers, "--out", self.project)
        exported = json.loads((self.project / "papers_v1.0001.json").read_text(encoding="utf-8"))
        p_by_title = {p["title"]: p for p in exported["papers"]}
        p1, p2 = p_by_title["RainVision One"], p_by_title["RainVision Two"]
        self.assertTrue(p1["id"].startswith("P") and p2["id"].startswith("P"))
        self.assertNotEqual(p1["id"], p2["id"])
        self.item[CURRENT] = [
            paper(p1["id"], title="RainVision One", venue="CVPR", url="https://openaccess.thecvf.com/p1"),
            paper(p2["id"], title="RainVision Two", venue="ICLR", url="https://openreview.net/forum?id=p2"),
        ]
        with self.report.open("a", encoding="utf-8") as stream:
            stream.write(f"\nPP-01：雨天的路标会被误读（[{p1['id']}], [{p2['id']}]）。\n")
        result = self.audit(0, "--check-plain-language", "--verdict", self.verdict,
                            "--papers-json", self.project / "papers_v1.0001.json",
                            "--bib", self.project / "references_v1.0001.bib")
        self.assertEqual(result["citations"]["json_papers"], 2)
        self.assertEqual(result["citations"]["bib_survey_ids"], 2)
        self.assertEqual(result["review"]["effective_decision"], READY)

    def test_custom_anchor_and_reload(self):
        data = self.scout("--anchor-year", 2025)
        self.assertEqual(data["anchor_year_stats"]["formal_anchor_year"], 1)
        self.cli(0, SCOUT, "--offline-input", self.project / "papers_v1.0001.json", "--out", self.project,
                 "--top", 1, "--format", "json", "--no-archive-old")
        self.assertTrue(self.report.exists())
        latest = json.loads((self.project / "papers_v1.0002.json").read_text(encoding="utf-8"))
        self.assertEqual(len(latest["papers"]), 1)

    def test_previous_versions_archived_intact(self):
        names = ["painpoint_review_report_v1.0003.md", "painpoint_review_verdict_v1.0003.json",
                 "survey_report_v1.0001.md", "focus_direction_brief_v1.0001.md",
                 "papers_v1.0001.json", "references_v1.0001.bib"]
        for name in names:
            (self.project / name).write_text(name, encoding="utf-8")
        self.assertEqual(self.scout()["version"], "v1.0004")
        for name in names:
            self.assertFalse((self.project / name).exists())
            archived = self.root / "tmp" / "suhan-paper-research" / name
            self.assertEqual(archived.read_text(encoding="utf-8"), name)

    def test_missing_input(self):
        self.cli(2, SCOUT, "--offline-input", self.root / "missing.json", "--out", self.project)


class AuditTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.report.write_text(SURVEY, encoding="utf-8")
        self.flags = ("--check-plain-language", "--verdict", self.verdict, "--papers-json", self.papers)

    def test_legacy_citations_and_links(self):
        bib = self.root / "refs.bib"
        bib.write_text("@article{abc,\n  note={Survey ID: P01},\n}\n", encoding="utf-8")
        self.save(self.papers, [{"id": "P01", "bibtex_key": "abc"}])
        self.report.write_text("旧版报告 [P01]", encoding="utf-8")
        flags = ("--papers-json", self.papers, "--bib", bib)
        result = self.audit(0, *flags)
        self.assertEqual(result["citations"]["issues"], {})
        self.assertNotIn("reports", result)
        self.report.write_text("[P42] [缺失链接](missing.md)", encoding="utf-8")
        result = self.audit(1, *flags)
        self.assertEqual(len(result["broken_local_links"]), 1)
        self.assertIn("orphan_paper_ids", result["citations"]["issues"])

    def test_empty_or_commented_bib_and_orphan_p1_and_zero_reports_rejected(self):
        empty_bib = self.root / "empty.bib"
        empty_bib.write_text("", encoding="utf-8")
        res_bib = self.audit(1, "--papers-json", self.papers, "--bib", empty_bib)
        self.assertIn("empty_bib_file", res_bib["citations"]["issues"])
        # Fully commented-out BibTeX must ALSO fail as empty!
        commented_bib = self.root / "commented.bib"
        commented_bib.write_text("% @article{a2026,\n%   note = {Survey ID: P01},\n% }\n", encoding="utf-8")
        res_comm = self.audit(1, "--papers-json", self.papers, "--bib", commented_bib)
        self.assertIn("empty_bib_file", res_comm["citations"]["issues"])
        # Explicit [P1] citation when only P2/P3 exist must be flagged as orphan!
        p23_papers = self.root / "p23.json"
        self.save(p23_papers, [{"id": "P2", "bibtex_key": "k2"}, {"id": "P3", "bibtex_key": "k3"}])
        p23_bib = self.root / "p23.bib"
        p23_bib.write_text("@article{k2,\n  note={Survey ID: P2},\n}\n@article{k3,\n  note={Survey ID: P3},\n}\n", encoding="utf-8")
        self.report.write_text("引用 [P1] 与 [P2]", encoding="utf-8")
        res_p1 = self.audit(1, "--papers-json", p23_papers, "--bib", p23_bib)
        self.assertIn("orphan_paper_ids", res_p1["citations"]["issues"])
        self.assertIn("P1", str(res_p1["citations"]["issues"]["orphan_paper_ids"]))
        # Remove all user-facing markdown deliverables -> must fail under --check-plain-language or --verdict
        self.report.unlink()
        res_empty = self.audit(1, *self.flags)
        self.assertIn("missing_deliverable_reports", res_empty)

    def test_legacy_cleanliness(self):
        (self.project / "survey_report_v1.0002.md").touch()
        (self.project / "old_notes.txt").touch()
        result = self.audit(1)
        self.assertEqual(len(result["duplicate_version_groups"]), 1)
        self.assertEqual(result["legacy_naming_hits"], ["old_notes.txt"])

    def test_combined_pass_and_exclusions(self):
        for name in ("README.md", "CHANGELOG.md", "tmp/stale.md", "docs/.hidden/report.md"):
            path = self.project / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("KEEP_CORE", encoding="utf-8")
        (self.project / "painpoint_review_report_v1.0001.md").write_text(REVIEW, encoding="utf-8")
        result = self.audit(0, *self.flags)
        self.assertEqual(len(result["reports"]), 2)
        self.assertEqual(result["review"]["effective_decision"], READY)

    def test_combined_failures_collected(self):
        self.report.write_text(SURVEY.replace("PP-01", "KEEP_CORE"), encoding="utf-8")
        self.save(self.papers, [])
        result = self.audit(1, *self.flags)
        self.assertIn(SUPPORT, result["review"]["hard_vetoes_triggered"])
        errors = str(result["reports"][0]["errors"])
        self.assertIn("internal_jargon_leak", errors)
        self.assertIn("verdict_alignment", errors)

    def test_optional_flags_are_independent(self):
        self.report.write_text("旧版报告 PP-01", encoding="utf-8")
        self.audit(0, "--verdict", self.verdict)
        self.audit(1, "--check-plain-language")
        self.report.write_text(SURVEY.replace("PP-01", "其他"), encoding="utf-8")
        self.audit(1, "--verdict", self.verdict)
        self.audit(0, "--check-plain-language")

    def test_thresholds_and_text_output(self):
        self.audit(1, *self.flags, "--strict-ccf-a")
        self.audit(1, *self.flags, "--min-2026-formal", 3)
        self.audit(1, *self.flags, "--anchor-year", 2027)
        text = self.cli(0, AUDIT, "--project-dir", self.project, *self.flags)
        self.assertIn(READY, text)
        self.assertIn(self.report.name, text)

    def test_input_errors(self):
        self.audit(2, "--verdict", self.root / "missing.json")
        self.data["specialists"] = []
        self.audit(2, *self.flags)
        self.audit(2, "--bib", self.root / "missing.bib")
        self.save(self.papers, {"papers": {}})
        self.audit(2, "--papers-json", self.papers)
