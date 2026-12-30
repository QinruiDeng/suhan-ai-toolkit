#!/usr/bin/env python3
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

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


ZH = """## 摘要
本文研究图像分割。
## 引言
低照度图像中的目标边界难以辨认。
## 相关工作
现有方法通常依赖精细标注。
## 方法
我们融合局部特征与全局上下文。
## 实验
我们比较不同照度下的分割精度。
## 结论
模型能够改善边缘定位。推理速度仍受限于显存带宽。
"""


class PaperTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def put(self, name, value):
        path = self.root / name
        path.write_text(value, encoding="utf-8")
        return path

    def check(self, text, min_citations=0, **kwargs):
        # Tiny structural fixtures opt out. Default-depth tests call validate or audit directly.
        return validator.validate(self.put("p.tex", text), min_citations=min_citations, **kwargs)

    def audit(self, text, scope='section', suffix='.tex', samples=None, report=None, **kwargs):
        errors, warnings, stats = validator._validate(
            self.put('draft' + suffix, text), scope, None, 'auto', None, report, samples, **kwargs)
        return stats, '\n'.join(errors), '\n'.join(warnings)

    def test_default_citation_depth_with_bib(self):
        bib = self.put('refs.bib', '\n'.join('@article{k%d,}' % i for i in range(30)))
        for n in (14, 29, 30):
            with self.subTest(n=n):
                group = ','.join('k%d' % i for i in range(n))
                draft = paper().replace('{a,b}', '{' + group + '}').replace('Intro.', r'\cite*{k1,k1}.')
                errors, warnings = validator.validate(self.put('p.tex', draft), bib=bib)
                expected = (f'insufficient citation depth: {n} unique cited references (< 30 minimum for full '
                            'top-venue paper; target 35-55 verified references across Introduction, Related Work, '
                            'Method, and Experiments)')
                self.assertEqual(errors, [expected] if n < 30 else [])
                self.assertFalse(any('cites only' in w for w in warnings))

    def test_citation_word_and_section_thresholds(self):
        base = paper().replace('Intro.', r'Intro. \cite*{a,b,c,d,a}')
        base = base.replace('}Related ', r'}Related \citet{c,d,e,f,g,h,i,j,k,l,m,n} ')
        draft = base.replace('Intro.', 'Intro. ' + 'word ' * (500 - validator.count_prose_words(base)))
        stats, errors, warnings = self.audit(draft.replace('word ', '', 1), 'paper')
        self.assertEqual(stats['word_count'], 499)
        self.assertIn('insufficient citation depth: 14', errors)
        self.assertNotIn('cites only', warnings)
        stats, errors, warnings = self.audit(draft, 'paper')
        self.assertEqual(stats['word_count'], 500)
        self.assertEqual(stats['unique_citations_count'], 14)
        self.assertIn('insufficient citation depth: 14', errors)
        self.assertIn('Introduction cites only 4 unique references (< 5)', warnings)
        self.assertIn('Related Work cites only 14 unique references (< 15)', warnings)
        more = draft.replace('Intro.', r'Intro. \cite{e}').replace('}Related ', r'}Related \cite{o} ')
        stats, errors, warnings = self.audit(more, 'paper', min_citations=15)
        self.assertFalse(errors)
        self.assertEqual((stats['intro_citation_count'], stats['related_work_citation_count']), (5, 15))
        self.assertNotIn('cites only', warnings)
        for scope, minimum in (('section', 30), ('paper', 0)):
            stats, errors, warnings = self.audit(draft, scope, min_citations=minimum)
            self.assertFalse(errors)
            self.assertNotIn('cites only', warnings)
            self.assertEqual(stats['unique_citations_count'], 14)

    def test_citation_visible_main_text_only(self):
        draft = (r'\newcommand{\example}{\cite{header}}' + paper()
                 .replace('Intro.', r'\cite*[see]{a,c} \nocite{*,d} \verb|\cite{code}|')
                 .replace('Results.', 'Results. % \\cite{comment}\n')
                 .replace(r'\end{document}', r'\appendix\cite{appendix}\end{document}'))
        stats, errors, _ = self.audit(draft, 'paper', min_citations=0)
        self.assertFalse(errors)
        self.assertEqual(stats['unique_citations_count'], 3)
        self.assertEqual(stats['intro_citation_count'], 2)
        self.assertEqual(stats['related_work_citation_count'], 2)
        md = """# Introduction
[@foo; @bar-2] @foo. user@example.org https://site/@skip
<!-- @hidden --> @fig:net
## Related Work
@bar-2 [@third] @third.
~~~
@code
~~~
# Method
@fourth
# References
@ignored"""
        stats, errors, _ = self.audit(md, suffix='.md')
        self.assertFalse(errors)
        self.assertEqual(stats['unique_citations_count'], 4)
        self.assertEqual(stats['intro_citation_count'], 2)
        self.assertEqual(stats['related_work_citation_count'], 2)

    def test_short_paper_default_citation_depth_without_bib(self):
        draft = paper().replace('Intro.', 'Intro. ' + 'word ' * (499 - validator.count_prose_words(paper())))
        path = self.put('short.tex', draft)
        errors, warnings = validator.validate(path)
        self.assertEqual(len(errors), 1)
        self.assertIn('insufficient citation depth: 2 unique cited references (< 30 minimum', errors[0])
        self.assertFalse(any('cites only' in w for w in warnings))
        self.assertEqual(validator.validate(path, scope='section')[0], [])
        self.assertEqual(validator.validate(path, min_citations=0)[0], [])
        result = subprocess.run([sys.executable, '-B', str(SCRIPTS / 'validate_paper_structure.py'),
                                 str(path), '--json'], capture_output=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual((data['word_count'], data['min_citations'], data['unique_citations_count']), (499, 30, 2))
        self.assertEqual(data['errors'], errors)

    def test_nested_iffalse_citations_and_lines(self):
        draft = r"""\section{Introduction}\cite{before}\iffalse \cite{hidden}
\iffalse \cite{nested}\fi % \fi
\iftrue \cite{inner}\fi \cite{stillhidden}
\fi \cite{after} Visible?
\iffalse\cite{other}\else\cite{active}\fi"""
        stats, errors, _ = self.audit(draft)
        self.assertEqual((stats['unique_citations_count'], stats['intro_citation_count']), (3, 3))
        self.assertEqual(validator._citation_keys(validator._main_text(draft, True), True),
                         {'before', 'after', 'active'})
        self.assertIn('line 4: rhetorical question mark', errors)

    def test_frontmatter_excluded_only_at_start(self):
        draft = '---\nnocite: |\n  @fake @another\ntitle: Why?\n---\n# Introduction\n@real?\n---\n@second\n---'
        stats, errors, _ = self.audit(draft, suffix='.md')
        self.assertEqual((stats['unique_citations_count'], stats['intro_citation_count']), (2, 2))
        self.assertEqual(stats['question_mark_count'], 1)
        self.assertIn('line 7: rhetorical question mark', errors)

    def test_tex_quotes_preserve_citations_and_markdown_code_stays_hidden(self):
        for quote in ('"word"', "\x60\x60word''", "\x60word'"):
            with self.subTest(quote=quote):
                text = quote + r' \cite{a} ' + quote + r' \verb|\cite{fake}|'
                self.assertEqual(validator._citation_keys(validator._main_text(text, True), True), {'a'})
        stats, _, _ = self.audit('\x60\x60@fake\x60\x60 @real', suffix='.md')
        self.assertEqual(stats['unique_citations_count'], 1)

    def test_explicit_min_citations(self):
        self.assertFalse(self.check(paper(), min_citations=0)[0])
        self.assertIn('insufficient citation depth', self.check(paper(), min_citations=30)[0][0])
        with self.assertRaises(ValueError):
            self.check(paper(), min_citations=-1)
        draft = self.put('p.tex', paper())
        bib = self.put('refs.bib', '@article{a,}\n@book{b,}')
        cmd = [sys.executable, '-B', str(SCRIPTS / 'validate_paper_structure.py'), str(draft), '--json']
        for value, code in [('0', 0), ('2', 0), ('30', 1), ('-1', 2), ('1.5', 2)]:
            with self.subTest(value=value):
                options = ['--bib', str(bib)] if value == '0' else []
                result = subprocess.run(cmd + options + ['--min-citations', value], capture_output=True)
                self.assertEqual(result.returncode, code, result.stderr)
                if code != 2:
                    self.assertEqual(json.loads(result.stdout)['min_citations'], int(value))

    def test_zh_translation_cli(self):
        draft = self.put('p.tex', paper().replace('Intro.', 'word ' * 100))
        zh = self.put('main_zh.md', ZH)
        cmd = [sys.executable, '-B', str(SCRIPTS / 'validate_paper_structure.py'), str(draft),
               '--json', '--min-citations', '0', '--zh-translation', str(zh)]
        data = json.loads(subprocess.check_output(cmd))
        self.assertTrue(data['zh_translation_checked'])
        self.assertEqual(data['zh_char_count'], len(re.findall(r'[\u3400-\u4dbf\u4e00-\u9fff]', ZH)))
        self.assertEqual(data['errors'], [])
        result = subprocess.run(cmd[:-1] + [str(self.root / 'absent.md')], capture_output=True)
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertIsNone(data['zh_char_count'])
        self.assertIn('Cannot read Chinese translation', data['errors'][0])
        self.assertIn('Chinese translation is empty', self.check(
            paper(), zh_translation=self.put('empty.md', ' \n'))[0])

    def test_zh_sections_and_placeholders(self):
        headings = ('摘要', '引言', '相关工作', '方法', '实验', '结论')
        for heading, name in zip(headings, validator.SECTIONS):
            with self.subTest(heading=heading):
                zh = self.put('zh.md', ZH.replace('## ' + heading, '## 其他'))
                errors, _ = self.check(paper(), zh_translation=zh)
                self.assertIn('Chinese translation missing required section: ' + name, errors)
        for tag in ('〈填〉', 'TODO', 'TBD', 'FIXME', 'XXX', '结果TODO待填'):
            with self.subTest(tag=tag):
                zh = self.put('zh.md', tag + '\n' + ZH)
                errors, _ = self.check(paper(), zh_translation=zh)
                self.assertIn('placeholder', errors[0])

    def test_translation_placeholder_delimiters_and_normal_brackets(self):
        for tag in ('[待填结果]', '[待补充]', '【待填】', '[占位]', '【占位】', '<待补数据>',
                    '＜待核实＞', '[insert figure]', '[placeholder]', '<fill in>', '【TODO】'):
            with self.subTest(tag=tag):
                zh = self.put('zh.md', ZH.replace('本文', tag + '本文'))
                errors, _ = self.check(paper(), zh_translation=zh)
                self.assertTrue(any('unfilled template placeholder' in e for e in errors), errors)
        zh = self.put('zh.md', ZH.replace('本文', '[1] [E1] [Ours] 【基线】本文'))
        self.assertEqual(self.check(paper(), zh_translation=zh)[0], [])

    def test_translation_sections_need_body_beyond_markdown(self):
        for name, body in zip(validator.SECTIONS, ZH.splitlines()[1::2]):
            for empty in ('---', '  ***  ', '___', '### 3.1 子节', '<!-- 隐藏\n说明 -->\n###### 标题\n---\n  '):
                with self.subTest(name=name, empty=empty):
                    zh = self.put('zh.md', ZH.replace(body, empty))
                    errors, _ = self.check(paper(), zh_translation=zh)
                    self.assertIn('Chinese translation missing required section: ' + name, errors)
        zh = self.put('zh.md', ZH.replace('我们融合', '### 3.1 子节\n---\n我们融合'))
        self.assertEqual(self.check(paper(), zh_translation=zh)[0], [])

    def test_zh_visible_questions_and_characters(self):
        hidden = ('<!-- 注释？ -->\n~~~\n代码?\n# 附录\n~~~\n'
                  '[link](https://site.com/?a=b)\n$$中文$$\n')
        for heading in ('# 参考文献', '## References', '## 附录 A'):
            with self.subTest(heading=heading):
                zh = self.put('zh.md', hidden + ZH + heading + '\n参考？\n' + '附' * 200)
                stats, errors, _ = self.audit(paper(), 'paper', min_citations=0, zh_translation=zh)
                self.assertFalse(errors)
                self.assertEqual(stats['zh_char_count'], len(re.findall(r'[\u3400-\u4dbf\u4e00-\u9fff]', ZH)))
        zh = self.put('zh.md', ZH.replace('本文', '为什么？Why? 本文'))
        errors, _ = self.check(paper(), zh_translation=zh)
        self.assertEqual(len(errors), 2)
        for error in errors:
            self.assertIn('Chinese translation line 2: rhetorical question mark', error)

    def test_url_stops_before_chinese_question(self):
        for boundary in ('。', '，', '；', '！', '、', '”', ''):
            with self.subTest(boundary=boundary):
                sentence = '请见 https://example.org/demo' + boundary + '为什么有效?'
                self.assertEqual(validator.URL.search(sentence)[0], 'https://example.org/demo')
                zh = self.put('zh.md', ZH.replace('本文', sentence + '本文'))
                errors, _ = self.check(paper(), zh_translation=zh)
                self.assertEqual(len(errors), 1)
                self.assertIn("Chinese translation line 2: rhetorical question mark '?'", errors[0])
                self.assertIn('为什么有效?', errors[0])

    def test_markdown_link_targets_hide_only_query_questions(self):
        links = '[查阅](./results?lang=zh) [图](#fig?view=1) [表](../a(b)?x=2)'
        zh = self.put('zh.md', ZH.replace('本文', links + '本文'))
        self.assertEqual(self.check(paper(), zh_translation=zh)[0], [])
        for link in ('[为什么?](./a)', '[为什么有效?](./results)', '[为什么?](#anchor?lang=zh)'):
            with self.subTest(link=link):
                zh = self.put('zh.md', ZH.replace('本文', links + '\n' + link + '本文'))
                errors, _ = self.check(paper(), zh_translation=zh)
                self.assertEqual(len(errors), 1)
                self.assertIn('Chinese translation line 3: rhetorical question mark', errors[0])
                self.assertIn('为什么', errors[0])

    def test_zh_final_sentence(self):
        for last in ('取得良好效果。', '模型没有任何局限。', '本研究仍有一些局限性。', '未来工作将改进推理速度。'):
            with self.subTest(last=last):
                zh = self.put('zh.md', ZH + last)
                errors, _ = self.check(paper(), zh_translation=zh)
                self.assertEqual(errors, ['Chinese translation conclusion final sentence must explicitly '
                                          'state a concrete limitation'])

    def test_zh_negated_and_generic_limitations(self):
        for sentence in ('该方法不受显存限制', '系统不受到吞吐量限制', '模型无须受限于训练集大小',
                         '本研究未受数据规模局限', '系统不再受限', '我们仍有很多不足', '仍存在许多局限',
                         '还有一些不足之处', '仍存在较多问题', '仍存在较多缺陷', '该算法有诸多局限性'):
            with self.subTest(sentence=sentence):
                self.assertFalse(validator.concrete_limitation(sentence))
                zh = self.put('zh.md', ZH + sentence + '。')
                errors, _ = self.check(paper(), zh_translation=zh)
                self.assertEqual(errors, ['Chinese translation conclusion final sentence must explicitly '
                                          'state a concrete limitation'])

    def test_zh_specific_limitations(self):
        for sentence in ('模型无法处理超过 512 个词元的输入', '推理速度在百万级候选集上显著下降',
                         '仅在静态室内仿真中验证，尚未在真实动态场景测试', '系统不能解析嵌套表格',
                         '尚未评估跨语言检索', '强噪声下精度退化', '仅在单卡上进行了测试',
                         '图像边长超过 4096 时显存超限', '批量超过 128 时推理超时'):
            with self.subTest(sentence=sentence):
                self.assertTrue(validator.concrete_limitation(sentence))
                zh = self.put('zh.md', ZH + sentence + '。')
                self.assertEqual(self.check(paper(), zh_translation=zh)[0], [])

    def test_zh_length_boundary(self):
        outline = self.put('outline.md', '## 摘要\n甲\n## 引言\n乙\n## 相关工作\n丙\n## 方法\n丁\n'
                                        '## 实验\n戊\n## 结论\n速度受限于显存。')
        for size in (99, 100):
            draft = paper().replace('Intro.', 'Intro. ' + 'word ' * (size - validator.count_prose_words(paper())))
            errors, _ = self.check(draft, zh_translation=outline)
            self.assertEqual(bool(errors), size == 100)
        draft = paper().replace('Intro.', 'Intro. ' + 'word ' * (200 - validator.count_prose_words(paper())))
        count = len(re.findall(r'[\u3400-\u4dbf\u4e00-\u9fff]', ZH))
        for target in (count, 139, 140):
            with self.subTest(target=target):
                zh = self.put('zh.md', ZH.replace('本文', '文' * (target - count) + '本文'))
                stats, errors, _ = self.audit(draft, 'paper', min_citations=0, zh_translation=zh)
                self.assertEqual(stats['zh_char_count'], target)
                expected = (f'Chinese translation appears truncated or summarized ({target} CJK chars < '
                            '140 expected for 200-word English paper)')
                self.assertEqual(errors, expected if target < 140 else '')
                self.assertFalse(self.check(draft, scope='section', zh_translation=zh)[0])

    def test_zh_exact_integer_length_at_5130_words(self):
        draft = paper().replace('Intro.', 'Intro. ' + 'word ' * (5130 - validator.count_prose_words(paper())))
        base = len(re.findall(r'[\u3400-\u4dbf\u4e00-\u9fff]', ZH))
        for size in (3590, 3591):
            with self.subTest(size=size):
                zh = self.put('zh.md', ZH.replace('本文', '甲' * (size - base) + '本文'))
                stats, errors, _ = self.audit(draft, 'paper', min_citations=0, zh_translation=zh)
                self.assertEqual((stats['word_count'], stats['zh_char_count']), (5130, size))
                expected = ('Chinese translation appears truncated or summarized '
                            '(3590 CJK chars < 3591 expected for 5130-word English paper)')
                self.assertEqual(errors, expected if size == 3590 else '')

    def test_zh_display_and_table_warnings(self):
        equation = r'\begin{equation}x=1\end{equation}'
        draft = paper(method=equation * 3 + r'\begin{table*}a\end{table*}')
        zh = self.put('zh.md', ZH)
        errors, warnings = self.check(draft, zh_translation=zh)
        self.assertFalse(errors)
        self.assertEqual(len([w for w in warnings if 'Chinese translation' in w]), 2)
        self.assertFalse(any('Chinese translation' in w for w in self.check(
            paper(method=equation * 2), zh_translation=zh)[1]))
        for formula in ('$$x=1$$', equation):
            extra = (formula + '\n') * 2 + '| 方法 | 得分 |\n| --- | --- |\n| 基线 | 1 |\n'
            zh = self.put('zh.md', ZH.replace('## 结论', extra + '## Conclusion'))
            errors, warnings = self.check(draft, zh_translation=zh)
            self.assertFalse(errors)
            self.assertFalse(any('Chinese translation' in w for w in warnings))

    def test_translation_display_ratio_counts_independent_rows(self):
        align = r'\begin{align}a&=1\\[2pt]b&=2\\&+3\\c&=\begin{matrix}1\\2\end{matrix}\\\end{align}'
        gather = r'\begin{gather*}a=1\\-b=2\end{gather*}'
        singles = r'\begin{equation}d=4\end{equation} $$e=5$$ \[f=6\]'
        for main, translated, en, zh in (
                (gather, '', 2, 0), (align, '', 3, 0), (align, r'\[a=1\]', 3, 1),
                (singles, gather, 3, 2), (align + gather, gather, 5, 2),
                (align + singles, gather, 6, 2), (align + singles, singles, 6, 3),
                (align + singles, align, 6, 3)):
            with self.subTest(en=en, zh=zh, translated=translated):
                errors, warnings = [], []
                path = self.put('zh.md', ZH.replace('## 结论', translated + '\n## 结论'))
                validator.audit_zh_translation(path, main, 'paper', 0, errors, warnings)
                self.assertEqual(errors, [])
                if en >= 3 and zh * 2 < en:
                    self.assertEqual(len(warnings), 1)
                    self.assertIn('display equations', warnings[0])
                    self.assertIn(f'English: {en}, Chinese: {zh}', warnings[0])
                else:
                    self.assertEqual(warnings, [])

    def test_translation_table_count_uses_blocks_not_rows(self):
        draft = paper(method=r'\begin{table}a\end{table}\begin{table*}b\end{table*}')
        table = '| 方法 | 得分 |\n| :--- | ---: |\n| 甲 | 1 |\n| 乙 | 2 |\n\n'
        for blocks in (0, 1, 2, 3):
            with self.subTest(blocks=blocks):
                extra = table * blocks + '~~~\n' + table + '~~~\n'
                zh = self.put('zh.md', ZH.replace('## 结论', extra + '## 结论'))
                errors, warnings = self.check(draft, zh_translation=zh)
                self.assertEqual(errors, [])
                sync = [w for w in warnings if 'Chinese translation' in w]
                self.assertEqual(len(sync), int(blocks < 2))
                if blocks < 2:
                    self.assertIn('Markdown table blocks', sync[0])
                    self.assertIn(f'English: 2, Chinese: {blocks}', sync[0])

    def test_question_locations_and_line_numbers(self):
        text = r"""\title{Why?}
\begin{document}
\section{What?}\subsection{如何？}
\paragraph{When?}\textbf{Why?} Body?
\caption{Caption?}
\begin{tabular}{c}Cell？\end{tabular}
\appendix Ignored?
\end{document}"""
        for scope in ('paper', 'section'):
            stats, errors, _ = self.audit(text, scope, min_citations=0)
            self.assertEqual(stats['question_mark_count'], 8)
            self.assertEqual(errors.count('rewrite as a declarative academic statement'), 8)
            self.assertIn("line 5: rhetorical question mark '?'", errors)
            self.assertIn("line 6: rhetorical question mark '？'", errors)

    def test_question_hidden_material(self):
        text = r"""% comment ?
\url{https://a.b/?p}\href{a?b}{link}\doi{10.1234/a?b}
\citep[see?]{what?}\ref{why?}\label{why?}
https://example.com/?a=b 10.5678/item?x
\verb|?|"""
        for env in ('verbatim', 'lstlisting', 'minted', 'comment'):
            text += r'\begin{' + env + r'}?\appendix\end{' + env + '}\n'
        stats, errors, _ = self.audit(text + 'Visible?\n' + r'\bibliography{refs}After?')
        self.assertEqual(stats['question_mark_count'], 1)
        self.assertIn('Visible?', errors)

    def test_markdown_code_urls_and_back_matter(self):
        for title in ('# References', '## Appendix A', '# Appendix'):
            text = ('# Heading?\n~~~python\n# References\nwhy?\n~~~\n'
                    '\x60\x60\x60\n?\n\x60\x60\x60\n\x60why?\x60 <!-- ? --> [site](https://x.y/?v)\n'
                    '| 叶？ | more |\n' + title + '\nIgnored?')
            stats, errors, _ = self.audit(text, suffix='.md')
            self.assertEqual(stats['question_mark_count'], 2, errors)
            self.assertEqual(stats['inline_math_count'], 0)

    def test_display_same_line_separators_and_operators(self):
        for sep in (',', ';', r'\quad ', r'\qquad ', r'\hspace{2em}'):
            for operator in ('=', ':=', r'\triangleq '):
                with self.subTest(sep=sep, operator=operator):
                    text = '\n' + r'\begin{equation}' + '\n A=1' + sep + ' B' + operator + r'2\end{equation}'
                    stats, errors, _ = self.audit(text)
                    self.assertEqual(stats['display_equation_violations'], 1, errors)
                    self.assertIn('line 3: multiple equations on one display line', errors)

    def test_display_nested_groups_cases_and_chain(self):
        for body in (r'A=B=C', r'A=\sum_{i=1,j=2}^N f(i,j)^{k=1}',
                     r'A=\sum_{\substack{i=1\\ j=2,k=3}}^N z_i',
                     r'A=\text{a=1\\b=2,c=3}',
                     r'A=\{x:x=1,y=2\}', r'A=\left\{x\mid f(x)=1,g(x)=2\right\}',
                     r'A=f(x=2,y=3),\quad\text{for } i=1,\dots,n',
                     r'A=\begin{cases}x& i=1, j=2\\y& i=2\end{cases}',
                     r'A=\operatorname{foo=x,bar=y}+\mathrm{x=1,y=2}+\text{a=1,b=2}',
                     r'A=B,\quad C\le D'):
            with self.subTest(body=body):
                stats, errors, _ = self.audit(r'\begin{equation}' + body + r'\end{equation}')
                self.assertEqual(stats['display_equation_violations'], 0, errors)

    def test_display_aligned_gathered_and_continuations(self):
        for env in ('aligned', 'gathered'):
            def wrap(lines):
                return (r'\begin{equation}\begin{' + env + '}' + lines
                        + r'\end{' + env + r'}\end{equation}')
            stats, errors, _ = self.audit(wrap(r'x&=1\\[3pt]y&=2'))
            self.assertEqual(stats['display_equation_violations'], 1)
            self.assertIn('share one equation number', errors)
            for op in ('=', '+', '-', r'\cdot ', r'\le ', r'\ge ', '<', '>', r'\approx ', r'\to '):
                text = wrap(r'A&=B\\&' + op + 'C')
                self.assertEqual(self.audit(text)[1], '')
            self.assertFalse(self.audit(wrap(r'A&=B\\&=C\\&+D\\&\cdot E'))[1])

    def test_display_unnumbered_only_for_paper(self):
        blocks = [r'\[x=1\]', '$$y=2$$']
        for env in ('equation*', 'align*', 'gather*', 'flalign*', 'multline*', 'IEEEeqnarray*'):
            blocks.append(r'\begin{' + env + r'}x=1\end{' + env + '}')
        for env in ('align', 'gather', 'flalign'):
            blocks.append(r'\begin{' + env + r'}x&=1\notag\\&=2\nonumber\\y=3\nonumber\end{' + env + '}')
        text = '\n'.join(blocks)
        self.assertEqual(self.audit(text)[0]['display_equation_violations'], 0)
        stats, errors, _ = self.audit(paper(method=text), 'paper', min_citations=0)
        self.assertEqual(stats['display_equation_violations'], 14)
        self.assertEqual(errors.count('unnumbered display equation'), 14)

    def test_math_skips_hidden_and_back_matter(self):
        bad = r'\[x=1,y=2\] $\sum_i a_i$'
        text = '% ' + bad + '\n'
        for env in ('comment', 'verbatim', 'lstlisting', 'minted'):
            text += r'\begin{' + env + '}' + bad + r'\end{' + env + '}'
        stats, errors, _ = self.audit(paper() + text, 'paper', min_citations=0)
        self.assertEqual(stats['display_equation_violations'], 0)
        self.assertEqual(stats['inline_math_count'], 0)
        stats, _, _ = self.audit(text + r'\appendix ' + bad, 'paper', min_citations=0)
        self.assertEqual(stats['display_equation_violations'], 0)
        self.assertEqual(stats['inline_math_count'], 0)

    def test_inline_simple_assignments_subscripts_and_length(self):
        light = [r'G=4', r'k=1', r'\tau=0.7', 's=5', r'\alpha=0.5', 'N=512', 't=0',
                 'x=y_i', r'x_{ij}=z', 'A_{i=1}', 'a'*35]
        stats, _, _ = self.audit(' '.join('$'+x+'$' for x in light))
        self.assertEqual(stats['inline_math_count'], len(light))
        self.assertEqual(stats['heavy_inline_math_count'], 0)
        heavy = [r'\frac ab', r'\dfrac12', r'\sum_i', r'\prod_i', r'\int_0', r'\arg\max_i',
                 r'\arg \min x', r'\operatorname{foo}', r'\begin{matrix}x\end{matrix}',
                 r'\{x:y\}', r'\{x|y\}', 'A=B+C', 'a'*36]
        stats, errors, _ = self.audit(' '.join(r'\(' + x + r'\)' for x in heavy))
        self.assertEqual(stats['heavy_inline_math_count'], len(heavy))
        self.assertNotIn('heavy inline', errors)

    def test_running_text_exclusions_and_escaped_dollar(self):
        text = r'\$20 $x$ \(y\) $$z$$ \[z\] \footnote{Nested \textbf{$x$}} \caption{Here $y$}'
        for env in ('figure*', 'table', 'algorithm', 'tabular', 'align', 'equation'):
            text += r'\begin{' + env + r'}$\sum_i x_i$\end{' + env + '}'
        stats, _, _ = self.audit(text)
        self.assertEqual(stats['inline_math_count'], 2)
        self.assertEqual(stats['heavy_inline_math_count'], 0)

    def test_inline_severity_and_density_boundaries(self):
        for n in (0, 1, 3, 4):
            stats, errors, warnings = self.audit(paper(method=r'$\sum_i x_i$ ' * n), 'paper', min_citations=0)
            self.assertEqual(stats['heavy_inline_math_count'], n)
            self.assertEqual('heavy inline math' in errors, n > 3)
            self.assertEqual('heavy inline math' in warnings, 1 <= n <= 3)
        for words, n, level in ((49, 3, ''), (94, 4, 'error'), (500, 11, ''), (500, 12, 'warning'),
                                (1000, 35, 'warning'), (1000, 36, 'error'), (501, 18, 'error')):
            stats, errors, warnings = self.audit('body '*words + '$x$ '*n, 'paper', min_citations=0)
            self.assertEqual(stats['word_count'], words)
            self.assertEqual(stats['inline_math_per_100_words'], round(100*n/words, 2))
            self.assertEqual('inline math density' in errors, level == 'error')
            self.assertEqual('inline math density' in warnings, level == 'warning')

    def test_v32_review_blockers_regression(self):
        # 1. Official comparison template filled cleanly passes with 0 errors!
        tpl = (SCRIPTS.parent / "templates" / "exemplar-imitation-report-template.md").read_text(encoding="utf-8")
        filled = tpl.replace("P〈填〉 S〈填〉", "P01 S1").replace("〈填〉", "Sample verified entry")
        filled = re.sub(r'〈[^〉\n]+〉', 'Substantive paragraph text verifying independent evidence and structure.', filled)
        report = self.put("filled_official_template.md", filled)
        samples = self.sample_sections(
            {'abstract': ['Distinct alpha exemplar sentence with independent topic words.']},
            {'abstract': ['Distinct beta exemplar sentence with unrelated benchmark framing.']},
            {'abstract': ['Distinct gamma exemplar sentence with separate algorithmic scope.']},
        )
        errors, _ = self.check(paper(), imitation_report=report, exemplar_sections=samples)
        self.assertEqual(errors, [])

        # 2. Multi-file \input expansion cannot bypass question/equation/overlap gates.
        self.put("sub_bad.tex", r"Hidden question? \[z=1\]")
        parent = paper().replace("Intro.", r"Intro. \input{sub_bad}")
        errs_multi, _ = self.check(parent)
        self.assertTrue(any("rhetorical question mark" in e for e in errs_multi))
        self.assertTrue(any("unnumbered display equation" in e for e in errs_multi))

        # 3. Display equation edge cases: align two-column, split inside equation, equation \notag.
        for bad_eq in (
            r"\begin{align}a &= 1 & b &= 2\end{align}",
            r"\begin{equation}\begin{split}x &= 1\\y &= 2\end{split}\end{equation}",
            r"\begin{equation}x = 1\notag\end{equation}",
        ):
            with self.subTest(bad_eq=bad_eq):
                stats, errs, _ = self.audit(paper(method=bad_eq), 'paper', min_citations=0)
                self.assertGreaterEqual(stats['display_equation_violations'], 1, errs)

        # 4. Inline \tfrac is heavy; \href visible text preserves question marks and 10-gram overlap.
        stats_tf, _, _ = self.audit(r"Ratio $\tfrac{a}{b}$ here.")
        self.assertEqual(stats_tf['heavy_inline_math_count'], 1)
        stats_hq, errs_hq, _ = self.audit(r"See \href{https://example.com/?k=1}{Why?}.")
        self.assertEqual(stats_hq['question_mark_count'], 1, errs_hq)
        words10 = "alpha beta gamma delta epsilon zeta eta theta iota kappa"
        s3 = self.sample_sections({'abstract': [words10]},
                                  {'abstract': ['completely separate second paper words']},
                                  {'abstract': ['completely separate third paper words']})
        draft_href = r"alpha beta gamma delta \href{https://example.com}{epsilon zeta} eta theta iota kappa."
        stats_ov, errs_ov, _ = self.audit(draft_href, 'paper', min_citations=0, samples=s3)
        self.assertEqual(stats_ov['max_exemplar_overlap_words'], 10)
        self.assertIn("consecutive words", errs_ov)
        self.assertNotIn(words10, errs_ov)

        # 5. Fewer than 3 or duplicate exemplars rejected in paper scope.
        dup = self.sample_sections({'abstract': ['same text words repeated']},
                                   {'abstract': ['same text words repeated']},
                                   {'abstract': ['same text words repeated']})
        _, errs_dup, _ = self.audit(paper(), 'paper', min_citations=0, samples=dup)
        self.assertTrue("Duplicate exemplar" in errs_dup)
        one = self.sample_sections({'abstract': ['only one exemplar present']})
        _, errs_one, _ = self.audit(paper(), 'paper', min_citations=0, samples=one)
        self.assertIn("requires 3 distinct exemplars", errs_one)

        # 6. Round 2 hardening: repeated \input, inequality \notag & split, CJK duplicate exemplars, non-填 template placeholders.
        self.put("five.tex", "alpha beta gamma delta epsilon ")
        rep_draft = paper().replace("Intro.", r"Intro. \input{five}\input{five}")
        s_rep = self.sample_sections({'abstract': ['alpha beta gamma delta epsilon alpha beta gamma delta epsilon']},
                                     {'abstract': ['unique second paper text here']},
                                     {'abstract': ['unique third paper text here']})
        stats_rep, errs_rep, _ = self.audit(rep_draft, 'paper', min_citations=0, samples=s_rep)
        self.assertEqual(stats_rep['max_exemplar_overlap_words'], 10, errs_rep)
        for ineq in (r"\begin{equation}x\leq 1\notag\end{equation}",
                     r"\begin{equation}\begin{split}a &= 1\\b &\leq 2\end{split}\end{equation}"):
            with self.subTest(ineq=ineq):
                stats, _, _ = self.audit(paper(method=ineq), 'paper', min_citations=0)
                self.assertGreaterEqual(stats['display_equation_violations'], 1)
        cjk_dup = self.sample_sections({'abstract': ['中文重复样文内容测试']},
                                       {'abstract': ['中文重复样文内容测试']},
                                       {'abstract': ['中文重复样文内容测试']})
        self.assertIn("Duplicate exemplar content", self.audit(paper(), 'paper', min_citations=0, samples=cjk_dup)[1])
        partial_tpl = self.put("partial_tpl.md", tpl.replace("P〈填〉 S〈填〉", "P01 S1").replace("〈填〉", "ok"))
        self.assertTrue(any("placeholder" in e.lower() for e in self.check(paper(), imitation_report=partial_tpl)[0]))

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

    def comparison(self, title='Section comparison'):
        text = REPORT.replace('# E1 E2 E3', '# ' + title)
        for heading in ('Title / Abstract', 'Introduction', 'Related Work', 'Method', 'Experiments', 'Conclusion'):
            block = '## ' + heading + '\n'
            for tag in ('E1', 'E2', 'E3', 'Ours'):
                block += f'### [{tag}]\nThe {heading} passage from {tag} describes the evidence.\n'
            text = text.replace('## ' + heading + '\n', block)
        return text

    def sample_sections(self, *samples):
        rows = [dict(id=f'Example-{i}', sections=sections) for i, sections in enumerate(samples, 1)]
        return self.put('exemplar_sections.json', json.dumps(dict(schema_version='3.2', exemplars=rows)))

    def test_comparison_report_all_blocks_and_alias(self):
        report = self.put('compare.md', self.comparison().replace('[Ours]', '本文初稿'))
        draft = self.put('p.tex', paper())
        samples = self.sample_sections(
            {'abstract': ['A different first sentence for alpha paper.']},
            {'abstract': ['A different second sentence for beta paper.']},
            {'abstract': ['A different third sentence for gamma paper.']},
        )
        cmd = [sys.executable, '-B', str(SCRIPTS / 'validate_paper_structure.py'), str(draft), '--json',
               '--min-citations', '0', '--exemplar-sections', str(samples)]
        a, b = [json.loads(subprocess.check_output(cmd + [option, str(report)]))
                for option in ('--comparison-report', '--imitation-report')]
        self.assertEqual(a, b)
        self.assertTrue(a['imitation_report_checked'])
        self.assertEqual(a['error_count'], 0)
        self.assertIsInstance(a['max_exemplar_overlap_words'], int)

    def test_comparison_missing_empty_or_placeholder_in_one_section(self):
        for title in ('Section Comparison', '逐板块复核', '并排报告'):
            for tag in ('E1', 'E2', 'E3', 'Ours'):
                for substitute in ('', '<!-- hidden text -->', 'TODO', '---'):
                    block = f'The Method passage from {tag} describes the evidence.'
                    report = self.put('report.md', self.comparison(title).replace(block, substitute))
                    errors, _ = self.check(paper(), imitation_report=report)
                    self.assertIn(f'Section comparison missing substantive [{tag}] block in methodology', errors)
        legacy = self.put('report.md', REPORT)
        self.assertFalse(self.check(paper(), imitation_report=legacy)[0])
        errors, _ = self.check(paper(), imitation_report=legacy,
                               exemplar_sections=self.sample_sections(
                                   {'method': ['Different words one.']},
                                   {'method': ['Different words two.']},
                                   {'method': ['Different words three.']}))
        self.assertEqual(sum('Section comparison' in e for e in errors), 24)

    def test_overlap_exact_ten_and_longest_across_sections(self):
        words = 'one two three four five six seven eight nine ten eleven twelve thirteen'.split()
        sample = self.sample_sections({'abstract': [' '.join(words[:10])]},
                                      {'method': [' '.join(words[:6]), ' '.join(words[6:11])],
                                       'experiments': [' '.join(words[11:])]})
        draft = r'ONE, two \emph{three} FOUR five \cite{key} six seven eight nine ten eleven twelve thirteen.'
        stats, errors, _ = self.audit(draft, samples=sample)
        self.assertEqual(stats['max_exemplar_overlap_words'], 13)
        self.assertIn('Example-1: 10 consecutive words', errors)
        self.assertIn('Example-2: 13 consecutive words', errors)
        self.assertNotIn(' '.join(words), errors)

    def test_overlap_nine_words_reference_and_no_cross_exemplar_match(self):
        phrase = 'one two three four five six seven eight nine'
        samples = self.sample_sections({'related_work': [phrase], 'references': ['ten eleven twelve']},
                                       {'conclusion': ['ten eleven twelve']})
        stats, errors, _ = self.audit(phrase + ' ten eleven twelve', samples=samples)
        self.assertEqual(stats['max_exemplar_overlap_words'], 9)
        self.assertFalse(errors)
        sample = self.sample_sections({'abstract': ['on the other hand', phrase + ' ten']})
        for draft, suffix in (('On the other hand.\n# References\n' + phrase + ' ten', '.md'),
                              ('On the other hand.' + r'\bibliography{b}' + phrase + ' ten', '.tex')):
            stats, errors, _ = self.audit(draft, suffix=suffix, samples=sample)
            self.assertFalse(errors)
            self.assertEqual(stats['max_exemplar_overlap_words'], 4)
        self.assertIsNone(self.audit(phrase)[0]['max_exemplar_overlap_words'])

    def test_overlap_invalid_input_does_not_pass_silently(self):
        for value in ('invalid', '{}', '{"exemplars":[{"sections":{"method":"broken"}}]}'):
            self.assertTrue(self.audit('Words.', samples=self.put('bad.json', value))[1])

    def test_longest_run_extends_repeated_shingle_at_later_offset(self):
        short = 'one two three four five six seven eight nine ten'.split()
        long = short + ['extra'] * 2000
        self.assertEqual(validator._longest_overlap(short + ['gap'] + long, long), (len(long), len(short) + 1))
        self.assertEqual(validator._longest_overlap(long, short + ['gap'] + long), (len(long), 0))

    def test_comparison_inline_labels_and_missing_sample(self):
        text = self.comparison().replace('### [', '**[').replace(']\nThe', ']**: The')
        self.assertFalse(self.check(paper(), imitation_report=self.put('inline.md', text))[0])
        text = text.replace('**[E2]**: The Introduction passage from E2 describes the evidence.', '')
        errors, _ = self.check(paper(), imitation_report=self.put('inline.md', text))
        self.assertEqual(errors, ['Section comparison missing substantive [E2] block in introduction'])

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
            numbered = equation.startswith(r"\begin{gather}")
            self.assertEqual(len(errors), 0 if numbered else 1)
            if not numbered:
                self.assertIn("unnumbered display equation", errors[0])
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
        errors, _ = self.check(paper(), blueprint=plan, bib=bib, min_citations=0)
        self.assertEqual(set(errors), {"duplicate BibTeX key: a", "undefined citation: b",
                         "missing blueprint figure/table label: tab:a", "missing blueprint core citation: c"})
        bib.write_text("@article{a,}\n@book{b,}\n@book{c,}", encoding="utf-8")
        text = paper().replace("Intro.", "We propose a model.").replace("Results.", r"Results.\label{tab:a}\cite{c}\ref{tab:a}")
        errors, warnings = self.check(text, blueprint=plan, bib=bib, min_citations=0)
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
        errors, warnings = validator.validate(self.put("p.md", text), min_citations=0)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("short paper", warnings[0])
        self.assertIn(validator.LIMIT_ERROR, validator.validate(
            self.put("p.md", text.replace("limited", "ample")), min_citations=0)[0])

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
                    errors, warnings = self.check(draft, venue=venue, min_citations=0)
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
        _, _, stats = validator._validate(self.put("nested.tex", nested), "paper", None, "cvpr", None, None,
                                          min_citations=0)
        self.assertEqual(stats["section_word_counts"]["experiments"], 5)
        sibling = paper().replace(
            r"\section{Evaluation}Results.",
            r"\section{Experiments}One two.\section{Evaluation}Three four five.",
        )
        _, _, stats_sib = validator._validate(self.put("sib.tex", sibling), "paper", None, "cvpr", None, None,
                                              min_citations=0)
        self.assertEqual(stats_sib["section_word_counts"]["experiments"], 5)
        cross = (r"\begin{document}\begin{abstract}Abs.\end{abstract}\section{Introduction}Intro."
                 r"\section{Related Work}Rel.\section{Method}One two.\subsection{Experimental Setup}Three four five."
                 r"\begin{verbatim}\section{Method}Fake nine ten.\end{verbatim}"
                 r"\section{Conclusion}Limited by memory.\appendix\section{Method}Appendix extra.\end{document}")
        _, _, stats_cross = validator._validate(self.put("cross.tex", cross), "paper", None, "cvpr", None, None,
                                                min_citations=0)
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
        cmd = [sys.executable, "-B", str(SCRIPTS / "validate_paper_structure.py"), str(draft),
               "--venue", "eccv", "--min-citations", "0"]
        output = subprocess.check_output(cmd, text=True)
        total = validator.count_prose_words(paper())
        self.assertIn(f"Word count: {total}", output)
        report = self.put("report.md", REPORT)
        data = json.loads(subprocess.check_output(cmd + ["--json", "--imitation-report", str(report)]))
        self.assertEqual(data["schema_version"], "3.4")
        self.assertFalse(data["zh_translation_checked"])
        self.assertIsNone(data["zh_char_count"])
        self.assertEqual(data["min_citations"], 0)
        self.assertEqual(data["unique_citations_count"], 2)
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
        cmd = [sys.executable, "-B", str(SCRIPTS / "validate_paper_structure.py"), "--json", "--min-citations", "0"]
        for code, last in ((0, "Limited data."), (1, "Success.")):
            result = subprocess.run(cmd + [str(self.put("p.tex", paper(last)))], text=True, capture_output=True)
            self.assertEqual(result.returncode, code)
            self.assertEqual(json.loads(result.stdout)["error_count"], code)
            self.assertFalse(json.loads(result.stdout)["imitation_report_checked"])
            self.assertTrue(any("Introduction" in w for w in json.loads(result.stdout)["warnings"]))
        for args in (["missing.tex"], ["--venue", "other"], ["--blueprint", str(self.put("bad.json", "{"))]):
            result = subprocess.run(cmd + [str(self.root / "p.tex")] + args, capture_output=True)
            self.assertEqual(result.returncode, 2)

    def test_v33_round2_review_edge_cases(self):
        # 1. Markdown link path with @key must not inflate citations; ref-def link must not false-flag questions.
        cites29 = " ".join(f"[@k{i}]" for i in range(1, 30))
        md = (f"# Abstract\nSummary.\n## Introduction\nWe present a model {cites29} "
              "[资料](https://example.org/作者/@k30) https://example.org/示例?lang=zh\n"
              "[ref]: ./results?lang=zh\n"
              "## Related Work\nRelated.\n## Method\nFigure 1. $$x = 1$$\n"
              "## Experiments\nTable.\n## Conclusion\nMemory is limited by GPU capacity.\n")
        errors, _, stats = validator._validate(self.put("md29.md", md), "paper", None, "cvpr", None, None)
        self.assertEqual(stats["unique_citations_count"], 29)
        self.assertTrue(any("insufficient citation depth" in e for e in errors))
        self.assertEqual(stats["question_mark_count"], 0)

        # 2. \iff inside \iffalse must not swallow subsequent citations/questions; hidden words/sections must not count.
        hidden_tex = (
            r"\begin{document}\begin{abstract}Abs.\end{abstract}"
            r"\section{Introduction}We present a model. \iffalse $a \iff b$ " + "hidden " * 50 +
            r"\section{Method}Fake method.\fi " + " ".join(rf"\cite{{k{i}}}" for i in range(1, 31)) +
            r" Why? \section{Related Work}Rel.\section{Experiments}Exp.\section{Conclusion}Memory is limited.\end{document}"
        )
        errors_h, _, stats_h = validator._validate(self.put("iff.tex", hidden_tex), "paper", None, "cvpr", None, None)
        self.assertEqual(stats_h["unique_citations_count"], 30)
        self.assertEqual(stats_h["question_mark_count"], 1)
        self.assertLess(stats_h["word_count"], 30)
        self.assertTrue(any("missing required section: methodology" in e for e in errors_h))

        # 3. LaTeX [1](Why?). must be caught as a question (Markdown link stripping must not run on .tex).
        tex_q = paper().replace("Intro.", "We study [1](Why?).")
        errors_q, _ = self.check(tex_q, min_citations=0)
        self.assertTrue(any("rhetorical question mark" in e for e in errors_q))

        # 4. Chinese placeholders (待补充), bare [1], bare ![](fig1.png) must fail zh translation audit.
        base_en = paper().replace("Intro.", "Intro. " + "word " * 190)
        base_zh = (
            "# 标题\n## 摘要\n" + "摘" * 40 + "\n## 引言\n" + "引" * 40 + "\n## 相关工作\n" + "关" * 40 +
            "\n## 方法\nMETHOD_SLOT\n## 实验\n" + "实" * 40 + "\n## 结论\n模型无法处理超过512个词元的输入。\n"
        )
        for bad_slot in ("（待补充）", "[1]", "![](fig1.png)"):
            with self.subTest(bad_slot=bad_slot):
                zh_file = self.put("zh_bad.md", base_zh.replace("METHOD_SLOT", bad_slot))
                errs_z, _ = self.check(base_en, min_citations=0, zh_translation=zh_file)
                self.assertTrue(errs_z, f"Expected error for {bad_slot}")

        # 5. Chinese limitation regressions (negated decline, latency reduction vs concession-limitation).
        for bad_lim in ("在强噪声下精度不会下降。", "该方法使推理延迟下降了30%。", "模型并未出现性能退化。"):
            with self.subTest(bad_lim=bad_lim):
                self.assertFalse(validator.concrete_limitation(bad_lim))
        for good_lim in ("该方法不受显存限制，但无法处理超长序列。", "模型无法处理超过512个词元的输入。"):
            with self.subTest(good_lim=good_lim):
                self.assertTrue(validator.concrete_limitation(good_lim))

        # 6. Ceiling CJK char floor: 4501 words -> 3150 rejected, 3151 accepted.
        en_4501 = paper().replace("Intro.", "Intro. " + "word " * (4501 - validator.count_prose_words(paper())))
        self.assertEqual(validator.count_prose_words(en_4501), 4501)
        zh_prefix = "# 标\n## 摘要\n摘\n## 引言\n引\n## 相关工作\n关\n## 方法\n方\n## 实验\n实\n## 结论\n"
        zh_tail = "模型无法处理超长序列。"
        # Count existing CJK chars in visible body (excluding headings stripped? wait: audit counts CJK in visible including headings)
        base_cjk = len(validator.re.findall(r'[\u3400-\u4dbf\u4e00-\u9fff]', zh_prefix + zh_tail))
        zh_3150 = self.put("zh3150.md", zh_prefix + "文" * (3150 - base_cjk) + zh_tail)
        zh_3151 = self.put("zh3151.md", zh_prefix + "文" * (3151 - base_cjk) + zh_tail)
        self.assertTrue(any("truncated or summarized" in e for e in self.check(en_4501, min_citations=0, zh_translation=zh_3150)[0]))
        self.assertFalse(any("truncated or summarized" in e for e in self.check(en_4501, min_citations=0, zh_translation=zh_3151)[0]))

        # 7. Multi-line IEEEeqnarray/eqnarray equations and longtable trigger Chinese sync warnings.
        en_eq_tab = (
            r"\begin{document}\begin{abstract}Abs.\end{abstract}\section{Introduction}We present a model."
            r"\section{Related Work}Rel.\section{Method}Figure 1."
            r"\begin{IEEEeqnarray}{rCl}a &=& 1 \\ b &=& 2 \\ c &=& 3\end{IEEEeqnarray}"
            r"\begin{longtable}{cc}x & y\end{longtable}"
            r"\section{Experiments}Exp.\section{Conclusion}Memory is limited.\end{document}"
        )
        zh_no_eq_tab = self.put("zh_sync.md", zh_prefix + "文" * 120 + zh_tail)
        _, warns_sync = self.check(en_eq_tab, min_citations=0, zh_translation=zh_no_eq_tab)
        self.assertTrue(any("fewer than half the display equations" in w for w in warns_sync))
        self.assertTrue(any("fewer Markdown table blocks" in w for w in warns_sync))


    def test_related_work_all_phrases(self):
        draft = paper().replace('}Related ', '}Our method, our approach, our framework, our proposed. '
                                'We propose. This paper introduces. In contrast, we. '
                                'Unlike prior work, we. Unlike prior works, we. ')
        stats, _, warnings = self.audit(draft, 'paper')
        self.assertEqual(stats['related_work_self_mentions'], 9)
        self.assertIn('self-mention', warnings)

    def test_related_work_method_literal_words(self):
        draft = paper().replace('}Related ', r'}A+B-net, xa+b-Net, A+B-NETs, \cite{a+b-net}. ')
        stats, _, _ = self.audit(draft, 'paper', method_name='A+B-Net')
        self.assertEqual(stats['related_work_self_mentions'], 1)
        self.assertEqual(self.audit(draft, method_name='A+B-Net')[0]['related_work_self_mentions'], 0)

    def test_related_work_normalizes_tex_spaces_and_line_breaks(self):
        draft = paper().replace('}Related ', '}Our~method. We\n  propose. New~\n Unit. New Units. ')
        stats, _, warnings = self.audit(draft, 'paper', method_name='New Unit')
        self.assertEqual(stats['related_work_self_mentions'], 3)
        self.assertIn('self-mention', warnings)

    def test_related_work_section_boundaries(self):
        draft = paper().replace('Intro.', 'We propose.').replace(
            '}Related ', r'}\subsection{Our approach to prior results}Our method. ')
        draft = draft.replace('Results.', 'In contrast, we.')
        self.assertEqual(self.audit(draft, 'paper')[0]['related_work_self_mentions'], 1)

    def test_typography_visible_regions(self):
        text = (r'\title{\textsc{Title}}\begin{document}\section{\texttt{Name}}'
                r'\caption{\textsc{Metric}}\begin{tabular}{cc}\texttt{head}&w\_future\end{tabular}'
                r'wo_future use_gate with_aux no_mask hard_pilot\end{document}')
        stats, errors, warnings = self.audit(text)
        self.assertFalse(errors)
        self.assertEqual((stats['texttt_count'], stats['textsc_count'], stats['code_identifier_count']), (2, 2, 6))
        for marker in ('texttt', 'textsc', 'snake_case'):
            self.assertIn(marker, warnings)

    def test_typography_hidden_and_availability(self):
        hidden = r'\texttt{w_future} \textsc{Test}'
        text = '\n'.join(rf'\begin{{{env}}}{hidden}\end{{{env}}}' for env in ('verbatim', 'lstlisting', 'minted'))
        text += (rf'\url{{{hidden}}} \href{{x}}{{{hidden}}}. For reproducibility, {hidden}. '
                 rf'Code availability: {hidden}. Normal \texttt{{visible}}.')
        stats, _, _ = self.audit(text)
        self.assertEqual((stats['texttt_count'], stats['textsc_count'], stats['code_identifier_count']), (1, 2, 2))

    def test_availability_only_exempts_texttt_and_source_files(self):
        for phrase in ('For reproducibility', 'Code availability'):
            with self.subTest(phrase=phrase):
                text = (phrase + r': \texttt{tool} train.py \textsc{Model} use_gate '
                        r'\begin{equation}x=\resizebox{1cm}{!}{$y$}\end{equation}. '
                        r'Next \texttt{normal} test.py.')
                stats, errors, warnings = self.audit(text)
                self.assertIn('shrink', errors)
                self.assertEqual(stats['texttt_count'], 1)
                self.assertEqual(stats['textsc_count'], 1)
                self.assertEqual(stats['code_identifier_count'], 1)
                self.assertIn('test.py', warnings)
                self.assertNotIn('train.py', warnings)

    def test_slash_separated_identifiers_and_paths(self):
        text = (r'w_future/wo_future. w\_future/wo\_future '
                r'a/b/c.py foo_bar/baz_qux.py /foo_bar/baz_qux ./foo_bar/baz_qux '
                r'foo_bar/baz_qux/train_file https://host/foo_bar/baz_qux')
        stats, _, warnings = self.audit(text)
        self.assertEqual(stats['code_identifier_count'], 4)
        self.assertIn('w_future', warnings)

    def test_code_identifiers_exemptions(self):
        text = (r'$x_y$ \(x_y\) \[x_y\] \begin{equation}x_y\end{equation} \ensuremath{x_y} '
                r'\label{model_id}\ref{model_id}\citep[see]{ref_key} scripts/train_model.py '
                r'train\_model.yaml run_config.jsonl ./exp_dir/test_case /data/train_ids '
                r'\includegraphics{fig_name} https://data/val_set \path{model_dir}')
        self.assertEqual(self.audit(text)[0]['code_identifier_count'], 0)
        md = '[@key_name] [cite_key] [paper](file_name) @ref_key \x60code_name\x60 data_set'
        self.assertEqual(self.audit(md, suffix='.md')[0]['code_identifier_count'], 1)

    def test_display_shrink_environment_wrappers(self):
        for size in ('small', 'footnotesize', 'scriptsize', 'tiny'):
            for env in ('equation', 'align', 'gather', 'multline', 'align*', 'alignat', 'alignat*',
                        'IEEEeqnarray', 'IEEEeqnarray*', 'flalign', 'flalign*', 'eqnarray', 'displaymath'):
                with self.subTest(size=size, env=env):
                    text = rf'{{\{size} \begin{{{env}}}x=1\end{{{env}}}}}'
                    stats, errors, _ = self.audit(text)
                    self.assertEqual(stats['display_math_shrink_violations'], 1)
                    self.assertIn('shrink', errors)

    def test_display_shrink_local_and_resize(self):
        eq = r'\begin{equation}x=1\end{equation}'
        for text in (r'\resizebox{.8\linewidth}{!}{' + eq + '}',
                     r'\begin{small}' + eq + r'\end{small}',
                     r'\begin{equation}\label{eq:x}{\tiny x=1}\end{equation}',
                     r'\begin{equation}\resizebox{2cm}{!}{$x=1$}\end{equation}'):
            self.assertEqual(self.audit(text)[0]['display_math_shrink_violations'], 1, text)

    def test_display_shrink_inside_expression_and_delimiters(self):
        for start, end in ((r'\begin{equation}', r'\end{equation}'),
                           (r'\begin{alignat*}{2}', r'\end{alignat*}'), (r'\[', r'\]'), ('$$', '$$')):
            for expr in (r'x=\resizebox{1cm}{!}{$x$}', r'x={\scriptsize y}'):
                with self.subTest(start=start, expr=expr):
                    stats, errors, _ = self.audit(start + expr + end)
                    self.assertEqual(stats['display_math_shrink_violations'], 1)
                    self.assertIn('shrink', errors)

    def test_display_shrink_scoping(self):
        for display in (r'\[\tiny x\]', r'$$\tiny x$$'):
            stats, errors, _ = self.audit(display + r'\begin{equation}a=1\end{equation}')
            self.assertEqual(stats['display_math_shrink_violations'], 1)
            self.assertNotIn('shrink in equation', errors)
        text = (r'{\small A}\begin{table}\footnotesize B\end{table}'
                r'\resizebox{2cm}{!}{\textbf{C}}\tiny D\normalsize'
                r'\begin{equation}a=1\end{equation}')
        stats, errors, _ = self.audit(text)
        self.assertFalse(errors)
        self.assertEqual(stats['display_math_shrink_violations'], 0)

    def test_microheading_adjacency_and_scope(self):
        heading = r'\noindent \textbf{Lead.} Text.'
        for sep in ('\n\n', r'\par '):
            draft = paper().replace('Results.', heading + sep + heading)
            stats, _, warnings = self.audit(draft, 'paper')
            self.assertEqual(stats['noindent_textbf_count'], 2)
            self.assertIn('noindent', warnings)
            self.assertNotIn('noindent', self.audit(draft)[2])

    def test_microheading_threshold_and_nested_lists(self):
        heading = r'\noindent\textbf{Lead.} Text.'
        listing = (r'\begin{itemize}\item ' + heading + r'\begin{enumerate}\item ' + heading +
                   r'\end{enumerate}\item ' + heading + r'\end{itemize}')
        for n in (0, 3, 4):
            text = listing + (heading + '\n\nRegular text.\n\n') * n
            stats, _, warnings = self.audit(paper().replace('Results.', text), 'paper')
            self.assertEqual(stats['noindent_textbf_count'], n)
            self.assertEqual('noindent' in warnings, n == 4)

    def test_microheading_excludes_non_paragraphs(self):
        text = (r'\title{\noindent\textbf{Title}}\caption{\noindent\textbf{Caption}}'
                r'\begin{tabular}{l}\noindent\textbf{Header}\end{tabular}')
        self.assertEqual(self.audit(text)[0]['noindent_textbf_count'], 0)

    def test_introduction_emphasis_and_parallelism(self):
        for env in ('itemize', 'enumerate'):
            for mark in ('emph', 'textbf'):
                items = rf'\begin{{{env}}}\item \{mark}{{One}} text.\item We test.\end{{{env}}}'
                draft = paper().replace('Intro.', items)
                warnings = self.audit(draft, 'paper')[2]
                self.assertIn('textbf/emph', warnings)
                self.assertIn('non-parallel', warnings)
                self.assertIn('We <active verb>', warnings)
                self.assertNotIn('non-parallel', self.audit(draft)[2])

    def test_introduction_separate_lists_check_all_non_we_items(self):
        items = (r'\begin{itemize}\item We test.\item We develop.\end{itemize}'
                 r'\begin{enumerate}\item The \emph{first}.\item The second.\end{enumerate}')
        warnings = self.audit(paper().replace('Intro.', items), 'paper')[2]
        self.assertEqual(warnings.count('non-parallel'), 1)
        self.assertIn('We <active verb>', warnings)
        self.assertNotIn('textbf/emph', warnings)
        parallel = items.replace('The ', 'We present the ')
        self.assertNotIn('non-parallel', self.audit(paper().replace('Intro.', parallel), 'paper')[2])

    def test_abstract_length_boundary(self):
        for n in (260, 261):
            draft = paper().replace('Summary.', 'word ' * n + r'中文 $x_i$ \cite{paper}.')
            self.assertEqual('English words' in self.audit(draft, 'paper')[2], n > 260)
            self.assertNotIn('English words', self.audit(draft)[2])

    def test_abstract_numeric_token_boundary(self):
        for n in (7, 8):
            numbers = [r'12.3\%', '0.452'] * 4
            draft = paper().replace('Summary.', 'v2 2D x123 ' + ' '.join(numbers[:n]))
            self.assertEqual('numeric tokens' in self.audit(draft, 'paper')[2], n == 8)

    def test_abstract_bold_sequence(self):
        draft = paper().replace('Summary.', 'First, A.\nSecond, B. Third, ' + r'\textbf{C}.')
        warnings = self.audit(draft, 'paper')[2]
        self.assertIn('Abstract uses \\textbf', warnings)
        self.assertIn('mechanical', warnings)
        self.assertNotIn('mechanical', self.audit(draft.replace('Second,', 'Next,'), 'paper')[2])

    def test_resizebox_table_hints(self):
        for width, columns, hint in (('columnwidth', 5, False), ('columnwidth', 6, True), ('textwidth', 2, True)):
            text = (r'\resizebox{\linewidth}{!}{\includegraphics{a}}'
                    rf'\resizebox{{\{width}}}{{!}}{{\begin{{tabular}}{{' + 'c' * columns +
                    '}' + ' & '.join('X' * columns) + r'\end{tabular}}')
            stats, _, warnings = self.audit(text)
            self.assertEqual(stats['table_resizebox_count'], 1)
            self.assertIn('resizebox', warnings)
            self.assertEqual('footnotesize' in warnings and 'tabular*' in warnings, hint)

    def test_table_vertical_rules_all_specs(self):
        for env in ('tabular', 'tabular*', 'tabularx'):
            width = '' if env == 'tabular' else r'{\textwidth}'
            text = rf'\begin{{{env}}}{width}[t]{{|p{{2cm}}||c|}}A&B|C\end{{{env}}}'
            stats, _, warnings = self.audit(text)
            self.assertEqual(stats['table_vertical_rule_count'], 4)
            self.assertIn('booktabs', warnings)

    def test_table_precision_and_wrong_ranks(self):
        table = r"""\begin{tabular}{lcc}
        \toprule Model & Loss $\downarrow$ & Accuracy ↑ \\
        \midrule A & \textbf{0.2000} & 90.01\% \\
        B & \underline{0.10000} & $\underline{92.00}$ \\
        C & 0.3000 & \textbf{91.00}\% \\
        \bottomrule\end{tabular}"""
        warnings = self.audit(table)[2]
        self.assertEqual(warnings.count('decimal precision'), 1)
        self.assertEqual(warnings.count('not rank 1'), 2)
        self.assertEqual(warnings.count('not rank 2'), 2)

    def test_table_math_delimiters_nested_formats_and_true_maximum(self):
        for cell in (r'\(92.0\)', '$92.0$', r'\textbf{\(\mathbf{\mathrm{92.0}}\)}',
                     r'$\underline{\mathrm{92.0}}$'):
            self.assertEqual(str(validator._numeric_cell(cell)), '92.0', cell)
        table = r"""\begin{tabular}{lc}
        Model & Acc ↑ \\ \midrule
        A & \textbf{91.0} \\ B & \(92.0\) \\ C & $90.0$ \\
        \end{tabular}"""
        self.assertIn(r'\textbf value 91.0 is not rank 1', self.audit(table)[2])

    def test_table_protocol_rankings_independent_across_rules(self):
        for rule in (r'\midrule', r'\hline', r'\cmidrule(lr){1-2}'):
            with self.subTest(rule=rule):
                table = (r'\begin{tabular}{lc}\hline Model & Acc ↑ \\ \midrule '
                         r'A & \textbf{80} \\ B & \underline{79} \\ C & 78 \\ ' + rule +
                         r' D & \textbf{92} \\ E & \underline{91} \\ F & 90 \\ \hline\end{tabular}')
                self.assertNotIn('not rank', self.audit(table)[2])
                wrong = table.replace(r'\textbf{80}', r'\textbf{77}')
                self.assertIn(r'\textbf value 77 is not rank 1', self.audit(wrong)[2])

    def test_table_unparseable_number_skips_only_affected_ranking(self):
        for cell in (r'$92.0\pm 0.1$', '92.0*', r'\unknown{92.0}', r'\(9\) \(2\)', '$91$ $92$'):
            with self.subTest(cell=cell):
                table = (r'\begin{tabular}{lcc} Model & Acc ↑ & Loss ↓ \\ \midrule '
                         r'A & \textbf{90.0} & \textbf{3.0} \\ B & 91.0 & 2.0 \\ C & 89.0 & 1.0 \\ '
                         'D & ' + cell + r' & 4.0 \\ \midrule '
                         r'E & \textbf{82.0} & 3.0 \\ F & 83.0 & 2.0 \\ G & 81.0 & 1.0 \end{tabular}')
                warnings = self.audit(table)[2]
                self.assertIn('ranking skipped', warnings)
                self.assertNotIn('90.0 is not rank', warnings)
                self.assertIn('3.0 is not rank 1', warnings)
                self.assertIn('82.0 is not rank 1', warnings)

    def test_table_precision_strict_integer_majority(self):
        for cells, warn in ((['1', '2', '3.0000'], False), (['1', '2.00'], True),
                            (['1', '2.00', '3.00'], True), (['1', '2.0000', '3.00000'], True),
                            (['1.00', '2.00', '3.00'], False)):
            with self.subTest(cells=cells):
                table = r'\begin{tabular}{c}Score\\' + r'\\'.join(cells) + r'\end{tabular}'
                self.assertEqual('decimal precision' in self.audit(table)[2], warn)

    def test_table_correct_ranks_signed_and_ties(self):
        table = r"""\begin{tabular*}{\linewidth}{lcc}
        Model & Error ↓ & Gain $\uparrow$ \\
        A & \textbf{-1.00} & \underline{+1.20} \\
        B & \underline{-0.20} & \textbf{+1.21} \\
        C & 0.50 & \textbf{+1.21} \end{tabular*}"""
        warnings = self.audit(table)[2]
        self.assertNotIn('rank', warnings)
        self.assertNotIn('decimal precision', warnings)

    def test_table_precision_exemptions(self):
        table = r"""\begin{tabularx}{\linewidth}{lccc}
        ID & Params (M) & Error & Size\\
        A & 0.1 & 0.10 ± 0.01 & 1 \\
        B & 0.22 & $0.300\pm 0.1$ & 20 \\
        C & 0.333 & 0.2 & 300\end{tabularx}"""
        self.assertNotIn('decimal precision', self.audit(table)[2])

    def test_table_ambiguous_direction_and_short_column(self):
        for head in ('Score', 'Score ↑↓', r'\multicolumn{1}{c}{Score ↑}', 'Score ↑'):
            extra = '' if head == 'Score ↑' else r'\\C&3'
            table = r'\begin{tabular}{lc}Model&' + head + r'\\A&\textbf{1}\\B&2' + extra + r'\end{tabular}'
            self.assertNotIn('not rank', self.audit(table)[2])

    def test_registry_aliases_main_text_only(self):
        registry = [{'full_name': 'Feature Unit', 'acronym': 'FU', 'forbidden_aliases': ['F+U', 'Old Unit']},
                    {'full_name': 'Module', 'acronym': 'M'}]
        plan = self.put('plan.json', json.dumps({'module_registry': registry}))
        clean = paper().replace('Results.', r'XF+U Old Units \cite{F+U}\label{Old Unit}\appendix Old Unit.')
        self.assertFalse(any('alias' in e for e in self.check(clean, blueprint=plan)[0]))
        errors, _ = self.check(paper().replace('Results.', 'f+u and Old Unit.'), blueprint=plan)
        self.assertEqual(sum('Forbidden module alias' in e for e in errors), 2)

    def test_registry_aliases_normalize_tex_spaces_and_line_breaks(self):
        plan = self.put('plan.json', json.dumps({'module_registry': [
            {'acronym': 'FU', 'forbidden_aliases': ['Old Unit']}]}))
        for alias in ('Old~Unit', 'Old\nUnit', 'Old   Unit', 'Old~ \n Unit'):
            with self.subTest(alias=alias):
                errors, _ = self.check(paper().replace('Results.', alias), blueprint=plan)
                self.assertTrue(any('Forbidden module alias: Old Unit' in e for e in errors))

    def test_pdf_tools_optional(self):
        with mock.patch.object(validator.shutil, 'which', return_value=None), \
                mock.patch.object(validator.subprocess, 'run') as run:
            self.assertNotIn('PDF', self.audit('Text.')[2])
            stats, _, warnings = self.audit('Text.', pdf=self.root / 'paper.pdf')
            run.assert_not_called()
        self.assertIn('audit skipped: pdffonts not found', warnings)
        self.assertIn('audit skipped: pdftotext not found', warnings)
        self.assertEqual(stats['cm_fonts_found'], [])
        self.assertEqual(stats['floats_after_references'], 0)

    def test_pdf_subset_fonts_and_references_start_page(self):
        fonts = ('name type emb\nABCDEF+CMR10 Type1 yes\nCMMI7 Type1 yes\nCMR10 Type1 yes\n'
                 'CMSY8\nCMEX10\nCMBX10\nCMTI10\nCMSS10\nABCDEF+CMTT10\nOtherCMR10')
        pages = 'Table 1\nSee References.\fTABLE II\nR EFERENCES\n[1] See Fig. 4.\fFig. 2. Demo\nTable 4'
        warnings = []
        with mock.patch.object(validator.shutil, 'which', side_effect=lambda name: name), \
                mock.patch.object(validator.subprocess, 'run', side_effect=[
                    mock.Mock(stdout=fonts), mock.Mock(stdout=pages)]) as run:
            stats = validator.audit_pdf(self.root / 'paper.pdf', warnings)
        self.assertEqual(run.call_count, 2)
        self.assertEqual(stats['cm_fonts_found'], sorted('CMR10 CMMI7 CMSY8 CMEX10 CMBX10 CMTI10 CMSS10 CMTT10'.split()))
        self.assertEqual(stats['floats_after_references'], 3)
        self.assertEqual(len(warnings), 2)

    def test_pdf_caption_variants_when_font_tool_missing(self):
        pages = ('Figure 1: Before\fReferences\nFigure 2: Caption\nFIGURE 3: Test\nfigure 4: Test\n'
                 'Table 1: Results\nTABLE IV\nFig. 7\nTable 8: More\nSee Figure 9: Mention\nFigure 10 shows')
        warnings = []
        with mock.patch.object(validator.shutil, 'which', side_effect=[None, 'pdftotext']), \
                mock.patch.object(validator.subprocess, 'run', return_value=mock.Mock(stdout=pages)):
            stats = validator.audit_pdf(self.root / 'paper.pdf', warnings)
        self.assertEqual(stats['floats_after_references'], 7)
        self.assertTrue(any('pdffonts not found' in w for w in warnings))

    def test_pdf_independent_tools_and_chinese_heading(self):
        warnings = []
        with mock.patch.object(validator.shutil, 'which', side_effect=lambda name: name), \
                mock.patch.object(validator.subprocess, 'run', side_effect=[
                    OSError('tool unavailable'), mock.Mock(stdout='参考文献\nFig. 1. Caption')]):
            stats = validator.audit_pdf(self.root / 'paper.pdf', warnings)
        self.assertEqual(stats['floats_after_references'], 1)
        self.assertTrue(any('pdffonts' in w for w in warnings))

    def test_v34_json_cli(self):
        draft = self.put('draft.tex', paper().replace('}Related ', '}Model-Z '))
        pdf = self.put('draft.pdf', '')
        command = [sys.executable, '-B', str(SCRIPTS / 'validate_paper_structure.py'), str(draft),
                   '--method-name', 'model-z', '--pdf', str(pdf), '--json', '--min-citations', '0']
        data = json.loads(subprocess.check_output(command, env={'PATH': ''}))
        self.assertEqual(data['related_work_self_mentions'], 1)
        for field in ('texttt_count', 'textsc_count', 'code_identifier_count', 'display_math_shrink_violations',
                      'noindent_textbf_count', 'table_resizebox_count', 'table_vertical_rule_count',
                      'floats_after_references'):
            self.assertEqual(data[field], 0)
        self.assertEqual(data['cm_fonts_found'], [])
        for tool in ('pdffonts', 'pdftotext'):
            self.assertTrue(any(tool + ' not found' in w for w in data['warnings']))


if __name__ == "__main__":
    unittest.main()
