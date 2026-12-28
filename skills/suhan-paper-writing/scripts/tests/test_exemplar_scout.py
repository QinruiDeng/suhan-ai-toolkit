#!/usr/bin/env python3
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import exemplar_scout as scout


class ScoutTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        network = patch("urllib.request.urlopen", side_effect=AssertionError("unexpected network"))
        self.urlopen = network.start()
        self.addCleanup(network.stop)

    def put(self, name, content):
        path = self.root / name
        path.write_text(content, encoding="utf-8")
        return str(path)

    def run_scout(self, *args):
        scout.main([*args, "--out", str(self.root)])
        reports = []
        for name in ("exemplar_candidates.json", "exemplar_dna_skeleton.json"):
            data = json.loads((self.root / name).read_text())
            self.assertEqual(set(data), {"schema_version", "selection_mode", "excluded_blind_targets",
                                         "target_venue", "exemplars", "synthesized_style_contract"})
            self.assertEqual(data["schema_version"], "3.3")
            reports.append(data)
        return reports

    def test_blind_filter_aliases_before_selection(self):
        rows = [
            {"title": "The Ｂlind—Target: Revisited"},
            {"title": "Other name", "doi": "https://doi.org/10.1234/XYZ"},
            {"title": "Other Name", "arxiv_id": "2301.99999v3"},
            {"title": "Indirect alias", "url": "https://arxiv.org/abs/2301.99999"},
            {"title": "Hidden", "externalIds": {"ArXiv": "2401.12345v5"}},
            {"title": "Keep", "url": "https://arxiv.org/pdf/2401.12346.pdf"},
            {"title": "Keep too", "doi": "10.1234/xyz1"},
            {"title": "Old", "year": 2022}]
        path = self.put("papers.json", json.dumps({"candidates": rows}))
        exclusions = ["blind target", "doi:10.1234/xyz", "https://arxiv.org/pdf/2401.12345v1.pdf"]
        reports = self.run_scout("--offline-input", path, *[v for e in exclusions for v in ("--exclude", e)])
        for report in reports:
            self.assertEqual(report["excluded_blind_targets"], exclusions)
            self.assertEqual({r["title"] for r in report["exemplars"]}, {"Keep", "Keep too"})

    def test_sections_report_keeps_legacy_fields_and_selected_ids(self):
        tex = self.put('paper.tex', r"""\title{Sample}
\begin{abstract}First \emph{abstract} sentence.\end{abstract}
\section{Introduction}Intro text. % hidden
\section{Related Work}Related \cite{paper} work.
\section{Approach}A first
paragraph.\par A second paragraph.\footnote{hidden}
\begin{figure}\caption{hidden}\end{figure}
\section{Experiments}We measure the result.
\section{Conclusion}总结正文。
\bibliography{refs}hidden""")
        _, dna = self.run_scout('--user-exemplars', tex, '--exclude', 'blind title')
        report = json.loads((self.root / 'exemplar_sections.json').read_text())
        self.assertEqual(set(report), {'schema_version', 'selection_mode', 'excluded_blind_targets', 'exemplars'})
        for field in ('schema_version', 'selection_mode', 'excluded_blind_targets'):
            self.assertEqual(report[field], dna[field])
        row, = report['exemplars']
        for field in ('id', 'title', 'venue', 'year', 'url', 'source_type'):
            self.assertEqual(row[field], dna['exemplars'][0][field])
        self.assertEqual(set(row['sections']), set(scout.SCHEMA_SECTIONS))
        self.assertTrue(all(row['sections'].values()))
        self.assertNotIn('hidden', str(row['sections']))
        self.assertEqual(row['sections']['method'], ['A first paragraph.', 'A second paragraph.'])
        self.assertEqual(row['section_word_counts']['method'], 6)
        self.assertEqual(row['sections']['conclusion'], ['总结正文。'])

    def test_pdf_sections_reflow_page_breaks_and_small_caps(self):
        text = ('Running Title\nA BSTRACT\nA hyphen-\nated sentence.\n\nNext paragraph.\n'
                '1\nI NTRODUCTION\nThis crosses\n1\fRunning Title\npages.\n\n'
                'R ELATED W ORK\nOther\x01\x10\x11 authors.\nMethod\n我们使用\n中文正文。\n\n'
                'Experiments\nTests.\nC ONCLUSION\nWe conclude.\nR EFERENCES\nIgnored.\n2\f')
        sections = scout.extract_sections_text(text, tex=False)
        self.assertEqual(sections['abstract'], ['A hyphenated sentence.', 'Next paragraph.'])
        self.assertEqual(sections['introduction'], ['This crosses pages.'])
        self.assertEqual(sections['related_work'], ['Other authors.'])
        self.assertEqual(sections['method'], ['我们使用中文正文。'])
        self.assertEqual(sections['conclusion'], ['We conclude.'])
        self.assertTrue(all(sections.values()))

    def test_blind_alias_rank_before_body_read_and_extraction(self):
        path = self.put('opaque.md', '# Neutral title\n## Method\nConfidential material')
        data = self.put('aliases.json', json.dumps([
            {'title': 'Neutral title', 'doi': '10.1234/blind'},
            {'title': 'Blind target', 'doi': '10.1234/blind'},
        ]))
        with patch.object(scout, '_read_local', side_effect=AssertionError('body read')), \
                patch.object(scout, 'extract_sections_text', side_effect=AssertionError('extracted')):
            self.run_scout('--offline-input', data, '--user-exemplars', path, '--exclude', 'blind target')
        report = json.loads((self.root / 'exemplar_sections.json').read_text())
        self.assertEqual(report['exemplars'], [])

    def test_blind_pdf_header_and_selected_pdf_once(self):
        blind = self.put('opaque.pdf', '%PDF')
        keep = self.put('other.pdf', '%PDF')
        with patch.object(scout, 'pdf_header_text', side_effect=['Blind name', 'Other paper']), \
                patch.object(scout, 'pdf_text', return_value='Abstract\nClean text.') as full_text, \
                patch.object(scout, 'extract_sections_text', wraps=scout.extract_sections_text) as extract:
            self.run_scout('--user-exemplars', blind, '--user-exemplars', keep, '--exclude', 'blind name')
        full_text.assert_called_once_with(Path(keep))
        extract.assert_called_once_with('Abstract\nClean text.', tex=False)
        report = json.loads((self.root / 'exemplar_sections.json').read_text())
        row, = report['exemplars']
        self.assertEqual(row['sections']['abstract'], ['Clean text.'])

    def test_metadata_only_exports_six_empty_lists(self):
        self.run_scout('--user-exemplars', '2401.11111')
        report = json.loads((self.root / 'exemplar_sections.json').read_text())
        row, = report['exemplars']
        self.assertEqual(row['sections'], dict.fromkeys(scout.SCHEMA_SECTIONS, []))
        self.assertEqual(row['section_word_counts'], dict.fromkeys(scout.SCHEMA_SECTIONS, 0))

    def test_blind_long_preamble_and_pdf_margin_id(self):
        tex = self.put('neutral.tex', r'\documentclass{article}' + '\n% padding\n' * 300 +
                       r'\title{Hidden target}\begin{document}Private text.')
        pdf = self.put('neutral.pdf', '%PDF')
        with patch.object(scout, '_read_local', side_effect=AssertionError('body read')), \
                patch('shutil.which', side_effect=lambda name: name if name == 'pdftotext' else None), \
                patch('subprocess.run') as run:
            run.side_effect = [subprocess.CompletedProcess([], 0, b'Neutral paper'),
                               subprocess.CompletedProcess([], 0, b'arXiv:2401.12345v2')]
            self.run_scout('--user-exemplars', tex, '--user-exemplars', pdf,
                           '--exclude', 'hidden target', '--exclude', '2401.12345')
        self.assertEqual(json.loads((self.root / 'exemplar_sections.json').read_text())['exemplars'], [])

    def test_venue_ranking_count_and_duplicate(self):
        rows = [{"title": "Preprint", "venue": "arXiv", "year": 2026},
                {"title": "Formal", "venue": "ICLR", "year": 2025},
                {"title": "Best!", "venue": "arXiv", "year": 2025},
                {"title": "Best", "venue": "IEEE Conference on Computer Vision and Pattern Recognition", "year": 2023}]
        pool, chosen = self.run_scout("--offline-input", self.put("papers.json", json.dumps(rows)),
                                      "--count", "1", "--venues", "CVPR,ICLR")
        self.assertEqual([r["title"] for r in pool["exemplars"]], ["Best", "Formal", "Preprint"])
        self.assertEqual(len(chosen["exemplars"]), 1)
        self.assertEqual(chosen["selection_mode"], "auto_scouted")
        self.assertEqual(chosen["target_venue"], "CVPR")
        self.assertEqual(chosen["exemplars"][0]["section_dna"]["method"]["paragraph_count"], 0)
        self.assertTrue(chosen["synthesized_style_contract"]["anti_plagiarism_guardrails"]["abstract_patterns_only"])

    def test_local_tex_densities_and_exclusion(self):
        path = self.put("template.tex", r"""\title{Example \textbf{Article}}
\begin{abstract}A.\end{abstract}
\section{Approach}
One paragraph \citep[see]{a,b}.

Another paragraph with Fig.~1. % \cite{notReal}
\begin{align}x=1\end{align}
\begin{figure*}\end{figure*}
\begin{table}\end{table}
\section{Conclusion}Limited data.""")
        report = self.run_scout("--user-exemplars", path)[1]
        self.assertEqual(report["selection_mode"], "user_provided")
        dna = report["exemplars"][0]["section_dna"]
        self.assertEqual(set(dna), {"abstract", "introduction", "related_work",
                                    "method", "experiments", "conclusion"})
        self.assertEqual(dna["method"]["paragraph_count"], 2)
        metrics = dna["method"]["density_metrics"]
        self.assertGreater(metrics["sentences_per_paragraph"], 0)
        self.assertGreater(metrics["citation_groups_per_10_sentences"], 0)
        self.assertGreater(metrics["display_equations_per_10_sentences"], 0)
        self.assertGreater(metrics["figure_table_refs_per_10_sentences"], 0)
        self.assertFalse(self.run_scout("--user-exemplars", path, "--exclude", "example article")[0]["exemplars"])

    def test_markdown_plaintext_and_user_ids(self):
        md = self.put("paper.md", "# Paper\n## Methodology\nFigure 1. [@key]\n| A | B |\n| --- | --- |\n$$x$$")
        txt = self.put("example.txt", "Different paper\n4. Evaluation\nTest [1].\n\nMore text.")
        report = self.run_scout("--user-exemplars", md, "--user-exemplars", txt,
                                "--user-exemplars", "2401.11111", "--user-exemplars",
                                "https://arxiv.org/abs/2301.22222v2", "--exclude", "2301.22222")[1]
        self.assertEqual(len(report["exemplars"]), 3)
        papers = {r["title"]: r for r in report["exemplars"]}
        self.assertIn("arXiv:2401.11111", papers)
        stats = papers["Paper"]["section_dna"]["method"]["density_metrics"]
        self.assertGreater(stats["display_equations_per_10_sentences"], 0)
        self.assertGreater(stats["figure_table_refs_per_10_sentences"], 0)
        self.assertGreater(stats["citation_groups_per_10_sentences"], 0)
        self.assertEqual(papers["Different paper"]["section_dna"]["experiments"]["paragraph_count"], 2)

    def test_local_identifier_and_repeated_stems(self):
        md = self.put("example.md", "# Visible title\nDOI: 10.5555/Paper\n## Introduction\nText")
        tex = self.put("example.tex", r"\title{Separate manuscript}\section{Method}Text")
        args = ["--user-exemplars", md, "--user-exemplars", tex]
        self.assertEqual(len(self.run_scout(*args)[0]["exemplars"]), 2)
        pool, _ = self.run_scout(*args, "--exclude", "https://doi.org/10.5555/paper")
        self.assertEqual([r["title"] for r in pool["exemplars"]], ["Separate manuscript"])

    def test_local_exclusion_skips_path_before_opening(self):
        path = self.put("blind-target.md", "# Blind target\n## Methodology\nSecret full text")
        with patch.object(Path, "open", side_effect=AssertionError("excluded path must not be opened")), \
                patch.object(Path, "read_bytes", side_effect=AssertionError("excluded path must not be opened")), \
                patch.object(Path, "read_text", side_effect=AssertionError("excluded path must not be read")):
            self.assertIsNone(scout.user_exemplar(path, ["blind target"]))

    def test_arxiv_user_exemplar_is_filtered_before_selection(self):
        self.assertIsNone(scout.user_exemplar("2401.11111", ["https://arxiv.org/abs/2401.11111v2"]))

    def test_local_header_exclusion_happens_before_full_read(self):
        path = self.put("candidate.md", "# Blind Target\n## Methodology\nSecret full text")
        with patch.object(Path, "read_text", side_effect=AssertionError("excluded header must not be fully read")), \
                patch.object(Path, "read_bytes", side_effect=AssertionError("must not read whole file")):
            self.assertIsNone(scout.user_exemplar(path, ["blind target"]))

    def test_generic_url_blind_filter_and_exclusion_deduplication(self):
        rows = [
            {"title": "OpenReview target", "url": "https://www.openreview.net/forum?id=AbC123#review"},
            {"title": "Keep", "url": "http://openreview.net/forum?id=Keep/"},
        ]
        path = self.put("papers.json", json.dumps(rows))
        report = self.run_scout("--offline-input", path,
                                "--exclude", "https://OPENREVIEW.net/forum?id=abc123#abstract",
                                "--exclude", "https://OPENREVIEW.net/forum?id=abc123#abstract")[0]
        self.assertEqual(report["excluded_blind_targets"], ["https://OPENREVIEW.net/forum?id=abc123#abstract"])
        self.assertEqual([row["title"] for row in report["exemplars"]], ["Keep"])

    def test_density_sentence_and_grouped_reference_rules(self):
        self.assertEqual(scout.count_sentences("第一句。第二句。"), 2)
        self.assertEqual(scout.count_sentences("An e.g. example. A value 1.5 works."), 2)
        body = "第一句 [@a; @b] \\cite{c,d} [1, 2]. 第二句。"
        metrics = scout.density(body)["density_metrics"]
        self.assertEqual(metrics["citation_groups_per_10_sentences"], 15.0)
        self.assertEqual(scout.density(r"\begin{figure}\end{figure}")["density_metrics"]["figure_table_refs_per_10_sentences"], 0.0)
        self.assertGreater(scout.density("Figure 1. Table 2.")["density_metrics"]["figure_table_refs_per_10_sentences"], 0.0)

    def test_strict_density_and_schema_totals(self):
        body = r"""We don't count $a+b$ \emph{math} or \citep{smith,jones} floats. 中文
% hidden words
\begin{table*}ignored words\end{table*}
\begin{figure}more ignored\end{figure}
\begin{equation}more ignored\end{equation}
\begin{algorithm}ignored step\end{algorithm}
state-of-the-art."""
        self.assertEqual(scout.density(body)["word_count"], 9)
        self.assertEqual(scout.empty_section()["word_count"], 0)
        source = self.put("study.tex", r"\title{Study}\begin{abstract}Two words\end{abstract}\section{Method}" + body)
        candidates, report = self.run_scout("--user-exemplars", source)
        for output in (candidates, report):
            dna = output["exemplars"][0]["section_dna"]
            self.assertEqual(dna["method"]["word_count"], 9)
            self.assertEqual(dna["introduction"]["word_count"], 0)
            self.assertTrue(all(type(s["word_count"]) is int for s in dna.values()))
        self.assertEqual(report["exemplars"][0]["total_word_count"], 11)

    def test_consensus_word_median_including_missing_sections(self):
        rows = [{"section_dna": scout.section_dna("# Method\n" + "word " * n)} for n in (91, 0, 7)]
        consensus = scout.synthesize_contract(rows)["section_consensus"]
        self.assertEqual(consensus["method"]["word_count"], 7)
        self.assertTrue(all(type(s["word_count"]) is int for s in consensus.values()))
        self.assertEqual(scout.synthesize_contract([])["section_consensus"]["abstract"]["word_count"], 0)

    def test_legacy_offline_word_counts_and_invalid_values(self):
        dna = scout.section_dna()
        for section in dna.values():
            del section["word_count"]
        legacy = self.put("legacy.json", json.dumps({"schema_version": "3.0", "exemplars": [
            {"title": "Legacy study", "section_dna": dna}]}))
        candidates, report = self.run_scout("--offline-input", legacy)
        self.assertTrue(all(s["word_count"] == 0 for s in candidates["exemplars"][0]["section_dna"].values()))
        self.assertEqual(report["exemplars"][0]["total_word_count"], 0)
        for value in (True, False, -1, 1.5, "10", None):
            dna["method"]["word_count"] = value
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "word_count"):
                scout.validate_section_dna(dna)

    def test_offline_section_dna_is_schema_validated(self):
        row = {"title": "Bad", "section_dna": {key: scout.empty_section() for key in scout.SCHEMA_SECTIONS}}
        row["section_dna"]["method"]["transition_patterns"] = ["free natural language"]
        path = self.put("bad-dna.json", json.dumps([row]))
        with patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit) as raised:
            self.run_scout("--offline-input", path)
        self.assertEqual(raised.exception.code, 2)

    def test_source_types_and_missing_bibliography_are_preserved(self):
        md = self.put("paper.md", "# Paper\n## Methodology\nText")
        txt = self.put("paper.txt", "Text Paper\nMethodology\nText")
        report = self.run_scout("--user-exemplars", md, "--user-exemplars", txt, "--count", "2")[1]
        types = {row["source_type"] for row in report["exemplars"]}
        self.assertEqual(types, {"markdown", "text"})
        self.assertTrue(all(row["year"] is None for row in report["exemplars"]))
        self.assertTrue(all(row["url"].startswith("file:///") for row in report["exemplars"]))
        generic = scout.to_schema_exemplar({"title": "Generic", "venue": "Venue"}, 0)
        self.assertIsNone(generic["source_type"])

    def test_pdf_fallback_and_success(self):
        path = self.put("test.pdf", "%PDF-1.6")
        with patch("shutil.which", return_value=None):
            cand = self.run_scout("--user-exemplars", path)[0]["exemplars"][0]
            self.assertTrue(cand["needs_agent_pdf_read"])
            self.assertEqual(cand["section_dna"]["introduction"]["paragraph_count"], 0)
        with patch("shutil.which", return_value="/bin/pdftotext"), patch("subprocess.run") as run:
            run.return_value.stdout = b"\xff\xff"
            self.assertTrue(scout.user_exemplar(path)["needs_agent_pdf_read"])
            run.side_effect = subprocess.TimeoutExpired("pdftotext", 30)
            self.assertTrue(scout.user_exemplar(path)["needs_agent_pdf_read"])
            run.side_effect = None
            run.return_value.stdout = b"Example title\nIntroduction\nA paragraph of real text."
            row = scout.user_exemplar(path)
            self.assertFalse(row["needs_agent_pdf_read"])
            self.assertEqual(row["section_dna"]["introduction"]["paragraph_count"], 1)

    def test_four_source_parsing_from_fact_sheet(self):
        self.urlopen.side_effect = [
            io.BytesIO(b'{"results":[{"title":"First","publication_year":2025}]}'),
            io.BytesIO(b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Second</title>'
                       b'<published>2024-01-01</published><id>https://arxiv.org/abs/2401.12345</id></entry></feed>'),
            io.BytesIO(b'{"data":[{"title":"Third","externalIds":{"DOI":"10.1234/abc"}}]}'),
            io.BytesIO(b'{"message":{"items":[{"title":["Fourth"],"issued":{"date-parts":[[2023]]}}]}}')]
        fact = self.put("fact.json", '{"inferred_domain":{"primary_area":"Robotics"}}')
        pool, chosen = self.run_scout("--fact-sheet", fact)
        self.assertEqual(len(chosen["exemplars"]), 3)
        self.assertEqual({r["source"] for r in pool["exemplars"]}, set(scout.API))
        for call in self.urlopen.call_args_list:
            self.assertIn("Robotics", call.args[0].full_url)

    @patch("time.sleep")
    def test_retry_degrade_and_no_retry_for_400(self, sleep):
        def error(code):
            return HTTPError("https://example.test", code, "reason", {}, None)
        self.urlopen.side_effect = [error(429), error(503), URLError("down"), error(400),
                                    io.BytesIO(b'{"data":[{"title":"Survivor"}]}')]
        with patch("sys.stderr", new_callable=io.StringIO) as err:
            pool, _ = self.run_scout("--domain", "VLN", "--sources", "openalex,arxiv,s2")
        self.assertEqual([c.args[0] for c in sleep.call_args_list], [1, 2])
        self.assertIn("openalex", err.getvalue())
        self.assertIn("arxiv", err.getvalue())
        self.assertEqual(pool["exemplars"][0]["title"], "Survivor")

    def test_caption_and_float_do_not_pollute_density(self):
        tex = self.put("cap.tex", r"""\title{Clean Paper}
\section{Method}
One sentence.
\begin{figure}[t]
\caption{Figure 2 illustrates prior work \cite{a,b}.}
\label{fig:demo}
\end{figure}
\begin{table}[t]
\caption{Table 1 summary \cite{c}.}
\end{table}""")
        dna = self.run_scout("--user-exemplars", tex)[1]["exemplars"][0]["section_dna"]["method"]
        self.assertEqual(dna["paragraph_count"], 1)
        self.assertEqual(dna["density_metrics"]["citation_groups_per_10_sentences"], 0.0)
        self.assertEqual(dna["density_metrics"]["figure_table_refs_per_10_sentences"], 0.0)

    def test_header_exclusion_reads_bounded_bytes_and_skips_full_pdf_parse(self):
        large_tex = self.put("blind_doc.tex", "\\title{Secret Blind Paper}\n" + ("x" * 50000))
        read_sizes = []
        real_open = Path.open

        def tracking_open(self_path, *args, **kwargs):
            fh = real_open(self_path, *args, **kwargs)
            orig_read = fh.read

            def wrapped_read(n=-1):
                read_sizes.append(n)
                return orig_read(n)

            fh.read = wrapped_read
            return fh

        with patch.object(Path, "open", tracking_open):
            res = scout.user_exemplar(large_tex, exclusions=["Secret Blind Paper"])
        self.assertIsNone(res)
        self.assertEqual(read_sizes, [2048])

        pdf = self.put("opaque.pdf", "%PDF-1.6\n" + ("\x00" * 4096))
        with patch("shutil.which", side_effect=lambda name: "/bin/" + name if name == "pdftotext" else None), \
             patch("subprocess.run") as run, \
             patch.object(scout, "section_dna", side_effect=AssertionError("must not parse excluded PDF")):
            run.return_value.stdout = b"Opaque Blind Title\nAbstract\nBody text."
            self.assertIsNone(scout.user_exemplar(pdf, exclusions=["Opaque Blind Title"]))
            self.assertEqual(run.call_count, 1)
            self.assertIn("-f", run.call_args.args[0])
            self.assertIn("-l", run.call_args.args[0])

    def test_invalid_cli(self):
        for args in (["--count", "0"], ["--offline-input", self.put("bad.json", "{}")],
                     ["--user-exemplars", "missing.tex"], ["--domain", "x", "--sources", "unknown"]):
            with self.subTest(args=args), patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit) as raised:
                self.run_scout(*args)
            self.assertEqual(raised.exception.code, 2)

    def test_sibling_and_nested_section_word_counts_match_validator(self):
        tex = (r"\begin{abstract}Abs.\end{abstract}"
               r"\section{Experiments}One two.\subsection{Experimental Setup}Three four five.")
        self.assertEqual(scout.section_dna(tex, tex=True)["experiments"]["word_count"], 5)
        sibling = (r"\begin{abstract}Abs.\end{abstract}"
                   r"\section{Experiments}One two.\section{Evaluation}Three four five.")
        self.assertEqual(scout.section_dna(sibling, tex=True)["experiments"]["word_count"], 5)
        cross = (r"\begin{abstract}Abs.\end{abstract}"
                 r"\section{Method}One two.\subsection{Experimental Setup}Three four five."
                 r"\begin{verbatim}\section{Method}Fake nine.\end{verbatim}"
                 r"\appendix\section{Method}Appendix words.")
        cross_dna = scout.section_dna(cross, tex=True)
        self.assertEqual(cross_dna["method"]["word_count"], 2)
        self.assertEqual(cross_dna["experiments"]["word_count"], 3)
        md = "# Abstract\nAccuracy reaches 95% on CityNav.\n"
        self.assertEqual(scout.section_dna(md, tex=False)["abstract"]["word_count"], 4)

    def test_offline_import_preserves_pages_and_total_word_count(self):
        partial_dna = scout.section_dna()
        for k in partial_dna:
            partial_dna[k].pop("word_count", None)
        partial_dna["abstract"]["word_count"] = 180
        offline = self.put("offline.json", json.dumps([
            {"id": f"e{i}", "title": f"Paper {i}", "venue": "CVPR", "year": 2025,
             "url": f"https://example.org/p{i}", "source_type": "pdf",
             "main_body_pages": 7.5 + i, "total_word_count": 4900 + i,
             **({"section_dna": partial_dna} if i == 0 else {})}
            for i in range(3)
        ]))
        _, dna = self.run_scout("--offline-input", str(offline))
        self.assertEqual([e["main_body_pages"] for e in dna["exemplars"]], [7.5, 8.5, 9.5])
        self.assertEqual([e["total_word_count"] for e in dna["exemplars"]], [4900, 4901, 4902])

    def test_parent_project_folder_name_does_not_false_exclude_exemplar(self):
        nested = self.root / "FlightGPT" / "exemplars"
        nested.mkdir(parents=True)
        other = nested / "E1_MapGPT.md"
        other.write_text("# MapGPT\n## Abstract\nMap-guided navigation.\n", encoding="utf-8")
        target = nested / "FlightGPT_paper.md"
        target.write_text("# FlightGPT\n## Abstract\nTarget text.\n", encoding="utf-8")
        _, dna = self.run_scout("--user-exemplars", str(other), "--user-exemplars", str(target),
                                "--exclude", "FlightGPT", "--count", "1")
        self.assertEqual([e["title"] for e in dna["exemplars"]], ["MapGPT"])

    def test_abs_path_file_uri_and_same_doi_alias_excluded_before_sections(self):
        target = self.root / "secret_copy.md"
        target.write_text("# Target Study\ndoi: 10.5555/blind-target\n## Abstract\nSecret words.\n", encoding="utf-8")
        alias = self.root / "alias_copy.md"
        alias.write_text("# Renamed Preprint\ndoi: 10.5555/blind-target\n## Abstract\nLeaked words.\n", encoding="utf-8")
        clean = self.root / "clean_ref.md"
        clean.write_text("# Clean Ref\n## Abstract\nUnrelated reference text.\n", encoding="utf-8")
        # Exclude by exact path and file:// URI (and propagate target DOI to block alias_copy too!)
        for ex in (str(target.resolve()), target.resolve().as_uri()):
            with self.subTest(exclude=ex):
                _, dna = self.run_scout("--user-exemplars", str(target), "--user-exemplars", str(alias),
                                        "--user-exemplars", str(clean), "--exclude", ex, "--count", "3")
                self.assertEqual([e["title"] for e in dna["exemplars"]], ["Clean Ref"])
                sec_p = json.loads((self.root / "exemplar_sections.json").read_text(encoding="utf-8"))
                self.assertEqual([e["title"] for e in sec_p["exemplars"]], ["Clean Ref"])
        # Exclude by title propagates DOI to block alias_copy too!
        _, dna_alias = self.run_scout("--user-exemplars", str(target), "--user-exemplars", str(alias),
                                      "--user-exemplars", str(clean), "--exclude", "Target Study", "--count", "3")
        self.assertEqual([e["title"] for e in dna_alias["exemplars"]], ["Clean Ref"])
        sec = json.loads((self.root / "exemplar_sections.json").read_text(encoding="utf-8"))
        self.assertEqual([e["title"] for e in sec["exemplars"]], ["Clean Ref"])


if __name__ == "__main__":
    unittest.main()
