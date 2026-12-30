#!/usr/bin/env python3
"""Standard-library checks, independent of installed fonts, TeX and python-docx."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import build_venue_zh_pdf as pdf
import export_zh_docx as word


SAMPLE = r"""# 论文标题
## 摘要
摘要文本与 $a_i$。
## 1. 引言
- **贡献** [ref_key, B:2022]。
- 实验提高 10%。
### 1.1 定义
$$
\alpha_i = \frac{x}{y} \tag{12}
$$
### 表 1：结果
| 模型 | 指标 ↓ |
| :--- | ---: |
| A_B | **2.30** |
| C | <u>3.00</u> |
> **图 2：示意图**
## 结论
未遗漏的末段。
"""


class ExportTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.md = self.root / '中文稿.md'
        self.md.write_text(SAMPLE, encoding='utf-8')
        self.out = self.root / 'out'
        self.images = self.root / 'figures'
        self.images.mkdir()

    def build(self, *args):
        command = [sys.executable, '-B', str(SCRIPTS / 'build_venue_zh_pdf.py'),
                   '--zh-md', str(self.md), '--out-dir', str(self.out), '--json', *map(str, args)]
        result = subprocess.run(command, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        data = json.loads(result.stdout)
        return Path(data['tex']).read_text(encoding='utf-8'), data

    def test_help_without_site_packages(self):
        for script in ('build_venue_zh_pdf.py', 'export_zh_docx.py'):
            result = subprocess.run([sys.executable, '-B', '-S', str(SCRIPTS / script), '--help'],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0)
            self.assertIn('--zh-md', result.stdout)

    def assert_rejected(self, script, *args):
        command = [sys.executable, '-B', '-S', str(SCRIPTS / script), '--zh-md', str(self.md),
                   '--json', *map(str, args)]
        result = subprocess.run(command, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('Traceback', result.stderr)
        return json.loads(result.stdout)['error']

    def test_pdf_rejects_english_directory_alias_before_writing(self):
        english = self.root / 'main.tex'
        english.write_text('original')
        self.out.symlink_to(self.root, target_is_directory=True)
        error = self.assert_rejected('build_venue_zh_pdf.py', '--en-dir', self.root, '--out-dir', self.out)
        self.assertIn('--en-dir', error)
        self.assertIn('--out-dir', error)
        self.assertEqual(english.read_text(), 'original')

    def test_pdf_rejects_linked_manuscripts_before_copying_assets(self):
        english = self.root / 'main.tex'
        english.write_text('original')
        (self.root / 'main.bib').write_text('references')
        for source, option in ((english, '--en-dir'), (self.md, '--zh-md')):
            with self.subTest(source=source):
                out = self.out / source.stem
                out.mkdir(parents=True)
                (out / 'main.tex').symlink_to(source)
                before = source.read_bytes()
                error = self.assert_rejected('build_venue_zh_pdf.py', '--out-dir', out, '--en-dir', self.root)
                self.assertIn(option, error)
                self.assertEqual(source.read_bytes(), before)
                self.assertFalse((out / 'main.bib').exists())

    def test_docx_rejects_source_and_existing_non_docx_before_import(self):
        alias = self.root / 'alias.docx'
        alias.symlink_to(self.md)
        linked = self.root / 'linked.docx'
        os.link(self.md, linked)
        other = self.root / 'source.tex'
        other.write_text('original')
        for target in (self.md, alias, linked, other):
            with self.subTest(target=target):
                error = self.assert_rejected('export_zh_docx.py', '--out', target)
                self.assertIn('--out', error)
                self.assertIn('--zh-md' if target != other else '.docx', error)
                self.assertEqual(self.md.read_text(encoding='utf-8'), SAMPLE)
                self.assertEqual(other.read_text(), 'original')

    def test_tex_numeric_arrays_are_not_citations(self):
        text = '[0.81, 0.93] [1, 2] [12] [A, 2] [3B, A] [A; @2B] [a.b]'
        self.assertEqual(pdf.md_to_tex(text), text)
        self.assertEqual(pdf.md_to_tex('[@A:1; B_2-c]'), r'~\cite{A:1,B_2-c}')

    def test_tex_inline_protection_and_escapes(self):
        source = r'**A_B $x_i=\frac{a}{b}$** 50% 20\% A\_B & [K_1, cite-2]'
        self.assertEqual(pdf.md_to_tex(source),
                         r'\textbf{A\_B $x_i=\frac{a}{b}$} 50\% 20\% A\_B \& ~\cite{K_1,cite-2}')

    def test_tex_symbols_multiple_spans(self):
        self.assertEqual(pdf.md_to_tex(r'$x_i$ T_1 \(y_j\) <u>5%</u>'),
                         r'$x_i$ T\_1 \(y_j\) \underline{5\%}')

    def test_markdown_tables_skip_math_pipes(self):
        blocks = list(pdf.parse_blocks("A | B\n---|---\n" + r"$|x_i|$ | a\|b"))
        self.assertEqual(blocks, [('table', [['A', 'B'], ['$|x_i|$', 'a|b']])])

    def test_markdown_table_preserves_tex_norms_and_escaped_pipes(self):
        source = "A | B | C\n---|---|---\n" + r"$\|x\|_2$ | \(|x|\) | a\|b\|"
        self.md.write_text(source, encoding='utf-8')
        self.assertIn(r'$\|x\|_2$ & \(|x|\) & a|b| \\', self.build()[0])

    def test_acl_emnlp_table_captions_below(self):
        for venue in ('acl', 'emnlp'):
            with self.subTest(venue=venue):
                tex, data = self.build('--venue', venue)
                self.assertEqual(data['venue'], venue)
                self.assertLess(tex.index(r'\end{tabular*}'), tex.index(r'\captionof{table}{结果}'))

    def test_unclosed_display_and_ragged_rows(self):
        for source in ('$$\nx_i', '|A|B|\n|---|---|\n|a|b|c|'):
            with self.assertRaises(ValueError):
                list(pdf.parse_blocks(source))

    def test_prose_figure_references_are_not_captions(self):
        source = '图 2 展示了示例。\n表 1 汇总了结果。\n图 1：示例\n### 表 1 结果'
        self.assertEqual([kind for kind, _ in pdf.parse_blocks(source)],
                         ['p', 'p', 'figure', 'table_caption'])

    def test_default_ieee_title_and_fonts(self):
        tex, data = self.build()
        self.assertEqual(data['venue'], 'ieee')
        self.assertIsNone(data['pdf'])
        for marker in ('IEEEtran', 'xeCJK', 'Times New Roman', 'Songti SC', 'Heiti SC', 'Noto Serif CJK SC',
                       'FandolSong', r'\setcounter{bottomnumber}{0}', r'\setcounter{dbltopnumber}{2}',
                       r'\title{论文标题}', r'\begin{abstract}', r'\end{abstract}', r'\section{引言}',
                       r'\subsection{定义}', r'\begin{equation}', r'\alpha_i = \frac{x}{y} \tag{12}',
                       r'\item \textbf{贡献}', r'\cite{ref_key,B:2022}', '未遗漏的末段。'):
            self.assertIn(marker, tex)
        self.assertEqual(tex.count('论文标题'), 1)
        self.assertEqual(tex.count(r'\begin{itemize}'), 1)
        self.assertIn('No matching PDF', data['warnings'][0])

    def test_venue_styles_and_override(self):
        for venue in ('acl', 'cvpr', 'article'):
            if venue != 'article':
                (self.root / (venue + '.sty')).write_text('style')
            tex, data = self.build('--en-dir', self.root, '--title', '新_题名', '--venue', venue)
            self.assertEqual(data['venue'], venue)
            self.assertIn('twocolumn', tex)
            self.assertIn(r'\title{新\_题名}', tex)
            self.assertNotIn('论文标题', tex)
            if venue != 'article':
                self.assertIn(r'\usepackage{' + venue + '}', tex)
                self.assertTrue((self.out / (venue + '.sty')).is_file())

    def test_bib_and_figure_copy_and_order(self):
        bib = self.root / 'refs.bib'
        bib.write_text('@article{ref_key,}')
        for name in ('Fig_02-demo.pdf', 'fig20.pdf', 'Fig_02.png'):
            (self.images / name).write_bytes(name.encode())
        tex, data = self.build('--figures-dir', self.images, '--bib', bib)
        self.assertEqual(data['figures'], 2)
        self.assertEqual(data['warnings'], [])
        self.assertEqual((self.out / 'main.bib').read_bytes(), bib.read_bytes())
        self.assertIn(r'\bibliography{main}', tex)
        self.assertIn(r'\bibliographystyle{IEEEtran}', tex)
        self.assertEqual((self.out / 'figures' / 'Fig_02-demo.pdf').read_bytes(), b'Fig_02-demo.pdf')
        self.assertFalse((self.out / 'figures' / 'Fig_02.png').exists())
        self.assertIn('figures/Fig_02-demo.pdf', tex)
        self.assertLess(tex.index(r'\includegraphics'), tex.index(r'\captionof{figure}{示意图}'))
        self.assertLess(tex.index(r'\captionof{table}{结果}'), tex.index(r'\begin{tabular*}'))
        self.assertEqual(tex.count(r'\begin{minipage}'), 2)
        for rule in ('toprule', 'midrule', 'bottomrule'):
            self.assertEqual(tex.count('\\' + rule), 1)
        self.assertNotIn('resizebox', tex)
        self.assertNotIn('|', tex)

    def test_english_project_discovery_and_explicit_assets(self):
        (self.root / 'main.bib').write_text('auto')
        (self.images / 'fig2.pdf').write_bytes(b'auto')
        tex, _ = self.build('--en-dir', self.root)
        self.assertIn('figures/fig2.pdf', tex)
        self.assertEqual((self.out / 'main.bib').read_text(), 'auto')
        bib = self.root / 'other.bib'
        bib.write_text('selected')
        self.build('--en-dir', self.root, '--bib', bib)
        self.assertEqual((self.out / 'main.bib').read_text(), 'selected')

    def test_figure_exact_number_and_target(self):
        files = [Path(name) for name in ('fig10.png', 'Figure-001.jpg', '图2.jpeg', 'diagram.png')]
        self.assertEqual(pdf.find_figure(files, '图 1 文本'), files[1])
        self.assertEqual(pdf.find_figure(files, 'Fig. 2: Example'), files[2])
        self.assertEqual(pdf.find_figure(files, '图 1', 'figures/diagram.pdf'), files[3])
        self.assertIsNone(pdf.find_figure(files, '图 3'))
        self.assertEqual(list(pdf.parse_blocks('![图 1](demo.pdf)')), [('figure', ('图 1', 'demo.pdf'))])

    def test_compile_sequence(self):
        (self.root / 'main.pdf').write_bytes(b'%PDF')
        with mock.patch.object(pdf.subprocess, 'run', return_value=mock.Mock(returncode=0)) as run:
            pdf.compile_project(self.root, True)
        self.assertEqual([c.args[0][0] for c in run.call_args_list], ['xelatex', 'bibtex', 'xelatex', 'xelatex'])
        self.assertTrue(all(c.kwargs['cwd'] == self.root for c in run.call_args_list))

    def test_compile_error_stops(self):
        failure = subprocess.CompletedProcess([], 1, 'fatal', '')
        with mock.patch.object(pdf.subprocess, 'run', return_value=failure) as run:
            with self.assertRaisesRegex(ValueError, 'fatal'):
                pdf.compile_project(self.root, True)
        run.assert_called_once()

    def test_missing_docx_dependency_cli(self):
        command = [sys.executable, '-B', '-S', str(SCRIPTS / 'export_zh_docx.py'),
                   '--zh-md', str(self.md), '--out', str(self.root / 'draft.docx')]
        for flag in ([], ['--json']):
            result = subprocess.run(command + flag, text=True, capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            message = json.loads(result.stdout)['error'] if flag else result.stderr
            self.assertIn('pip install python-docx', message)
            self.assertNotIn('Traceback', result.stderr)

    def test_unicode_math_and_nested_atoms(self):
        self.assertEqual(word.math_to_unicode(r'\frac{\alpha_i}{\sqrt{x^2}}\leq\beta'),
                         '(αᵢ)/(√(x²))≤β')
        self.assertEqual(word.math_to_unicode(r'\hat{\mathbf{Y}}+\mathcal{L}+\mathbb{R}'), 'Ŷ+ℒ+ℝ')
        self.assertEqual(word.math_to_unicode(r'\sum_{i=1}^n x_i \tag{45}'), '∑ᵢ₌₁ⁿ xᵢ     (45)')

    def test_word_indexed_and_plain_roots(self):
        self.assertEqual(word.math_to_unicode(r'\sqrt[3]{x}+\sqrt[n]{y}+\sqrt{z}'), '3√(x)+n√(y)+√(z)')
        self.assertEqual(word.plain_text(r'$\sqrt [n+1] {\sqrt{x^2}}$'), '(n+1)√(√(x²))')

    def test_word_plain_text_no_raw_delimiters(self):
        text = word.plain_text(r'**公式** $\pm 1 \times \gamma$ 和 \(\Delta\) \cite{ref_1} 50\% \unknown{x} $')
        for symbol in ('±', '×', 'γ', 'Δ', '[ref_1]', '50%'):
            self.assertIn(symbol, text)
        self.assertNotRegex(text, r'[$\\]')

    def test_word_run_styles(self):
        p = mock.Mock()
        runs = []

        def append(value):
            runs.append(mock.Mock(text=value, bold=False, underline=False))
            return runs[-1]

        p.add_run.side_effect = append
        word.add_runs(p, r'**$\alpha$** <u>2.5</u> $x_i$')
        self.assertEqual(''.join(run.text for run in runs), 'α 2.5 xᵢ')
        self.assertTrue(runs[0].bold)
        self.assertTrue(any(run.underline and run.text == '2.5' for run in runs))

    def test_word_table_native_rules(self):
        doc = mock.MagicMock()
        table = doc.add_table.return_value
        cells = [[mock.MagicMock() for _ in range(2)] for _ in range(2)]
        table.rows = [mock.Mock(cells=row) for row in cells]
        oxml = mock.Mock(parse_xml=ET.fromstring)
        ns = mock.Mock(nsdecls=lambda name: 'xmlns:w="urn:word"')
        with mock.patch.dict(sys.modules, {'docx.oxml': oxml, 'docx.oxml.ns': ns}):
            word.add_table(doc, [['A', 'B'], ['1', '2']])
        doc.add_table.assert_called_once_with(rows=2, cols=2)
        borders = table._tbl.tblPr.append.call_args.args[0]
        self.assertEqual([b.tag for b in borders if b.get('{urn:word}val') == 'single'],
                         ['{urn:word}top', '{urn:word}bottom'])
        for header, body in zip(*cells):
            rule = header._tc.get_or_add_tcPr.return_value.append.call_args.args[0]
            self.assertEqual(rule[0].tag, '{urn:word}bottom')
            body._tc.get_or_add_tcPr.assert_not_called()

    def test_docx_image_and_save(self):
        self.md.write_text('> 图 2：示意图\n> 图 3：缺图', encoding='utf-8')
        for name in ('fig20.png', 'fig_02.JPG', 'fig3.pdf'):
            (self.images / name).write_bytes(b'image')
        doc = mock.MagicMock()
        options = mock.Mock(figures_dir=self.images, zh_md=self.md, out=self.root / 'draft.docx')
        with mock.patch.dict(sys.modules, {'docx': mock.Mock(Document=lambda: doc), 'docx.enum.text': mock.Mock()}):
            result = word.export(options)
        picture = doc.add_paragraph.return_value.add_run.return_value.add_picture
        self.assertEqual(picture.call_args.args[0], str(self.images / 'fig_02.JPG'))
        self.assertEqual(result['figures'], 1)
        self.assertEqual(len(result['warnings']), 1)
        doc.save.assert_called_once_with(str(options.out))


if __name__ == '__main__':
    unittest.main()
