#!/usr/bin/env python3
"""Read-only, advisory checks for a Markdown/LaTeX vision paper.

Optional PDF inspection uses local Poppler tools. No compilation or edits.
Exit 1: structural errors; 0: no errors (warnings may remain); 2: bad input.
"""
from __future__ import annotations
import argparse
import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
import re
import shutil
import subprocess
import unicodedata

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
    r'|\\(?:(?:sub)*section|paragraph|chapter)\*?\s*\{(?:acknowledg[e]?ments?|references|bibliography|appendix|参考文献|致谢|附录)\}', re.I)
DISPLAY = re.compile(r'\\begin\s*\{(?:equation|align(?:at)?|gather|multline|displaymath|eqnarray|IEEEeqnarray|flalign)\*?\}|\\\[|\$\$')
CITATION = r'\\(?:[cC]ite[a-zA-Z]*|parencite|textcite|autocite|nocite)\*?\s*(?:\[[^\]]*\]\s*)*\{([^}]+)\}'
REFERENCE = r'\\(?:ref|eqref|autoref|pageref|[cC]ref|[vV]ref)\*?\s*\{([^}]+)\}'
LIMIT_ERROR = 'Conclusion final sentence must explicitly state a concrete limitation'
VENUES = ('auto', 'cvpr', 'iccv', 'eccv', 'iclr', 'neurips', 'icml', 'acl', 'emnlp', 'ieee')


def venue_word_budget(venue):
    low, high = {
        'iclr': (4800, 6800), 'neurips': (4800, 6800), 'eccv': (5200, 7500),
        'acl': (4500, 6000), 'emnlp': (4500, 6000), 'ieee': (6000, 8500),
    }.get(venue, (4500, 6200))
    threshold = 3800 if venue in ('iclr', 'neurips', 'eccv') else 3600
    return dict(min_warning=threshold, recommended_min=low, recommended_max=high)


def clean_heading(title):
    title = re.sub(r'\\[a-zA-Z]+\*?|[{}*]', '', title).replace('&', ' and ')
    title = re.sub(r'^\s*(?:\d+(?:\.\d+)*|[IVXLCDM]+)[.):]?\s+', '', title)
    return ' '.join(title.split()).strip(' .:').lower()


MASK_ENV = re.compile(r'\\begin\s*\{(comment|verbatim|lstlisting|minted)\}.*?\\end\s*\{\1\}', re.S)


def _mask_non_prose_containers(text):
    return MASK_ENV.sub(lambda m: re.sub(r'[^\n]', ' ', m[0]), text)


def _trim_back_matter(text):
    text = BACK_MATTER.split(text, maxsplit=1)[0]
    return re.split(r'^#{1,6}\s+(?:references|bibliography|appendix|acknowledg[e]?ments?|参考文献|致谢|附录)\s*$',
                    text, maxsplit=1, flags=re.I | re.M)[0]


def _section_spans(text):
    """Yield (heading_start, stop, depth, title, body), ignoring masked blocks and back matter."""
    trimmed = _trim_back_matter(text)
    masked = _mask_non_prose_containers(trimmed)
    starts = []
    for m in HEADING.finditer(masked):
        if m[1]:
            title, depth, end = m[2], len(m[1]), m.end()
        elif m[3]:
            group = brace_group(masked, m.end())
            if not group:
                continue
            title, end = group
            depth = 1 + m[3].count('sub')
        else:
            title, depth, end = 'abstract', 1, m.end()
        starts.append((m.start(), end, depth, clean_heading(title)))
    for i, (heading_start, start, depth, title) in enumerate(starts):
        stop = next((p for p, _, d, t in starts[i+1:] if d <= depth or
                     re.fullmatch(r'references|bibliography|appendix|acknowledg[e]?ments?|参考文献|致谢|附录', t)), len(trimmed))
        body = trimmed[start:stop]
        if title == 'abstract':
            body = body.split(r'\end{abstract}', 1)[0]
        yield heading_start, stop, depth, title, body


def sections(text):
    """Return titles and bodies, keeping lower-level headings inside their parent."""
    for _, _, _, title, body in _section_spans(text):
        yield title, body


def partition_section_bodies(text, patterns=None):
    """Partition text into disjoint canonical section bodies (no same- or cross-bucket double counting)."""
    patterns = SECTIONS if patterns is None else patterns
    trimmed = _trim_back_matter(text)
    spans = list(_section_spans(trimmed))
    matched = []
    for name, pattern in patterns.items():
        for start, stop, depth, title, body in spans:
            if re.fullmatch(pattern, title, re.I):
                matched.append((start, stop, depth, name, body))
    # Drop nested spans matched by the SAME bucket (parent already covers them).
    deduped = []
    for item in matched:
        start, stop, _, name, _ = item
        if any(a_name == name and a_start <= start and stop <= a_stop and (a_start, a_stop) != (start, stop)
               for a_start, a_stop, _, a_name, _ in matched):
            continue
        deduped.append(item)
    # Carve out nested spans claimed by a DIFFERENT canonical bucket so words are never counted twice.
    buckets = {name: [] for name in patterns}
    for start, stop, _, name, body in deduped:
        body_start = stop - len(body) if trimmed[stop - len(body):stop] == body else trimmed.find(body, start, stop)
        if body_start < 0:
            buckets[name].append(body)
            continue
        children = sorted((c_start, c_stop) for c_start, c_stop, _, c_name, _ in deduped
                          if c_name != name and body_start <= c_start and c_stop <= stop)
        if not children:
            buckets[name].append(body)
            continue
        parts, cursor = [], body_start
        for c_start, c_stop in children:
            if c_start >= cursor:
                parts.append(trimmed[cursor:c_start])
                cursor = max(cursor, c_stop)
        parts.append(trimmed[cursor:stop])
        buckets[name].append('\n'.join(parts))
    return buckets


def matched_section_bodies(spans, title_pattern):
    """Return matching section bodies without double-counting subsections inside a matched parent."""
    kept = []
    for start, stop, _, title, body in spans:
        if not re.fullmatch(title_pattern, title, re.I):
            continue
        if any(a_start <= start and stop <= a_stop for a_start, a_stop, _ in kept):
            continue
        kept.append((start, stop, body))
    return [body for _, _, body in kept]


def headings(text):
    return [title for title, _ in sections(text)]


def section_body(text, title_pattern):
    return next((body for title, body in sections(text) if re.fullmatch(title_pattern, title, re.I)), '')


def unwrap_href(text, *, keep_lines=False):
    """Strip the URL argument of \\href{url}{label} while keeping visible label text."""
    pattern = re.compile(r'\\href\*?\s*(?:\[[^\]]*\]\s*)*(?=\{)')
    chunks, cursor = [], 0
    for match in pattern.finditer(text):
        if match.start() < cursor:
            continue
        url_arg = brace_group(text, match.end())
        if not url_arg:
            continue
        label_arg = brace_group(text, url_arg[1])
        if not label_arg:
            continue
        pad = '\n' * text.count('\n', match.start(), url_arg[1]) if keep_lines else ' '
        chunks.extend((text[cursor:match.start()], pad, label_arg[0]))
        cursor = label_arg[1]
    return ''.join(chunks) + text[cursor:]


def _expand_tex_inputs(raw, base_dir, seen=None):
    """Expand relative \\input/\\include files inside base_dir so multi-file papers cannot bypass checks."""
    if base_dir is None:
        return raw
    base = Path(base_dir).resolve()
    seen = set() if seen is None else seen
    pat = re.compile(r'\\(?:input|include)\s*\{([^}\n]+)\}')

    def repl(match):
        # Ignore matches inside line comments.
        line_start = raw.rfind('\n', 0, match.start()) + 1
        prefix = raw[line_start:match.start()]
        if re.search(r'(?<!\\)%', prefix):
            return match[0]
        rel = match[1].strip()
        if not rel:
            return match[0]
        candidates = [base / rel] if Path(rel).suffix else [base / (rel + '.tex'), base / rel]
        for cand in candidates:
            try:
                resolved = cand.resolve()
            except OSError:
                continue
            if resolved.is_file() and (resolved == base or base in resolved.parents) and resolved not in seen:
                try:
                    return _expand_tex_inputs(resolved.read_text(encoding='utf-8'), base, seen | {resolved})
                except (OSError, UnicodeError):
                    return match[0]
        return match[0]

    return pat.sub(repl, raw)


def remove_arguments(text, commands, *, keep_lines=False):
    """Remove entire balanced arguments, including nested formatting in footnotes."""
    pattern = re.compile(r'\\(' + commands + r')\*?\s*(?:\[[^\]]*\]\s*)*(?=\{)')
    chunks, cursor = [], 0
    for match in pattern.finditer(text):
        if match.start() < cursor:
            continue
        arg = brace_group(text, match.end())
        if arg and match[1] == 'href':
            arg = brace_group(text, arg[1]) or arg
        if arg:
            replacement = ' ' + '\n' * text.count('\n', match.start(), arg[1]) if keep_lines else ' '
            chunks.extend((text[cursor:match.start()], replacement))
            cursor = arg[1]
    return ''.join(chunks) + text[cursor:]


def remove_blocks(text):
    text = re.sub(
        r'\\begin\s*\{((?:figure|table|equation|align(?:ed|at)?|flalign|gather|multline|eqnarray|'
        r'IEEEeqnarray|displaymath|comment|verbatim|lstlisting|minted)\*?)\}.*?\\end\s*\{\1\}',
        ' ', text, flags=re.S)
    return re.sub(r'\\\[.*?\\\]|\$\$.*?\$\$|<!--.*?-->', ' ', text, flags=re.S)


def prose(text):
    text = unwrap_href(text)
    text = remove_blocks(text)
    text = remove_arguments(text, r'label|footnote(?:text)?|thanks|url|caption|(?:sub)*section|paragraph|begin|end')
    text = re.sub(CITATION, ' ', text)
    text = re.sub(REFERENCE, '1', text)
    text = re.sub(r'\\[a-zA-Z]+\*?|[{}~$*_\\]', ' ', text)
    return ' '.join(text.split())


PROSE_WORD = re.compile(r"\b[A-Za-z]+(?:[-'][A-Za-z]+)*\b|[\u3400-\u4dbf\u4e00-\u9fff]")
NON_PROSE_ENV = re.compile(
    r'\\begin\s*\{((?:figure|table|tabularx?|longtable|tblr|equation|align(?:ed|at)?|flalign|'
    r'gather|multline|eqnarray|IEEEeqnarray|displaymath|math|algorithm(?:ic)?|comment|'
    r'verbatim|lstlisting|minted)\*?)\}.*?\\end\s*\{\1\}', re.S)


def count_prose_words(text, tex=True):
    """Count visible prose, keeping the text inside inline formatting commands."""
    if tex:
        text = _mask_iffalse(strip_comments(text))
    text = re.split(r'\\begin\s*\{document\}', text, maxsplit=1)[-1]
    text = NON_PROSE_ENV.sub(' ', text)
    text = BACK_MATTER.split(text, maxsplit=1)[0]
    text = re.split(r'^#{1,6}\s+(?:references|bibliography|appendix|acknowledg[e]?ments?|参考文献|致谢|附录)\s*$',
                    text, maxsplit=1, flags=re.I | re.M)[0]
    text = re.sub(r'^[ \t]*(?:#{1,6}[ \t]+.*|\|.*\|[ \t]*)$', ' ', text, flags=re.M)
    text = re.sub(r'\\\$|\\\(.*?\\\)|\\\[.*?\\\]|\$\$.*?\$\$|\$[^$]*\$', ' ', text, flags=re.S)
    # A bold run-in heading at the start of a paragraph is not part of its prose.
    text = re.sub(r'^[ \t]*\\textbf\{[^{}\n]*[.?!。？！]\}', ' ', text, flags=re.M)
    text = remove_arguments(text, r'title|author|date|affiliation|input|include|includegraphics|vspace|hspace')
    return len(PROSE_WORD.findall(prose(text)))


CODE_BLOCKS = (
    r'<!--.*?-->|^[ \t]*(\x60{3,}|~{3,})[^\n]*\n.*?(?:^[ \t]*\1[ \t]*$|\Z)'
    r'|\\verb\*?([^\w\s]).*?\2')
TEX_CODE = re.compile(CODE_BLOCKS, re.M | re.S)
CODE = re.compile(CODE_BLOCKS + r'|(\x60+)[^\n]*?\3', re.M | re.S)
FRONTMATTER = re.compile(r'\A\ufeff?---[ \t]*\r?\n.*?^(?:---|\.\.\.)[ \t]*\r?$', re.M | re.S)
URL = re.compile(
    r'(?:https?://|www\.|\b10\.\d{4,9}/)'
    r'(?:/[^\s<>{}\])\u3000-\u303f\uff01-\uff65“”‘’…—?？]+(?=[/#]|\?[A-Za-z0-9_.,~:%&+=-]+)'
    r'|\?[A-Za-z0-9_.,~:%&+=/#-]+'
    r'|[^\s<>{}\])\u3000-\u303f\u3400-\u9fff\uff01-\uff65“”‘’…—?？])+',
    re.I)
MARKDOWN_LINK = re.compile(r'(\[[^\]\n]*\])\((?:\\.|[^()\\\n]|\([^()\n]*\))*\)')
MARKDOWN_REF_DEF = re.compile(r'^[ \t]{0,3}\[[^\]\n]+\]:[ \t]+\S[^\n]*$', re.M)
DISPLAY_BLOCK = re.compile(
    r'\\begin\s*\{(?P<env>(?:equation|align(?:at)?|gather|multline|displaymath|eqnarray|'
    r'IEEEeqnarray|flalign)\*?)\}(?P<body>.*?)\\end\s*\{(?P=env)\}'
    r'|\\\[(?P<bracket>.*?)\\\]|(?<!\\)\$\$(?P<dollars>.*?)(?<!\\)\$\$', re.S)
INLINE = re.compile(r'(?<!\\)\$(?!\$)((?:\\.|[^$\\])+?)\$|\\\((.*?)\\\)', re.S)


def _mask_iffalse(text):
    """Skip inactive TeX branches, retaining newlines and any active outer else."""
    if r'\iffalse' not in text:
        return text
    depth = start = 0
    chunks = []
    for token in re.finditer(r'\\(?:[a-zA-Z@]+|.)', text):
        command = token[0]
        if not depth:
            if command == r'\iffalse':
                chunks.append(text[start:token.start()])
                start, depth = token.start(), 1
        elif command.startswith(r'\if') and command != r'\iff':
            depth += 1
        elif command == r'\fi' or (depth == 1 and command == r'\else'):
            depth -= 1
            if not depth:
                chunks.append('\n' * text.count('\n', start, token.end()))
                start = token.end()
    chunks.append('\n' * text.count('\n', start) if depth else text[start:])
    return ''.join(chunks)


def _main_text(raw, tex):
    """Keep source line numbers even across hidden material and preamble declarations."""
    if not tex:
        raw = FRONTMATTER.sub(lambda m: '\n' * m[0].count('\n'), raw)
    # TeX opening quotation marks are not Markdown inline code delimiters.
    code = TEX_CODE if tex else CODE
    text = code.sub(lambda m: '\n' * m[0].count('\n'), _mask_non_prose_containers(raw))
    if tex:
        text = _mask_iffalse(strip_comments(text))
        start = re.search(r'\\begin\s*\{document\}', text)
        if start:
            header = text[:start.end()]
            # The paper title is often declared before the document begins.
            title = re.search(r'\\title\s*(?:\[[^\]]*\]\s*)?(?=\{)', header)
            group = brace_group(header, title.end()) if title else None
            if group:
                header = ('\n' * header.count('\n', 0, title.start()) + header[title.start():group[1]]
                          + '\n' * header.count('\n', group[1]))
            else:
                header = '\n' * header.count('\n')
            text = header + text[start.end():]
    else:
        text = re.split(r'^[ \t]{0,3}#{1,6}[ \t]+(?:references|appendix|appendices|参考文献|附录)\b',
                        text, maxsplit=1, flags=re.I | re.M)[0]
    return _trim_back_matter(text)


def audit_questions(text, errors, tex=True):
    visible = unwrap_href(text, keep_lines=True)
    visible = remove_arguments(visible, r'url|doi|label|[cC]ite[a-zA-Z]*|parencite|textcite|'
                               r'autocite|nocite|ref|eqref|autoref|pageref|[cC]ref|[vV]ref', keep_lines=True)
    if not tex:
        visible = MARKDOWN_REF_DEF.sub('', visible)
        visible = MARKDOWN_LINK.sub(r'\1', visible)
    visible = URL.sub(' ', visible)
    count = 0
    for number, line in enumerate(visible.split('\n'), 1):
        for match in re.finditer('[?？]', line):
            snippet = line[max(0, match.start()-18):match.end()+6].strip()
            errors.append(f'line {number}: rhetorical question mark {match[0]!r} near {snippet!r}; '
                          'rewrite as a declarative academic statement')
            count += 1
    return count


def _top_level(expr):
    """Hide nested equality signs and delimiters while retaining an operand for groups."""
    stack, result = [], []
    pairs = {'{': '}', '(': ')', '[': ']', r'\{': r'\}', r'\langle': r'\rangle'}
    for match in re.finditer(r'\\[A-Za-z]+|\\.|.', expr, re.S):
        token = match[0]
        if stack and token == stack[-1]:
            stack.pop()
        elif token in pairs:
            if not stack:
                result.append('{}')
            stack.append(pairs[token])
        elif not stack or token == '\n':
            result.append(' ' if token in (r'\,', r'\;') else token)
    return ''.join(result)


REL_OP = r':?=|\\(?:triangleq|leq?|geq?|approx|equiv|sim)(?![a-zA-Z])|[<>]'


def _independent_equation(fragment):
    operator = re.search(REL_OP, fragment)
    if not operator:
        return False
    lhs = fragment[:operator.start()].replace('&', '').strip()
    return bool(re.search(r'[a-zA-Z0-9{]', lhs) and
                not re.match(r'[-+<>]|\\(?:cdot|leq?|geq?|approx|to|times)(?![a-zA-Z])', lhs))


def _display_rows(body):
    """Split top-level display rows without splitting matrices or grouped arguments."""
    body = remove_arguments(body, r'label|tag', keep_lines=True)
    body = re.sub(r'\\begin\s*\{((?:[dr]?cases|[pbvBV]?matrix|array)\*?)\}.*?\\end\s*\{\1\}',
                  lambda m: '{}' + '\n' * m[0].count('\n'), body, flags=re.S)
    aligned = re.search(r'\\begin\s*\{(?:aligned|gathered|split)\}', body)
    body = re.sub(r'\\(?:begin|end)\s*\{(?:aligned|gathered|split)\}(?:\[[tbc]\])?', '', body)
    body = re.sub(r'\\text\s*\{\s*(?:for|where|with|if|when|such that)\b', r'\\condition{', body)
    body = _top_level(re.sub(r'\\\\\*?(?:\[[^\]]*\])?', r'\\\\', body))
    return body.split(r'\\'), aligned


def _display_count(text):
    count = 0
    for display in DISPLAY_BLOCK.finditer(text):
        if (display['env'] or '').rstrip('*') in ('align', 'alignat', 'flalign', 'gather', 'eqnarray', 'IEEEeqnarray'):
            rows, _ = _display_rows(display['body'])
            for row in rows:
                expr = re.sub(r'\\(?:nonumber|notag)\b', '', row).lstrip(' &\t\n\r')
                if not expr or re.match(rf'{REL_OP}|\\(?:cdot|times|to)\b', expr):
                    continue
                # A leading sign can start a new equation or continue the previous row.
                if expr[0] not in '+-' or re.search(REL_OP, expr):
                    count += 1
        elif (display['body'] or display['bracket'] or display['dollars'] or '').strip():
            count += 1
    return count


def audit_equations(text, scope, errors):
    before = len(errors)
    unnumbered = 'unnumbered display equation; every display equation must occupy one line with its own equation number'
    for display in DISPLAY_BLOCK.finditer(text):
        env = display['env'] or ''
        if scope == 'paper' and (not env or env.endswith('*') or env == 'displaymath'):
            errors.append(f'line {line_no(text, display.start())}: {unnumbered}')
        key = next(k for k in ('body', 'bracket', 'dollars') if display[k] is not None)
        rows, aligned = _display_rows(display[key])
        independent = 0
        number = line_no(text, display.start(key))
        for row in rows:
            row_number = number + row[:len(row)-len(row.lstrip())].count('\n')
            number += row.count('\n')
            expr = re.sub(r'\\(?:nonumber|notag)\b', '', row.partition(r'\condition{}')[0])
            # Collapse standard alignment markers '&=' / '&\le' so '&' only separates distinct columns/equations.
            expr = re.sub(rf'&\s*({REL_OP})', r' \1 ', expr)
            parts = re.split(r'[,;]|\\(?:q?quad\b|hspace\*?\s*\{\})|&', expr)
            eq_only = sum(bool(re.search(r':?=|\\triangleq(?![a-zA-Z])', p)) and _independent_equation(p) for p in parts)
            count = sum(_independent_equation(part) for part in parts)
            if eq_only >= 2:
                errors.append(f'line {row_number}: multiple equations on one display line; '
                              'use one equation per line with its own number')
            if count:
                independent += 1
                if (scope == 'paper' and env in ('equation', 'align', 'gather', 'flalign', 'IEEEeqnarray')
                        and re.search(r'\\(?:nonumber|notag)\b', row)):
                    errors.append(f'line {row_number}: {unnumbered}')
        if env == 'equation' and aligned and independent >= 2:
            errors.append(f'line {line_no(text, display.start())}: multiple equations in aligned/gathered/split '
                          'share one equation number; give each equation its own numbered line')
    return len(errors) - before


HEAVY_MATH = re.compile(r'\\(?:[dt]?frac|sum|prod|int|sqrt|binom|operatorname|arg\s*\\(?:max|min))(?![A-Za-z])|'
                        r'\\begin\s*\{|\\\{.*?(?:[:|]|\\mid\b).*?\\\}', re.S)
ATOM = r'(?:[A-Za-z]|\\[A-Za-z]+)(?:\s*_\s*(?:[a-zA-Z0-9]|\{[a-zA-Z0-9]+\}))?'
SIMPLE_ASSIGNMENT = re.compile(rf'{ATOM}\s*=\s*(?:[+-]?(?:\d+(?:\.\d+)?|\.\d+)|{ATOM})')


def audit_inline_math(text, scope, word_count, errors, warnings):
    running = NON_PROSE_ENV.sub(' ', text)
    running = DISPLAY_BLOCK.sub(' ', running)
    running = unwrap_href(running)
    running = remove_arguments(running, r'caption|footnote(?:text)?|title|(?:sub)*section|(?:sub)?paragraph|'
                               r'url|label|thanks|author')
    count = heavy = 0
    for match in INLINE.finditer(running):
        expr = (match[1] or match[2]).strip()
        count += 1
        if (len(expr) > 35 or HEAVY_MATH.search(expr)
                or ('=' in _top_level(expr) and not SIMPLE_ASSIGNMENT.fullmatch(expr))):
            heavy += 1
    rate = 100 * count / word_count if word_count else 0.0
    if scope == 'paper':
        if heavy:
            (errors if heavy > 3 else warnings).append(
                f'{heavy} heavy inline math expression(s); move complex formulas to numbered display lines')
        if word_count >= 50 and rate > 2.2:
            (errors if rate > 3.5 else warnings).append(
                f'inline math density: {rate:.2f} per 100 words; reduce inline math in running prose')
    return dict(inline_math_count=count, heavy_inline_math_count=heavy, inline_math_per_100_words=round(rate, 2))


def sentences(text):
    # Protect common abbreviations and decimal points before looking for sentence ends.
    text = re.sub(r'\b(?:e\.g|i\.e|et al|figs?|eqs?|tab|sec|dr|vs|cf|no)\.',
                  lambda m: m[0].replace('.', '\u2024'), text, flags=re.I)
    return [part.strip().replace('\u2024', '.') for part in re.split(r'(?<!\d)\.|\.(?!\d)|[!?。！？]', text)
            if re.search(r'[^\W\d_]', part)]


def final_sentence(body):
    parts = sentences(prose(body))
    return parts[-1] if parts else ''


def _clause_concrete_limitation(s):
    s = s.strip()
    if not s:
        return False
    if re.search(r'\b(?:no|without)\s+(?:any\s+)?(?:known\s+|significant\s+|additional\s+|extra\s+)?'
                 r'(?:limitations?|overhead|constraints?|bottlenecks?)\b', s):
        return False
    if re.search(r'\b(?:not\s+limited|free\s+of\s+limitation|without\s+limitation)\b', s):
        return False
    if re.search(r'没有(?:任何)?(?:限制|局限)|无(?:限制|局限)|不存在(?:限制|局限)|'
                 r'(?:不再?|未曾?|没有|无须|无需|不必)受(?:限|到?[^，。；,;!?！？]*(?:限制|局限|约束|制约))|'
                 r'(?:不会|并未|未曾?|没有|不再)(?:出现|发生|造成|导致)?[^，。；,;!?！？]{0,8}'
                 r'(?:下降|退化|失效|失败|衰减|恶化|受限|限制|局限|瓶颈)|'
                 r'(?:延迟|时延|耗时|运行时间|推理时间|时间|显存|内存|成本|开销|能耗|误差|损失|'
                 r'错误率|误报率|计算量|复杂度|参数量)[^，。；,;!?！？]{0,10}(?:下降|降低|减少|缩小|压缩)', s):
        return False
    if re.fullmatch(r'(?:我们(?:的)?|本|该|此)?(?:文|研究|工作|方法|模型|系统|方案|算法|性能)?'
                    r'(?:目前|当前)?(?:仍然?|还|依然)?(?:存在着?|具有|有|面临|受到)?'
                    r'(?:一些|一定|若干|部分|很多|许多|较多|不少|诸多|多种|各种|明显|一定程度上|显著)?的?'
                    r'(?:局限性?|限制|不足(?:之处)?|瓶颈|问题|缺陷|无法|不能|尚未|退化|下降|仅在|超限|超时)[。.]?', s):
        return False

    signal = re.search(
        r'局限|限制|瓶颈|不足|受限|开销|假设|难以|依赖于|不适用|失败|仅适用|仍需|'
        r'无法|不能|尚未|退化|下降|仅在|超限|超时|'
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


def concrete_limitation(sentence):
    s = sentence.casefold().strip()
    if not s or 'future work' in s or '未来工作' in s or '未来将' in s:
        return False
    contrast = re.split(r'(?:[，,;；]\s*)?(?:但是?|然而|不过|\b(?:but|however|yet)\b)\s*', s, maxsplit=1)
    if len(contrast) == 2:
        return _clause_concrete_limitation(contrast[1])
    return _clause_concrete_limitation(s)


def grouped_keys(pattern, text):
    return {key.strip() for group in re.findall(pattern, text) for key in group.split(',')
            if key.strip() and '#' not in key}


DEFAULT_MIN_CITATIONS = 30


def _markdown_keys(text):
    cleaned = MARKDOWN_REF_DEF.sub('', text)
    cleaned = MARKDOWN_LINK.sub(r'\1', cleaned)
    cleaned = URL.sub(' ', cleaned)
    for key in re.findall(r'(?<!\w)@([\w:.-]+)', cleaned):
        key = key.rstrip('.')
        if key:
            yield key, key.startswith(('fig:', 'tab:', 'fig-', 'tbl-'))


def _citation_keys(text, tex):
    # Bibliography-only \nocite entries must not contribute to citation depth.
    keys = {key.strip() for match in re.finditer(CITATION, text)
            if not match[0].startswith(r'\nocite') for key in match[1].split(',')
            if key.strip() not in ('', '*') and '#' not in key}
    if not tex:
        keys.update(key for key, is_ref in _markdown_keys(text) if not is_ref)
    return keys


def audit_citations(main_text, tex, scope, word_count, bib, min_citations, errors, warnings):
    parts = partition_section_bodies(main_text)
    n = len(_citation_keys(main_text, tex))
    intro = len(_citation_keys('\n'.join(parts['introduction']), tex))
    related = len(_citation_keys('\n'.join(parts['related work']), tex))
    if scope == 'paper' and min_citations > 0:
        if n < min_citations:
            errors.append(f'insufficient citation depth: {n} unique cited references (< {min_citations} minimum '
                          'for full top-venue paper; target 35-55 verified references across Introduction, '
                          'Related Work, Method, and Experiments)')
        if word_count >= 500 and intro < 5:
            warnings.append(f'Introduction cites only {intro} unique references (< 5); '
                            'strengthen problem and prior-work grounding')
        if word_count >= 500 and related < 15:
            warnings.append(f'Related Work cites only {related} unique references (< 15); '
                            'expand literature synthesis across thematic axes')
    return dict(unique_citations_count=n, intro_citation_count=intro,
                related_work_citation_count=related, min_citations=int(min_citations))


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


def _outside_availability(text):
    for sentence in re.split(r'(?<=[.!?])\s+|[。！？]|\n\s*\n', text):
        if not re.search(r'\b(?:reproducibility|code\s+availability)\b', sentence, re.I):
            yield sentence


def audit_source_files(text, warnings):
    body = re.split(r'\\begin\s*\{document\}', text, maxsplit=1)[-1]
    body = BACK_MATTER.split(body, maxsplit=1)[0]
    body = re.split(r'^#{1,6}\s+(?:references|bibliography|appendix|参考文献)\s*$', body, maxsplit=1, flags=re.I | re.M)[0]
    body = remove_arguments(remove_blocks(body), r'url|href|texttt|input|include|includegraphics|label|footnote|caption')
    body = re.sub(r'https?://\S+|~~~.*?~~~|```.*?```|\\begin\{(verbatim|lstlisting|minted)\}.*?\\end\{\1\}',
                  ' ', body, flags=re.S)
    body = body.replace(r'\_', '_')
    for sentence in _outside_availability(body):
        match = re.search(r'[\w./-]+\.(?:py|jsonl|yaml)(?!\w|\.\w)', sentence, re.I)
        if match:
            warnings.append(f'Bare internal source file in prose ({match[0]}). Describe the operation or data instead.')
            break


def _visible_source(text):
    text = remove_arguments(text, r'url|href|doi|label|includegraphics|input|include|author|thanks')
    text = re.sub(REFERENCE, ' ', re.sub(CITATION, ' ', text))
    text = MARKDOWN_LINK.sub(r'\1', MARKDOWN_REF_DEF.sub('', text))
    return URL.sub(' ', text)


def _normalize_name(text):
    return ' '.join(text.replace(r'\_', '_').replace('~', ' ').split())


def _whole_word(name):
    return r'(?<!\w)' + re.escape(_normalize_name(name)) + r'(?!\w)'


def audit_related_work(body, method_name, warnings):
    body = remove_arguments(_visible_source(unwrap_href(body)), r'(?:sub)*section|paragraph')
    body = re.sub(r'^\s*#{1,6}\s+.*$', ' ', body, flags=re.M)
    body = _normalize_name(body)
    pattern = (r'\b(?:our method|our approach|our framework|our proposed|we propose|'
               r'this paper introduces|in contrast,\s+we|unlike prior works?,\s+we)\b')
    count = len(re.findall(pattern, body, re.I))
    if method_name and method_name.strip():
        count += len(re.findall(_whole_word(method_name.strip()), body, re.I))
    if count:
        warnings.append(f'Related Work contains {count} self-mention(s). Keep the survey neutral.')
    return count


def audit_abstract(body, warnings):
    visible = _visible_source(body)
    words = re.findall(r"\b[A-Za-z]+(?:[-'][A-Za-z]+)*\b", prose(INLINE.sub(' ', visible)))
    if len(words) > 260:
        warnings.append(f'Abstract has {len(words)} English words (> 260).')
    if re.search(r'\\textbf\s*\{', visible):
        warnings.append(r'Abstract uses \textbf. Remove bold emphasis.')
    numbers = re.findall(r'(?<![\w.])(?:\d+(?:\.\d+)?|\.\d+)(?:\\?%)?(?!\w|\.\d)', visible)
    if len(numbers) >= 8:
        warnings.append(f'Abstract contains {len(numbers)} numeric tokens. Retain only key results.')
    if re.search(r'\bFirst,.*?\bSecond,.*?\bThird,', visible, re.I | re.S):
        warnings.append('Abstract uses a mechanical First, Second, Third sequence.')


def _resizeboxes(text):
    """Yield width, height and the exact extent of the third argument."""
    for match in re.finditer(r'\\resizebox\*?(?=\s*\{)', text):
        width = brace_group(text, match.end())
        height = width and brace_group(text, width[1])
        content = height and brace_group(text, height[1])
        if content:
            yield width[0].strip(), height[0].strip(), content[1] - len(content[0]) - 1, content[1] - 1


def _shrunken_displays(text):
    # Font declarations are scoped by both TeX groups and environments.
    small = ('small', 'footnotesize', 'scriptsize', 'tiny')
    sizes = r'\\(?:' + '|'.join(small) + r')\b'
    local = re.compile(sizes + r'|\\resizebox\b|\\begin\s*\{(?:' + '|'.join(small) + r')\}')
    tokens = re.compile(r'\\(begin|end)\s*\{([^}]+)\}|' + sizes +
                        r'|\\(?:normalsize|large|Large|LARGE|huge|Huge|begingroup|endgroup)\b|\\.|[{}]|\$\$')
    displays = {m.start(): m for m in DISPLAY_BLOCK.finditer(text)}
    boxes = list(_resizeboxes(text))
    stack = [False]
    display_end = 0
    for token in tokens.finditer(text):
        if token.start() < display_end:
            continue
        display = displays.get(token.start())
        if display:
            # Each display has its own scope, including \[...\] and $$...$$.
            display_end = display.end()
            if stack[-1] or local.search(display[0]) or any(a <= token.start() < b for _, _, a, b in boxes):
                yield display['env'] or token[0]
            continue
        if token[1] == 'begin':
            stack.append(stack[-1] or token[2] in small)
        elif token[0] in ('{', r'\begingroup'):
            stack.append(stack[-1])
        elif token[1] == 'end' or token[0] in ('}', r'\endgroup'):
            if len(stack) > 1:
                stack.pop()
        elif re.fullmatch(sizes, token[0]):
            stack[-1] = True
        elif len(token[0]) > 2:
            stack[-1] = False


def audit_typography_and_code_leak(text, errors, warnings):
    visible = _visible_source(text)
    shrink = list(_shrunken_displays(visible))
    for env in shrink:
        errors.append(f'Display math shrink in {env}. Use the normal font size without resizing.')
    stats = dict(display_math_shrink_violations=len(shrink))
    for command in ('texttt', 'textsc'):
        source = '\n'.join(_outside_availability(visible)) if command == 'texttt' else visible
        count = len(re.findall(r'\\' + command + r'\s*\{', source))
        stats[command + '_count'] = count
        if count:
            warnings.append(f'Found {count} visible \\{command} command(s). Use the manuscript font.')
    plain = INLINE.sub(' ', DISPLAY_BLOCK.sub(' ', visible))
    plain = re.sub(r'\\begin\s*\{math\}.*?\\end\s*\{math\}', ' ', plain, flags=re.S)
    plain = remove_arguments(plain, r'ensuremath|path|nolinkurl').replace(r'\_', '_')
    # A pair of ablation identifiers separated by a slash is prose, not a path.
    identifier = r'[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+'
    pair = re.compile(rf'{identifier}/{identifier}[.,]?')
    plain = re.sub(r'[A-Za-z]:(?:\\[\w.-]+)+|[\w.-]*(?:/[\w.-]+)+|\b[\w.-]+\.[a-zA-Z]\w*\b',
                   lambda m: m[0] if pair.fullmatch(m[0]) else ' ', plain)
    plain = re.sub(r'\\[a-zA-Z]+', ' ', plain)
    plain = re.sub(r'@[\w:.-]+|\[(?:[\w:.-]+,\s*)*[\w:.-]+\]|\{#[\w:.-]+\}', ' ', plain)
    names = re.findall(rf'(?<![A-Za-z0-9_]){identifier}(?![A-Za-z0-9_])', plain)
    stats['code_identifier_count'] = len(names)
    if names:
        warnings.append(f'Found {len(names)} snake_case code identifier(s), including {names[0]}.')
    return stats


def audit_noindent_textbf(text, scope, warnings):
    text = remove_arguments(remove_blocks(text), r'title|caption|url|href|footnote')
    text = TABULAR.sub(' ', text)
    depth = count = 0
    previous = adjacent = False
    for part in re.split(r'(\\(?:begin|end)\s*\{(?:itemize|enumerate)\}|\\(?:sub)*section\*?\s*\{[^}]*\})'
                         r'|\n\s*\n|\\par\b', text):
        if not part or not part.strip():
            continue
        part = part.strip()
        if re.fullmatch(r'\\(?:begin|end)\s*\{(?:itemize|enumerate)\}', part):
            depth = max(0, depth + (1 if part.startswith(r'\begin') else -1))
            previous = False
        elif not depth:
            matches = re.findall(r'^[ \t]*\\noindent\s*\\textbf\s*\{', part, re.M)
            count += len(matches)
            adjacent |= bool(matches and previous) or len(matches) >= 2
            previous = bool(matches)
    if scope == 'paper' and (adjacent or count > 3):
        warnings.append(r'Repeated \noindent\textbf paragraph headings' + f' ({count} occurrences).')
    return count


def audit_introduction(body, warnings):
    if not (re.search(r'\\begin\s*\{(?:itemize|enumerate)\}', body) or
            re.search(r'\b(?:contributions?|we (?:propose|introduce|develop|formulate|present))\b', prose(body), re.I)):
        warnings.append('Introduction lacks a clear contribution statement or list')
    lists = []
    for token in re.finditer(r'\\(begin|end)\s*\{(?:itemize|enumerate)\}|\\item\b\s*', body):
        if token[1] == 'begin':
            lists.append([])
        elif token[1] == 'end' and lists:
            items = lists.pop()
            if any(formatted for formatted, _ in items):
                warnings.append('Introduction contribution list starts an item with textbf/emph.')
            starts = sum(starts_we for _, starts_we in items)
            if len(items) >= 2 and starts < len(items):
                warnings.append('Introduction contribution list has non-parallel openings. '
                                'Start every item with We <active verb>...')
        elif lists and not token[1]:
            formatted = re.compile(r'\\(?:textbf|emph)\s*\{').match(body, token.end())
            starts_we = re.compile(r'We\s').match(body, token.end())
            lists[-1].append((bool(formatted), bool(starts_we)))


TABULAR = re.compile(r'\\begin\s*\{(tabular(?:x|\*)?)\}(.*?)\\end\s*\{\1\}', re.S)
TABLE_RULES = re.compile(r'\\(?:(?:top|mid|bottom)rule\b|hline\b|addlinespace\b|'
                         r'(?:cmidrule|cline)(?:\[[^\]]*\])?(?:\([^)]*\))?\s*\{[^}]*\})(?:\s*\[[^\]]*\])?')


def _tabular_data(match):
    content = match[2].lstrip()
    if match[1] != 'tabular':
        width = brace_group(content, 0)
        if not width:
            return '', []
        content = content[width[1]:].lstrip()
    content = re.sub(r'^\[[^\]]*\]\s*', '', content)
    spec = brace_group(content, 0)
    if not spec:
        return '', []
    body = content[spec[1]:]
    rows = []
    for row in re.split(r'\\\\\*?(?:\s*\[[^\]]*\])?|\\tabularnewline\b', body):
        # Keep a boundary between protocols, ignoring rules around the header.
        if len(rows) > 1 and rows[-1] and re.search(r'\\(?:midrule|hline|cmidrule)\b', row):
            rows.append([])
        row = TABLE_RULES.sub(' ', row)
        if row.strip():
            rows.append([cell.strip() for cell in re.split(r'(?<!\\)&', row)])
    return spec[0], rows


def _numeric_cell(cell):
    # Peel complete wrappers only. Adjacent numbers must never become one value.
    plain = re.sub(r'\\[,!]', '', cell).strip().replace('−', '-')
    while plain:
        plain = re.sub(r'\\?%$', '', plain).rstrip()
        if plain.startswith(r'\(') and plain.endswith(r'\)'):
            plain = plain[2:-2].strip()
        elif plain.startswith('$') and plain.endswith('$'):
            plain = plain[1:-1].strip()
        else:
            wrapper = re.match(r'\\(?:textbf|underline|mathbf|mathrm|text|num)\b', plain)
            group = brace_group(plain, wrapper.end() if wrapper else 0)
            if not group or group[1] != len(plain):
                break
            plain = group[0].strip()
    if re.fullmatch(r'[+-]?(?:\d+(?:\.\d+)?|\.\d+)', plain):
        return Decimal(plain)
    return None


def _audit_column_ranks(values, column, up, warnings):
    if len(values) < 3:
        return
    ordered = sorted({value for value, _ in values}, reverse=up)
    for value, cell in values:
        for rank, mark in enumerate(('textbf', 'underline'), 1):
            if (re.search(r'\\' + mark + r'\s*\{', cell) and
                    (len(ordered) < rank or ordered[rank - 1] != value)):
                warnings.append(f'{column}: \\{mark} value {value} is not rank {rank}.')


def audit_table_numerics(rows, warnings):
    if len(rows) < 3:
        return
    header = rows[0]
    groups = [[]]
    for row in rows[1:]:
        if row:
            groups[-1].append(row)
        else:
            groups.append([])
    ambiguous = [any(len(row) != len(header) or any(re.search(r'\\multi(?:row|column)\b', c) for c in row)
                     for row in [header, *group]) for group in groups]
    for index, label in enumerate(header):
        if re.search(r'\b(?:params?|parameters?)\b|参数', label, re.I):
            continue
        column = f'Table column {index + 1} ({label})'
        up = bool(re.search(r'↑|\\uparrow\b', label))
        down = bool(re.search(r'↓|\\downarrow\b', label))
        places = []
        for group, unclear in zip(groups, ambiguous):
            values = []
            incomplete = False
            for row in group:
                if len(row) != len(header):
                    continue
                cell = row[index]
                number = _numeric_cell(cell)
                if number is not None:
                    values.append((number, cell))
                    places.append(-number.as_tuple().exponent)
                elif re.search(r'\d', cell):
                    incomplete = True
            if unclear or up == down:
                continue
            if incomplete:
                warnings.append(f'{column}: ranking skipped for a group with unparseable numeric cells.')
            else:
                _audit_column_ranks(values, column, up, warnings)
        if len(set(places)) > 1 and places.count(0) * 2 <= len(places):
            warnings.append(f'{column} has inconsistent decimal precision.')


def audit_tables_and_numerics(text, warnings):
    resized = vertical = 0
    for width, height, start, end in _resizeboxes(text):
        content = text[start:end]
        if not re.search(r'\\begin\s*\{(?:table\*?|tabular(?:x|\*)?)\}', content):
            continue
        resized += 1
        wide = False
        for table in TABULAR.finditer(content):
            spec, rows = _tabular_data(table)
            wide |= (any(len(row) > 5 for row in rows) or
                     len(re.findall(r'[lcrpmbXS]', _top_level(spec))) > 5)
        hint = (r' Use native \footnotesize with tabular*.' if height == '!' and
                (width == r'\textwidth' or (wide and width == r'\columnwidth')) else '')
        warnings.append(r'Table uses \resizebox.' + hint)
    for table in TABULAR.finditer(text):
        spec, rows = _tabular_data(table)
        vertical += spec.count('|')
        audit_table_numerics(rows, warnings)
    if vertical:
        warnings.append(f'Found {vertical} vertical table rule(s). Use booktabs without vertical rules.')
    return dict(table_resizebox_count=resized, table_vertical_rule_count=vertical)


def audit_pdf(path, warnings):
    stats = dict(cm_fonts_found=[], floats_after_references=0)
    if path is None:
        return stats
    for tool in ('pdffonts', 'pdftotext'):
        executable = shutil.which(tool)
        if not executable:
            check = 'font' if tool == 'pdffonts' else 'float caption'
            warnings.append(f'PDF {check} audit skipped: {tool} not found.')
            continue
        args = [executable, str(Path(path).resolve())]
        if tool == 'pdftotext':
            args.append('-')
        try:
            output = subprocess.run(args, capture_output=True, text=True, encoding='utf-8',
                                    errors='replace', check=True, timeout=60).stdout
        except (OSError, subprocess.SubprocessError) as exc:
            warnings.append(f'PDF audit failed with {tool}: {exc}')
            continue
        if tool == 'pdffonts':
            fonts = {line.split()[0].split('+')[-1] for line in output.splitlines() if line.strip()}
            stats['cm_fonts_found'] = sorted(f for f in fonts if re.match(r'^CM(?:R|MI|SY|EX|BX|TI|SS|TT)', f))
            if stats['cm_fonts_found']:
                warnings.append('Computer Modern fonts in PDF: ' + ', '.join(stats['cm_fonts_found']))
        else:
            started = False
            for page in output.split('\f'):
                if re.search(r'^[ \t]*(?:r[ \t]*eferences|参考文献)[ \t]*$', page, re.I | re.M):
                    started = True
                if started:
                    stats['floats_after_references'] += len(re.findall(
                        r'^[ \t]*(?:Figure[ \t]+\d+:|Table[ \t]+(?:\d+|[IVXLCDM]+)\b|'
                        r'Fig\.[ \t]*(?:\d+|[IVXLCDM]+)\b)', page, re.I | re.M))
            if stats['floats_after_references']:
                warnings.append('PDF contains float captions on or after the References page.')
    return stats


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


def _markdown_table_rows(text):
    """Mark the first data row of each table so repeated headers count separately."""
    previous, header = [], []
    first = False
    for line in text.splitlines():
        if '|' not in line:
            previous, header = [], []
            continue
        cells = [cell.strip() for cell in re.split(r'(?<!\\)\|', line.strip().strip('|'))]
        if len(cells) >= 2 and all(re.fullmatch(r':?-+:?', cell) for cell in cells):
            header = previous if len(previous) == len(cells) else []
            first = True
        elif header and len(cells) == len(header):
            yield header, cells, first
            first = False
        previous = cells


def markdown_rows(text):
    """Yield header and data cells for pipe tables with a Markdown delimiter row."""
    for header, cells, _ in _markdown_table_rows(text):
        yield header, cells


REPORT_PLACEHOLDER = re.compile(
    r'〈[^〉\n]{1,80}〉|\b(?:TODO|TBD|FIXME|XXX)\b|'
    r'[\[【<＜（(][ \t]*(?:待|占位|填写|填入|fill(?:in)?\b|insert\b|placeholder\b)[^\]】>＞）)\n]*[\]】>＞）)]',
    re.ASCII | re.I)
MARKDOWN_DECORATION = re.compile(r'^[ \t]*(?:#{1,6}[ \t]+.*|[-*_]{3,})[ \t]*$', re.M)
MARKDOWN_IMAGE = re.compile(r'!\[[^\]\n]*\]\((?:\\.|[^()\\\n]|\([^()\n]*\))*\)')
BARE_CITATION_TOKEN = re.compile(r'\[\s*(?:@?[\w:.-]+|\d+(?:\s*[-–,，]\s*\d+)*)\s*\]')


def _zh_has_substantive_prose(body):
    cleaned = MARKDOWN_DECORATION.sub('', body)
    cleaned = MARKDOWN_IMAGE.sub('', cleaned)
    cleaned = MARKDOWN_REF_DEF.sub('', cleaned)
    cleaned = MARKDOWN_LINK.sub(r'\1', cleaned)
    cleaned = BARE_CITATION_TOKEN.sub('', cleaned)
    return bool(re.search(r'[\u3400-\u9fffA-Za-z]', cleaned))


def audit_zh_translation(path, main_text, scope, word_count, errors, warnings):
    try:
        raw = Path(path).read_text(encoding='utf-8-sig')
    except (OSError, UnicodeError) as exc:
        errors.append(f'Cannot read Chinese translation {path}: {exc}')
        return None
    if not raw.strip():
        errors.append('Chinese translation is empty')
        return 0
    placeholder = REPORT_PLACEHOLDER.search(raw)
    if placeholder:
        errors.append(f'Chinese translation contains unfilled template placeholder: {placeholder[0]!r}')

    text = _main_text(raw, tex=False)
    question_errors = []
    audit_questions(text, question_errors, tex=False)
    errors.extend(f'Chinese translation {message}' for message in question_errors)
    visible = URL.sub(' ', DISPLAY_BLOCK.sub(' ', text))
    parts = partition_section_bodies(visible)
    for name, bodies in parts.items():
        if not any(_zh_has_substantive_prose(body) for body in bodies):
            errors.append(f'Chinese translation missing required section: {name}')
    if parts['conclusion'] and not concrete_limitation(final_sentence(parts['conclusion'][-1])):
        errors.append('Chinese translation conclusion final sentence must explicitly state a concrete limitation')

    count = len(re.findall(r'[\u3400-\u4dbf\u4e00-\u9fff]', visible))
    required = (word_count * 7 + 9) // 10
    if scope == 'paper' and word_count >= 100 and count < required:
        errors.append(f'Chinese translation appears truncated or summarized ({count} CJK chars < '
                      f'{required} expected for {word_count}-word English paper)')
    en_equations, zh_equations = _display_count(main_text), _display_count(text)
    if en_equations >= 3 and 2 * zh_equations < en_equations:
        warnings.append(f'Chinese translation has fewer than half the display equations '
                        f'(English: {en_equations}, Chinese: {zh_equations})')
    en_tables = len(re.findall(r'\\begin\s*\{(?:table\*?|longtable)\}', main_text))
    zh_tables = sum(first for _, _, first in _markdown_table_rows(visible))
    if zh_tables < en_tables:
        warnings.append(f'Chinese translation has fewer Markdown table blocks than English tables '
                        f'(English: {en_tables}, Chinese: {zh_tables})')
    return count


def _substantive_cell(cell):
    cleaned = re.sub(r'<!--.*?-->', '', cell, flags=re.S).strip()
    if not cleaned or re.fullmatch(r'[-—–]+|n/?a|§\s*\d+(?:\.\d+)?|(?:\[E\d+\]\s*){2,}', cleaned, re.I):
        return False
    return bool(re.search(r'[^\W_]', cleaned)) and not REPORT_PLACEHOLDER.search(cleaned)


BLOCK_TAG = re.compile(r'^[ \t]*(?:#{1,6}[ \t]+)?(?:[-+*][ \t]+)?(?:\*\*|__)?'
                       r'(?:\[(E[123]|Ours|本文初稿)\]|(本文初稿))(?:\*\*|__)?[ \t]*[:：]?', re.I | re.M)


def _comparison_blocks(report, errors):
    report = CODE.sub('', report)
    headings = list(re.finditer(r'^[ \t]*(#{1,6})[ \t]+(.+)$', report, re.M))
    for name, pattern in SECTIONS.items():
        if name == 'abstract':
            pattern += '|题摘'
        filled = set()
        for i, heading in enumerate(headings):
            if BLOCK_TAG.match(heading[0]) or not re.search(rf'(?<![a-z])(?:{pattern})(?![a-z])', heading[2], re.I):
                continue
            stop = next((h.start() for h in headings[i+1:]
                         if len(h[1]) <= len(heading[1]) and not BLOCK_TAG.match(h[0])), len(report))
            section = report[heading.end():stop]
            for tag in BLOCK_TAG.finditer(section):
                following = section[tag.end():]
                if tag[0].lstrip().startswith('#'):
                    # Skip the remainder of the Markdown heading line (e.g. '### [Ours] 本文初稿该板块').
                    nl = following.find('\n')
                    following = following[nl + 1:] if nl >= 0 else ''
                boundary = re.search(r'^[ \t]*(?:#{1,6}\s|\|)', following, re.M)
                sibling = BLOCK_TAG.search(following)
                end = min([m.start() for m in (boundary, sibling) if m] + [len(following)])
                body = following[:end].strip(' \t\n*_:：')
                if (_substantive_cell(body) and not PLACEHOLDER.search(body)
                        and len(PROSE_WORD.findall(body)) >= 2):
                    label = (tag[1] or tag[2]).upper()
                    filled.add('Ours' if label in ('OURS', '本文初稿') else label)
        for label in ('E1', 'E2', 'E3', 'Ours'):
            if label not in filled:
                errors.append(f'Section comparison missing substantive [{label}] block in {name}')


def audit_imitation_report(path, errors, warnings, require_blocks=False):
    try:
        report = Path(path).read_text(encoding='utf-8-sig').strip()
    except (OSError, UnicodeError) as exc:
        errors.append(f'Cannot read imitation report {path}: {exc}')
        return
    if not report:
        errors.append('Imitation report is empty')
        return
    placeholder = REPORT_PLACEHOLDER.search(report)
    if placeholder:
        errors.append(f'Imitation report contains unfilled template placeholder: {placeholder.group()!r}')
    for tag in ('E1', 'E2', 'E3'):
        if not re.search(rf'(?<![a-z0-9]){tag}(?![a-z0-9])', report, re.I):
            errors.append(f'Imitation report missing exemplar {tag}')
    headings_with_spans = list(re.finditer(r'^[ \t]*#{1,6}[ \t]+(.+)$', report, re.M))
    titles = [m[1].strip() for m in headings_with_spans]
    if require_blocks or re.search(r'并排|逐板块|section comparison', titles[0] if titles else report.splitlines()[0], re.I):
        _comparison_blocks(report, errors)
    labels = list(titles)
    mapping = missing_words = False
    for header, cells in markdown_rows(report):
        labels.append(cells[0])
        has_pid = False
        all_filled = True
        for column, cell in zip(header, cells):
            if (re.search(r'(?<![a-z0-9])P[_ -]?\d+(?![a-z0-9])|第\s*\d+\s*段', cell, re.I)
                    or (re.search(r'段号|段落|paragraph', column, re.I) and cell.isdigit())):
                has_pid = True
            elif not _substantive_cell(cell):
                all_filled = False
            if (re.search(r'词数|英文词|字数|words?\b|word_count', column, re.I)
                    and re.search(r'未提供|未载', cell)
                    and not re.search(r'初稿|本文|本稿|\bdraft\b', column + ' ' + cells[0], re.I)):
                missing_words = True
        if has_pid and all_filled and len(cells) >= 2:
            mapping = True
    for name, pattern in SECTIONS.items():
        if name == 'abstract':
            pattern += '|题摘'
        if not any(re.search(rf'(?<![a-z])(?:{pattern})(?![a-z])', label, re.I) for label in labels):
            errors.append(f'Imitation report missing section: {name}')
    if not mapping:
        errors.append('Imitation report missing filled Markdown paragraph mapping table with paragraph IDs')
    if not any(re.search(r'总表|篇幅|体量|词数|密度|全篇对标|length|word count|density', t, re.I) for t in titles):
        errors.append('Imitation report missing length/density comparison section')
    orig_idx = next((i for i, t in enumerate(titles)
                     if re.search(r'原创|零抄袭|独立性|originality|plagiarism', t, re.I)), None)
    if orig_idx is None:
        errors.append('Imitation report missing originality/zero-plagiarism review section')
    else:
        orig_start = headings_with_spans[orig_idx].end()
        orig_end = headings_with_spans[orig_idx + 1].start() if orig_idx + 1 < len(headings_with_spans) else len(report)
        orig_body = re.sub(r'<!--.*?-->', '', report[orig_start:orig_end], flags=re.S).strip()
        orig_rows = list(markdown_rows(orig_body))
        if orig_rows:
            if any(not _substantive_cell(cell) for _, row_cells in orig_rows for cell in row_cells):
                errors.append('Imitation report originality/zero-plagiarism table contains unfilled cells')
        elif not re.search(r'[^\W_]', orig_body):
            errors.append('Imitation report originality/zero-plagiarism review section has no substantive content')
    if missing_words:
        warnings.append('Imitation report: exemplar word counts unavailable (未提供/未载)')


def _english_words(text):
    return re.findall(r'[a-z]+', unicodedata.normalize('NFKC', text).lower())


def _longest_overlap(draft, sample):
    """Return (length, draft_start_offset) for the longest shared word run."""
    index = {}
    for i in range(len(draft) - 9):
        index.setdefault(tuple(draft[i:i+10]), []).append(i)
    best_len, best_pos = 0, -1
    for j in range(len(sample) - 9):
        if len(sample) - j <= best_len:
            break
        for i in index.get(tuple(sample[j:j+10]), ()):
            if len(draft) - i <= best_len:
                break
            if i and j and draft[i-1] == sample[j-1]:
                continue
            length = 10
            while (i+length < len(draft) and j+length < len(sample)
                   and draft[i+length] == sample[j+length]):
                length += 1
            if length > best_len:
                best_len, best_pos = length, i
    if best_len:
        return best_len, best_pos
    # Preserve the exact metric even for sub-threshold matches.
    for size in range(min(9, len(draft), len(sample)), 0, -1):
        windows = {}
        for i in range(len(draft)-size+1):
            windows.setdefault(tuple(draft[i:i+size]), i)
        for j in range(len(sample)-size+1):
            key = tuple(sample[j:j+size])
            if key in windows:
                return size, windows[key]
    return 0, -1


def audit_exemplar_overlap(text, path, errors, scope='paper'):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as exc:
        errors.append(f'Cannot read exemplar sections {path}: {exc}')
        return 0
    samples = data.get('exemplars') if isinstance(data, dict) else None
    if not isinstance(samples, list) or not samples:
        errors.append('Exemplar sections must contain a nonempty exemplars array')
        return 0
    if scope == 'paper' and len(samples) < 3:
        errors.append(f'Exemplar sections requires 3 distinct exemplars; found {len(samples)}')
    running = INLINE.sub(' ', DISPLAY_BLOCK.sub(' ', NON_PROSE_ENV.sub(' ', text)))
    running = re.sub(r'^[ \t]*#{1,6}[ \t]+.*$', ' ', running, flags=re.M)
    draft = _english_words(prose(remove_arguments(running, r'title|author|date|affiliation')))
    longest = 0
    seen_ids, seen_digests = set(), set()
    for i, sample in enumerate(samples, 1):
        sections = sample.get('sections') if isinstance(sample, dict) else None
        if not isinstance(sections, dict):
            errors.append(f'Invalid exemplar sections for E{i}')
            continue
        name = str(sample.get('id') or f'E{i}').strip()
        if scope == 'paper' and name.casefold() in seen_ids:
            errors.append(f'Duplicate exemplar id in exemplar_sections.json: {name}')
        seen_ids.add(name.casefold())
        paragraphs = []
        for key in ('abstract', 'introduction', 'related_work', 'method', 'experiments', 'conclusion'):
            body = sections.get(key, [])
            if not isinstance(body, list) or not all(isinstance(p, str) for p in body):
                errors.append(f'Invalid exemplar paragraphs for {name} in {key}')
                continue
            paragraphs.extend(body)
        joined_text = _trim_back_matter('\n'.join(paragraphs))
        words = _english_words(joined_text)
        if not any(p.strip() for p in paragraphs):
            errors.append(f'No exemplar text available for overlap audit: {name}')
            continue
        digest = tuple(PROSE_WORD.findall(unicodedata.normalize('NFKC', joined_text).lower())[:40])
        if scope == 'paper' and digest and digest in seen_digests:
            errors.append(f'Duplicate exemplar content in exemplar_sections.json: {name}')
        seen_digests.add(digest)
        match_len, draft_pos = _longest_overlap(draft, words)
        longest = max(longest, match_len)
        if match_len >= 10:
            errors.append(f'Exemplar overlap with {name}: {match_len} consecutive words '
                          f'(limit < 10) starting at draft word #{draft_pos + 1}')
    return longest


def validate(path: Path, scope: str = 'paper', bib: Path | None = None,
             venue: str = 'auto', blueprint: Path | None = None,
             imitation_report: Path | None = None,
             exemplar_sections: Path | None = None, min_citations: int = DEFAULT_MIN_CITATIONS,
             zh_translation: Path | None = None) -> tuple[list[str], list[str]]:
    errors, warnings, _ = _validate(path, scope, bib, venue, blueprint, imitation_report, exemplar_sections,
                                    min_citations, zh_translation)
    return errors, warnings


def _validate(path, scope, bib, venue, blueprint, imitation_report, exemplar_sections=None,
              min_citations=DEFAULT_MIN_CITATIONS, zh_translation=None, method_name=None, pdf=None):
    if not isinstance(min_citations, int) or isinstance(min_citations, bool) or min_citations < 0:
        raise ValueError('--min-citations must be a non-negative integer')
    raw = path.read_text(encoding='utf-8')
    tex = path.suffix.lower() == '.tex'
    if tex:
        raw = _expand_tex_inputs(raw, path.parent, {path.resolve()})
    text = _mask_iffalse(strip_comments(raw)) if tex else raw
    errors, warnings = [], []
    if venue == 'auto' and re.search(r'\\documentclass(?:\[[^\]]*\])?\{IEEEtran\}', text, re.I):
        venue = 'ieee'
    budget = venue_word_budget(venue)
    total = count_prose_words(text, tex=tex)
    counts = {}
    main_text = _main_text(raw, tex)
    typography = audit_typography_and_code_leak(main_text, errors, warnings)
    tables = audit_tables_and_numerics(main_text, warnings)
    microheadings = audit_noindent_textbf(main_text, scope, warnings)
    pdf_stats = audit_pdf(pdf, warnings)
    mentions = 0
    if scope == 'paper':
        visible_parts = partition_section_bodies(main_text)
        mentions = audit_related_work('\n'.join(visible_parts['related work']), method_name, warnings)
        audit_abstract('\n'.join(visible_parts['abstract']), warnings)
    citations = audit_citations(main_text, tex, scope, total, bib, min_citations, errors, warnings)
    zh_chars = None
    if zh_translation is not None:
        zh_chars = audit_zh_translation(zh_translation, main_text, scope, total, errors, warnings)
    questions = audit_questions(main_text, errors, tex=tex)
    displays = audit_equations(main_text, scope, errors) if tex else 0
    inline = audit_inline_math(main_text if tex else '', scope, total, errors, warnings)
    overlap = audit_exemplar_overlap(main_text, exemplar_sections, errors, scope=scope) if exemplar_sections is not None else None
    if imitation_report is not None:
        audit_imitation_report(imitation_report, errors, warnings, exemplar_sections is not None)
    if scope == 'paper' and total < budget['min_warning']:
        warnings.append(f'{venue.upper()}: short paper ({total} words < {budget["min_warning"]}). '
                        f'Recommended full-length range: {budget["recommended_min"]}-{budget["recommended_max"]} words.')
    all_patterns = dict(SECTIONS, limitations=r'limitations|局限性')
    partitioned = partition_section_bodies(text, all_patterns)
    for name in SECTIONS:
        bodies = partitioned[name]
        key = {'related work': 'related_work', 'methodology': 'method'}.get(name, name)
        if bodies or scope == 'paper':
            counts[key] = sum(count_prose_words(body, tex=tex) for body in bodies)
        if scope == 'paper':
            if not bodies:
                errors.append(f'missing required section: {name}')
            elif name == 'introduction':
                audit_introduction('\n'.join(visible_parts[name]), warnings)
            elif name == 'methodology':
                audit_method(bodies[0], warnings)
            elif name == 'experiments':
                audit_experiments(bodies[0], warnings)
            elif name == 'conclusion' and not concrete_limitation(final_sentence(bodies[-1])):
                errors.append(LIMIT_ERROR)
    if partitioned['limitations']:
        counts['limitations'] = sum(count_prose_words(body, tex=tex) for body in partitioned['limitations'])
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
        for key, is_ref in _markdown_keys(text):
            (refs if is_ref else cited).add(key)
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
    if venue in ('acl', 'emnlp'):
        visible = re.sub(r'\\begin\s*\{(comment|verbatim|lstlisting|minted)\}.*?\\end\s*\{\1\}',
                         lambda m: re.sub(r'[^\n]', ' ', m[0]), text, flags=re.S)
        for table in re.finditer(r'\\begin\s*\{(table\*?)\}(.*?)\\end\s*\{\1\}', visible, re.S):
            caption = re.search(r'\\caption\b', table[2])
            tabular = re.search(r'\\begin\s*\{(?:tabular(?:x|\*)?|tblr|longtable)\b', table[2])
            if caption and tabular and caption.start() < tabular.start():
                warnings.append(f'ACL/EMNLP: table caption above tabular at line {line_no(text, table.start())}. '
                                'Place the caption below the table.')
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
        plan = json.loads(blueprint.read_text(encoding='utf-8'))
        planned, core = blueprint_keys(plan)
        visible = _normalize_name(_visible_source(unwrap_href(main_text)))
        registry = plan.get('module_registry')
        for module in registry if isinstance(registry, list) else []:
            aliases = module.get('forbidden_aliases') if isinstance(module, dict) else None
            if isinstance(aliases, list):
                for alias in aliases:
                    if isinstance(alias, str) and alias.strip() and re.search(_whole_word(alias.strip()), visible, re.I):
                        errors.append(f'Forbidden module alias: {alias}. Use {module.get("acronym", "the registered name")}.')
        for key in sorted(planned - set(labels)):
            errors.append(f'missing blueprint figure/table label: {key}')
        for key in sorted(core - cited):
            errors.append(f'missing blueprint core citation: {key}')
    return errors, warnings, dict(word_count=total, section_word_counts=counts, venue_word_budget=budget,
                                  imitation_report_checked=imitation_report is not None,
                                  question_mark_count=questions, display_equation_violations=displays,
                                  zh_translation_checked=zh_translation is not None, zh_char_count=zh_chars,
                                  related_work_self_mentions=mentions, noindent_textbf_count=microheadings,
                                  max_exemplar_overlap_words=overlap, **citations, **inline,
                                  **typography, **tables, **pdf_stats)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('draft', type=Path)
    ap.add_argument('--scope', choices=('paper', 'section'), default='paper')
    ap.add_argument('--bib', type=Path)
    ap.add_argument('--venue', choices=VENUES, default='auto')
    ap.add_argument('--blueprint', type=Path)
    ap.add_argument('--imitation-report', '--comparison-report', dest='imitation_report', type=Path)
    ap.add_argument('--exemplar-sections', type=Path)
    ap.add_argument('--min-citations', type=int, default=DEFAULT_MIN_CITATIONS,
                    help='minimum unique cited references (default: 30, 0 disables the depth gate)')
    ap.add_argument('--zh-translation', type=Path, help='Chinese Markdown translation to audit')
    ap.add_argument('--method-name', help='method name to flag in Related Work')
    ap.add_argument('--pdf', type=Path, help='final PDF for optional font and float checks')
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()
    for p in (args.draft, args.bib, args.blueprint, args.pdf):
        if p is not None and not p.is_file():
            ap.error(f'file not found: {p}')
    try:
        errors, warnings, stats = _validate(args.draft, args.scope, args.bib, args.venue,
                                            args.blueprint, args.imitation_report, args.exemplar_sections,
                                            args.min_citations, args.zh_translation, args.method_name, args.pdf)
    except (OSError, ValueError) as exc:
        ap.error(str(exc))
    if args.json:
        print(json.dumps(dict(schema_version='3.4', draft=str(args.draft), scope=args.scope, venue=args.venue,
                              errors=errors, warnings=warnings, error_count=len(errors),
                              warning_count=len(warnings), **stats), ensure_ascii=False))
    else:
        print(f'Read-only paper structure report: {args.draft}')
        for level, items in (('error', errors), ('warning', warnings)):
            for item in items:
                print(f'{level}: {item}')
        print(f'Summary: {len(errors)} error(s), {len(warnings)} warning(s). Word count: {stats["word_count"]}')
        print('Scientific validity and rendered layout need separate inspection.')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
