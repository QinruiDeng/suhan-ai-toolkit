#!/usr/bin/env python3
"""Convert a Chinese Markdown manuscript to a two-column XeLaTeX project."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys


INLINE_MATH = r'(?<!\\)\$(?:\\.|[^$\\])+\$|\\\(.*?\\\)'
FIGURE = re.compile(r'^(?:图|Fig(?:ure)?\.?)\s*(\d+)', re.I)
TABLE = re.compile(r'^(?:表|Table)\s*(?:\d+|[IVXLCDM]+)(?![A-Za-z0-9])', re.I)
CAPTION = re.compile(r'^(?:图|Fig(?:ure)?\.?|表|Table)\s*(?:\d+|[IVXLCDM]+)[.、:：\s]*', re.I)


def _cells(line):
    # Only unescaped pipes outside math are column separators.
    cells = ['']
    line = re.sub(r'^\||(?<!\\)\|$', '', line.strip())
    for token in re.finditer(INLINE_MATH + r'|\\\||[^$|\\]+|.', line):
        if token[0] == '|':
            cells.append('')
        else:
            cells[-1] += '|' if token[0] == r'\|' else token[0]
    return [cell.strip() for cell in cells]


def parse_blocks(markdown):
    """Shared Markdown block reader for XeLaTeX and Word."""
    markdown = re.sub(r'\A---[ \t]*\n.*?\n(?:---|\.\.\.)[ \t]*\n', '', markdown.lstrip('\ufeff'), flags=re.S)
    lines = [line.strip() for line in re.sub(r'<!--.*?-->', '', markdown, flags=re.S).splitlines()]
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if not line or line == '---':
            continue
        heading = re.match(r'^(#{1,6})\s+(.+)', line)
        caption = (heading[2] if heading else line.lstrip('> ')).replace('**', '')
        # Ordinary paragraphs can start with a reference such as "图 2 展示…".
        marked = heading or line.startswith(('>', '**'))
        image = re.fullmatch(r'!\[([^]]*)\]\((.+)\)', line)
        if line.startswith(('$$', r'\[')):
            end = '$$' if line.startswith('$$') else r'\]'
            expr = line[2:]
            while not expr.endswith(end) and i < len(lines):
                expr += '\n' + lines[i]
                i += 1
            if not expr.endswith(end):
                raise ValueError('Unclosed display math delimiter')
            yield 'math', expr[:-2].strip()
        elif image:
            yield 'figure', (image[1], image[2])
        elif FIGURE.match(caption) and (marked or re.match(r'\s*[.:：、]', FIGURE.sub('', caption))):
            yield 'figure', (caption, '')
        elif TABLE.match(caption) and (marked or re.match(r'\s*[.:：、]', TABLE.sub('', caption))):
            yield 'table_caption', caption
        elif heading:
            yield 'h' + str(len(heading[1])), heading[2]
        elif '|' in line and i < len(lines) and '|' in lines[i] and all(
                re.fullmatch(r':?-+:?', c) for c in _cells(lines[i])):
            rows = [_cells(line)]
            i += 1
            while i < len(lines) and '|' in lines[i] and not lines[i].startswith(('$$', '#', '>')):
                row = _cells(lines[i])
                if len(row) != len(rows[0]):
                    raise ValueError(f'Inconsistent table width on line {i + 1}')
                rows.append(row)
                i += 1
            yield 'table', rows
        elif re.match(r'[-*+]\s+', line):
            yield 'item', line[1:].strip()
        else:
            yield 'p', line.lstrip('> ')


def find_figure(files, caption, target=''):
    if target:
        for path in files:
            if path.stem.casefold() == Path(target).stem.casefold():
                return path
    number = FIGURE.match(caption) or FIGURE.match(Path(target).stem)
    if not number:
        return None
    pattern = re.compile(r'(?:^|[._ -])(?:fig(?:ure)?|图)[._ -]*0*' + str(int(number[1])) + r'(?!\d)', re.I)
    return next((path for path in files if pattern.search(path.stem) or
                 re.match(r'^0*' + str(int(number[1])) + r'(?!\d)', path.stem)), None)


def figure_files(directory, extensions):
    if directory is None:
        return []
    if not directory.is_dir():
        raise ValueError(f'Figure directory not found: {directory}')
    return sorted(p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in extensions)


CITE_KEY = r'@?[A-Za-z][A-Za-z0-9_:-]*'
TEX_TOKENS = re.compile(
    rf'(?P<math>{INLINE_MATH})'
    rf'|(?P<cite>\[{CITE_KEY}(?:\s*[,;]\s*{CITE_KEY})*\])(?!\()'
    r'|(?P<bold>\*\*.+?\*\*)|(?P<underline><u>.*?</u>)|(?P<code>\x60[^\x60]+\x60)'
    r'|(?P<escape>\\[%_&#{}$])|(?P<special>[%_&#{}$~^\\↑↓±])')
SPECIAL = {'~': r'\textasciitilde{}', '^': r'\textasciicircum{}', '\\': r'\textbackslash{}',
           '↑': r'$\uparrow$', '↓': r'$\downarrow$', '±': r'$\pm$'}


def md_to_tex(text):
    """Protect math and citation keys before escaping ordinary text."""
    def render(match):
        value = match[0]
        if match.lastgroup == 'cite':
            keys = re.split(r'\s*[,;]\s*', value[1:-1])
            return r'~\cite{' + ','.join(k.lstrip('@') for k in keys) + '}'
        if match.lastgroup == 'bold':
            return r'\textbf{' + md_to_tex(value[2:-2]) + '}'
        if match.lastgroup == 'underline':
            return r'\underline{' + md_to_tex(value[3:-4]) + '}'
        if match.lastgroup == 'code':
            return r'\textit{' + md_to_tex(value[1:-1]) + '}'
        if match.lastgroup == 'special':
            return SPECIAL.get(value, '\\' + value)
        return value
    return TEX_TOKENS.sub(render, text)


PREAMBLE = r"""
\usepackage{amsmath,amssymb,graphicx,booktabs,fontspec,xeCJK}
\IfFontExistsTF{Times New Roman}{\setmainfont{Times New Roman}}{
  \IfFontExistsTF{TeX Gyre Termes}{\setmainfont{TeX Gyre Termes}}{}}
\IfFontExistsTF{Songti SC}{
  \setCJKmainfont[BoldFont=Heiti SC]{Songti SC}
  \setCJKsansfont{Heiti SC}
}{
  \IfFontExistsTF{Noto Serif CJK SC}{
    \setCJKmainfont{Noto Serif CJK SC}
    \setCJKsansfont{Noto Sans CJK SC}
  }{
    \setCJKmainfont[BoldFont=FandolHei-Regular.otf]{FandolSong-Regular.otf}
    \setCJKsansfont{FandolHei-Regular.otf}
  }
}
\setcounter{bottomnumber}{0}
\setcounter{dbltopnumber}{2}
\makeatletter
\providecommand{\captionof}[1]{\def\@captype{#1}\caption}
\makeatother
\renewcommand{\figurename}{图}
\renewcommand{\tablename}{表}
\renewcommand{\abstractname}{摘要}
\renewcommand{\refname}{参考文献}
"""


def _atomic(kind, content, caption, *, table_caption_below=False):
    title = md_to_tex(CAPTION.sub('', caption).strip())
    label = rf'\captionof{{{kind}}}{{{title}}}'
    parts = [label, content] if kind == 'table' and not table_caption_below else [content, label]
    return '\n'.join([r'\par\medskip\noindent\begin{minipage}{\columnwidth}', r'\centering',
                      *parts, r'\end{minipage}\par\medskip'])


def _table(rows):
    columns = 'l' + 'c' * (len(rows[0]) - 1)
    result = [r'\footnotesize\setlength{\tabcolsep}{3pt}',
              r'\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}' + columns + '@{}}', r'\toprule']
    for index, row in enumerate(rows):
        result.append(' & '.join(map(md_to_tex, row)) + r' \\')
        if index == 0:
            result.append(r'\midrule')
    return '\n'.join(result + [r'\bottomrule', r'\end{tabular*}'])


def render_body(blocks, files, warnings, *, venue='ieee'):
    output = []
    abstract = listing = False
    caption = ''
    for kind, data in blocks:
        if listing and kind != 'item':
            output.append(r'\end{itemize}')
            listing = False
        if caption and kind != 'table':
            output.append(md_to_tex(caption))
            caption = ''
        if kind.startswith('h'):
            if abstract:
                output.append(r'\end{abstract}')
                abstract = False
            title = re.sub(r'^\d+(?:\.\d+)*[.、]?\s+', '', data)
            if re.fullmatch(r'摘要|abstract', title, re.I):
                output.append(r'\begin{abstract}')
                abstract = True
            else:
                command = {'h1': 'section', 'h2': 'section', 'h3': 'subsection'}.get(kind, 'subsubsection')
                output.append('\\' + command + '{' + md_to_tex(title) + '}')
        elif kind == 'math':
            output.append('\\begin{equation}\n' + data + '\n\\end{equation}')
        elif kind == 'table_caption':
            caption = data
        elif kind == 'table':
            output.append(_atomic('table', _table(data), caption, table_caption_below=venue in ('acl', 'emnlp')))
            caption = ''
        elif kind == 'figure':
            label, target = data
            path = find_figure(files, label, target)
            graphic = ''
            if path:
                graphic = r'\includegraphics[width=\linewidth]{figures/' + path.name + '}'
            else:
                warnings.append('No matching PDF for ' + (target or label))
            output.append(_atomic('figure', graphic, label))
        elif kind == 'item':
            if not listing:
                output.append(r'\begin{itemize}')
                listing = True
            output.append(r'\item ' + md_to_tex(data))
        else:
            output.append(md_to_tex(data))
    if caption:
        output.append(md_to_tex(caption))
    if listing:
        output.append(r'\end{itemize}')
    if abstract:
        output.append(r'\end{abstract}')
    return '\n\n'.join(output)


def _copy(source, dest):
    if source.resolve() != dest.resolve():
        shutil.copy2(source, dest)


def compile_project(directory, has_bib):
    tex = ['xelatex', '-interaction=nonstopmode', '-halt-on-error', 'main.tex']
    for command in (tex, ['bibtex', 'main'], tex, tex):
        result = subprocess.run(command, cwd=directory, capture_output=True, text=True, errors='replace')
        if result.returncode:
            # BibTeX has no work in a manuscript without a bibliography.
            if command[0] == 'bibtex' and not has_bib and 'no \\bibdata command' in result.stdout:
                continue
            raise ValueError(f'{command[0]} failed:\n' + (result.stdout + result.stderr)[-1500:])
    if not (directory / 'main.pdf').is_file():
        raise ValueError('XeLaTeX did not produce main.pdf')


def build(args):
    out, en = args.out_dir, args.en_dir
    main = out / 'main.tex'
    if en and out.resolve() == en.resolve():
        raise ValueError('--out-dir must differ from --en-dir to protect the English manuscript.')
    sources = [('--zh-md', args.zh_md)]
    if en:
        sources.append(('--en-dir/main.tex', en / 'main.tex'))
    for option, source in sources:
        if main.resolve() == source.resolve() or (main.exists() and source.exists() and main.samefile(source)):
            raise ValueError(f'--out-dir/main.tex would overwrite {option}: {source}')
    blocks = list(parse_blocks(args.zh_md.read_text(encoding='utf-8')))
    title = blocks.pop(0)[1] if blocks and blocks[0][0] == 'h1' else args.zh_md.stem
    title = args.title or title
    warnings = []
    if en and not en.is_dir():
        raise ValueError(f'English project directory not found: {en}')
    bib, figures = args.bib, args.figures_dir
    if en:
        if not bib:
            candidates = sorted(en.glob('*.bib'))
            if (en / 'main.bib').is_file():
                bib = en / 'main.bib'
            elif len(candidates) == 1:
                bib = candidates[0]
        if not figures and (en / 'figures').is_dir():
            figures = en / 'figures'
    files = figure_files(figures, {'.pdf'})
    out.mkdir(parents=True, exist_ok=True)
    if files:
        (out / 'figures').mkdir(exist_ok=True)
        for path in files:
            _copy(path, out / 'figures' / path.name)
    if bib:
        _copy(bib, out / 'main.bib')
    venue = 'acl' if args.venue == 'emnlp' else args.venue
    cls = r'\documentclass[10pt,twocolumn]{article}'
    style = 'plain'
    if venue == 'ieee':
        cls = r'\documentclass[journal,twocolumn]{IEEEtran}'
        style = 'IEEEtran'
    elif venue in ('cvpr', 'acl'):
        if venue == 'acl':
            cls = r'\documentclass[11pt,twocolumn]{article}'
        cls += ('\n' + rf'\IfFileExists{{{venue}.sty}}{{\usepackage{{{venue}}}}}'
                + rf'{{\typeout{{Missing {venue}.sty, using article}}}}')
        style = 'ieeenat_fullname' if venue == 'cvpr' else 'acl_natbib'
    if en:
        for name in ('IEEEtran.cls' if venue == 'ieee' else venue + '.sty', style + '.bst'):
            if (en / name).is_file():
                _copy(en / name, out / name)
    body = render_body(blocks, files, warnings, venue=args.venue)
    tex = [cls, PREAMBLE, r'\title{' + md_to_tex(title) + '}', r'\author{}\date{}',
           r'\begin{document}', r'\maketitle', body]
    if bib:
        if venue in ('cvpr', 'acl') and not (out / (style + '.bst')).is_file():
            if not shutil.which('kpsewhich') or subprocess.run(
                    ['kpsewhich', style + '.bst'], capture_output=True).returncode:
                warnings.append(f'Missing {style}.bst, using plain.')
                style = 'plain'
        tex.extend([rf'\bibliographystyle{{{style}}}', r'\bibliography{main}'])
    tex.append(r'\end{document}')
    main.write_text('\n'.join(tex) + '\n', encoding='utf-8')
    if args.compile:
        compile_project(out, bool(bib))
        log = out / 'main.log'
        if log.exists() and f'Missing {venue}.sty, using article' in log.read_text(encoding='utf-8', errors='replace'):
            warnings.append(f'Missing {venue}.sty, using two-column article.')
    elif venue in ('cvpr', 'acl') and not (out / (venue + '.sty')).is_file():
        warnings.append(f'Provide {venue}.sty at compile time or the project will use two-column article.')
    return dict(tex=str(main), pdf=str(out / 'main.pdf') if args.compile else None,
                venue=args.venue, figures=len(files), warnings=warnings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zh-md', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--en-dir', type=Path)
    parser.add_argument('--venue', choices=('ieee', 'cvpr', 'acl', 'emnlp', 'article'), default='ieee')
    parser.add_argument('--title')
    parser.add_argument('--bib', type=Path)
    parser.add_argument('--figures-dir', type=Path)
    parser.add_argument('--compile', action='store_true')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        result = build(args)
    except (OSError, ValueError) as exc:
        print(json.dumps({'error': str(exc)}, ensure_ascii=False) if args.json else str(exc),
              file=sys.stdout if args.json else sys.stderr)
        return 1
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(result['pdf'] or result['tex'])
        for warning in result['warnings']:
            print(warning, file=sys.stderr)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
