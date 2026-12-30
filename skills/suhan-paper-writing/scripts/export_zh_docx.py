#!/usr/bin/env python3
"""Export a Chinese Markdown manuscript to an editable Word document."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import unicodedata

from build_venue_zh_pdf import INLINE_MATH, figure_files, find_figure, parse_blocks


SYMBOLS = dict(zip(
    'alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi omicron pi rho sigma tau '
    'upsilon phi chi psi omega'.split(), 'αβγδεζηθικλμνξοπρστυφχψω'))
SYMBOLS.update({k.capitalize(): v.upper() for k, v in SYMBOLS.items()})
SYMBOLS.update({
    'varepsilon': 'ϵ', 'varphi': 'ϕ', 'vartheta': 'ϑ', 'ell': 'ℓ', 'infty': '∞',
    'le': '≤', 'leq': '≤', 'ge': '≥', 'geq': '≥', 'ne': '≠', 'neq': '≠', 'approx': '≈',
    'sim': '∼', 'equiv': '≡', 'propto': '∝', 'in': '∈', 'notin': '∉', 'subseteq': '⊆',
    'sum': '∑', 'prod': '∏', 'int': '∫', 'partial': '∂', 'nabla': '∇', 'forall': '∀',
    'exists': '∃', 'times': '×', 'cdot': '·', 'pm': '±', 'mp': '∓', 'div': '÷',
    'otimes': '⊗', 'oplus': '⊕', 'odot': '⊙', 'top': '⊤', 'perp': '⊥', 'circ': '∘',
    'rightarrow': '→', 'to': '→', 'Rightarrow': '⇒', 'leftarrow': '←', 'mapsto': '↦',
    'uparrow': '↑', 'downarrow': '↓', 'ldots': '…', 'dots': '…', 'cdots': '⋯',
    'langle': '⟨', 'rangle': '⟩', 'lVert': '‖', 'rVert': '‖', 'Vert': '‖', '|': '‖',
    'vert': '|', 'mid': '|', 'quad': ' ', 'qquad': '  ', ',': ' ', ';': ' ', '!': '',
    'left': '', 'right': '', 'displaystyle': '', 'limits': '', 'nonumber': '', '\\': '\n',
})
ACCENTS = {'hat': '\u0302', 'widehat': '\u0302', 'bar': '\u0304', 'tilde': '\u0303',
           'widetilde': '\u0303', 'vec': '\u20d7', 'dot': '\u0307'}
SUB = str.maketrans('0123456789+-=()aehijklmnoprstuvx', '₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ')
SUP = str.maketrans('0123456789+-=()in', '⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ⁱⁿ')


def math_to_unicode(expr):
    """Read nested TeX atoms without a manuscript-specific equation dictionary."""
    tokens = iter(re.findall(r'\\[A-Za-z]+|\\.|.', expr, flags=re.S))

    def next_token():
        token = next(tokens, '')
        while token.isspace():
            token = next(tokens, '')
        return token

    def argument():
        return atom(next_token())

    def atom(token):
        if token == '{':
            return sequence()
        if token in ('_', '^'):
            raw = argument()
            mapping = SUB if token == '_' else SUP
            if all(ord(c) in mapping for c in raw):
                return raw.translate(mapping)
            return token + (f'({raw})' if len(raw) > 1 else raw)
        if not token.startswith('\\'):
            return token
        name = token[1:]
        if name in ('frac', 'dfrac', 'tfrac'):
            return f'({argument()})/({argument()})'
        if name == 'sqrt':
            first = next_token()
            if first == '[':
                degree = sequence(']').strip()
                if not degree.isalnum():
                    degree = f'({degree})'
                return f'{degree}√({argument()})'
            return f'√({atom(first)})'
        if name in ACCENTS:
            return unicodedata.normalize('NFC', argument() + ACCENTS[name])
        if name == 'tag':
            return f'    ({argument()})'
        if name in ('begin', 'end', 'label'):
            argument()
            return ''
        if name in ('mathbf', 'mathit', 'mathrm', 'mathsf', 'boldsymbol', 'operatorname', 'text',
                    'textbf', 'textit', 'underline', 'emph', 'bm'):
            return argument()
        if name in ('mathbb', 'mathcal'):
            raw = argument()
            return raw.translate(str.maketrans('RNZCQ', 'ℝℕℤℂℚ') if name == 'mathbb'
                                 else str.maketrans('LEHB', 'ℒℰℋℬ'))
        return SYMBOLS.get(name, name)

    def sequence(end='}'):
        result = []
        for token in tokens:
            if token == end:
                break
            result.append(atom(token))
        return ''.join(result)

    return sequence().replace('$', '').replace('\\', '').strip()


def plain_text(text):
    def convert(match):
        value = match[0]
        return math_to_unicode(value[1:-1] if value.startswith('$') else value[2:-2])
    text = re.sub(INLINE_MATH, convert, text)
    text = re.sub(r'\\(?:cite\w*|ref)\{([^{}]*)\}', r'[\1]', text)
    text = re.sub(r'\\[A-Za-z]+(?:\{[^{}]*\})?', lambda m: math_to_unicode(m[0]), text)
    return text.replace('$', '').replace('\\', '')


def add_runs(paragraph, text, bold=False):
    for token in re.finditer(INLINE_MATH + r'|\*\*.+?\*\*|<u>.+?</u>|\x60[^\x60]+\x60|[^$*<\\\x60]+|.', text):
        value = token[0]
        strong = value.startswith('**')
        underline = value.startswith('<u>')
        italic = value.startswith(chr(96)) and len(value) > 1
        if strong:
            value = value[2:-2]
        elif underline:
            value = value[3:-4]
        elif italic:
            value = value[1:-1]
        run = paragraph.add_run(plain_text(value))
        if strong or bold:
            run.bold = True
        if underline:
            run.underline = True
        if italic:
            run.italic = True


def add_table(doc, rows):
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    table = doc.add_table(rows=len(rows), cols=len(rows[0]))
    table._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        '<w:top w:val="single" w:sz="10"/><w:left w:val="nil"/>'
        '<w:bottom w:val="single" w:sz="10"/><w:right w:val="nil"/>'
        '<w:insideH w:val="nil"/><w:insideV w:val="nil"/></w:tblBorders>'))
    for index, row in enumerate(rows):
        for cell, value in zip(table.rows[index].cells, row):
            if index == 0:
                cell._tc.get_or_add_tcPr().append(parse_xml(
                    f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="6"/></w:tcBorders>'))
            add_runs(cell.paragraphs[0], value, bold=index == 0)


def export(args):
    if args.out.resolve() == args.zh_md.resolve() or (args.out.exists() and args.out.samefile(args.zh_md)):
        raise ValueError(f'--out would overwrite --zh-md: {args.zh_md}')
    if args.out.exists() and args.out.suffix.lower() != '.docx':
        raise ValueError(f'--out would overwrite an existing non-.docx file: {args.out}')

    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    files = figure_files(args.figures_dir, {'.png', '.jpg', '.jpeg'})
    doc = Document()
    section = doc.sections[0]
    width = section.page_width - section.left_margin - section.right_margin
    images = 0
    warnings = []
    for kind, data in parse_blocks(args.zh_md.read_text(encoding='utf-8')):
        if kind == 'table':
            add_table(doc, data)
        elif kind == 'math':
            p = doc.add_paragraph(math_to_unicode(data))
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        elif kind == 'figure':
            caption, target = data
            path = find_figure(files, caption, target)
            if path:
                p = doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.keep_with_next = True
                p.add_run().add_picture(str(path), width=width)
                images += 1
            else:
                warnings.append('No matching preview for ' + (target or caption))
            add_runs(doc.add_paragraph(style='Caption'), caption)
        elif kind.startswith('h'):
            add_runs(doc.add_heading(level=int(kind[1]) - 1), data)
        elif kind == 'table_caption':
            p = doc.add_paragraph(style='Caption')
            p.paragraph_format.keep_with_next = True
            add_runs(p, data)
        else:
            add_runs(doc.add_paragraph(style='List Bullet' if kind == 'item' else None), data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(args.out))
    return dict(docx=str(args.out), figures=images, tables=len(doc.tables), warnings=warnings)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zh-md', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--figures-dir', type=Path)
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        result = export(args)
    except ImportError:
        result = {'error': '缺少 python-docx，请运行 python3 -m pip install python-docx'}
    except (OSError, ValueError) as exc:
        result = {'error': str(exc)}
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif 'error' in result:
        print(result['error'], file=sys.stderr)
    else:
        print(result['docx'])
        for warning in result['warnings']:
            print(warning, file=sys.stderr)
    return int('error' in result)


if __name__ == '__main__':
    raise SystemExit(main())
