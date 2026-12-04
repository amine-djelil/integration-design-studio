"""Chart data of PPTX and DOCX documents, read deterministically from the chart parts' XML caches.

An Office chart part (``ppt/charts/chartN.xml``, ``word/charts/chartN.xml``) carries, next to the
reference to its embedded workbook, a cached copy of what the chart displays: chart type, title,
axis titles, series names, categories and values (``c:strCache`` / ``c:numCache`` / literals).
This module reads those caches only. It does not open the embedded workbook, render the chart or
interpret it: a chart whose displayed data is not cached is reported ``CHART_CACHE_MISSING``, never
reconstructed. Values are kept as the cached strings, with the cache's format code alongside; the
display text of a value is added when the format code is in the small subset ``format_number``
supports (v1.31), so a quotation may use either the raw or the displayed value.

Office 2016 chart types (waterfall, treemap, sunburst, funnel, histogram, box and whisker) live in a
``chartex`` part (``ppt/charts/chartExN.xml``, namespace ``cx``); their data is cached in
``cx:chartData/cx:data`` (``cx:strDim`` / ``cx:numDim`` with ``cx:lvl`` / ``cx:pt``) and is read the
same way, with the same statuses (v1.31).

Same guards as the rest of the intake: archive member and size limits, no DTD (``safe_xml``).
"""
import posixpath
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from .architecture_assessment import (_A, _MAX_MEMBERS, _MAX_SOURCE_BYTES, _MAX_TOTAL_XML_BYTES, _MAX_XML_BYTES,
                                      _PKG_REL, _R_ID, _XML_TEXT, _normalize, _slide_parts, safe_xml)
from .model import fail

_C = '{http://schemas.openxmlformats.org/drawingml/2006/chart}'
_W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
_CHART_URI = 'http://schemas.openxmlformats.org/drawingml/2006/chart'
_CX = '{http://schemas.microsoft.com/office/drawing/2014/chartex}'
_CHARTEX_URI = 'http://schemas.microsoft.com/office/drawing/2014/chartex'
MAX_CHART_XML_BYTES = 2 * 1024 * 1024
MAX_CHARTS = 200
MAX_SERIES = 100
MAX_POINTS = 5000
MAX_CHART_TEXT = 6000
READ = 'READ'
STATUSES = (READ, 'CHART_CACHE_MISSING', 'CHART_PART_MISSING', 'CHART_UNREADABLE', 'CHART_TOO_LARGE_NOT_READ')
_TYPE = re.compile(r'[a-z][A-Za-z0-9]*Chart')


def _rels(z, part, code):
    """{id: (type suffix, resolved member name, external)} of one package part."""
    folder, name = posixpath.split(part)
    rels_name = posixpath.join(folder, '_rels', name + '.rels')
    try:
        info = z.getinfo(rels_name)
    except KeyError:
        return {}
    if info.file_size > _MAX_XML_BYTES:
        fail(code, 'Relationship part too large')
    rows = {}
    for rel in safe_xml(z.read(rels_name)).iter(_PKG_REL):
        target = rel.get('Target', '')
        external = rel.get('TargetMode') == 'External'
        resolved = target if external else posixpath.normpath(
            target.lstrip('/') if target.startswith('/') else posixpath.join(folder, target))
        rows[rel.get('Id')] = (rel.get('Type', '').rsplit('/', 1)[-1], resolved, external)
    return rows


def _rich_text(node):
    """Text of a title: rich text runs (paragraphs space-separated) or a cached string reference."""
    if node is None:
        return None
    tx = node.find(_C + 'tx')
    if tx is None:
        return None
    rich = tx.find(_C + 'rich')
    if rich is not None:
        paragraphs = [''.join(t.text or '' for t in p.iter(_XML_TEXT)) for p in rich.iter(_A + 'p')]
        return _clean(' '.join(paragraphs))
    ref = tx.find(_C + 'strRef')
    if ref is not None:
        points = _cache(ref, _C + 'strCache')
        if points is None:
            raise _Missing()
        return _clean(' '.join(p for p in points if p))
    return None


def _clean(text):
    text = ' '.join(text.split())
    return text or None


class _Missing(Exception):
    """A reference whose cache is absent: the displayed data is not in the chart part."""


class _TooLarge(Exception):
    pass


def _points(cache, codes=None):
    """Cached values by index; ``codes`` (a dict), when given, receives the per-point format codes."""
    count = cache.find(_C + 'ptCount')
    try:
        size = int(count.get('val')) if count is not None else None
    except (TypeError, ValueError):
        size = None
    rows = {}
    for pt in cache.findall(_C + 'pt'):
        try:
            idx = int(pt.get('idx'))
        except (TypeError, ValueError):
            continue
        value = pt.find(_C + 'v')
        rows[idx] = value.text if value is not None and value.text is not None else None
        if codes is not None and pt.get('formatCode'):
            codes[idx] = pt.get('formatCode')
    return _sized(rows, size)


def _sized(rows, size):
    if size is None:
        size = max(rows) + 1 if rows else 0
    if size < 0 or size > MAX_POINTS or len(rows) > MAX_POINTS or any(i < 0 or i >= MAX_POINTS for i in rows):
        raise _TooLarge()
    size = max([size] + [i + 1 for i in rows])
    return [rows.get(i) for i in range(size)]


def _cache(ref, cache_tag):
    cache = ref.find(cache_tag)
    if cache is None:
        return None
    return _points(cache)


def _format_code(cache):
    code = cache.find(_C + 'formatCode') if cache is not None else None
    return code.text if code is not None and code.text else None


def _data(node, codes=None):
    """(points, format code) of a c:cat / c:val / c:xVal / c:yVal element; raises _Missing without cache.
    ``codes`` receives per-point format codes of a number cache."""
    if node is None:
        return None, None
    for ref_tag, cache_tag in (('numRef', 'numCache'), ('strRef', 'strCache')):
        ref = node.find(_C + ref_tag)
        if ref is not None:
            cache = ref.find(_C + cache_tag)
            if cache is None:
                raise _Missing()
            return _points(cache, codes if ref_tag == 'numRef' else None), _format_code(cache)
    ref = node.find(_C + 'multiLvlStrRef')
    if ref is not None:
        cache = ref.find(_C + 'multiLvlStrCache')
        if cache is None:
            raise _Missing()
        levels = [_points(level) for level in cache.findall(_C + 'lvl')]
        if not levels:
            return _points(cache), None
        size = max(len(level) for level in levels)
        # Innermost level first in the file; display reads outer to inner.
        return [' / '.join(level[i] for level in reversed(levels) if i < len(level) and level[i]) or None
                for i in range(size)], None
    for literal in ('numLit', 'strLit'):
        lit = node.find(_C + literal)
        if lit is not None:
            return _points(lit, codes if literal == 'numLit' else None), _format_code(lit)
    raise _Missing()


def _with_display(row, codes=None):
    """Add ``formatted_values`` (display text under the format code) when at least one differs from
    the cached value; absent otherwise, so charts whose display equals the cache are unchanged."""
    codes = codes or {}
    shown = [format_number(v, codes.get(i, row['format_code'])) if v is not None else None
             for i, v in enumerate(row['values'] or [])]
    if any(f is not None and f != _value(v) for f, v in zip(shown, row['values'] or [])):
        row['formatted_values'] = shown
    return row


def _series(ser):
    tx = ser.find(_C + 'tx')
    name = None
    if tx is not None:
        ref = tx.find(_C + 'strRef')
        if ref is not None:
            points = _cache(ref, _C + 'strCache')
            if points is None:
                raise _Missing()
            name = _clean(' '.join(p for p in points if p))
        else:
            value = tx.find(_C + 'v')
            name = _clean(value.text or '') if value is not None else None
    cat = ser.find(_C + 'cat')
    if cat is None:
        cat = ser.find(_C + 'xVal')
    val = ser.find(_C + 'val')
    if val is None:
        val = ser.find(_C + 'yVal')
    if val is None:
        raise _Missing()
    categories, _ = _data(cat)
    codes = {}
    values, format_code = _data(val, codes)
    return _with_display({'name': name, 'categories': categories, 'values': values, 'format_code': format_code}, codes)


def parse_chart(payload):
    """Chart data of one chart part's XML. Returns (status, fields); fields are empty unless READ."""
    try:
        root = safe_xml(payload)
    except ElementTree.ParseError:
        return 'CHART_UNREADABLE', {}
    if root.tag == _CX + 'chartSpace':
        return _parse_chartex(root)
    chart = root.find(_C + 'chart')
    plot = chart.find(_C + 'plotArea') if chart is not None else None
    if plot is None:
        return 'CHART_UNREADABLE', {}
    try:
        title = _rich_text(chart.find(_C + 'title'))
        types, series, axes = [], [], []
        for child in plot:
            local = child.tag.rsplit('}', 1)[-1]
            if child.tag.startswith(_C) and _TYPE.fullmatch(local):
                types.append(local[:-len('Chart')])
                for ser in child.findall(_C + 'ser'):
                    series.append(_series(ser))
                    if len(series) > MAX_SERIES:
                        raise _TooLarge()
            elif child.tag in (_C + 'catAx', _C + 'valAx', _C + 'dateAx', _C + 'serAx'):
                axis_title = _rich_text(child.find(_C + 'title'))
                if axis_title:
                    axes.append({'axis': local, 'title': axis_title})
    except _Missing:
        return 'CHART_CACHE_MISSING', {}
    except _TooLarge:
        return 'CHART_TOO_LARGE_NOT_READ', {}
    if not types:
        return 'CHART_UNREADABLE', {}
    # An automatic title (PowerPoint shows the series name) is not text of the part: only an explicit title is reported.
    return READ, {'chart_types': types, 'title': title, 'axis_titles': axes, 'series': series}


# ---------------------------------------------------------------- chartex (Office 2016 chart types)

def _cx_text(node):
    """Text of a cx:title or of a series' cx:tx: cached string (cx:txData/cx:v) or rich text runs."""
    if node is None:
        return None
    tx = node.find(_CX + 'tx')
    if tx is None:
        return None
    rich = tx.find(_CX + 'rich')
    if rich is not None:
        paragraphs = [''.join(t.text or '' for t in p.iter(_XML_TEXT)) for p in rich.iter(_A + 'p')]
        return _clean(' '.join(paragraphs))
    data = tx.find(_CX + 'txData')
    if data is not None:
        value = data.find(_CX + 'v')
        if value is None:
            if data.find(_CX + 'f') is not None:
                raise _Missing()  # a reference whose cached text is absent
            return None
        return _clean(value.text or '')
    return None


def _cx_level(level, codes=None):
    try:
        size = int(level.get('ptCount')) if level.get('ptCount') is not None else None
    except ValueError:
        size = None
    rows = {}
    for pt in level.findall(_CX + 'pt'):
        try:
            idx = int(pt.get('idx'))
        except (TypeError, ValueError):
            continue
        rows[idx] = pt.text
        if codes is not None and pt.get('formatCode'):
            codes[idx] = pt.get('formatCode')
    return _sized(rows, size)


def _cx_dimension(dim, codes=None):
    """(points, format code) of one cx:strDim / cx:numDim; raises _Missing when only a formula is present."""
    levels = dim.findall(_CX + 'lvl')
    if not levels:
        raise _Missing()
    if dim.tag == _CX + 'numDim':
        return _cx_level(levels[0], codes), levels[0].get('formatCode') or None
    points = [_cx_level(level) for level in levels]
    if len(points) == 1:
        return points[0], None
    size = max(len(level) for level in points)
    # Hierarchical categories (treemap, sunburst): leaf level first in the file; display reads outer to inner.
    return [' / '.join(level[i] for level in reversed(points) if i < len(level) and level[i]) or None
            for i in range(size)], None


def _cx_series(series, data):
    name = _cx_text(series)
    ref = series.find(_CX + 'dataId')
    block = data.get(ref.get('val') if ref is not None else None)
    if block is None:
        raise _Missing()
    dims = {}
    for dim in block:
        if dim.tag in (_CX + 'strDim', _CX + 'numDim'):
            dims.setdefault((dim.tag == _CX + 'numDim', dim.get('type', '')), dim)
    value_dim = next((dims[(True, t)] for t in ('val', 'size', 'y') if (True, t) in dims), None)
    if value_dim is None:
        raise _Missing()
    category_dim = dims.get((False, 'cat')) if (False, 'cat') in dims else dims.get((True, 'x'))
    codes = {}
    values, format_code = _cx_dimension(value_dim, codes)
    categories = _cx_dimension(category_dim)[0] if category_dim is not None else None
    return _with_display({'name': name, 'categories': categories, 'values': values, 'format_code': format_code}, codes)


def _parse_chartex(root):
    chart = root.find(_CX + 'chart')
    plot = chart.find(_CX + 'plotArea') if chart is not None else None
    region = plot.find(_CX + 'plotAreaRegion') if plot is not None else None
    if region is None:
        return 'CHART_UNREADABLE', {}
    chart_data = root.find(_CX + 'chartData')
    data = {d.get('id'): d for d in chart_data.findall(_CX + 'data')} if chart_data is not None else {}
    try:
        title = _cx_text(chart.find(_CX + 'title'))
        types, series, axes = [], [], []
        for row in region.findall(_CX + 'series'):
            layout = row.get('layoutId') or 'unknown'
            if layout not in types:
                types.append(layout)
            series.append(_cx_series(row, data))
            if len(series) > MAX_SERIES:
                raise _TooLarge()
        for axis in plot.findall(_CX + 'axis'):
            axis_title = _cx_text(axis.find(_CX + 'title'))
            if axis_title:
                axes.append({'axis': 'catAx' if axis.find(_CX + 'catScaling') is not None else 'valAx', 'title': axis_title})
    except _Missing:
        return 'CHART_CACHE_MISSING', {}
    except _TooLarge:
        return 'CHART_TOO_LARGE_NOT_READ', {}
    if not series:
        return 'CHART_UNREADABLE', {}
    return READ, {'chart_types': types, 'title': title, 'axis_titles': axes, 'series': series, 'kind': 'chartex'}


def _workbook(rels):
    for rel_type, _target, external in rels.values():
        if rel_type in ('package', 'oleObject'):
            return 'EXTERNAL_NOT_READ' if external else 'EMBEDDED_NOT_READ'
    return 'NONE'


def _read_chart(z, part, code):
    """One chart unit (without location) for a chart part name; never raises on content."""
    unit = {'part': part}
    try:
        info = z.getinfo(part)
    except KeyError:
        return {**unit, 'status': 'CHART_PART_MISSING'}
    if info.file_size > MAX_CHART_XML_BYTES:
        return {**unit, 'status': 'CHART_TOO_LARGE_NOT_READ'}
    payload = z.read(part)
    try:
        status, fields = parse_chart(payload)
    except ValueError:  # DTD in a chart part: the whole document is refused, as for any other part
        fail(code, 'XML document type declarations are not accepted')
    unit['status'] = status
    unit['workbook'] = _workbook(_rels(z, part, code))
    unit.update(fields)
    return unit


def _chart_refs(root):
    """r:id of each chart referenced from graphic frames of an XML part, in document order."""
    refs = []
    for data in root.iter(_A + 'graphicData'):
        ref = _graphic_chart(data)
        if ref is not False:
            refs.append(ref)
    return refs


def _graphic_chart(data):
    """r:id of the chart (classic or chartex) of one a:graphicData; None if unresolved, False if not a chart."""
    uri = data.get('uri', '')
    if uri == _CHARTEX_URI:
        ref = data.find(_CX + 'chart')
    elif uri == _CHART_URI or uri.endswith('/chart'):
        ref = data.find(_C + 'chart')
    else:
        return False
    return ref.get(_R_ID) if ref is not None else None


def _resolve(z, rels, rid, code):
    rel = rels.get(rid)
    if rel is None or rel[2]:
        return {'part': None, 'status': 'CHART_PART_MISSING'}
    return _read_chart(z, rel[1], code)


def _check_archive(z, code):
    infos = z.infolist()
    if len(infos) > _MAX_MEMBERS or sum(x.file_size for x in infos if x.filename.endswith('.xml')) > _MAX_TOTAL_XML_BYTES:
        fail(code, 'Archive limits exceeded')


def pptx_charts(z):
    """Chart units of an open PPTX archive, by slide number (presentation order)."""
    units = []
    for number, name in _slide_parts(z).items():
        units.extend(slide_charts(z, number, name, safe_xml(z.read(name))))
        if len(units) > MAX_CHARTS:
            fail('PPTX_SOURCE', 'Too many charts')
    return units


def slide_charts(z, number, name, root):
    """Chart units of one parsed slide part (``root``), in document order."""
    refs = _chart_refs(root)
    if not refs:
        return []
    if len(refs) > MAX_CHARTS:
        fail('PPTX_SOURCE', 'Too many charts')
    rels = _rels(z, name, 'PPTX_SOURCE')
    return [{'location': {'slide': number, 'chart': position}, **_resolve(z, rels, rid, 'PPTX_SOURCE')}
            for position, rid in enumerate(refs, 1)]


def docx_charts(z):
    """Chart units of an open DOCX archive. The section number follows ``llm_assist._docx_sections``
    (a heading paragraph opens a new section once the current one has text); ``paragraph`` is the
    1-based position of the paragraph holding the chart among all ``w:p`` in document order."""
    _check_archive(z, 'DOCUMENT_TYPE')
    name = 'word/document.xml'
    if z.getinfo(name).file_size > _MAX_XML_BYTES:
        fail('DOCUMENT_LIMIT', 'DOCX main part too large')
    root = safe_xml(z.read(name))
    rels = None
    units = []
    seen = set()
    number, has_text = 1, False
    for position, paragraph in enumerate(root.iter(_W + 'p'), 1):
        text = ' '.join(n.text or '' for n in paragraph.iter() if n.tag == _W + 't').strip()
        style = paragraph.find('.//' + _W + 'pStyle')
        is_heading = style is not None and str(style.get(_W + 'val', '')).lower().startswith(('heading', 'titre'))
        if is_heading and has_text:
            number += 1
            has_text = False
        if text:
            has_text = True
        for data in paragraph.iter(_A + 'graphicData'):
            ref = _graphic_chart(data)
            if id(data) in seen or ref is False:
                continue
            seen.add(id(data))
            if rels is None:
                rels = _rels(z, name, 'DOCUMENT_TYPE')
            units.append({'location': {'section': number, 'paragraph': position},
                          **_resolve(z, rels, ref, 'DOCUMENT_TYPE')})
            if len(units) > MAX_CHARTS:
                fail('DOCUMENT_LIMIT', 'Too many charts')
    return units


def chart_units(path):
    """Chart units of a .pptx or .docx file: location, status, chart types, title, axis titles and
    series (name, categories, values, format code) read from the XML caches only."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in ('.pptx', '.docx') or not path.is_file() or path.stat().st_size > _MAX_SOURCE_BYTES:
        fail('DOCUMENT_TYPE', 'Expected a local .pptx or .docx file no larger than 30 MiB')
    code = 'PPTX_SOURCE' if suffix == '.pptx' else 'DOCUMENT_TYPE'
    try:
        with ZipFile(path) as z:
            return pptx_charts(z) if suffix == '.pptx' else docx_charts(z)
    except (BadZipFile, ElementTree.ParseError, RuntimeError, KeyError, ValueError) as exc:
        fail(code, 'Document could not be parsed: ' + type(exc).__name__)


def _value(text):
    return '' if text is None else ' '.join(str(text).split())


def chart_text(unit):
    """Quotable text of one READ chart unit: ``chart: <title> | <series>: <cat>=<val>; ...``.
    Axis titles are listed as ``axis: <title>``. Values are the cached strings; when the format code
    displays a value differently (``format_number``), the display text follows in brackets:
    ``q1=0.25 (25%)``. A quotation may use either form."""
    if unit.get('status') != READ:
        return ''
    parts = ['chart: ' + unit['title'] if unit['title'] else 'chart']
    for axis in unit['axis_titles']:
        parts.append('axis: ' + axis['title'])
    for series in unit['series']:
        values = series['values'] or []
        categories = series['categories'] or []
        shown = series.get('formatted_values') or []
        cells = []
        for i, value in enumerate(values):
            cat = _value(categories[i]) if i < len(categories) else ''
            display = shown[i] if i < len(shown) else None
            extra = ' (' + display + ')' if display is not None and display != _value(value) else ''
            cells.append((cat + '=' if cat else '') + _value(value) + extra)
        parts.append((series['name'] or '') + ': ' + '; '.join(cells))
    return _normalize(' | '.join(parts))[:MAX_CHART_TEXT]


def texts_by_location(units, key):
    """{slide or section number: [chart text, ...]} for the READ units (document order)."""
    rows = {}
    for unit in units:
        text = chart_text(unit)
        if text:
            rows.setdefault(unit['location'][key], []).append(text)
    return rows


# ---------------------------------------------------------------- number formats (documented subset)
# Excel number format codes are stored in an invariant (en-US) form; Office displays them with the
# reader's locale separators. ``format_number`` renders the invariant form only.
_LITERAL_CHARS = set('$-+()/:!^&\'~{}<>= ')
_COLORS = {'black', 'blue', 'cyan', 'green', 'magenta', 'red', 'white', 'yellow'}


def _split_sections(code):
    sections, current, i, quoted = [], '', 0, False
    while i < len(code):
        char = code[i]
        if char == '"':
            quoted = not quoted
        elif char == '\\' and not quoted and i + 1 < len(code):
            current += code[i:i + 2]
            i += 2
            continue
        elif char == ';' and not quoted:
            sections.append(current)
            current = ''
            i += 1
            continue
        current += char
        i += 1
    return None if quoted else sections + [current]


def _tokens(section):
    """[('lit', text) | ('num', char)] of one section, or None when it uses a code outside the subset."""
    tokens, i = [], 0
    while i < len(section):
        char = section[i]
        if char == '"':
            end = section.find('"', i + 1)
            tokens.append(('lit', section[i + 1:end]))
            i = end + 1
            continue
        if char in '\\_*':
            if i + 1 >= len(section):
                return None
            if char == '\\':
                tokens.append(('lit', section[i + 1]))
            elif char == '_':
                tokens.append(('lit', ' '))
            i += 2
            continue
        if char == '[':
            end = section.find(']', i)
            if end < 0:
                return None
            inner = section[i + 1:end]
            if inner.startswith('$'):
                tokens.append(('lit', inner[1:].split('-', 1)[0]))
            elif inner.lower() not in _COLORS and not re.fullmatch(r'(?i)color ?\d{1,2}', inner):
                return None  # conditions, elapsed time, locale-only codes: outside the subset
            i = end + 1
            continue
        if char in '0#.,':
            tokens.append(('num', char))
        elif char == '%':
            tokens.append(('lit', '%'))
            tokens.append(('pct', '%'))
        elif char in _LITERAL_CHARS or ord(char) > 127:
            tokens.append(('lit', char))
        else:
            return None  # ? E e @ / date and time codes, digits other than 0: outside the subset
        i += 1
    return tokens


def _general(value, raw):
    text = _value(raw)
    if len(text) <= 11:
        return text
    return format(float(value), '.10g').replace('e', 'E')


def format_number(raw, code):
    """Display text of a cached number under an Excel number format code, or None.

    Subset (documented in docs/review-workbench.md): ``General``; digit placeholders ``0`` and ``#``;
    one decimal point; thousands separator ``,`` between placeholders and scaling by 1000 with
    trailing commas; ``%`` (value x 100 per sign); literals (``"text"``, ``\\x``, ``_x`` as a space, the
    characters ``$ - + ( ) / : ! ^ & ' ~ { } < > =``, space and any non-ASCII symbol such as ``€``);
    ``[$€-407]`` currency tags; colour tags ignored; up to four ``;`` sections (positive; negative;
    zero; text). Rounding is half away from zero, separators are the invariant ``,`` and ``.``.
    Anything else (dates, times, fractions, scientific, ``?``, ``@``, conditions) returns None and the
    raw cached value is kept alone. Non-numeric values return None.
    """
    if raw is None or not code:
        return None
    try:
        value = Decimal(str(raw).strip())
    except InvalidOperation:
        return None
    if not value.is_finite():
        return None
    sections = _split_sections(code)
    if sections is None or len(sections) > 4:
        return None
    sign = ''
    if len(sections) == 1 or (value >= 0 and not (value == 0 and len(sections) >= 3)):
        section = sections[0]
        if value < 0:
            sign, value = '-', -value
    elif value < 0:
        section, value = sections[1], -value
    else:
        section = sections[2]
    bare = re.sub(r'\[[^\]]*\]', '', section).strip()
    if bare.lower() == 'general':
        return sign + _general(value, str(raw).strip().lstrip('-') if sign else raw)
    tokens = _tokens(section)
    if tokens is None:
        return None
    positions = [i for i, (kind, char) in enumerate(tokens) if kind == 'num' and char in '0#']
    if not positions:  # a literal-only section (for instance "-" for zero)
        return ' '.join(''.join(text for kind, text in tokens if kind == 'lit').split())
    first, last = positions[0], positions[-1]
    span = [char for kind, char in tokens[first:last + 1] if kind == 'num']
    if any(kind != 'num' for kind, _ in tokens[first:last + 1]) or span.count('.') > 1:
        return None
    scaling = 0
    j = last + 1
    while j < len(tokens) and tokens[j] == ('num', ','):
        scaling += 1
        j += 1
    if j < len(tokens) and tokens[j] == ('num', '.') and '.' not in span:
        span.append('.')
        j += 1
    rest = tokens[j:]
    if any(kind == 'num' for kind, _ in rest) or any(kind == 'num' for kind, _ in tokens[:first]):
        return None
    pattern = ''.join(span)
    integer, _, fraction = pattern.partition('.')
    grouping = ',' in integer
    integer = integer.replace(',', '')
    if ',' in fraction:
        return None
    percent = sum(1 for kind, _ in tokens if kind == 'pct')
    value = value * (Decimal(100) ** percent) / (Decimal(1000) ** scaling)
    places = len(fraction)
    rounded = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    whole, _, decimals = format(rounded, 'f').partition('.')
    minimum = fraction.rfind('0') + 1
    while len(decimals) > minimum and decimals.endswith('0'):
        decimals = decimals[:-1]
    if whole == '0' and '0' not in integer:
        whole = ''
    whole = whole.rjust(integer.count('0'), '0')
    if grouping and len(whole) > 3:
        head = len(whole) % 3 or 3
        whole = whole[:head] + ''.join(',' + whole[k:k + 3] for k in range(head, len(whole), 3))
    number = whole + ('.' + decimals if '.' in pattern else '')
    if rounded == 0:
        sign = ''
    prefix = ''.join(text for kind, text in tokens[:first] if kind == 'lit')
    suffix = ''.join(text for kind, text in rest if kind == 'lit')
    return ' '.join((sign + prefix + number + suffix).split())
