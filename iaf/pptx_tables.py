"""Tables of a PowerPoint file, cell by cell (ADR-038).

``extract_slide_text`` gives one normalized sentence per slide and stays the text quotations are checked
against. This reader keeps next to it what that sentence loses: rows, columns, empty cells, case, merges and
strikethrough. Same guards as the rest of the intake: archive member and size limits, no DTD (``safe_xml``).

Strikethrough is read on the text runs, then on the paragraph and the list style of the cell; a style of the whole
presentation is not resolved. A line drawn over a row as a shape is not detected, and a table pasted
as a picture or embedded from Excel is not a table here (``slide_inventory`` reports those).
"""
import hashlib
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from .architecture_assessment import _A, _A_BR, _A_P, _P, _XML_TEXT, _open_source, _slide_parts, _xml_text, safe_xml
from .model import fail

NONE, PARTIAL, WHOLE = 'NONE', 'PARTIAL', 'WHOLE'


def struck_state(flags):
    """NONE, PARTIAL or WHOLE for a list of booleans, one per non-blank text run."""
    return NONE if not any(flags) else WHOLE if all(flags) else PARTIAL


def _paragraph(paragraph, styles):
    """(text, [struck or not, one per non-blank run]) of one a:p; ``styles`` is the list style of its text body."""
    text = ''.join((n.text or '') if n.tag == _XML_TEXT else ' ' for n in paragraph.iter() if n.tag in (_XML_TEXT, _A_BR))
    props = paragraph.find(_A + 'pPr')
    level = _A + 'lvl%dpPr' % (int(props.get('lvl', 0)) + 1 if props is not None else 1)
    inherited = [x.find(_A + 'defRPr') for x in (props, styles.find(level) if styles is not None else None) if x is not None]
    struck = []
    for run in paragraph.iter():
        if run.tag in (_A + 'r', _A + 'fld') and (run.findtext(_XML_TEXT) or '').strip():
            stated = (x.get('strike') for x in [run.find(_A + 'rPr')] + inherited if x is not None)
            struck.append(next((s for s in stated if s), 'noStrike') != 'noStrike')
    return text, struck


def _cell(node):
    found = [_paragraph(p, node.find(_A + 'txBody/' + _A + 'lstStyle')) for p in node.iter(_A_P)]
    return ' '.join(' '.join(text for text, _ in found).split()), [s for _, struck in found for s in struck]


def _covered(node):
    return any(node.get(name) in ('1', 'true') for name in ('hMerge', 'vMerge'))


def _table(root):
    grid = [row.findall(_A + 'tc') for row in root.findall(_A + 'tr')]
    origin = {}
    for r, cells in enumerate(grid):
        for c, node in enumerate(cells):
            if _covered(node):
                continue
            for below in range(r, min(r + int(node.get('rowSpan', 1)), len(grid))):
                for right in range(c, min(c + int(node.get('gridSpan', 1)), len(grid[below]))):
                    if (below, right) == (r, c) or _covered(grid[below][right]):
                        origin[below, right] = (r, c)
    rows = []
    for r, (row, nodes) in enumerate(zip(root.findall(_A + 'tr'), grid)):
        cells, own = [], []
        for c, node in enumerate(nodes):
            top, left = origin.get((r, c), (r, c))
            text, struck = _cell(grid[top][left])
            if (top, left) == (r, c) and int(node.get('rowSpan', 1)) == 1:
                own += struck   # a cell shared by several rows says nothing about this one
            cells.append({'text': text, 'struck': struck_state(struck), 'merged': (top, left) != (r, c),
                          'origin': [top + 1, left + 1]})
        rows.append({'row': r + 1, 'struck': struck_state(own), 'quote': _xml_text(row), 'cells': cells})
    return rows


def read_tables(source):
    """{'source_sha256', 'slides', 'tables': [{'slide', 'table', 'hidden', 'rows'}]}: ``slides`` is a count; slides, tables, rows and columns count from 1.

    A cell covered by a merge has the text of its origin cell and ``merged: true``. ``quote`` is the row's text as
    ``extract_slide_text`` gives it, so it is a valid quotation of the slide.
    """
    source = _open_source(source)
    tables = []
    try:
        with ZipFile(source) as z:
            parts = _slide_parts(z)
            for number, name in parts.items():
                slide = safe_xml(z.read(name))
                hidden = slide.get('show') in ('0', 'false')
                for position, root in enumerate((t for frame in slide.iter(_P + 'graphicFrame')
                                                 for t in frame.iter(_A + 'tbl')), 1):
                    tables.append({'slide': number, 'table': position, 'hidden': hidden, 'rows': _table(root)})
    except (BadZipFile, ElementTree.ParseError, RuntimeError, KeyError, ValueError) as exc:
        fail('PPTX_SOURCE', 'PowerPoint could not be parsed: ' + type(exc).__name__)
    return {'source_sha256': hashlib.sha256(source.read_bytes()).hexdigest(), 'slides': len(parts),
            'tables': tables}


def read_texts(source):
    """[{'slide', 'text', 'struck', 'hidden'}]: the paragraphs of the shapes, outside the tables, in their original case.
    Each one is a valid quotation of the slide."""
    source, found = _open_source(source), []
    try:
        with ZipFile(source) as z:
            for number, name in _slide_parts(z).items():
                slide = safe_xml(z.read(name))
                for body in slide.iter(_P + 'txBody'):
                    for paragraph in body.iter(_A_P):
                        text, struck = _paragraph(paragraph, body.find(_A + 'lstStyle'))
                        if text.strip():
                            found.append({'slide': number, 'text': ' '.join(text.split()), 'struck': struck_state(struck),
                                          'hidden': slide.get('show') in ('0', 'false')})
    except (BadZipFile, ElementTree.ParseError, RuntimeError, KeyError, ValueError) as exc:
        fail('PPTX_SOURCE', 'PowerPoint could not be parsed: ' + type(exc).__name__)
    return found
