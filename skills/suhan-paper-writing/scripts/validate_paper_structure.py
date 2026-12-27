#!/usr/bin/env python3
"""Read-only, advisory checks for a Markdown/LaTeX vision paper.

No compilation, edits, web access, numeric validation, or semantic evaluation.
Exit 1: structural errors; 0: no errors (warnings may remain); 2: bad input.
"""
from __future__ import annotations
import argparse
import json
from collections import Counter
from pathlib import Path
import re

SECTIONS = {
    'abstract': r'abstract|摘要',
    'introduction': r'introduction|引言',
    'related work': r'related (?:work|works|literature)|literature review|prior work|background and related work|相关工作|相关研究',
    'methodology': r'(?:(?:our|proposed|the proposed) )?(?:methods?|methodology|approach|framework|model architecture)|方法|研究方法|模型框架',
    'experiments': r'experiments?|experimental (?:results|evaluation|setup)|evaluation|empirical (?:results|evaluation)|results and discussion|实验|实验结果|实验与分析|评估',
    'conclusion': r'(?:discussion and )?conclusions?(?: and (?:future work|discussion|limitations))?|结论|总结|结论与展望|总结与展望',
}
PLACEHOLDER = re.compile(r'\b(?:TODO|TBD|FIXME|XXX)\b|\[(?:fill\s*in|insert|placeholder|待填|填写|填入)[^\]]*\]', re.I)


def strip_comments(text: str) -> str:
    """Strip TeX comments, retaining line positions and escaped percent signs."""
    return '\n'.join(
        _uncomment(line) for line in text.split('\n'))


def _uncomment(line: str) -> str:
    for i, char in enumerate(line):
        if char == '%':
            n = 0
            j = i - 1
            while j >= 0 and line[j] == '\\':
                n += 1
                j -= 1
            if n % 2 == 0:
                return line[:i]
    return line


def line_no(text: str, pos: int) -> int:
    return text.count('\n', 0, pos) + 1


def brace_group(text: str, pos: int) -> tuple[str, int] | None:
    """Read one literal balanced argument; not a general TeX expansion engine."""
    while pos < len(text) and text[pos].isspace():
        pos += 1
    if pos == len(text) or text[pos] != '{':
        return None
    start, depth = pos + 1, 1
    pos += 1
    while pos < len(text):
        if text[pos] == '\\':
            pos += 2
            continue
        depth += (text[pos] == '{') - (text[pos] == '}')
        if depth == 0:
            return text[start:pos], pos + 1
        pos += 1
    return None


def defined_labels(text: str) -> list[str]:
    labels = [k for k in re.findall(r'\\label\s*\{([^}]+)\}', text) if '#' not in k]
    # Support local figure wrappers with a literal label argument, as used by
    # the manuscript. Optional arguments/recursive expansion remain out of scope.
    for definition in re.finditer(r'\\newcommand\*?\{\\([A-Za-z]+)\}\[(\d)\]', text):
        name, count = definition.group(1), int(definition.group(2))
        body = brace_group(text, definition.end())
        if body is None:
            continue
        indices = [int(i) for i in re.findall(r'\\label\{#([1-9])\}', body[0])]
        for call in re.finditer(r'\\' + re.escape(name) + r'\b', text):
            args, pos = [], call.end()
            for _ in range(count):
                arg = brace_group(text, pos)
                if arg is None:
                    break
                value, pos = arg
                args.append(value)
            if len(args) == count:
                labels.extend(args[i - 1] for i in indices if i <= count)
    return labels


HEADING = re.compile(
    r'^[ \t]{0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$'
    r'|\\((?:sub){0,2}section)\*?\s*(?:\[[^\]]*\]\s*)?(?=\{)'
    r'|\\begin\s*\{abstract\}', re.M)
BACK_MATTER = re.compile(
    r'\\(?:appendix\b|bibliographystyle\b|bibliography\b|printbibliography\b|'
    r'begin\s*\{(?:thebibliography|appendices|acknowledgments?)\}|end\s*\{document\})'
    r'|\\(?:paragraph|chapter)\*?\s*\{(?:acknowledg[e]?ments?|references|appendix)\}', re.I)
DISPLAY = re.compile(r'\\begin\s*\{(?:equation|align(?:at)?|gather|multline|displaymath|eqnarray|IEEEeqnarray|flalign)\*?\}|\\\[|\$\$')
CITATION = r'\\(?:[cC]ite[a-zA-Z]*|parencite|textcite|autocite|nocite)\*?\s*(?:\[[^\]]*\]\s*)*\{([^}]+)\}'
REFERENCE = r'\\(?:ref|eqref|autoref|pageref|[cC]ref|[vV]ref)\*?\s*\{([^}]+)\}'
LIMIT_ERROR = 'Conclusion final sentence must explicitly state a concrete limitation'
VENUES = ('auto', 'cvpr', 'iclr', 'neurips', 'icml', 'acl', 'ieee')


def clean_heading(title):
    title = re.sub(r'\\[a-zA-Z]+\*?|[{}*]', '', title).replace('&', ' and ')
    title = re.sub(r'^\s*(?:\d+(?:\.\d+)*|[IVXLCDM]+)[.):]?\s+', '', title)
    return ' '.join(title.split()).strip(' .:').lower()


def sections(text):
    """Return titles and bodies, keeping lower-level headings inside their parent."""
    starts = []
    for m in HEADING.finditer(text):
        if m[1]:
            title, depth, end = m[2], len(m[1]), m.end()
        elif m[3]:
            group = brace_group(text, m.end())
            if not group:
                continue
            title, end = group
            depth = 1 + m[3].count('sub')
        else:
            title, depth, end = 'abstract', 1, m.end()
        starts.append((m.start(), end, depth, clean_heading(title)))
    for i, (_, start, depth, title) in enumerate(starts):
        stop = next((p for p, _, d, t in starts[i+1:] if d <= depth or
                     re.fullmatch(r'references|bibliography|appendix|acknowledg[e]?ments?|参考文献|致谢', t)), len(text))
        body = BACK_MATTER.split(text[start:stop], maxsplit=1)[0]
        if title == 'abstract':
            body = body.split(r'\end{abstract}', 1)[0]
        yield title, body


def headings(text):
    return [title for title, _ in sections(text)]


def section_body(text, title_pattern):
    return next((body for title, body in sections(text) if re.fullmatch(title_pattern, title, re.I)), '')


def remove_arguments(text, commands):
    """Remove entire balanced arguments, including nested formatting in footnotes."""
    pattern = re.compile(r'\\(' + commands + r')\*?\s*(?:\[[^\]]*\]\s*)?(?=\{)')
    chunks, cursor = [], 0
    for match in pattern.finditer(text):
        if match.start() < cursor:
            continue
        arg = brace_group(text, match.end())
        if arg and match[1] == 'href':
            arg = brace_group(text, arg[1]) or arg
        if arg:
            chunks.extend((text[cursor:match.start()], ' '))
            cursor = arg[1]
    return ''.join(chunks) + text[cursor:]


def remove_blocks(text):
    text = re.sub(r'\\begin\{(figure\*?|table\*?|equation\*?|align\*?|gather\*?|comment)\}.*?\\end\{\1\}', ' ', text, flags=re.S)
    return re.sub(r'\\\[.*?\\\]|\$\$.*?\$\$|<!--.*?-->', ' ', text, flags=re.S)


def prose(text):
    text = remove_blocks(text)
    text = remove_arguments(text, r'label|footnote(?:text)?|thanks|url|caption|(?:sub)*section|paragraph|begin|end')
    text = re.sub(CITATION, ' ', text)
    text = re.sub(REFERENCE, '1', text)
    text = re.sub(r'\\[a-zA-Z]+\*?|[{}~$*_\\]', ' ', text)
    return ' '.join(text.split())


def sentences(text):
    # Protect common abbreviations and decimal points before looking for sentence ends.
    text = re.sub(r'\b(?:e\.g|i\.e|et al|figs?|eqs?|tab|sec|dr|vs|cf|no)\.',
                  lambda m: m[0].replace('.', '\u2024'), text, flags=re.I)
    return [part.strip().replace('\u2024', '.') for part in re.split(r'(?<!\d)\.|\.(?!\d)|[!?。！？]', text)
            if re.search(r'[^\W\d_]', part)]


def final_sentence(body):
    parts = sentences(prose(body))
    return parts[-1] if parts else ''


def concrete_limitation(sentence):
    s = sentence.casefold().strip()
    if not s:
        return False
    if re.search(r'\b(?:no|without)\s+(?:any\s+)?(?:known\s+|significant\s+|additional\s+|extra\s+)?'
                 r'(?:limitations?|overhead|constraints?|bottlenecks?)\b', s):
        return False
    if re.search(r'\b(?:not\s+limited|free\s+of\s+limitation|without\s+limitation)\b', s):
        return False
    if re.search(r'没有(?:任何)?(?:限制|局限)|无(?:限制|局限)|不存在(?:限制|局限)', s):
        return False
    if 'future work' in s or '未来工作' in s or '未来将' in s:
        return False

    signal = re.search(
        r'局限|限制|瓶颈|不足|受限|开销|假设|难以|依赖于|不适用|失败|仅适用|仍需|'
        r'\b(?:limitation\w*|limited|limits?|constrain\w*|bottleneck\w*|assumption\w*|'
        r'overhead\w*|trade[ -]?offs?|fail(?:s|ed|ure\w*)?|restrict\w*|scope|challeng\w*|'
        r'bound(?:ed|s|ary|aries)?|struggl\w*|cannot|unable|suffer\w*|sensitive|'
        r'relies on|requires?|expensive|costly|lack\w*|degrad\w*|only works|depends on)\b', s)
    if not signal:
        return False

    # A signal alone, or a generic modifier, cannot establish the affected object,
    # trigger, or consequence required by the conclusion gate.
    generic = re.sub(r'\b(?:our|the|this|study|work|method|approach|model|paper|results?|'
                     r'has|have|faces?|there|are|remain|some|several|a few|any|known|'
                     r'could|can|be|is|are|will|still|only|more|less|difficult|cases?|'
                     r'challenges?|limitations?|limitation|limited|limits?|constrain\w*|'
                     r'bottleneck\w*|assumptions?|overhead\w*|trade[ -]?offs?|'
                     r'fail(?:s|ed|ure\w*)?|restrict\w*|scope|narrow|bound(?:ed|s|ary|aries)?|'
                     r'struggl\w*|cannot|unable|suffer\w*|sensitive|relies|requires?|'
                     r'expensive|costly|lack\w*|degrad\w*|only works|depends|performance|'
                     r'局限|限制|瓶颈|不足|受限|开销|假设|难以|依赖于|不适用|失败|仅适用|仍需|'
                     r'relaxed|remain(?:s|ed)?|challenging|a|an|and|as|at|by|for|from|in|into|'
                     r'of|on|or|so|than|that|to|under|with|due|when|where|therefore|because)\b', ' ', s)
    generic = re.sub(r'[^\w\u3400-\u9fff]+', ' ', generic, flags=re.UNICODE).strip()
    if not generic:
        return False
    if re.fullmatch(r'(?:could be )?relaxed', generic):
        return False
    if re.fullmatch(r'(?:difficult )?cases?', generic):
        return False
    if re.fullmatch(r'(?:more )?languages?', generic):
        return False
    if re.search(r'\b(?:challenging|difficult)\s+(?:datasets?|benchmarks?|tasks?|scenarios?|settings?|conditions?)\b', s):
        return False
    return True


def grouped_keys(pattern, text):
    return {key.strip() for group in re.findall(pattern, text) for key in group.split(',')
            if key.strip() and '#' not in key}


def blueprint_keys(data):
    """Read literal labels and citation keys from lists or nested section plans."""
    labels, citations = set(), set()

    def visit(value, mode=None):
        if isinstance(value, list):
            for item in value:
                visit(item, mode)
        elif isinstance(value, dict):
            for key, item in value.items():
                if key in {'figures', 'tables', 'planned_figures', 'planned_tables', 'figure_labels',
                           'table_labels', 'planned_figure_labels', 'planned_table_labels', 'figure_label',
                           'table_label', 'figure_plan', 'table_plan', 'figure_table_plan', 'figures_and_tables',
                           'math_and_figure_slots'}:
                    visit(item, 'label')
                elif key in {'core_citations', 'core_references', 'core_citation_keys', 'citation_keys', 'required_citations'}:
                    visit(item, 'cite')
                elif mode == 'label' and key in {'label', 'id', 'latex_label', 'figure_id', 'table_id'}:
                    visit(item, mode)
                elif mode == 'cite' and key in {'key', 'cite_key', 'citation_key', 'bibtex_key', 'bib_key', 'citekey'}:
                    visit(item, mode)
                elif isinstance(item, (list, dict)):
                    visit(item)
        elif isinstance(value, str) and mode:
            if mode == 'label' and value.strip().casefold().startswith('unnumbered '):
                return
            target = labels if mode == 'label' else citations
            target.update(grouped_keys(r'\\label\{([^}]+)\}' if mode == 'label' else CITATION, value)
                          or {value.strip()})
    if not isinstance(data, dict):
        raise ValueError("blueprint must be a JSON object")
    visit(data)
    return labels, citations


def audit_style(text, warnings):
    body = prose(text)
    for category, pattern in (
        ('AI-style', r'\b(?:delve(?:s|d|ing)? into|a testament to|ever[- ]evolving (?:landscape|world)|'
                     r'paves? the way for|game[- ]changer|it is worth noting that|in the realm of|'
                     r'groundbreaking|revolutionary|transformative|seamlessly|meticulously)\b|值得注意的是|毋庸置疑'),
        ('defensive', r'\b(?:to (?:the best of )?our knowledge|we (?:would like to |must )?(?:stress|emphasize|clarify) that|'
                      r'it should be noted that|we do not claim|we acknowledge that|admittedly|arguably)\b|我们并不声称|需要强调的是')):
        matches = re.findall(pattern, body, re.I)
        if len(matches) >= 3:
            warnings.append(f'Repeated {category} phrasing ({len(matches)} occurrences): {matches[0]}')


def audit_source_files(text, warnings):
    body = re.split(r'\\begin\s*\{document\}', text, maxsplit=1)[-1]
    body = BACK_MATTER.split(body, maxsplit=1)[0]
    body = re.split(r'^#{1,6}\s+(?:references|bibliography|appendix|参考文献)\s*$', body, maxsplit=1, flags=re.I | re.M)[0]
    body = remove_arguments(remove_blocks(body), r'url|href|texttt|input|include|includegraphics|label|footnote|caption')
    body = re.sub(r'https?://\S+|~~~.*?~~~|```.*?```|\\begin\{(verbatim|lstlisting|minted)\}.*?\\end\{\1\}',
                  ' ', body, flags=re.S)
    body = body.replace(r'\_', '_')
    for sentence in re.split(r'(?<=[.!?])\s+|[。！？]|\n\s*\n', body):
        if re.search(r'\b(?:reproducibility|code\s+availability)\b', sentence, re.I):
            continue
        match = re.search(r'[\w./-]+\.(?:py|jsonl|yaml)(?!\w|\.\w)', sentence, re.I)
        if match:
            warnings.append(f'Bare internal source file in prose ({match[0]}). Describe the operation or data instead.')
            break


def audit_introduction(body, warnings):
    if not (re.search(r'\\begin\s*\{(?:itemize|enumerate)\}', body) or
            re.search(r'\b(?:contributions?|we (?:propose|introduce|develop|formulate|present))\b', prose(body), re.I)):
        warnings.append('Introduction lacks a clear contribution statement or list')


def audit_experiments(body, warnings):
    # Count numeric cells after a column separator, once per TeX or Markdown row.
    rows = re.split(r'\\\\|\n', body)
    numeric = sum(bool(re.search(r'[&|](?:\\(?:textbf|mathbf|underline)|[{$\s])*[+-]?\d', row))
                  for row in rows)
    if numeric >= 2:
        return
    body = remove_blocks(body)
    body = re.sub(r'\\begin\{tabular\*?\}.*?\\end\{tabular\*?\}', ' ', body, flags=re.S)
    body = re.sub(r'^[ \t]*(?:\|.*|#{1,6} .*)$', ' ', body, flags=re.M)
    paragraphs = re.split(r'\n\s*\n|\\par\b|(?=\\paragraph\b)', body)
    counts = [len(sentences(prose(p))) for p in paragraphs]
    counts = [n for n in counts if n]
    if len(counts) >= 12 and sum(counts) / len(counts) < 3.5:
        warnings.append(f'Experiments has {len(counts)} short paragraphs and few numeric table rows. '
                        'Consolidate paragraphs to match the available evidence.')


def audit_method(method, warnings):
    preamble = re.split(r'\\subsection\b|^#{2,6}\s', method, maxsplit=1, flags=re.M)[0]
    if not prose(preamble):
        warnings.append('Method has no visible preamble before the first subsection')
    if not DISPLAY.search(method) and len(prose(method).split()) > 120:
        warnings.append('Method exceeds 120 words without a displayed mathematical equation')
    refs = grouped_keys(REFERENCE, method)
    if not (any(k.lower().startswith('fig') for k in refs) or
            re.search(r'\b(?:figs?\.|figures?\b)|图\s*\d', prose(method), re.I)):
        warnings.append('Method has no figure reference')


def validate(path: Path, scope: str = 'paper', bib: Path | None = None,
             venue: str = 'auto', blueprint: Path | None = None) -> tuple[list[str], list[str]]:
    raw = path.read_text(encoding='utf-8')
    tex = path.suffix.lower() == '.tex'
    text = strip_comments(raw) if tex else raw
    errors, warnings = [], []
    if scope == 'paper':
        blocks = list(sections(text))
        for name, pattern in SECTIONS.items():
            bodies = [body for title, body in blocks if re.fullmatch(pattern, title, re.I)]
            if not bodies:
                errors.append(f'missing required section: {name}')
            elif name == 'introduction':
                audit_introduction(bodies[0], warnings)
            elif name == 'methodology':
                audit_method(bodies[0], warnings)
            elif name == 'experiments':
                audit_experiments(bodies[0], warnings)
            elif name == 'conclusion' and not concrete_limitation(final_sentence(bodies[-1])):
                errors.append(LIMIT_ERROR)
    for m in PLACEHOLDER.finditer(text):
        errors.append(f'line {line_no(text, m.start())}: unfinished placeholder {m.group()!r}')
    audit_style(text, warnings)
    audit_source_files(text, warnings)
    if scope == 'paper' and tex:
        for env in ('document', 'abstract'):
            begin = list(re.finditer(r'\\begin\s*\{' + env + r'\}', text))
            end = list(re.finditer(r'\\end\s*\{' + env + r'\}', text))
            if len(begin) != 1 or len(end) != 1:
                errors.append(f'{env}: expected one begin and one end; got {len(begin)}/{len(end)}')
            elif begin[0].start() >= end[0].start():
                errors.append(f'{env}: end precedes begin')
        end_doc = re.search(r'\\end\s*\{document\}', text)
        if end_doc and text[end_doc.end():].strip():
            errors.append('non-comment content after end{document}; possible duplicate paste')

    labels = defined_labels(text)
    refs = grouped_keys(REFERENCE, text)
    cited = grouped_keys(CITATION, text) - {'*'}
    if not tex:
        labels.extend(re.findall(r'\{#([\w:.-]+)\}', text))
        refs.update(re.findall(r'\]\(#([\w:.-]+)\)', text))
        for key in re.findall(r'(?<!\w)@([\w:.-]+)', text):
            key = key.rstrip('.')
            (refs if key.startswith(('fig:', 'tab:', 'fig-', 'tbl-')) else cited).add(key)
    for key, count in Counter(labels).items():
        if count > 1:
            errors.append(f'duplicate label: {key}')
    for key in sorted(refs - set(labels)):
        (errors if scope == 'paper' else warnings).append(f'unresolved reference: {key}')
    if scope == 'paper':
        floats = {k for k in labels if re.match(r'(?:fig|tab)', k, re.I)}
        for match in re.finditer(r'\\begin\{(figure\*?|table\*?)\}(.*?)\\end\{\1\}', text, re.S):
            floats.update(defined_labels(match[2]))
        for key in sorted(floats - refs):
            warnings.append(f'unreferenced figure/table label: {key}')
    if venue == 'auto' and re.search(r'\\documentclass(?:\[[^\]]*\])?\{IEEEtran\}', text, re.I):
        venue = 'ieee'
    if venue == 'ieee' and re.search(r'\\begin\{align\*?\}', text):
        warnings.append('IEEE: check align numbering and spacing against the selected template')
    for command in ('newpage', 'clearpage', 'cleardoublepage', 'pagebreak', 'onecolumn', 'twocolumn', 'FloatBarrier'):
        if re.search(r'\\' + command + r'\b', text):
            warnings.append(f'explicit {command}: inspect against the no-forced-page-break rule')

    if bib is not None:
        b = strip_comments(bib.read_text(encoding='utf-8'))
        keys = re.findall(r'@(?!(?:comment|string|preamble)\b)[A-Za-z]+\s*[{(]\s*([^,\s]+)\s*,', b, re.I)
        for key, count in Counter(keys).items():
            if count > 1:
                errors.append(f'duplicate BibTeX key: {key}')
        for key in sorted(cited - set(keys)):
            errors.append(f'undefined citation: {key}')
    elif tex:
        warnings.append('BibTeX keys not checked: pass --bib references.bib')
    if blueprint:
        planned, core = blueprint_keys(json.loads(blueprint.read_text(encoding='utf-8')))
        for key in sorted(planned - set(labels)):
            errors.append(f'missing blueprint figure/table label: {key}')
        for key in sorted(core - cited):
            errors.append(f'missing blueprint core citation: {key}')
    return errors, warnings


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('draft', type=Path)
    ap.add_argument('--scope', choices=('paper', 'section'), default='paper')
    ap.add_argument('--bib', type=Path)
    ap.add_argument('--venue', choices=VENUES, default='auto')
    ap.add_argument('--blueprint', type=Path)
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()
    for p in (args.draft, args.bib, args.blueprint):
        if p is not None and not p.is_file():
            ap.error(f'file not found: {p}')
    try:
        errors, warnings = validate(args.draft, args.scope, args.bib, args.venue, args.blueprint)
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    if args.json:
        print(json.dumps(dict(schema_version='3.0', draft=str(args.draft), scope=args.scope, venue=args.venue,
                              errors=errors, warnings=warnings, error_count=len(errors),
                              warning_count=len(warnings)), ensure_ascii=False))
    else:
        print(f'Read-only paper structure report: {args.draft}')
        for level, items in (('error', errors), ('warning', warnings)):
            for item in items:
                print(f'{level}: {item}')
        print(f'Summary: {len(errors)} error(s), {len(warnings)} warning(s)')
        print('Source checks only. Scientific validity and rendered layout need separate inspection.')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
