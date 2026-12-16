#!/usr/bin/env python3
"""Read-only, advisory checks for a Markdown/LaTeX vision paper.

No compilation, edits, web access, numeric validation, or semantic evaluation.
Exit 1: structural errors; 0: no errors (warnings may remain); 2: bad input.
"""
from __future__ import annotations
import argparse
from collections import Counter
from pathlib import Path
import re

SECTIONS = {
    'abstract': r'abstract|摘要',
    'introduction': r'introduction|引言',
    'related work': r'related\s+work|literature\s+review|相关工作|相关研究',
    'methodology': r'method(?:ology)?|方法',
    'experiments': r'experiments?|实验',
    'conclusion': r'conclusions?|结论',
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
    labels = [k for k in re.findall(r'\\label\{([^}]+)\}', text) if '#' not in k]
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


def headings(text: str) -> list[str]:
    result = re.findall(r'^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$', text, re.M)
    result += re.findall(r'\\(?:section|subsection|subsubsection)\*?(?:\[[^\]]*\])?\{([^{}]+)\}', text)
    if re.search(r'\\begin\{abstract\}', text):
        result.append('abstract')
    return result


def section_body(text: str, title_pattern: str) -> str:
    start = re.search(r'\\section\*?\{(?:' + title_pattern + r')\}', text, re.I)
    if not start:
        return ''
    tail = text[start.end():]
    end = re.search(r'\\section\*?\{', tail)
    return tail[:end.start()] if end else tail


def validate(path: Path, scope: str = 'paper', bib: Path | None = None) -> tuple[list[str], list[str]]:
    raw = path.read_text(encoding='utf-8')
    tex = path.suffix.lower() == '.tex'
    text = strip_comments(raw) if tex else raw
    errors, warnings = [], []
    hs = headings(text)
    if scope == 'paper':
        for name, pattern in SECTIONS.items():
            if not any(re.search(pattern, h, re.I) for h in hs):
                errors.append(f'missing required section: {name}')
    for m in PLACEHOLDER.finditer(text):
        errors.append(f'line {line_no(text, m.start())}: unfinished placeholder {m.group()!r}')
    if not tex:
        warnings.append('Markdown audit covers headings/placeholders only; formulas, citations and PDF require review.')
        return errors, warnings

    if scope == 'paper':
        for env in ('document', 'abstract'):
            begin = list(re.finditer(r'\\begin\{' + env + r'\}', text))
            end = list(re.finditer(r'\\end\{' + env + r'\}', text))
            if len(begin) != 1 or len(end) != 1:
                errors.append(f'{env}: expected one begin and one end; got {len(begin)}/{len(end)}')
            elif begin[0].start() >= end[0].start():
                errors.append(f'{env}: end precedes begin')
        end_doc = re.search(r'\\end\{document\}', text)
        if end_doc and text[end_doc.end():].strip():
            errors.append('non-comment content after end{document}; possible duplicate paste')

    labels = defined_labels(text)
    for key, count in Counter(labels).items():
        if count > 1:
            errors.append(f'duplicate label: {key}')
    refs = re.findall(r'\\(?:ref|eqref|autoref|pageref|[cC]ref)\*?\{([^}]+)\}', text)
    for key in sorted({k.strip() for group in refs for k in group.split(',')} - set(labels)):
        (errors if scope == 'paper' else warnings).append(f'unresolved reference: {key}')

    method = section_body(text, r'Methodology|Method|Proposed Method')
    if method:
        preamble = method.split('\\subsection', 1)[0]
        prose = re.sub(r'\\label\{[^}]*\}', '', preamble).strip()
        if not prose:
            warnings.append('Method has no visible preamble before the first subsection')
        for env in ('equation*', 'align', 'align*', 'aligned', 'split', 'multline', 'multline*', 'gather', 'gather*', 'displaymath', 'eqnarray', 'eqnarray*'):
            if '\\begin{' + env + '}' in method:
                warnings.append(f'Method uses {env}; review one printed line with an individual number')
        if '\\[' in method or '$$' in method:
            warnings.append('Method contains an unnumbered display delimiter')
        for eq in re.finditer(r'\\begin\{equation\}([\s\S]*?)\\end\{equation\}', method):
            if re.search(r'\\\\|\\(?:notag|nonumber)\b', eq.group(1)):
                warnings.append('Method equation has a row break or suppressed number')
    for command in ('newpage', 'clearpage', 'cleardoublepage', 'pagebreak', 'onecolumn', 'twocolumn', 'FloatBarrier'):
        if re.search(r'\\' + command + r'\b', text):
            warnings.append(f'explicit {command}: inspect against the no-forced-page-break rule')

    if bib is not None:
        b = strip_comments(bib.read_text(encoding='utf-8'))
        keys = re.findall(r'@(?!(?:comment|string|preamble)\b)[A-Za-z]+\s*\{\s*([^,\s]+)\s*,', b, re.I)
        for key, count in Counter(keys).items():
            if count > 1:
                errors.append(f'duplicate BibTeX key: {key}')
        cited = re.findall(r'\\(?:cite[a-zA-Z]*|nocite)\*?(?:\[[^\]]*\])*\{([^}]+)\}', text)
        for key in sorted({k.strip() for group in cited for k in group.split(',')} - set(keys) - {'*'}):
            errors.append(f'undefined citation: {key}')
    else:
        warnings.append('BibTeX keys not checked: pass --bib references.bib')
    return errors, warnings


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('draft', type=Path)
    ap.add_argument('--scope', choices=('paper', 'section'), default='paper')
    ap.add_argument('--bib', type=Path)
    args = ap.parse_args()
    for p in (args.draft, args.bib):
        if p is not None and not p.is_file():
            ap.error(f'file not found: {p}')
    errors, warnings = validate(args.draft, args.scope, args.bib)
    print(f'Read-only paper structure report: {args.draft}')
    for level, items in (('error', errors), ('warning', warnings)):
        for item in items:
            print(f'{level}: {item}')
    print(f'Summary: {len(errors)} error(s), {len(warnings)} warning(s)')
    print('Source checks only; scientific validity and rendered layout need separate inspection.')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
