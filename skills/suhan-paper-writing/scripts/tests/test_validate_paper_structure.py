#!/usr/bin/env python3
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import validate_paper_structure as validator


REPORT = """# E1 E2 E3
## Title / Abstract
## Introduction
## Related Work
## Method
## Experiments
## Conclusion
| Paragraph | Exemplar |
| --- | --- |
| P01 | [E1] |
## Length and density comparison
| Sample | Words | Pages |
| --- | ---: | ---: |
| [E2] | 5000 | 未载 |
## Originality review
All six sections were independently authored from repository code and verified citations.
"""


def paper(last="Performance is limited by memory.", method=None):
    if method is None:
        method = r"See Fig.~\ref{fig:net}. \begin{align}x=1\end{align}"
    return r"""\begin{document}
\begin{abstract}Summary.\end{abstract}
\section{Introduction}Intro.
\section{Related Work}Related \citep[see][p. 1]{a,b}.
\section{Approach}
""" + method + r"""
\begin{figure}\label{fig:net}\end{figure}
\section{Evaluation}Results.
\section{Conclusion}\label{sec:conclusion}
""" + last + "\n" + r"\end{document}"


class PaperTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def put(self, name, value):
        path = self.root / name
        path.write_text(value, encoding="utf-8")
        return path

    def check(self, text, **kwargs):
        return validator.validate(self.put("p.tex", text), **kwargs)

    def test_conclusion_positive(self):
        for last in (
            "We are limited in dim light, e.g., indoor scenes.",
            "Our scope is narrow, i.e. daytime only.",
            r"Memory is a bottleneck in Fig.~\ref{fig:net} and Eq. 2.",
            "We rely on an assumption from Lee et al. (2023).",
            "The runtime overhead is 2.1 seconds.",
            "Generalization to unseen rooms remains challenging.",
            r"Performance \emph{degrades} in rain.\footnote{More \textbf{details}.}",
            "我们的方法受限于显存容量。", "模型具有速度上的局限性。",
            "Failures occur at night. % final comment\n" + r"\bibliography{refs}",
        ):
            with self.subTest(last=last):
                self.assertEqual(self.check(paper(last))[0], [])

    def test_conclusion_must_be_final_and_specific(self):
        for last in (
            "", "The model is limited at night. Results are promising.",
            "There are some limitations. We achieve robust results.",
            "Our approach has some limitations.", "We leave this to future work.",
            "Our results remain strong.", "We have no known limitations.",
            "We perform well on challenging datasets.", "Some challenges remain.",
            "Performance is limited.", "Our scope is narrow.",
            "Future work will improve performance.", "We achieve higher accuracy with no extra overhead.",
            r"Results improve.\footnote{An \emph{important} limitation.}",
            "We perform well. % overhead is high.",
            r"All done.\label{limitation}",
            r"All done.\begin{thebibliography}{1}\bibitem{a}Failure.\end{thebibliography}",
            r"All done.\appendix\section{Proof}A memory bottleneck.",
            r"All done.\section*{Acknowledgements}The scope is narrow.",
            "该算法仍有不足。实验验证了方法的有效性。",
            "Our method has some overhead.",
            "Our assumptions could be relaxed.",
            "我们的方法没有任何限制。",
            "Future work will cover more languages."
        ):
            with self.subTest(last=last):
                self.assertIn("Conclusion final sentence must explicitly state a concrete limitation",
                              self.check(paper(last))[0])

    def test_playbook_limitation_examples_pass(self):
        examples = (
            "A limitation of this study is that all queries were in English, leaving cross-language retrieval untested.",
            "A limitation of our guarantee is that it requires convexity and therefore does not cover nonconvex objectives.",
            "One limitation is that the index must fit in device memory, so our measurements do not establish latency under disk paging.",
            "A limitation of our evaluation is that all test windows precede the policy change, leaving post-change forecast error unknown.",
            "A limitation of the method is its lower recall than the baseline on the heavily occluded subset.",
        )
        for last in examples:
            with self.subTest(last=last):
                self.assertEqual(self.check(paper(last))[0], [])

    def test_trailing_material_and_abbreviations(self):
        last = (r"Data is limited, e.g., for scenes in Fig. 3. \cite{b}\label{closing}"
                r"\begin{thebibliography}{9}\bibitem{b} Good results.\end{thebibliography}")
        self.assertFalse(self.check(paper(last))[0])
        self.assertEqual(validator.final_sentence("First. Limited to Eq. 3 at 1.5 GHz."), "Limited to Eq. 3 at 1.5 GHz")

    def test_headings_variants_and_six_required(self):
        for method, evaluation, conclusion in (
            ("Methodology", "Experiments", "Conclusions"),
            ("Method", "Empirical Results", "Discussion and Conclusion"),
            ("Framework", "Experimental Results", "Conclusion and Future Work"),
            ("Proposed Method", "Evaluation", "Conclusion"),
        ):
            text = paper().replace("Approach", method).replace("Evaluation", evaluation)
            text = text.replace(r"\section{Conclusion}", r"\section*[Short]{\textbf{" + conclusion + "}}")
            self.assertFalse(self.check(text)[0])
        for name in ("abstract", "Introduction", "Related Work", "Approach", "Evaluation", "Conclusion"):
            with self.subTest(name=name):
                errors, _ = self.check(paper().replace(name, "Missing"))
                self.assertTrue(any("missing required section" in item for item in errors))

    def test_method_threshold_figures_and_venues(self):
        for words in (120, 121):
            errors, warnings = self.check(paper(method="word " * words))
            self.assertFalse(errors)
            self.assertEqual(any("equation" in w for w in warnings), words > 120)
            self.assertTrue(any("no figure reference" in w for w in warnings))
            self.assertTrue(any("unreferenced figure/table" in w for w in warnings))
        for equation in (r"\[x\]", r"\begin{equation*}1\end{equation*}",
                         r"\begin{gather}x\end{gather}", r"\begin{align*}x\end{align*}"):
            errors, warnings = self.check(paper(method="word " * 121 + r"\cref{fig:net}" + equation))
            self.assertFalse(errors)
            self.assertFalse(any("equation" in w or "figure" in w for w in warnings))
        for venue in validator.VENUES:
            errors, warnings = self.check(paper(), venue=venue)
            self.assertFalse(errors)
            self.assertEqual(any("align" in w for w in warnings), venue == "ieee")
        self.assertTrue(any("align" in w for w in self.check(r"\documentclass{IEEEtran}" + paper())[1]))

    def test_tex_comments_nested_labels_and_scope(self):
        self.assertEqual(validator.strip_comments("a\\%b%c\nd\\\\%hide"), "a\\%b\nd\\\\")
        self.assertIsNone(validator.brace_group("{oops", 0))
        text = r"""\newcommand{\myfig}[2]{\caption{#1}\label{#2}}
\myfig{Caption {one} \{two\}}{fig:a}
\Cref{fig:a,fig:b} % TODO
"""
        errors, warnings = self.check(text, scope="section")
        self.assertFalse(errors)
        self.assertEqual([w for w in warnings if "unresolved" in w], ["unresolved reference: fig:b"])
        errors, _ = self.check(paper() + "\n" + text + r"\label{fig:a} TODO")
        for token in ("duplicate label", "unresolved reference", "placeholder", "after end"):
            self.assertTrue(any(token in e for e in errors))

    def test_bib_and_blueprint(self):
        plan = self.put("plan.json", json.dumps({"planned_figures": [{"label": "fig:net", "caption": "Architecture"}],
                   "sections": [{"tables": ["tab:a"], "core_citations": ["a", {"bibtex_key": "c"}]}]}))
        bib = self.put("refs.bib", "@article{a,}\n@book{a,}\n% @book{b,}")
        errors, _ = self.check(paper(), blueprint=plan, bib=bib)
        self.assertEqual(set(errors), {"duplicate BibTeX key: a", "undefined citation: b",
                         "missing blueprint figure/table label: tab:a", "missing blueprint core citation: c"})
        bib.write_text("@article{a,}\n@book{b,}\n@book{c,}", encoding="utf-8")
        text = paper().replace("Intro.", "We propose a model.").replace("Results.", r"Results.\label{tab:a}\cite{c}\ref{tab:a}")
        errors, warnings = self.check(text, blueprint=plan, bib=bib)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("short paper", warnings[0])

    def test_blueprint_math_and_figure_slots(self):
        plan = self.put("slots.json", json.dumps({"math_and_figure_slots": [
            {"label": "eq:one", "id": "fig:arch", "figure_id": "fig:result"},
            {"label": "unnumbered J"}
        ]}))
        errors, _ = self.check(paper(), blueprint=plan)
        self.assertEqual(set(errors), {"missing blueprint figure/table label: eq:one",
                                       "missing blueprint figure/table label: fig:arch",
                                       "missing blueprint figure/table label: fig:result"})

    def test_style_frequency_warnings_only(self):
        phrase = "It is worth noting that we do not claim optimality. "
        for n in (1, 3):
            errors, warnings = self.check(paper().replace("Intro.", phrase * n))
            self.assertFalse(errors)
            for kind in ("AI-style", "defensive"):
                self.assertEqual(any(kind in w for w in warnings), n == 3)

    def test_bare_source_files_and_exemptions(self):
        for name in ("scripts/train.py", r"data/test\_metadata.jsonl", "model.yaml"):
            errors, warnings = self.check(f"For reproducibility we use run.py. We train with {name}.", scope="section")
            self.assertFalse(errors)
            self.assertTrue(any("source file" in w and name.replace("\\", "") in w for w in warnings))
        safe = r"""\url{https://host/train.py} \href{https://host/model.yaml}{\emph{model.yaml}}
        \texttt{scripts/train.py} and \input{settings.yaml}.
        For reproducibility we release train.py. Code availability: metadata.jsonl.
        % See train.py.
        \appendix See settings.yaml."""
        self.assertFalse(any("source file" in w for w in self.check(safe, scope="section")[1]))

    def test_introduction_contributions_only_in_paper(self):
        errors, warnings = self.check(paper())
        self.assertFalse(errors)
        self.assertTrue(any("Introduction" in w and "contribution" in w for w in warnings))
        for intro in ("Our contributions are", "We propose", "We introduce", "We develop",
                      "We formulate", "We present", r"\begin{itemize}\item A\end{itemize}",
                      r"\begin{enumerate}\item A\end{enumerate}"):
            with self.subTest(intro=intro):
                self.assertFalse(any("Introduction" in w for w in self.check(paper().replace("Intro.", intro))[1]))
        self.assertFalse(any("Introduction" in w for w in self.check(paper(), scope="section")[1]))

    def test_experiment_paragraph_and_table_thresholds(self):
        def warned(paragraphs, table="", scope="paper"):
            text = paper().replace("Results.", "\n\n".join(paragraphs) + "\n" + table)
            errors, warnings = self.check(text, scope=scope)
            self.assertFalse(errors)
            return any("Experiments" in w and "paragraphs" in w for w in warnings)

        short = ["We report Fig. 1. We use 0.25. We train."] * 12
        self.assertTrue(warned(short))
        self.assertFalse(warned(short[:11]))
        self.assertFalse(warned(short, scope="section"))
        self.assertFalse(warned(short[:6] + [p + " We test." for p in short[6:]]))
        self.assertTrue(warned(short, r"\begin{table}A & 1.2 \\\end{table}"))
        self.assertFalse(warned(short, r"\begin{table}A & 1.2 \\ B & \textbf{2.5} \\\end{table}"))
        self.assertFalse(warned(short, "|Model|Score|\n|---|---|\n|A|1.2|\n|B|2.5|"))

    def test_markdown(self):
        text = """# Title
## Abstract
Summary
## Introduction
We present a model.
## Related Work
Related
## 3. Framework
Figure 1. $$x$$
## Empirical Results
Good.
## Conclusions
Memory is limited.
## References
Smith et al. (2025).
"""
        errors, warnings = validator.validate(self.put("p.md", text))
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("short paper", warnings[0])
        self.assertIn(validator.LIMIT_ERROR, validator.validate(self.put("p.md", text.replace("limited", "ample")))[0])

    def test_strict_prose_count(self):
        text = r"""\documentclass{article}
\begin{document}\section{Ignored title}
Don't lose fine-grained \emph{words} or 中文. 123 a2 \% stays % hidden
\label{hidden:label}\citep[see][p. 1]{hidden,key}\ref{fig:hidden}
\footnote{hidden \textbf{note}}$inline math$ $$display math$$ \(inline\) \[display\]
\appendix More hidden words\end{document}"""
        self.assertEqual(validator.count_prose_words(text), 8)
        for env in ("figure", "table*", "equation", "align*", "gather", "comment", "algorithm", "algorithmic"):
            with self.subTest(env=env):
                self.assertEqual(validator.count_prose_words(
                    rf"left \begin{{{env}}}hidden text\end{{{env}}} right"), 2)
        self.assertEqual(validator.count_prose_words("# Header\nVisible text\n## References\nIgnore"), 2)

    def test_venue_thresholds_and_section_scope(self):
        original = paper()
        size = validator.count_prose_words(original)
        for venue in ("iclr", "neurips", "eccv", "cvpr", "iccv", "icml", "acl", "emnlp", "ieee", "auto"):
            limit = 3800 if venue in ("iclr", "neurips", "eccv") else 3600
            for count in (limit - 1, limit):
                with self.subTest(venue=venue, count=count):
                    draft = original.replace("Intro.", "Intro. " + "word " * (count - size))
                    errors, warnings = self.check(draft, venue=venue)
                    self.assertFalse(errors)
                    short = [item for item in warnings if "short paper" in item]
                    self.assertEqual(len(short), int(count < limit))
                    if short:
                        self.assertIn(str(count), short[0])
                        self.assertIn("full-length", short[0])
        self.assertFalse(any("short paper" in w for w in self.check(original, scope="section")[1]))

    def test_acl_table_caption_order(self):
        for env in ("table", "table*"):
            for venue in ("acl", "emnlp", "cvpr"):
                for position in ("above", "below", "missing"):
                    tab = r"\begin{tabularx}data\end{tabularx}"
                    caption = r"\caption[short]{Title}"
                    row = {"above": caption + tab, "below": tab + caption, "missing": tab}[position]
                    comment = (r"\begin{comment}\caption{hidden}\end{comment}"
                               r"\begin{verbatim}\begin{table}\caption{ex}\begin{tabular}a\end{tabular}\end{table}\end{verbatim}"
                               "% \\caption{comment}\n")
                    text = rf"\begin{{{env}}}" + comment + row + rf"\end{{{env}}}"
                    errors, warnings = self.check(text, scope="section", venue=venue)
                    self.assertFalse(errors)
                    self.assertEqual(any("below the table" in w for w in warnings),
                                     position == "above" and venue in ("acl", "emnlp"))
        tblr = r"\begin{table}\caption{Top}\begin{tblr}{cc}a&b\end{tblr}\end{table}"
        self.assertTrue(any("below the table" in w for w in self.check(tblr, scope="section", venue="acl")[1]))
        verb_only = r"\begin{verbatim}\begin{table}\caption{Top}\begin{tabular}{c}a\end{tabular}\end{table}\end{verbatim}"
        self.assertFalse(any("below the table" in w for w in self.check(verb_only, scope="section", venue="acl")[1]))

    def test_prose_word_count_excludes_extra_math_refs_and_keeps_md_percent(self):
        tex = (r"\begin{document}\begin{abstract}Alpha.\end{abstract}\section{Introduction}Beta."
               r"\begin{flalign}a &= b\end{flalign}\begin{IEEEeqnarray}{rCl}c &=& d\end{IEEEeqnarray}"
               r"\section*{References}Smith et al. Reference entry words.\end{document}")
        self.assertEqual(validator.count_prose_words(tex, tex=True), 2)
        md = "# Abstract\nAccuracy reaches 95% on CityNav.\n# References\nRef words."
        self.assertEqual(validator.count_prose_words(md, tex=False), 4)

    def test_section_word_counts_no_nested_double_count_and_counts_siblings(self):
        nested = paper().replace(
            r"\section{Evaluation}Results.",
            r"\section{Experiments}One two.\subsection{Experimental Setup}Three four five.",
        )
        _, _, stats = validator._validate(self.put("nested.tex", nested), "paper", None, "cvpr", None, None)
        self.assertEqual(stats["section_word_counts"]["experiments"], 5)
        sibling = paper().replace(
            r"\section{Evaluation}Results.",
            r"\section{Experiments}One two.\section{Evaluation}Three four five.",
        )
        _, _, stats_sib = validator._validate(self.put("sib.tex", sibling), "paper", None, "cvpr", None, None)
        self.assertEqual(stats_sib["section_word_counts"]["experiments"], 5)
        cross = (r"\begin{document}\begin{abstract}Abs.\end{abstract}\section{Introduction}Intro."
                 r"\section{Related Work}Rel.\section{Method}One two.\subsection{Experimental Setup}Three four five."
                 r"\begin{verbatim}\section{Method}Fake nine ten.\end{verbatim}"
                 r"\section{Conclusion}Limited by memory.\appendix\section{Method}Appendix extra.\end{document}")
        _, _, stats_cross = validator._validate(self.put("cross.tex", cross), "paper", None, "cvpr", None, None)
        self.assertEqual(stats_cross["section_word_counts"]["method"], 2)
        self.assertEqual(stats_cross["section_word_counts"]["experiments"], 3)

    def test_imitation_rejects_unfilled_template_and_empty_originality(self):
        tpl = (SCRIPTS.parent / "templates" / "exemplar-imitation-report-template.md").read_text(encoding="utf-8")
        bypass = self.put("tpl_bypass.md", tpl.replace("P_〈填〉", "P01", 1))
        errors, _ = self.check(paper(), imitation_report=bypass)
        self.assertTrue(any("placeholder" in e.lower() for e in errors))
        stripped = self.put("tpl_stripped.md", tpl.replace("P_〈填〉", "P01", 1).replace("〈填〉", ""))
        errors_stripped, _ = self.check(paper(), imitation_report=stripped)
        self.assertTrue(any("mapping" in e.lower() or "originality" in e.lower() for e in errors_stripped))
        html_comment_orig = self.put("comment_orig.md", REPORT.replace(
            "All six sections were independently authored from repository code and verified citations.",
            "<!-- placeholder comment only -->"))
        errors_orig, _ = self.check(paper(), imitation_report=html_comment_orig)
        self.assertTrue(any("originality" in e.lower() for e in errors_orig))

    def test_imitation_required_elements(self):
        missing = self.root / "missing.md"
        self.assertTrue(self.check(paper(), imitation_report=missing)[0])
        for content in (" ", REPORT.replace("E3", "E30"), REPORT.replace("| P01 | [E1] |", "P01 [E1]"),
                        REPORT.replace("P01", "entry"), REPORT.replace("## Originality review", ""),
                        REPORT.replace("## Length and density comparison", "")):
            with self.subTest(content=content):
                self.assertTrue(self.check(paper(), imitation_report=self.put("report.md", content))[0])
        for name in ("Title / Abstract", "Introduction", "Related Work", "Method", "Experiments", "Conclusion"):
            report = self.put("report.md", REPORT.replace(name, ""))
            self.assertTrue(self.check(paper(), imitation_report=report)[0])

    def test_imitation_bilingual_mapping_and_word_columns(self):
        for number in ("P01", "P1", "1"):
            report = self.put("report.md", REPORT.replace("P01", number))
            errors, warnings = self.check(paper(), imitation_report=report)
            self.assertFalse(errors)
            self.assertFalse(any("Imitation report" in w for w in warnings))
        chinese = """# [E1] [E2] [E3]
## 逐段映射
|板块|段号|参考|
|---|---|---|
|题摘|P01|E1|
|引言|P02|E2|
|相关工作|P03|E3|
|方法|P04|E1|
|实验|P05|E2|
|结论|P06|E3|
## 体量与密度对标
|对象|正文英文词|
|---|---|
|[E1]|未提供|
## 六节四项独立性复核
六节四项均已完成独立源码与引文核对。"""
        for value in ("未提供", "未载"):
            report = self.put("report.md", chinese.replace("未提供", value))
            errors, warnings = self.check(paper(), imitation_report=report)
            self.assertFalse(errors)
            self.assertTrue(any("word counts unavailable" in item for item in warnings))

    def test_cli_word_stats_and_report_status(self):
        draft = self.put("p.tex", paper())
        cmd = [sys.executable, "-B", str(SCRIPTS / "validate_paper_structure.py"), str(draft), "--venue", "eccv"]
        output = subprocess.check_output(cmd, text=True)
        total = validator.count_prose_words(paper())
        self.assertIn(f"Word count: {total}", output)
        report = self.put("report.md", REPORT)
        data = json.loads(subprocess.check_output(cmd + ["--json", "--imitation-report", str(report)]))
        self.assertEqual(data["schema_version"], "3.1")
        self.assertTrue(data["imitation_report_checked"])
        self.assertEqual(data["word_count"], total)
        self.assertEqual(data["section_word_counts"]["abstract"], 1)
        self.assertEqual(sum(data["section_word_counts"].values()), total)
        self.assertEqual(data["venue_word_budget"], {"min_warning": 3800, "recommended_min": 5200,
                                                     "recommended_max": 7500})
        result = subprocess.run(cmd + ["--json", "--imitation-report", str(self.root / "absent")], capture_output=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["error_count"], 1)

    def test_cli_codes_and_json(self):
        cmd = [sys.executable, "-B", str(SCRIPTS / "validate_paper_structure.py"), "--json"]
        for code, last in ((0, "Limited data."), (1, "Success.")):
            result = subprocess.run(cmd + [str(self.put("p.tex", paper(last)))], text=True, capture_output=True)
            self.assertEqual(result.returncode, code)
            self.assertEqual(json.loads(result.stdout)["error_count"], code)
            self.assertFalse(json.loads(result.stdout)["imitation_report_checked"])
            self.assertTrue(any("Introduction" in w for w in json.loads(result.stdout)["warnings"]))
        for args in (["missing.tex"], ["--venue", "other"], ["--blueprint", str(self.put("bad.json", "{"))]):
            result = subprocess.run(cmd + [str(self.root / "p.tex")] + args, capture_output=True)
            self.assertEqual(result.returncode, 2)


if __name__ == "__main__":
    unittest.main()
