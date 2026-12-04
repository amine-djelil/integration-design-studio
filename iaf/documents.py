"""One intake for every specification format accepted by the Studio (v1.31).

A single registry detects the type of a document **from its content** (PDF header, ZIP members and
ODF ``mimetype``, text decoding), never from the file name alone: a name whose extension announces
another type than the content is refused. Every reader produces the same unit model:

- ``units``: ``{kind, number, title, text}`` with ``kind`` one of ``slide`` (PPTX, ODP), ``page``
  (PDF), ``section`` (DOCX, ODT, Markdown, HTML: delimited by headings), ``block`` (plain text:
  paragraphs grouped up to ``BLOCK_CHARS``) or ``sheet`` (XLSX, ODS; rows and cells are addressable).
  ``text`` is normalized as every intake text is (NFKC, case-folded, single spaces): a quotation is
  checked as an exact substring of it. ``not_extracted`` (per unit) counts what was not read there.
- ``gaps``: document-level content not read (comments, headers and footers, hidden sheets, external
  links...), ``active_content`` (macros, scripts, event handlers, data connections: never executed,
  never read) and, for text formats, the ``encoding`` that was detected.
- ``visual_candidates``: pictures stored in the package, with their location, for ``iaf.visual_units``.

PPTX, DOCX and PDF are thin delegations to the existing readers (``architecture_assessment``,
``llm_assist``, ``pdf_text``, ``chart_data``), whose output is unchanged. Everything here is stdlib:
ZIP members are bounded (count, size, compression ratio), XML is parsed by ``safe_xml`` (DTDs and
entities refused), HTML by ``html.parser`` without fetching any resource, and nothing is executed.
"""
import hashlib
import io
import posixpath
import re
import tempfile
import unicodedata
from collections import defaultdict
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from .model import fail

MAX_SOURCE_BYTES = 30 * 1024 * 1024
ENTRY_SOURCE_BYTES = 8 * 1024 * 1024    # one source uploaded in the Studio, Design and Review entries alike
MAX_TEXT_BYTES = 8 * 1024 * 1024
MAX_MEMBERS = 3000
MAX_XML_BYTES = 40 * 1024 * 1024          # one XML part (a large worksheet)
MAX_TOTAL_XML_BYTES = 120 * 1024 * 1024
MAX_RATIO = 200                            # uncompressed / compressed, above 1 MiB: refused as a ZIP bomb
MAX_UNITS = 2000
MAX_CELLS = 300000
MAX_ROW_REPEAT = 1000
MAX_HTML_DEPTH = 2000
BLOCK_CHARS = 3000
MAX_TITLE = 160

# extension -> type
EXTENSIONS = {'.pptx': 'pptx', '.docx': 'docx', '.pdf': 'pdf', '.xlsx': 'xlsx', '.ods': 'ods', '.odt': 'odt',
              '.odp': 'odp', '.md': 'md', '.markdown': 'md', '.txt': 'txt', '.html': 'html', '.htm': 'html',
              '.eml': 'eml', '.msg': 'msg'}
TYPES = ('pptx', 'docx', 'pdf', 'xlsx', 'ods', 'odt', 'odp', 'md', 'txt', 'html', 'eml', 'msg')
TEXT_TYPES = ('md', 'txt', 'html')
EMAIL_TYPES = ('eml', 'msg')       # v1.32: units ``part`` 1 (headers) and 2 (body), plus attachments read as sub-documents
UNIT_KEY = {'pptx': 'slide', 'odp': 'slide', 'pdf': 'page', 'docx': 'section', 'odt': 'section', 'md': 'section',
            'html': 'section', 'txt': 'block', 'xlsx': 'sheet', 'ods': 'sheet', 'eml': 'part', 'msg': 'part'}
LOCATION_KEYS = ('slide', 'page', 'section', 'block', 'sheet', 'part')
# Media types a download may announce for each type (``application/octet-stream`` is accepted for all).
MEDIA_TYPES = {
    'pptx': ('application/vnd.openxmlformats-officedocument.presentationml.presentation',),
    'docx': ('application/vnd.openxmlformats-officedocument.wordprocessingml.document',),
    'xlsx': ('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',),
    'pdf': ('application/pdf',),
    'odt': ('application/vnd.oasis.opendocument.text',),
    'odp': ('application/vnd.oasis.opendocument.presentation',),
    'ods': ('application/vnd.oasis.opendocument.spreadsheet',),
    'md': ('text/markdown', 'text/x-markdown', 'text/plain'),
    'txt': ('text/plain',),
    'html': ('text/html', 'application/xhtml+xml'),
    'eml': ('message/rfc822',),
    'msg': ('application/vnd.ms-outlook',),
}
_ODF_MIME = {'application/vnd.oasis.opendocument.text': 'odt', 'application/vnd.oasis.opendocument.presentation': 'odp',
             'application/vnd.oasis.opendocument.spreadsheet': 'ods'}
ACCEPT = ','.join(sorted(EXTENSIONS))

_OFFICE = '{urn:oasis:names:tc:opendocument:xmlns:office:1.0}'
_TEXT = '{urn:oasis:names:tc:opendocument:xmlns:text:1.0}'
_TABLE = '{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
_DRAW = '{urn:oasis:names:tc:opendocument:xmlns:drawing:1.0}'
_PRES = '{urn:oasis:names:tc:opendocument:xmlns:presentation:1.0}'
_STYLE = '{urn:oasis:names:tc:opendocument:xmlns:style:1.0}'
_SVG = '{urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0}'
_XLINK = '{http://www.w3.org/1999/xlink}'
_S = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
_R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
_XDR = '{http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing}'
_A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
_W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
_CELL = re.compile(r'^([A-Z]{1,3})([1-9][0-9]{0,6})$')


def normalize(text):
    """The intake normalization (identical to ``architecture_assessment._normalize``)."""
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def _title(text):
    return ' '.join(str(text).split())[:MAX_TITLE]


# ------------------------------------------------------------ detection

def type_for_name(name):
    """Type announced by a file name; refused when the extension is not a supported specification format."""
    suffix = Path(str(name)).suffix.lower()
    if suffix in ('.doc', '.ppt', '.xls'):
        fail('DOCUMENT_TYPE', 'Legacy binary Office files are not read: save the document as .docx, .pptx or .xlsx')
    if suffix in ('.docm', '.pptm', '.xlsm', '.dotm', '.potm', '.xltm'):
        fail('DOCUMENT_TYPE', 'Macro-enabled Office files are refused: save the document without macros')
    if suffix not in EXTENSIONS:
        fail('DOCUMENT_TYPE', 'Supported documents: ' + ', '.join(sorted(EXTENSIONS)))
    return EXTENSIONS[suffix]


def decode_text(body):
    """(text, encoding). A BOM decides; otherwise UTF-8, then Windows-1252 (reported). NUL bytes: not text."""
    if body.startswith(b'\xef\xbb\xbf'):
        try:
            return body[3:].decode('utf-8'), 'utf-8-bom'
        except UnicodeError:
            fail('DOCUMENT_ENCODING', 'The UTF-8 byte order mark announces UTF-8, but the content is not UTF-8')
    for bom, codec, label in ((b'\xff\xfe', 'utf-16-le', 'utf-16-le-bom'), (b'\xfe\xff', 'utf-16-be', 'utf-16-be-bom')):
        if body.startswith(bom):
            try:
                return body[2:].decode(codec), label
            except UnicodeError:
                fail('DOCUMENT_ENCODING', 'The UTF-16 byte order mark does not match the content')
    if b'\x00' in body:
        fail('DOCUMENT_TYPE', 'Binary content: not a text document')
    try:
        return body.decode('utf-8'), 'utf-8'
    except UnicodeError:
        pass
    try:
        return body.decode('cp1252'), 'cp1252'
    except UnicodeError:
        fail('DOCUMENT_ENCODING', 'Text is neither UTF-8 nor Windows-1252')


def _zip(body):
    try:
        z = ZipFile(io.BytesIO(body))
    except (BadZipFile, ValueError, OSError):
        fail('DOCUMENT_TYPE', 'Unreadable ZIP package')
    infos = z.infolist()
    if len(infos) > MAX_MEMBERS:
        fail('DOCUMENT_LIMIT', 'Too many package members')
    total = 0
    for info in infos:
        if info.file_size > 1024 * 1024 and info.file_size > MAX_RATIO * max(info.compress_size, 1):
            fail('DOCUMENT_LIMIT', 'Package member with an implausible compression ratio (refused as a ZIP bomb)')
        if info.filename.lower().endswith(('.xml', '.rels')):
            total += info.file_size
    if total > MAX_TOTAL_XML_BYTES:
        fail('DOCUMENT_LIMIT', 'Package XML exceeds the intake limit')
    return z


def detect(body):
    """Type of a document from its bytes: one of ``TYPES``, ``'text'`` (Markdown, plain text or HTML: the
    content cannot tell Markdown from text) or ``None`` when the content is not a supported format."""
    if b'%PDF-' in body[:1024]:
        return 'pdf'
    if body[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
        # v1.32: a compound file holding an Outlook message is a .msg; any other one is a legacy Office file.
        from .cfb import CompoundFile
        from .email_documents import looks_like_msg
        try:
            return 'msg' if looks_like_msg(CompoundFile(body)) else 'legacy-office'
        except Exception:  # noqa: BLE001 - a malformed compound file is not a message
            return 'legacy-office'
    if body[:4] in (b'PK\x03\x04', b'PK\x05\x06'):
        try:
            z = ZipFile(io.BytesIO(body))
            names = set(z.namelist())
            if 'mimetype' in names and z.getinfo('mimetype').file_size < 200:
                mime = z.read('mimetype').decode('ascii', 'replace').strip()
                return _ODF_MIME.get(mime)
        except (BadZipFile, ValueError, OSError, KeyError, RuntimeError):
            return None
        if 'word/document.xml' in names:
            return 'docx'
        if 'xl/workbook.xml' in names:
            return 'xlsx'
        if any(n.startswith('ppt/') for n in names):
            return 'pptx'
        return None
    if body[:5] == b'{\\rtf':
        return None
    from .email_documents import looks_like_eml
    if looks_like_eml(body):        # v1.32: recognised by its header block, never by its name
        return 'eml'
    try:
        decode_text(body[:65536] if len(body) <= 65536 else body)
    except Exception:  # noqa: BLE001 - any refusal means "not text"
        return None
    return 'text'


def _looks_like_html(text):
    head = text.lstrip('﻿ \t\r\n')[:2048].lower()
    return head.startswith('<') and bool(re.search(r'<(!doctype html|html|head|body|div|p|h[1-6]|table|section|article|span|ul|ol)\b', head))


def check_type(name, body):
    """The type of a named document; refused when the content does not match the extension."""
    announced = type_for_name(name)
    detected = detect(body)
    if detected == 'legacy-office' and announced == 'msg':
        fail('DOCUMENT_TYPE', 'The file content does not match its name (msg expected, compound file without an Outlook message found)')
    if detected == 'legacy-office':
        fail('DOCUMENT_TYPE', 'Legacy binary Office content is not read: save the document as .docx, .pptx or .xlsx')
    if detected is None:
        fail('DOCUMENT_TYPE', 'The content of ' + Path(str(name)).name[:80] + ' is not a supported document')
    if announced in TEXT_TYPES:
        if detected != 'text':
            fail('DOCUMENT_TYPE', 'The file content does not match its name (' + announced + ' expected, ' + detected + ' found)')
        if announced == 'html' and not _looks_like_html(decode_text(body)[0]):
            fail('DOCUMENT_TYPE', 'The file content does not match its name (HTML markup expected)')
        return announced
    if detected != announced:
        found = 'text' if detected == 'text' else detected
        fail('DOCUMENT_TYPE', 'The file content does not match its name (' + announced + ' expected, ' + found + ' found)')
    return announced


def suffix_for(body, name=None):
    """Stored suffix of a source: from the content, the name deciding only within the text family."""
    detected = detect(body)
    if detected == 'text':
        announced = EXTENSIONS.get(Path(str(name or '')).suffix.lower())
        # Text named as a text type keeps that type; otherwise the legacy reading (PowerPoint) refuses it.
        return '.' + announced if announced in TEXT_TYPES else '.pptx'
    if detected in TYPES:
        return '.' + detected
    return '.pptx'


# ------------------------------------------------------------ helpers

def _member(z, name, limit=MAX_XML_BYTES):
    try:
        info = z.getinfo(name)
    except KeyError:
        return None
    if info.file_size > limit:
        fail('DOCUMENT_LIMIT', 'Package part too large: ' + name[:80])
    return z.read(name)


def _xml(z, name, required=True):
    from .architecture_assessment import safe_xml
    payload = _member(z, name)
    if payload is None:
        if required:
            fail('DOCUMENT_TYPE', 'Missing package part: ' + name)
        return None
    try:
        return safe_xml(payload)
    except ValueError:
        fail('DOCUMENT_TYPE', 'XML document type declarations are not accepted')


def _rels(z, part):
    from .chart_data import _rels as chart_rels
    return chart_rels(z, part, 'DOCUMENT_TYPE')


def _result(kind, data, units, *, gaps=None, active=None, visuals=None, encoding=None, charts=None, rows=None, cells=None):
    result = {'type': kind, 'unit_kind': UNIT_KEY[kind], 'sha256': hashlib.sha256(data).hexdigest(), 'units': units,
              'gaps': dict(sorted((gaps or {}).items())), 'active_content': sorted(set(active or [])),
              'visual_candidates': visuals or [], 'charts': charts or {}, 'rows': rows or {}, 'cells': cells or {}}
    if encoding:
        result['encoding'] = encoding
    if len(units) > MAX_UNITS:
        fail('DOCUMENT_LIMIT', 'Too many units in the document')
    return result


def _unit(kind, number, title, raw, not_read=None, **extra):
    """``text`` is the normalized evidence text; ``raw`` the same text with its case (for display only)."""
    unit = {'kind': kind, 'number': number, 'title': _title(title), 'text': normalize(raw), 'raw': ' '.join(raw.split())}
    if not_read:
        unit['not_extracted'] = dict(sorted(not_read.items()))
    unit.update(extra)
    return unit


# ------------------------------------------------------------ plain text and Markdown

def _text_family(body):
    if len(body) > MAX_TEXT_BYTES:
        fail('DOCUMENT_LIMIT', 'Text document larger than 8 MiB')
    text, encoding = decode_text(body)
    return text.replace('\r\n', '\n').replace('\r', '\n'), encoding


def read_txt(body):
    """Plain text: paragraphs (separated by blank lines) grouped in blocks of about ``BLOCK_CHARS`` characters."""
    text, encoding = _text_family(body)
    paragraphs = [p for p in re.split(r'\n[ \t]*\n', text) if p.strip()]
    blocks, current = [], []
    for paragraph in paragraphs:
        if current and len(normalize(' '.join(current + [paragraph]))) > BLOCK_CHARS:
            blocks.append(current)
            current = []
        current.append(paragraph)
    if current:
        blocks.append(current)
    units = [_unit('block', n, block[0].strip().split('\n', 1)[0], ' '.join(block))
             for n, block in enumerate(blocks, 1)]
    if not units:
        fail('DOCUMENT_TYPE', 'The text document is empty')
    return _result('txt', body, units, encoding=encoding)


_ATX = re.compile(r'^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*#*[ \t]*$')
_SETEXT = re.compile(r'^ {0,3}(=+|-+)[ \t]*$')
_FENCE = re.compile(r'^ {0,3}(`{3,}|~{3,})')
_MD_IMAGE = re.compile(r'!\[([^\]]*)\]\([^)]*\)')
_MD_LINK = re.compile(r'\[([^\]]+)\]\([^)]*\)')
_MD_TAG = re.compile(r'<(/?)([A-Za-z][A-Za-z0-9-]*)\b[^>]*>')
_MD_EMPHASIS = re.compile(r'(?<![\w*])(\*{1,3}|_{1,3})(?=\S)(.+?)(?<=\S)\1(?![\w*])')
_MD_TABLE_RULE = re.compile(r'^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*$')


def _md_line(line, gaps, active):
    for alt in _MD_IMAGE.findall(line):
        gaps['picture'] += 1
        if alt.strip():
            gaps['alt_text'] += 1
    line = _MD_IMAGE.sub(' ', line)
    line = _MD_LINK.sub(r'\1', line)
    for closing, tag in _MD_TAG.findall(line):
        tag = tag.lower()
        if not closing and tag == 'script':
            active.add('script')
        elif not closing and tag in ('iframe', 'object', 'embed'):
            gaps['embedded_object'] += 1
        elif not closing and tag == 'img':
            gaps['picture'] += 1
    line = _MD_TAG.sub(' ', line)
    previous = None
    while previous != line:
        previous, line = line, _MD_EMPHASIS.sub(r'\2', line)
    line = line.replace('`', '')
    stripped = line.strip()
    if stripped.startswith('|') or stripped.endswith('|'):
        line = ' | '.join(cell.strip() for cell in stripped.strip('|').split('|'))
    return line


def read_md(body):
    """Markdown: sections delimited by ATX (``#``) and setext headings outside fenced code. Markup is removed
    (heading marks, emphasis, link targets, table rules); pictures and embedded HTML objects are not read."""
    text, encoding = _text_family(body)
    lines = text.split('\n')
    gaps, active = defaultdict(int), set()
    sections, current, title = [], [], ''
    fence = None
    in_comment = False

    def close():
        if any(x.strip() for x in current):
            sections.append((title, list(current), dict(unit_gaps)))
        current.clear()
        unit_gaps.clear()
    unit_gaps = defaultdict(int)
    index = 0
    while index < len(lines):
        raw = lines[index]
        index += 1
        if fence:
            if raw.strip().startswith(fence):
                fence = None
            else:
                current.append(raw)
            continue
        if in_comment:
            if '-->' in raw:
                in_comment = False
                raw = raw.split('-->', 1)[1]
            else:
                continue
        raw = re.sub(r'<!--.*?-->', ' ', raw)
        if '<!--' in raw:
            raw, in_comment = raw.split('<!--', 1)[0], True
        m = _FENCE.match(raw)
        if m:
            fence = m.group(1)[0] * 3
            continue
        heading = _ATX.match(raw)
        nxt = lines[index] if index < len(lines) else ''
        if heading and heading.group(1):
            close()
            title = _md_line(heading.group(2) or '', unit_gaps, active)
            current.append(title)
            continue
        if raw.strip() and _SETEXT.match(nxt) and '|' not in raw and not raw.lstrip().startswith(('-', '*', '+', '>', '|')):
            close()
            title = _md_line(raw, unit_gaps, active)
            current.append(title)
            index += 1
            continue
        if '|' in raw and _MD_TABLE_RULE.match(raw):
            continue
        current.append(_md_line(raw.lstrip('> ') if raw.lstrip().startswith('>') else raw, unit_gaps, active))
    close()
    units = []
    for number, (heading, body_lines, counts) in enumerate(sections, 1):
        units.append(_unit('section', number, heading or next((x.strip() for x in body_lines if x.strip()), ''),
                           ' '.join(body_lines), {k: v for k, v in counts.items() if v}))
    if not units:
        fail('DOCUMENT_TYPE', 'The Markdown document is empty')
    return _result('md', body, units, active=active, encoding=encoding)


# ------------------------------------------------------------ HTML

_VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}
_BLOCK = {'p', 'div', 'li', 'ul', 'ol', 'dl', 'dt', 'dd', 'tr', 'table', 'thead', 'tbody', 'tfoot', 'section', 'article',
          'header', 'footer', 'main', 'nav', 'aside', 'blockquote', 'pre', 'hr', 'br', 'figure', 'figcaption', 'caption',
          'address', 'details', 'summary', 'form', 'fieldset', 'legend', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6'}
# Elements whose content is never read; the value is the gap kind (None: not content, not reported).
_SKIP = {'script': 'script', 'style': None, 'template': 'template', 'noscript': None, 'iframe': 'embedded_object',
         'frame': 'embedded_object', 'object': 'embedded_object', 'applet': 'embedded_object', 'svg': 'vector_drawing',
         'math': 'formula', 'canvas': 'canvas', 'video': 'media', 'audio': 'media', 'select': None, 'textarea': None,
         'title': None, 'head': None}


class _HTMLText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sections = []           # [title, [parts], gaps]
        self.current = ['', [], defaultdict(int)]
        self.skip = None             # (tag, depth)
        self.heading = None          # parts of the heading being read
        self.title = ''
        self.in_title = False
        self.active = set()
        self.doc_gaps = defaultdict(int)
        self.depth = 0

    def _attrs(self, tag, attrs):
        for key, value in attrs:
            key = (key or '').lower()
            value = (value or '').strip().lower()
            if key.startswith('on'):
                self.active.add('event_handler')
            if key in ('href', 'src', 'action', 'formaction') and value.replace(' ', '').startswith(('javascript:', 'vbscript:')):
                self.active.add('script_url')
        if tag == 'meta' and any((k or '').lower() == 'http-equiv' and (v or '').lower() == 'refresh' for k, v in attrs):
            self.active.add('meta_refresh')

    def _hidden(self, attrs):
        for key, value in attrs:
            key, value = (key or '').lower(), (value or '').replace(' ', '').lower()
            if key == 'hidden' or (key == 'style' and ('display:none' in value or 'visibility:hidden' in value)) \
                    or (key == 'aria-hidden' and value == 'true'):
                return True
        return False

    def _gap(self, kind):
        if kind:
            self.current[2][kind] += 1

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        self._attrs(tag, attrs)
        if self.skip:
            if tag == self.skip[0] and tag not in _VOID:
                self.skip = (tag, self.skip[1] + 1)
            return
        self.depth += 1
        if self.depth > MAX_HTML_DEPTH:
            fail('DOCUMENT_LIMIT', 'HTML nested too deeply')
        if tag == 'title':
            self.in_title = True
        if tag in _SKIP or (self._hidden(attrs) and tag not in _VOID):
            if tag in _SKIP:
                if tag == 'script':
                    self.active.add('script')
                else:
                    self._gap(_SKIP[tag])
            else:
                self._gap('hidden_content')
            if tag not in _VOID:
                self.skip = (tag, 1)
            return
        if tag == 'img':
            self._gap('picture')
            if any((k or '').lower() == 'alt' and (v or '').strip() for k, v in attrs):
                self._gap('alt_text')
        elif tag == 'embed':
            self._gap('embedded_object')
        elif tag == 'base':
            self.doc_gaps['base_url'] += 1
        if re.fullmatch(r'h[1-6]', tag):
            self._close()
            self.heading = []
        if tag in _BLOCK:
            self._add('\n')
        elif tag in ('td', 'th'):
            self._add(' | ')

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower()
        self._attrs(tag, attrs)
        if self.skip:
            return
        if tag == 'img':
            self._gap('picture')
            if any((k or '').lower() == 'alt' and (v or '').strip() for k, v in attrs):
                self._gap('alt_text')
        elif tag in _SKIP and _SKIP[tag]:
            self._gap(_SKIP[tag])
        elif tag in ('embed', 'iframe', 'object'):
            self._gap('embedded_object')
        if tag in _BLOCK:
            self._add('\n')

    def handle_endtag(self, tag):
        tag = tag.lower()
        if self.skip:
            if tag == self.skip[0]:
                depth = self.skip[1] - 1
                self.skip = (tag, depth) if depth else None
                if not depth:
                    self.depth = max(0, self.depth - 1)
            return
        self.depth = max(0, self.depth - 1)
        if tag == 'title':
            self.in_title = False
        if re.fullmatch(r'h[1-6]', tag) and self.heading is not None:
            self.current[0] = ''.join(self.heading)
            self.heading = None
        if tag in _BLOCK:
            self._add('\n')

    def handle_data(self, data):
        if self.in_title and not self.skip:
            self.title += data
            return
        if self.skip:
            return
        self._add(data)

    def handle_comment(self, data):
        pass

    def handle_pi(self, data):
        pass

    def unknown_decl(self, data):
        pass

    def _add(self, text):
        self.current[1].append(text)
        if self.heading is not None:
            self.heading.append(text)

    def _close(self):
        if normalize(''.join(self.current[1])):
            self.sections.append(self.current)
        elif self.current[2]:  # gaps of an empty leading section stay visible on the next one
            carry = self.current[2]
            self.current = ['', [], carry]
            return
        self.current = ['', [], defaultdict(int)]

    def finish(self):
        self.close()
        self._close()
        return self.sections


def _html_cells(parts):
    """Rows of a table become lines whose cells are separated by `` | `` (leading separator removed)."""
    lines = []
    for line in ''.join(parts).split('\n'):
        line = ' '.join(line.split())
        if line.startswith('| '):
            line = line[2:]
        lines.append(line)
    return ' '.join(x for x in lines if x)


def read_html(body):
    """HTML (wiki and Confluence exports): sections delimited by ``h1``-``h6``; table cells separated by `` | ``.
    Scripts, styles, frames, objects, SVG, canvases, media and hidden elements are not read; no resource is
    fetched (pictures, stylesheets and links stay unresolved); event handlers and script URLs are reported."""
    text, encoding = _text_family(body)
    if not _looks_like_html(text):
        fail('DOCUMENT_TYPE', 'HTML markup expected')
    parser = _HTMLText()
    try:
        parser.feed(text)
        sections = parser.finish()
    except (AssertionError, ValueError, RecursionError):
        fail('DOCUMENT_TYPE', 'Unreadable HTML')
    units = []
    for number, (heading, parts, counts) in enumerate(sections, 1):
        flat = _html_cells(parts)
        units.append(_unit('section', number, heading or (parser.title if number == 1 else '') or flat,
                           flat, {k: v for k, v in counts.items() if v}))
    if not units:
        fail('DOCUMENT_TYPE', 'The HTML document carries no readable text')
    return _result('html', body, units, gaps=dict(parser.doc_gaps), active=parser.active, encoding=encoding)


# ------------------------------------------------------------ OpenDocument

def _odf_text(node, gaps):
    """Text of an ODF paragraph: spaces (``text:s``), tabs and line breaks kept as spaces; notes, annotations,
    frames and hidden text are not part of it (counted)."""
    parts = [node.text or '']
    for child in node:
        tag = child.tag
        if tag == _TEXT + 's':
            try:
                parts.append(' ' * max(1, min(int(child.get(_TEXT + 'c', '1')), 1000)))
            except ValueError:
                parts.append(' ')
        elif tag in (_TEXT + 'tab', _TEXT + 'line-break'):
            parts.append(' ')
        elif tag == _TEXT + 'note':
            gaps['footnote'] += 1
        elif tag == _OFFICE + 'annotation':
            gaps['comment'] += 1
        elif tag in (_TEXT + 'hidden-text', _TEXT + 'hidden-paragraph'):
            gaps['hidden_text'] += 1
        elif tag in (_DRAW + 'frame', _DRAW + 'a', _DRAW + 'custom-shape', _DRAW + 'g'):
            pass   # frames are walked separately
        elif tag == _OFFICE + 'annotation-end':
            pass
        else:
            parts.append(_odf_text(child, gaps))
        parts.append(child.tail or '')
    return ''.join(parts)


def _frames(node):
    """Top-level drawing elements below ``node`` (not inside another one)."""
    for child in node:
        if child.tag in (_DRAW + 'frame', _DRAW + 'custom-shape', _DRAW + 'g', _DRAW + 'rect', _DRAW + 'ellipse'):
            yield child
        elif child.tag not in (_TEXT + 'note', _OFFICE + 'annotation'):
            yield from _frames(child)


class _ODFWalker:
    """Collects paragraphs into units and counts what is not read (pictures, objects, notes...)."""

    def __init__(self, z, location_key):
        self.z = z
        self.key = location_key
        self.visuals = []

    def drawing(self, node, number, gaps, out):
        """A frame or shape: text boxes and shape text are read, pictures and objects are not."""
        tag = node.tag
        if tag == _DRAW + 'g':
            for child in _frames(node):
                self.drawing(child, number, gaps, out)
            return
        alt = ' '.join(''.join(x.itertext()) for x in node if x.tag in (_SVG + 'desc', _SVG + 'title')).strip()
        handled = False
        for child in node:
            if child.tag == _DRAW + 'image':
                handled = True
                gaps['picture'] += 1
                if alt:
                    gaps['alt_text'] += 1
                href = child.get(_XLINK + 'href', '')
                if href and not re.match(r'^[a-z][a-z0-9+.-]*:', href, re.I) and not href.startswith('/'):
                    self.visuals.append({'location': {self.key: number}, 'part': posixpath.normpath(href.lstrip('./')),
                                         'alt': alt})
                elif href:
                    self.visuals.append({'location': {self.key: number}, 'external': True})
            elif child.tag in (_DRAW + 'object', _DRAW + 'object-ole'):
                handled = True
                gaps['embedded_object' if child.tag == _DRAW + 'object-ole' else 'chart_or_object'] += 1
            elif child.tag == _DRAW + 'text-box':
                handled = True
                self.paragraphs(child, number, gaps, out)
            elif child.tag in (_TEXT + 'p', _TEXT + 'h', _TEXT + 'list'):
                handled = True
                self.paragraphs(node, number, gaps, out)
                break
            elif child.tag == _TABLE + 'table':
                handled = True
                self.paragraphs(child, number, gaps, out)
            elif child.tag == _DRAW + 'plugin':
                handled = True
                gaps['media'] += 1
        if not handled and tag in (_DRAW + 'custom-shape', _DRAW + 'rect', _DRAW + 'ellipse'):
            gaps['shape'] += 1

    def paragraphs(self, node, number, gaps, out):
        for child in node:
            tag = child.tag
            if tag in (_TEXT + 'p', _TEXT + 'h'):
                out.append(_odf_text(child, gaps))
                for frame in _frames(child):
                    self.drawing(frame, number, gaps, out)
            elif tag in (_DRAW + 'frame', _DRAW + 'custom-shape', _DRAW + 'g', _DRAW + 'rect', _DRAW + 'ellipse'):
                self.drawing(child, number, gaps, out)
            elif tag in (_TEXT + 'tracked-changes', _OFFICE + 'forms', _TEXT + 'sequence-decls', _TABLE + 'table-columns',
                         _TABLE + 'table-column', _OFFICE + 'annotation'):
                if tag == _OFFICE + 'annotation':
                    gaps['comment'] += 1
            elif tag == _PRES + 'notes':
                if normalize(' '.join(child.itertext())):
                    gaps['speaker_notes'] += 1
            else:
                self.paragraphs(child, number, gaps, out)


def _odf(body, kind):
    z = _zip(body)
    mime = (_member(z, 'mimetype', 200) or b'').decode('ascii', 'replace').strip()
    if _ODF_MIME.get(mime) != kind:
        fail('DOCUMENT_TYPE', 'OpenDocument type does not match')
    active = set()
    names = z.namelist()
    if any(n.startswith(('Basic/', 'Scripts/')) and not n.endswith('/') for n in names):
        active.add('macros')
    root = _xml(z, 'content.xml')
    styles = {}
    for style in root.iter(_STYLE + 'style'):
        props = {}
        for child in style:
            props.update(child.attrib)
        styles[style.get(_STYLE + 'name')] = props
    gaps = {}
    styles_root = _xml(z, 'styles.xml', required=False)
    if styles_root is not None:
        for tag in ('header', 'footer', 'header-left', 'footer-left'):
            if any(normalize(''.join(x.itertext())) for x in styles_root.iter(_STYLE + tag)):
                gaps['header_footer'] = 1
                break
    body_node = root.find(_OFFICE + 'body')
    if body_node is None:
        fail('DOCUMENT_TYPE', 'OpenDocument content without a body')
    return z, root, body_node, styles, gaps, active


def read_odt(body):
    """OpenDocument text: sections delimited by headings (``text:h``), as DOCX sections are."""
    z, _root, body_node, _styles, gaps, active = _odf(body, 'odt')
    text_node = body_node.find(_OFFICE + 'text')
    if text_node is None:
        fail('DOCUMENT_TYPE', 'OpenDocument text without a text body')
    walker = _ODFWalker(z, 'section')
    sections = []            # (title, parts, gaps)
    state = {'title': '', 'parts': [], 'gaps': defaultdict(int)}

    def close():
        if normalize(' '.join(state['parts'])):
            sections.append((state['title'], state['parts'], state['gaps']))
            state.update(title='', parts=[], gaps=defaultdict(int))

    def walk(node):
        for child in node:
            tag = child.tag
            if tag == _TEXT + 'h':
                close()
                heading = _odf_text(child, state['gaps'])
                state['title'] = heading
                state['parts'].append(heading)
            elif tag == _TEXT + 'p':
                state['parts'].append(_odf_text(child, state['gaps']))
                for frame in _frames(child):
                    walker.drawing(frame, len(sections) + 1, state['gaps'], state['parts'])
            elif tag in (_DRAW + 'frame', _DRAW + 'custom-shape', _DRAW + 'g'):
                walker.drawing(child, len(sections) + 1, state['gaps'], state['parts'])
            elif tag in (_TEXT + 'tracked-changes', _OFFICE + 'forms', _TEXT + 'sequence-decls', _TEXT + 'table-of-content'):
                if tag == _TEXT + 'table-of-content':
                    continue
            elif tag == _OFFICE + 'annotation':
                state['gaps']['comment'] += 1
            else:
                walk(child)
    walk(text_node)
    close()
    units = [_unit('section', n, title or next((p.strip() for p in parts if p.strip()), ''), ' '.join(parts),
                   {k: v for k, v in counts.items() if v}) for n, (title, parts, counts) in enumerate(sections, 1)]
    if not units:
        fail('DOCUMENT_TYPE', 'The OpenDocument text carries no readable text')
    return _result('odt', body, units, gaps=gaps, active=active, visuals=walker.visuals)


def read_odp(body):
    """OpenDocument presentation: one unit per slide (``draw:page``). Hidden slides and speaker notes are not read."""
    z, _root, body_node, styles, gaps, active = _odf(body, 'odp')
    pres = body_node.find(_OFFICE + 'presentation')
    if pres is None:
        fail('DOCUMENT_TYPE', 'OpenDocument presentation without slides')
    walker = _ODFWalker(z, 'slide')
    units = []
    for number, page in enumerate(pres.findall(_DRAW + 'page'), 1):
        counts = defaultdict(int)
        style = styles.get(page.get(_DRAW + 'style-name'), {})
        hidden = (style.get(_PRES + 'visibility') == 'hidden' or page.get(_PRES + 'visibility') == 'hidden')
        title = ''
        for frame in page.iter(_DRAW + 'frame'):
            if frame.get(_PRES + 'class') == 'title':
                title = ' '.join(''.join(p.itertext()) for p in frame.iter(_TEXT + 'p'))
                break
        if hidden:
            units.append(_unit('slide', number, page.get(_DRAW + 'name', ''), '', {'hidden_slide': 1}, hidden=True))
            continue
        parts = []
        walker.paragraphs(page, number, counts, parts)
        units.append(_unit('slide', number, title or page.get(_DRAW + 'name', ''), ' '.join(parts),
                           {k: v for k, v in counts.items() if v}))
    if not units:
        fail('DOCUMENT_TYPE', 'OpenDocument presentation without slides')
    return _result('odp', body, units, gaps=gaps, active=active, visuals=walker.visuals)


def column_letters(index):
    """1 -> A, 27 -> AA."""
    letters = ''
    while index:
        index, rest = divmod(index - 1, 26)
        letters = chr(65 + rest) + letters
    return letters


def column_index(letters):
    value = 0
    for ch in letters:
        value = value * 26 + (ord(ch) - 64)
    return value


class _Sheet:
    """Rows of one sheet; row and cell texts are addressable for evidence (``row``, ``cell``)."""

    def __init__(self, number, budget):
        self.number = number
        self.rows = {}           # row -> {column: text}
        self.gaps = defaultdict(int)
        self.budget = budget

    def put(self, row, column, text):
        text = ' '.join(str(text).split())
        if not text:
            return
        self.budget[0] += 1
        if self.budget[0] > MAX_CELLS:
            fail('DOCUMENT_LIMIT', 'Too many non-empty cells (limit ' + str(MAX_CELLS) + ')')
        self.rows.setdefault(row, {})[column] = text

    def finish(self, kind, name, rows_out, cells_out):
        row_texts = {}
        for row in sorted(self.rows):
            cells = self.rows[row]
            row_texts[row] = ' | '.join(cells[c] for c in sorted(cells))
            rows_out[(self.number, row)] = normalize(row_texts[row])
            for column, text in cells.items():
                cells_out[(self.number, column_letters(column) + str(row))] = normalize(text)
        raw = ' / '.join(row_texts[r] for r in sorted(row_texts))
        preview = [{'row': r, 'text': row_texts[r][:500]} for r in sorted(row_texts)[:200]]
        return _unit('sheet', self.number, name, raw, {k: v for k, v in self.gaps.items() if v},
                     rows=preview, row_count=len(row_texts))


def read_ods(body):
    """OpenDocument spreadsheet: one unit per sheet; hidden sheets, hidden rows and columns are not read; a formula
    is read through its stored value (a formula without one is counted). Cells of a row are joined by `` | ``."""
    z, _root, body_node, styles, gaps, active = _odf(body, 'ods')
    sheet_node = body_node.find(_OFFICE + 'spreadsheet')
    if sheet_node is None:
        fail('DOCUMENT_TYPE', 'OpenDocument spreadsheet without sheets')
    walker = _ODFWalker(z, 'sheet')
    units, rows_out, cells_out, budget = [], {}, {}, [0]
    for number, table in enumerate(sheet_node.findall(_TABLE + 'table'), 1):
        name = table.get(_TABLE + 'name', '')
        style = styles.get(table.get(_TABLE + 'style-name'), {})
        if style.get(_TABLE + 'display') == 'false':
            units.append(_unit('sheet', number, name, '', {'hidden_sheet': 1}, hidden=True, rows=[], row_count=0))
            continue
        sheet = _Sheet(number, budget)
        hidden_columns = set()
        column = 0
        for col in table.iter(_TABLE + 'table-column'):
            try:
                repeat = max(1, min(int(col.get(_TABLE + 'number-columns-repeated', '1')), 16384))
            except ValueError:
                repeat = 1
            if col.get(_TABLE + 'visibility') in ('collapse', 'collapsed', 'filter'):
                hidden_columns.update(range(column + 1, column + repeat + 1))
                sheet.gaps['hidden_column'] += repeat if repeat < 1000 else 1
            column += repeat
        row_number = 0

        def rows(node):
            for child in node:
                if child.tag == _TABLE + 'table-row':
                    yield child
                elif child.tag in (_TABLE + 'table-header-rows', _TABLE + 'table-rows', _TABLE + 'table-row-group'):
                    yield from rows(child)
                elif child.tag == _TABLE + 'shapes':
                    for frame in _frames(child):
                        walker.drawing(frame, number, sheet.gaps, [])
        for row in rows(table):
            try:
                repeat = max(1, int(row.get(_TABLE + 'number-rows-repeated', '1')))
            except ValueError:
                repeat = 1
            values = []
            col = 0
            for cell in row:
                if cell.tag not in (_TABLE + 'table-cell', _TABLE + 'covered-table-cell'):
                    continue
                try:
                    span = max(1, int(cell.get(_TABLE + 'number-columns-repeated', '1')))
                except ValueError:
                    span = 1
                local = defaultdict(int)
                texts = [_odf_text(p, local) for p in cell if p.tag in (_TEXT + 'p', _TEXT + 'h')]
                for frame in _frames(cell):
                    walker.drawing(frame, number, sheet.gaps, [])
                text = ' '.join(t for t in texts if t.strip())
                if not text:
                    for attr in ('value', 'date-value', 'time-value', 'boolean-value', 'string-value'):
                        if cell.get(_OFFICE + attr) is not None:
                            text = cell.get(_OFFICE + attr)
                            break
                if not text and cell.get(_TABLE + 'formula'):
                    sheet.gaps['formula_without_value'] += 1
                for k, v in local.items():
                    sheet.gaps[k] += v
                if text:
                    for i in range(min(span, MAX_ROW_REPEAT)):
                        values.append((col + 1 + i, text))
                col += span
            if row.get(_TABLE + 'visibility') in ('collapse', 'collapsed', 'filter'):
                if values:
                    sheet.gaps['hidden_row'] += min(repeat, MAX_ROW_REPEAT)
                row_number += repeat
                continue
            if values:
                for r in range(row_number + 1, row_number + 1 + min(repeat, MAX_ROW_REPEAT)):
                    for c, text in values:
                        if c in hidden_columns:
                            continue
                        sheet.put(r, c, text)
            row_number += repeat
        units.append(sheet.finish('ods', name, rows_out, cells_out))
    if not units:
        fail('DOCUMENT_TYPE', 'OpenDocument spreadsheet without sheets')
    return _result('ods', body, units, gaps=gaps, active=active, visuals=walker.visuals, rows=rows_out, cells=cells_out)


# ------------------------------------------------------------ XLSX

def _shared_strings(z):
    root = _xml(z, 'xl/sharedStrings.xml', required=False)
    if root is None:
        return []
    strings = []
    for si in root.iter(_S + 'si'):
        parts = []
        for node in si.iter():
            if node.tag == _S + 'rPh':
                continue
            if node.tag == _S + 't':
                parts.append(node.text or '')
        # phonetic runs (rPh) hold their own t: remove them
        phonetic = ''.join(t.text or '' for ph in si.iter(_S + 'rPh') for t in ph.iter(_S + 't'))
        text = ''.join(parts)
        if phonetic and text.endswith(phonetic):
            text = text[:-len(phonetic)]
        strings.append(text)
        if len(strings) > MAX_CELLS:
            fail('DOCUMENT_LIMIT', 'Too many shared strings')
    return strings


# Built-in number formats that are dates or times (ECMA-376 18.8.30, including the East Asian date formats).
_BUILTIN_DATE_FORMATS = {14: 'd', 15: 'd', 16: 'd', 17: 'd', 18: 't', 19: 't', 20: 't', 21: 't', 22: 'dt', 45: 't', 46: 'e',
                         47: 't', **{n: 'd' for n in range(27, 37)}, **{n: 'd' for n in range(50, 59)}}
_EXCEL_MAX_SERIAL = 2958465   # 9999-12-31


def _date_kind(code):
    """'d' (date), 't' (time), 'dt' (both), 'e' (elapsed time: not converted) or None, for a number format code."""
    section = code.split(';', 1)[0]
    if re.search(r'\[(h+|m+|s+)\]', section, re.I):
        return 'e'
    cleaned = re.sub(r'"[^"]*"|\\.|\[[^\]]*\]|_.|\*.', '', section).lower()
    if 'general' in cleaned or not re.search(r'[dmyhs]', cleaned):
        return None
    has_date = bool(re.search(r'[dy]', cleaned)) or (bool(re.search(r'm', cleaned)) and not re.search(r'[hs]', cleaned))
    has_time = bool(re.search(r'[hs]', cleaned))
    return 'dt' if has_date and has_time else 'd' if has_date else 't'


def _xlsx_styles(z):
    """[date kind or None] per cell style index (``cellXfs``), from the workbook's number formats."""
    root = _xml(z, 'xl/styles.xml', required=False)
    if root is None:
        return []
    custom = {}
    formats = root.find(_S + 'numFmts')
    for fmt in formats.findall(_S + 'numFmt') if formats is not None else []:
        try:
            custom[int(fmt.get('numFmtId', '-1'))] = fmt.get('formatCode', '')
        except ValueError:
            continue
    kinds = []
    xfs = root.find(_S + 'cellXfs')
    for xf in xfs.findall(_S + 'xf') if xfs is not None else []:
        try:
            number = int(xf.get('numFmtId', '0'))
        except ValueError:
            number = 0
        kinds.append(_date_kind(custom[number]) if number in custom else _BUILTIN_DATE_FORMATS.get(number))
    return kinds


def excel_date(serial, kind, date1904=False):
    """ISO text of an Excel serial date/time (1900 or 1904 date system); None when it cannot be one."""
    import datetime
    try:
        value = float(serial)
    except (TypeError, ValueError):
        return None
    if kind not in ('d', 't', 'dt') or value != value or value < 0 or value > _EXCEL_MAX_SERIAL:
        return None
    days = int(value)
    seconds = int(round((value - days) * 86400))
    if seconds == 86400:
        days, seconds = days + 1, 0
    if date1904:
        base = datetime.date(1904, 1, 1)
    elif days == 60:
        return None          # 1900-02-29 does not exist (the 1900 leap-year bug of the date system)
    elif days < 60:
        base = datetime.date(1899, 12, 31)
    else:
        base = datetime.date(1899, 12, 30)
    if kind != 't' and days == 0 and not date1904:
        return None
    day = base + datetime.timedelta(days=days)
    clock = '%02d:%02d:%02d' % (seconds // 3600, seconds // 60 % 60, seconds % 60)
    return day.isoformat() if kind == 'd' else clock if kind == 't' else day.isoformat() + 'T' + clock


def _xlsx_drawing(z, sheet_part, sheet, visuals, charts):
    from .chart_data import _resolve, chart_text
    rels = _rels(z, sheet_part)
    for rel_type, target, external in rels.values():
        if external:
            continue
        if rel_type == 'drawing':
            root = _xml(z, target, required=False)
            if root is None:
                continue
            drawing_rels = _rels(z, target)
            for pic in root.iter(_XDR + 'pic'):
                sheet.gaps['picture'] += 1
                descr = pic.find('.//' + _XDR + 'cNvPr')
                alt = ' '.join((descr.get('descr') or '').split()) if descr is not None else ''
                if alt:
                    sheet.gaps['alt_text'] += 1
                for blip in pic.iter(_A + 'blip'):
                    rid = blip.get(_R + 'embed') or blip.get(_R + 'link')
                    rel = drawing_rels.get(rid)
                    if rel and not rel[2] and blip.get(_R + 'embed'):
                        visuals.append({'location': {'sheet': sheet.number}, 'part': rel[1], 'alt': alt[:500]})
                    elif rel:
                        visuals.append({'location': {'sheet': sheet.number}, 'external': True})
            for frame in root.iter(_XDR + 'graphicFrame'):
                for data in frame.iter(_A + 'graphicData'):
                    uri = data.get('uri', '')
                    if uri.endswith('/chart'):
                        ref = next((c for c in data if c.tag.endswith('}chart')), None)
                        unit = _resolve(z, drawing_rels, ref.get(_R + 'id') if ref is not None else None, 'DOCUMENT_TYPE')
                        text = chart_text(unit)
                        if text:
                            charts.setdefault(sheet.number, []).append(text)
                        else:
                            sheet.gaps['chart'] += 1
                    elif uri.endswith('/diagram'):
                        sheet.gaps['diagram'] += 1
                    else:
                        sheet.gaps['embedded_object'] += 1
            for shape in root.iter(_XDR + 'sp'):
                if normalize(''.join(t.text or '' for t in shape.iter(_A + 't'))):
                    sheet.gaps['shape_text'] += 1
        elif rel_type in ('comments', 'threadedComment'):
            root = _xml(z, target, required=False)
            if root is not None:
                count = sum(1 for n in root.iter() if n.tag.endswith('}comment') or n.tag.endswith('}threadedComment'))
                if rel_type == 'comments':
                    sheet.gaps['comment'] += count
        elif rel_type in ('oleObject', 'package'):
            sheet.gaps['embedded_object'] += 1


def read_xlsx(body):
    """Excel workbook: one unit per sheet (workbook order). Values are read as stored (numbers unformatted); a number
    whose format is a date or time also gets its ISO form, ``45611 (2024-11-15)`` (1900 or 1904 date system); a formula is read through its cached value (a formula without one is counted). Hidden sheets,
    rows and columns, comments, pictures, shapes and charts without a cache are not read; macros, data connections and
    external links are reported, never followed. Cells of a row are joined by `` | ``."""
    z = _zip(body)
    names = set(z.namelist())
    active, gaps = set(), {}
    if any(n.lower().endswith('vbaproject.bin') for n in names):
        active.add('macros')
    if 'xl/connections.xml' in names:
        active.add('data_connection')
    external = [n for n in names if n.startswith('xl/externalLinks/') and n.endswith('.xml')]
    if external:
        gaps['external_link'] = len(external)
    workbook = _xml(z, 'xl/workbook.xml')
    rels = _rels(z, 'xl/workbook.xml')
    strings = _shared_strings(z)
    styles = _xlsx_styles(z)
    properties = workbook.find(_S + 'workbookPr')
    date1904 = properties is not None and properties.get('date1904') in ('1', 'true')
    units, rows_out, cells_out, charts, visuals, budget = [], {}, {}, {}, [], [0]
    sheets = workbook.find(_S + 'sheets')
    for number, entry in enumerate(sheets.findall(_S + 'sheet') if sheets is not None else [], 1):
        name = entry.get('name', '')
        state = entry.get('state', 'visible')
        rel = rels.get(entry.get(_R + 'id'))
        if state in ('hidden', 'veryHidden'):
            units.append(_unit('sheet', number, name, '', {'hidden_sheet': 1}, hidden=True, rows=[], row_count=0))
            continue
        if rel is None or rel[2]:
            fail('DOCUMENT_TYPE', 'Workbook sheet without its part')
        if rel[0] != 'worksheet':
            units.append(_unit('sheet', number, name, '', {'chartsheet' if rel[0] == 'chartsheet' else 'not_a_worksheet': 1},
                               rows=[], row_count=0))
            continue
        root = _xml(z, rel[1])
        sheet = _Sheet(number, budget)
        hidden_columns = set()
        for col in root.iter(_S + 'col'):
            if col.get('hidden') in ('1', 'true'):
                try:
                    low, high = int(col.get('min', '0')), int(col.get('max', '0'))
                except ValueError:
                    continue
                high = min(high, 16384)
                hidden_columns.update(range(low, high + 1))
                sheet.gaps['hidden_column'] += max(0, high - low + 1)
        data = root.find(_S + 'sheetData')
        last_row = 0
        for row in data.findall(_S + 'row') if data is not None else []:
            try:
                row_number = int(row.get('r') or last_row + 1)
            except ValueError:
                row_number = last_row + 1
            last_row = row_number
            hidden_row = row.get('hidden') in ('1', 'true')
            last_col = 0
            had_value = False
            for cell in row.findall(_S + 'c'):
                ref = cell.get('r') or ''
                match = _CELL.match(ref)
                col = column_index(match.group(1)) if match else last_col + 1
                last_col = col
                kind = cell.get('t', 'n')
                v = cell.find(_S + 'v')
                formula = cell.find(_S + 'f')
                if kind == 'inlineStr':
                    text = ''.join(t.text or '' for t in cell.iter(_S + 't'))
                elif v is None or v.text is None:
                    text = ''
                    if formula is not None:
                        sheet.gaps['formula_without_value'] += 1
                elif kind == 's':
                    try:
                        text = strings[int(v.text)]
                    except (ValueError, IndexError):
                        fail('DOCUMENT_TYPE', 'Cell refers to a missing shared string')
                elif kind == 'b':
                    text = 'TRUE' if v.text.strip() == '1' else 'FALSE'
                else:
                    text = v.text
                    if kind == 'n' and styles:
                        # A number shown as a date or time: the stored serial, then its ISO form (``raw (formatted)``).
                        try:
                            style = styles[int(cell.get('s', '0'))]
                        except (ValueError, IndexError):
                            style = None
                        formatted = excel_date(v.text, style, date1904) if style else None
                        if formatted:
                            text = v.text + ' (' + formatted + ')'
                if not str(text).strip():
                    continue
                had_value = True
                if hidden_row or col in hidden_columns:
                    continue
                sheet.put(row_number, col, text)
            if hidden_row and had_value:
                sheet.gaps['hidden_row'] += 1
        _xlsx_drawing(z, rel[1], sheet, visuals, charts)
        units.append(sheet.finish('xlsx', name, rows_out, cells_out))
    if not units:
        fail('DOCUMENT_TYPE', 'Workbook without sheets')
    return _result('xlsx', body, units, gaps=gaps, active=active, visuals=visuals, charts=charts, rows=rows_out,
                   cells=cells_out)


# ------------------------------------------------------------ delegations (unchanged readers)

def _with_path(body, kind, reader):
    with tempfile.TemporaryDirectory(prefix='iaf-intake-') as folder:
        path = Path(folder) / ('source.' + kind)
        path.write_bytes(body)
        return reader(path)


def _read_pptx(path):
    from .architecture_assessment import extract_chart_text, extract_slide_text, slide_inventory
    slides = extract_slide_text(path)
    charts = extract_chart_text(path)
    inventory = slide_inventory(path)
    units = []
    for number, text in sorted(slides.items()):
        row = inventory['slides'][number]
        counts = dict(row['not_extracted'])
        if row['notes_status'] != 'NONE':
            counts['speaker_notes'] = 1
        extra = {'hidden': True} if row['hidden'] else {}
        units.append(_unit('slide', number, '', text, counts, **extra))
    gaps = {'master_or_layout_text': len(inventory['master_or_layout_text'])} if inventory['master_or_layout_text'] else {}
    return _result('pptx', path.read_bytes(), units, gaps=gaps, charts=charts)


def _docx_counts(path):
    """Per section (numbering of ``llm_assist._docx_sections``): pictures, other drawings and embedded objects."""
    from .architecture_assessment import safe_xml
    counts = defaultdict(lambda: defaultdict(int))
    doc_gaps, active = {}, set()
    with ZipFile(path) as z:
        names = set(z.namelist())
        root = safe_xml(_member(z, 'word/document.xml'))
        number, has_text = 1, False
        for paragraph in root.iter(_W + 'p'):
            text = ' '.join(n.text or '' for n in paragraph.iter() if n.tag == _W + 't').strip()
            style = paragraph.find('.//' + _W + 'pStyle')
            is_heading = style is not None and str(style.get(_W + 'val', '')).lower().startswith(('heading', 'titre'))
            if is_heading and has_text:
                number += 1
                has_text = False
            if text:
                has_text = True
            for drawing in paragraph.iter(_W + 'drawing'):
                uris = [d.get('uri', '') for d in drawing.iter(_A + 'graphicData')]
                if any(u.endswith('/chart') for u in uris):
                    continue   # charts: read from their cache by chart_data; unread ones are reported there
                if any(True for _ in drawing.iter(_A + 'blip')):
                    counts[number]['picture'] += 1
                elif any(u.endswith('/diagram') for u in uris):
                    counts[number]['diagram'] += 1
                else:
                    counts[number]['drawing'] += 1
            for _obj in paragraph.iter(_W + 'object'):
                counts[number]['embedded_object'] += 1
        if any(re.fullmatch(r'word/(header|footer)[0-9]*\.xml', n) for n in names):
            doc_gaps['header_footer'] = 1
        if 'word/footnotes.xml' in names or 'word/endnotes.xml' in names:
            doc_gaps['footnotes'] = 1
        if 'word/comments.xml' in names:
            doc_gaps['comments'] = 1
        if any(n.lower().endswith('vbaproject.bin') for n in names):
            active.add('macros')
    return counts, doc_gaps, active


def _read_docx(path):
    from .chart_data import chart_units, texts_by_location
    from .llm_assist import _docx_sections
    sections = _docx_sections(path)
    units_charts = chart_units(path)
    charts = texts_by_location(units_charts, 'section')
    counts, doc_gaps, active = _docx_counts(path)
    for unit in units_charts:
        if unit.get('status') != 'READ':
            counts[unit['location']['section']]['chart'] += 1
    units = [_unit('section', n, '', t, dict(counts.get(n, {}))) for n, t in sorted(sections.items())]
    return _result('docx', path.read_bytes(), units, gaps=doc_gaps, active=active, charts=charts)


def _read_pdf(path):
    from .pdf_text import page_gaps, read as read_pdf
    parsed = read_pdf(path)
    units = []
    for page in parsed['pages']:
        counts = page_gaps(page)
        extra = {'likely_scanned': True} if not page['text'] and (page['images'] or page['inline_images']) else {}
        units.append(_unit('page', page['number'], '', page['text'], counts, **extra))
    return _result('pdf', path.read_bytes(), units, active=parsed['active_content'])


READERS = {'md': read_md, 'txt': read_txt, 'html': read_html, 'odt': read_odt, 'odp': read_odp, 'ods': read_ods,
           'xlsx': read_xlsx}


def _read_bytes(body, kind, depth=0, budget=None):
    """One document of a known type; ``depth`` and ``budget`` bound the attachments of email messages (v1.32)."""
    if kind in EMAIL_TYPES:
        from .email_documents import read_eml, read_msg
        try:
            return (read_eml if kind == 'eml' else read_msg)(body, depth, budget)
        except (BadZipFile, ElementTree.ParseError, KeyError, RuntimeError, EOFError, OSError) as exc:
            fail('DOCUMENT_TYPE', 'Document could not be parsed: ' + type(exc).__name__)
    if kind in READERS:
        try:
            return READERS[kind](body)
        except (BadZipFile, ElementTree.ParseError, KeyError, RuntimeError, EOFError, OSError) as exc:
            fail('DOCUMENT_TYPE', 'Document could not be parsed: ' + type(exc).__name__)
    reader = {'pptx': _read_pptx, 'docx': _read_docx, 'pdf': _read_pdf}[kind]
    try:
        return _with_path(body, kind, reader)
    except (BadZipFile, ElementTree.ParseError, KeyError, RuntimeError, EOFError) as exc:
        fail('DOCUMENT_TYPE', 'Document could not be parsed: ' + type(exc).__name__)


def read(source, kind=None):
    """Parse a document (path or bytes) into the unit model. ``kind``: the type (default: the path's suffix)."""
    if isinstance(source, (bytes, bytearray)):
        body = bytes(source)
        if kind is None:
            fail('DOCUMENT_TYPE', 'Document type required')
    else:
        path = Path(source)
        if not path.is_file():
            fail('DOCUMENT_TYPE', 'Missing document')
        if path.stat().st_size > MAX_SOURCE_BYTES:
            fail('DOCUMENT_LIMIT', 'Document larger than 30 MiB')
        kind = kind or EXTENSIONS.get(path.suffix.lower())
        body = path.read_bytes()
    if kind not in TYPES:
        fail('DOCUMENT_TYPE', 'Supported documents: ' + ', '.join(sorted(EXTENSIONS)))
    if len(body) > MAX_SOURCE_BYTES:
        fail('DOCUMENT_LIMIT', 'Document larger than 30 MiB')
    if kind in EMAIL_TYPES:
        # Review F-01: an email is read as the intake keeps it, without its Bcc (gap ``bcc_removed_at_intake``);
        # its SHA-256 is the one of these bytes.
        from .email_documents import without_bcc
        body = without_bcc(body)[0]
    return _read_bytes(body, kind)


# ------------------------------------------------------------ views for the entry points

def evidence_texts(parsed):
    """{location: normalized text} the evidence check uses: (number,) per unit, (number, 'row', n) and
    (number, 'cell', 'B3') for sheets."""
    texts = {(u['number'],): u['text'] for u in parsed['units']}
    for (number, row), text in parsed['rows'].items():
        texts[(number, 'row', row)] = text
    for (number, cell), text in parsed['cells'].items():
        texts[(number, 'cell', cell)] = text
    return texts


def preview(parsed, limit=5000):
    """The preview answer of a non-PowerPoint, non-PDF source (and the unit view of every type)."""
    units = []
    for unit in parsed['units']:
        row = {'number': unit['number'], 'kind': unit['kind'], 'text': unit['text'][:limit],
               'truncated': len(unit['text']) > limit}
        if unit['title']:
            row['title'] = unit['title']
        for key in ('not_extracted', 'hidden', 'likely_scanned', 'rows', 'row_count'):
            if key in unit:
                row[key] = unit[key]
        if not unit['text']:
            row['no_text'] = True
        if parsed['charts'].get(unit['number']):
            row['charts'] = [t[:limit] for t in parsed['charts'][unit['number']]]
        units.append(row)
    answer = {'source_sha256': parsed['sha256'], 'type': parsed['type'], 'unit_kind': parsed['unit_kind'], 'units': units,
              'visual_content': 'NOT_EXTRACTED', 'interpretation': 'NOT_PERFORMED'}
    if parsed['gaps']:
        answer['document_gaps'] = parsed['gaps']
    if parsed['active_content']:
        answer['active_content'] = parsed['active_content']
    if parsed.get('encoding'):
        answer['encoding'] = parsed['encoding']
    if parsed['type'] in EMAIL_TYPES:
        # v1.32: the header fields as data (the Bcc is removed at intake), and each attachment with its own units and gaps.
        answer['email'] = dict(parsed['email'])
        if parsed.get('signature'):
            answer['signature'] = parsed['signature']
        answer['attachments'] = [_attachment_preview(row, limit) for row in parsed['attachments']]
    return answer


def _attachment_preview(row, limit):
    out = {k: row[k] for k in ('number', 'name', 'media_type', 'bytes', 'status', 'reason', 'detail', 'type', 'unit_kind',
                               'inline', 'embedded_message') if k in row}
    if row.get('document'):
        out['preview'] = preview(row['document'], limit)
    return out


def _gap_rows(parsed):
    return [{'location': {parsed['unit_kind']: u['number']}, 'hidden': bool(u.get('hidden')), 'no_text': not u['text'],
             'not_extracted': u.get('not_extracted', {})}
            for u in parsed['units'] if u.get('not_extracted') or not u['text'] or u.get('hidden')]


def report_gaps(parsed):
    """Rows for the evidence report: units carrying content not read, plus the document-level gaps. v1.32: for an
    email, also each attachment not read (``attachment_<reason>``), the units of the attachments read that carry
    content not read, and their document-level gaps, at their attachment location."""
    rows = _gap_rows(parsed)
    if parsed['type'] in EMAIL_TYPES:
        from .email_documents import location_with, walk_attachments
        for path, row in walk_attachments(parsed):
            if row['status'] != 'READ':
                rows.append({'location': location_with(path, {}), 'hidden': False, 'no_text': True,
                             'not_extracted': {'attachment_' + row['reason'].lower(): 1}})
                continue
            doc = row['document']
            if doc['gaps']:
                rows.append({'location': location_with(path, {}), 'hidden': False, 'no_text': False,
                             'not_extracted': dict(doc['gaps'])})
            for inner in _gap_rows(doc):
                rows.append({**inner, 'location': location_with(path, inner['location'])})
    return {'type': parsed['type'], 'units': rows, 'document': parsed['gaps'], 'active_content': parsed['active_content'],
            'encoding': parsed.get('encoding')}


def index_units(parsed):
    """v1.32, email messages: [(location, normalized text)] of every unit with text, the attachments' units included
    (chart texts appended as in the document index), for the LLM document index whose units carry their location."""
    from .email_documents import location_with, walk_attachments
    rows = [({parsed['unit_kind']: u['number']}, u['text']) for u in parsed['units'] if u['text']]
    for path, row in walk_attachments(parsed):
        doc = row.get('document')
        if not doc:
            continue
        for unit in doc['units']:
            if not unit['text']:
                continue
            text = unit['text'] + ''.join(' [chart] ' + t for t in doc['charts'].get(unit['number'], []))
            rows.append((location_with(path, {doc['unit_kind']: unit['number']}), text))
    return rows


def plain_text(parsed):
    """Text for the Design entry: one paragraph per unit, prefixed by its location (the need is never inferred)."""
    if parsed['type'] in EMAIL_TYPES:
        return _email_text(parsed, ())
    lines = []
    for unit in parsed['units']:
        label = unit['kind'] + ' ' + str(unit['number']) + (' — ' + unit['title'] if unit['title'] else '')
        lines.append('[' + label + ']')
        if unit.get('not_extracted'):
            lines.append('(not read: ' + ', '.join(sorted(unit['not_extracted'])) + ')')
        if parsed['type'] in ('xlsx', 'ods') and unit.get('rows'):
            lines.extend('row ' + str(r['row']) + ': ' + r['text'] for r in unit['rows'])
        elif unit['raw']:
            lines.append(unit['raw'])
        lines.append('')
    return '\n'.join(lines).strip()


def _email_text(parsed, path):
    """An email for the Design entry: the header fields (data, never Bcc), the body, then each attachment with
    its units (``[attachment 2, page 3]``) or the reason it was not read."""
    from .email_documents import attachment_label
    prefix = ('attachment ' + attachment_label(path) + ', ') if path else ''
    lines = ['[' + prefix + 'part 1 — headers]']
    labels = dict(SHOWN_FIELDS)
    lines.extend(labels[k] + ': ' + v for k, v in parsed['email'].items())
    if parsed.get('signature'):
        lines.append('(signature present, not verified)')
    lines.append('')
    body = parsed['units'][1]
    lines.append('[' + prefix + 'part 2 — body]')
    if body.get('not_extracted'):
        lines.append('(not read: ' + ', '.join(sorted(body['not_extracted'])) + ')')
    if body['raw']:
        lines.append(body['raw'])
    lines.append('')
    for row in parsed['attachments']:
        here = path + (row['number'],)
        label = 'attachment ' + attachment_label(here) + ' — ' + row['name']
        if row['status'] != 'READ':
            lines.append('[' + label + ': not read, ' + row['reason'] + ']')
            lines.append('')
            continue
        doc = row['document']
        lines.append('[' + label + ' (' + doc['type'] + ', ' + str(len(doc['units'])) + ' × ' + doc['unit_kind'] + ')]')
        if doc['type'] in EMAIL_TYPES:
            lines.append(_email_text(doc, here))
        else:
            for line in plain_text(doc).split('\n'):
                lines.append('[attachment ' + attachment_label(here) + ', ' + line[1:] if line.startswith('[') else line)
        lines.append('')
    return '\n'.join(lines).strip()


SHOWN_FIELDS = (('from', 'From'), ('to', 'To'), ('cc', 'Cc'), ('date', 'Date'), ('subject', 'Subject'))
