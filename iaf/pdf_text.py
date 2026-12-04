"""Minimal, bounded PDF text reader for the intake (stdlib only, no rendering, no OCR).

Why a reader of our own rather than a library: IAF is stdlib-only at runtime, and the intake only
needs the text a common *text* PDF already carries, page by page, so that a quotation can be checked
as an exact substring of a page. This module reads exactly that and reports everything else as not
read. It never executes anything found in the file.

What is read:

- indirect objects found by scanning the file (classic cross-reference tables, cross-reference
  streams and incremental updates need no special handling) and objects stored in object streams;
- the page tree (``/Pages`` -> ``/Kids``), in document order; page numbers are 1-based;
- content streams and form XObjects, decoded with FlateDecode, LZWDecode, ASCIIHexDecode,
  ASCII85Decode or RunLengthDecode (PNG predictors supported);
- the text-showing operators ``Tj``, ``TJ``, ``'`` and ``"``; a positioning operator (``Td``, ``TD``,
  ``Tm``, ``T*``), a new text object or a large ``TJ`` gap separates words;
- characters through the font's ``/ToUnicode`` CMap (``bfchar``/``bfrange``, codespace ranges) when
  present, else the simple-font encodings WinAnsi, MacRoman and Standard with ``/Differences``
  glyph names. Glyphs that cannot be mapped (a composite font without ToUnicode, a symbolic font)
  are counted as ``undecoded_glyphs`` and left out of the text, never guessed.

What is not read, and reported per page: pictures (image XObjects, inline images), vector drawings
(path painting), and pages without extractable text (most often scanned pages). JavaScript, embedded
files, launch actions, forms and annotations are never processed; their presence is reported as
``active_content``. Encrypted PDFs are refused (``PDF_ENCRYPTED``).

Limits are enforced by refusing (``PDF_LIMIT``): file size, page count, object count, nesting depth,
size of each decoded stream and total decoded bytes (decompression-bomb guard).
"""
import hashlib
import re
import struct
import unicodedata
import zlib
from pathlib import Path

from .model import fail

MAX_PDF_BYTES = 30 * 1024 * 1024
MAX_PAGES = 300
MAX_OBJECTS = 50000
MAX_DEPTH = 40
MAX_STREAM_BYTES = 16 * 1024 * 1024        # one decoded stream
MAX_DECODED_TOTAL = 128 * 1024 * 1024      # every decoded stream of one read
MAX_FORM_DEPTH = 6
MAX_CMAP_ENTRIES = 70000
MAX_IMAGE_PIXELS = 40 * 1024 * 1024
WORD_GAP = -200                           # TJ adjustment (thousandths of an em) read as a space

_WS = b'\x00\t\n\x0c\r '
_DELIMS = b'()<>[]{}/%'
_REGULAR = re.compile(rb'[^\x00\t\n\x0c\r ()<>\[\]{}/%]+')
_NUMBER = re.compile(rb'[+-]?(?:\d+\.?\d*|\.\d+)$')
_OBJ = re.compile(rb'(?<![0-9])(\d{1,8})[\x00\t\n\x0c\r ]+(\d{1,5})[\x00\t\n\x0c\r ]+obj(?![^\x00\t\n\x0c\r ()<>\[\]{}/%])')


class Name(str):
    """A PDF name (``/Type``), distinct from a string."""


class Op(str):
    """A bare keyword (``obj``, ``R``) or a content-stream operator (``Tj``)."""


class Ref(tuple):
    @property
    def num(self):
        return self[0]


class Stream:
    __slots__ = ('dict', 'raw')

    def __init__(self, dictionary, raw):
        self.dict = dictionary
        self.raw = raw


class _Parse(Exception):
    pass


# ------------------------------------------------------------ lexer / parser

def _skip(data, pos):
    n = len(data)
    while pos < n:
        c = data[pos]
        if c in _WS:
            pos += 1
        elif c == 0x25:  # % comment
            end = data.find(b'\n', pos)
            end2 = data.find(b'\r', pos)
            ends = [e for e in (end, end2) if e != -1]
            pos = min(ends) + 1 if ends else n
        else:
            break
    return pos


def _literal(data, pos):
    """Literal string starting after '('. Returns (bytes, position after ')')."""
    out = bytearray()
    depth = 1
    n = len(data)
    while pos < n:
        c = data[pos]
        if c == 0x5C:  # backslash
            pos += 1
            if pos >= n:
                break
            e = data[pos]
            simple = {0x6E: 10, 0x72: 13, 0x74: 9, 0x62: 8, 0x66: 12, 0x28: 0x28, 0x29: 0x29, 0x5C: 0x5C}
            if e in simple:
                out.append(simple[e])
                pos += 1
            elif 0x30 <= e <= 0x37:
                digits = data[pos:pos + 3]
                k = 0
                while k < len(digits) and 0x30 <= digits[k] <= 0x37:
                    k += 1
                out.append(int(digits[:k], 8) & 0xFF)
                pos += k
            elif e == 0x0D:
                pos += 2 if data[pos + 1:pos + 2] == b'\n' else 1
            elif e == 0x0A:
                pos += 1
            else:
                out.append(e)
                pos += 1
            continue
        if c == 0x28:
            depth += 1
        elif c == 0x29:
            depth -= 1
            if depth == 0:
                return bytes(out), pos + 1
        out.append(c)
        pos += 1
    raise _Parse('unterminated string')


def _hex(data, pos):
    end = data.find(b'>', pos)
    if end == -1:
        raise _Parse('unterminated hex string')
    digits = re.sub(rb'[^0-9A-Fa-f]', b'', data[pos:end])
    if len(digits) % 2:
        digits += b'0'
    return bytes.fromhex(digits.decode('ascii')), end + 1


def _name(data, pos):
    m = _REGULAR.match(data, pos)
    raw = m.group(0) if m else b''
    if b'#' in raw:
        raw = re.sub(rb'#([0-9A-Fa-f]{2})', lambda x: bytes([int(x.group(1), 16)]), raw)
    return Name(raw.decode('latin-1')), pos + (len(m.group(0)) if m else 0)


def token(data, pos, depth=0):
    """One value or keyword at ``pos``: (value, new position). End of data: (None, -1)."""
    if depth > MAX_DEPTH:
        raise _Parse('nesting too deep')
    pos = _skip(data, pos)
    if pos >= len(data):
        return None, -1
    c = data[pos]
    if c == 0x2F:
        return _name(data, pos + 1)
    if c == 0x28:
        return _literal(data, pos + 1)
    if c == 0x3C:
        if data[pos + 1:pos + 2] == b'<':
            result = {}
            pos += 2
            while True:
                pos = _skip(data, pos)
                if data[pos:pos + 2] == b'>>':
                    return result, pos + 2
                if pos >= len(data):
                    raise _Parse('unterminated dictionary')
                key, pos = token(data, pos, depth + 1)
                if not isinstance(key, Name):
                    raise _Parse('dictionary key is not a name')
                value, pos = value_at(data, pos, depth + 1)
                if pos == -1:
                    raise _Parse('unterminated dictionary')
                result[str(key)] = value
        return _hex(data, pos + 1)
    if c == 0x5B:
        items = []
        pos += 1
        while True:
            pos = _skip(data, pos)
            if pos >= len(data):
                raise _Parse('unterminated array')
            if data[pos] == 0x5D:
                return items, pos + 1
            item, pos = value_at(data, pos, depth + 1)
            if pos == -1:
                raise _Parse('unterminated array')
            items.append(item)
    if c in (0x5D, 0x3E, 0x7B, 0x7D, 0x29):
        return Op(chr(c)), pos + 1
    m = _REGULAR.match(data, pos)
    word = m.group(0)
    end = pos + len(word)
    if _NUMBER.match(word):
        text = word.decode('ascii')
        try:
            return (float(text) if '.' in text else int(text)), end
        except ValueError:
            return 0, end
    if word == b'true':
        return True, end
    if word == b'false':
        return False, end
    if word == b'null':
        return None, end
    return Op(word.decode('latin-1')), end


_REF_TAIL = re.compile(rb'[\x00\t\n\x0c\r ]+(\d{1,5})[\x00\t\n\x0c\r ]+R(?![^\x00\t\n\x0c\r ()<>\[\]{}/%])')


def value_at(data, pos, depth=0):
    """Like ``token`` but folds ``n g R`` into a Ref."""
    value, end = token(data, pos, depth)
    if type(value) is int and end != -1:
        m = _REF_TAIL.match(data, end)
        if m:
            return Ref((value, int(m.group(1)))), m.end()
    return value, end


# ------------------------------------------------------------ filters

class _Budget:
    def __init__(self):
        self.used = 0

    def charge(self, size):
        self.used += size
        if self.used > MAX_DECODED_TOTAL:
            fail('PDF_LIMIT', 'PDF streams decompress beyond the total limit (possible decompression bomb)')


def _inflate(raw):
    engine = zlib.decompressobj()
    try:
        out = engine.decompress(raw, MAX_STREAM_BYTES + 1)
    except zlib.error:
        # Tolerate a damaged tail: keep what decompressed before the error, as readers do.
        engine = zlib.decompressobj()
        out = bytearray()
        for i in range(0, len(raw), 1024):
            try:
                out += engine.decompress(raw[i:i + 1024], MAX_STREAM_BYTES + 1 - len(out))
            except zlib.error:
                break
            if len(out) > MAX_STREAM_BYTES:
                break
        out = bytes(out)
        if not out:
            raise _Parse('corrupt deflate stream')
    if len(out) > MAX_STREAM_BYTES or engine.unconsumed_tail:
        fail('PDF_LIMIT', 'A PDF stream decompresses beyond the per-stream limit (possible decompression bomb)')
    return out


def _lzw(raw, early=1):
    out = bytearray()
    table = [bytes([i]) for i in range(256)] + [b'', b'']
    width, buffer, bits, previous = 9, 0, 0, None
    for byte in raw:
        buffer = (buffer << 8) | byte
        bits += 8
        while bits >= width:
            bits -= width
            code = (buffer >> bits) & ((1 << width) - 1)
            if code == 256:
                table = table[:258]
                width, previous = 9, None
                continue
            if code == 257:
                return bytes(out)
            if code < len(table):
                entry = table[code]
                if previous is not None:
                    table.append(previous + entry[:1])
            elif previous is not None:
                entry = previous + previous[:1]
                table.append(entry)
            else:
                raise _Parse('invalid LZW code')
            out += entry
            if len(out) > MAX_STREAM_BYTES:
                fail('PDF_LIMIT', 'A PDF stream decompresses beyond the per-stream limit (possible decompression bomb)')
            previous = entry
            if len(table) + early >= (1 << width) and width < 12:
                width += 1
    return bytes(out)


def _a85(raw):
    raw = re.sub(rb'[\x00\t\n\x0c\r ]', b'', raw)
    if raw.startswith(b'<~'):
        raw = raw[2:]
    end = raw.find(b'~>')
    if end != -1:
        raw = raw[:end]
    out = bytearray()
    group = []
    for c in raw:
        if c == 0x7A and not group:
            out += b'\0\0\0\0'
            continue
        if not 33 <= c <= 117:
            raise _Parse('invalid ASCII85')
        group.append(c - 33)
        if len(group) == 5:
            value = 0
            for g in group:
                value = value * 85 + g
            out += struct.pack('>I', value & 0xFFFFFFFF)
            group = []
    if group:
        n = len(group)
        group += [84] * (5 - n)
        value = 0
        for g in group:
            value = value * 85 + g
        out += struct.pack('>I', value & 0xFFFFFFFF)[:n - 1]
    return bytes(out)


def _run_length(raw):
    out = bytearray()
    i = 0
    while i < len(raw):
        n = raw[i]
        if n == 128:
            break
        if n < 128:
            out += raw[i + 1:i + 2 + n]
            i += n + 2
        else:
            out += raw[i + 1:i + 2] * (257 - n)
            i += 2
        if len(out) > MAX_STREAM_BYTES:
            fail('PDF_LIMIT', 'A PDF stream decompresses beyond the per-stream limit (possible decompression bomb)')
    return bytes(out)


def _unpredict(data, parms):
    predictor = parms.get('Predictor', 1) if isinstance(parms, dict) else 1
    if predictor in (1, None):
        return data
    if predictor < 10:
        raise _Parse('TIFF predictor not supported')
    colors = parms.get('Colors', 1)
    bpc = parms.get('BitsPerComponent', 8)
    columns = parms.get('Columns', 1)
    if not all(type(v) is int and 0 < v <= 1 << 16 for v in (colors, bpc, columns)):
        raise _Parse('invalid predictor parameters')
    bpp = max(1, colors * bpc // 8)
    row = (colors * bpc * columns + 7) // 8
    out = bytearray()
    prev = bytearray(row)
    for start in range(0, len(data) - row, row + 1):
        kind = data[start]
        line = bytearray(data[start + 1:start + 1 + row])
        for i in range(len(line)):
            left = line[i - bpp] if i >= bpp else 0
            up = prev[i]
            corner = prev[i - bpp] if i >= bpp else 0
            if kind == 1:
                line[i] = (line[i] + left) & 0xFF
            elif kind == 2:
                line[i] = (line[i] + up) & 0xFF
            elif kind == 3:
                line[i] = (line[i] + ((left + up) >> 1)) & 0xFF
            elif kind == 4:
                p = left + up - corner
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - corner)
                line[i] = (line[i] + (left if pa <= pb and pa <= pc else up if pb <= pc else corner)) & 0xFF
        out += line
        prev = line
    return bytes(out)


TEXT_FILTERS = {'FlateDecode': 'flate', 'Fl': 'flate', 'LZWDecode': 'lzw', 'LZW': 'lzw', 'ASCIIHexDecode': 'hex',
                'AHx': 'hex', 'ASCII85Decode': 'a85', 'A85': 'a85', 'RunLengthDecode': 'rl', 'RL': 'rl'}


def _as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


# ------------------------------------------------------------ fonts

_STANDARD_DIFF = {0x27: '’', 0x60: '‘'}
_GLYPHS = {
    'space': ' ', 'exclam': '!', 'quotedbl': '"', 'numbersign': '#', 'dollar': '$', 'percent': '%', 'ampersand': '&',
    'quotesingle': "'", 'parenleft': '(', 'parenright': ')', 'asterisk': '*', 'plus': '+', 'comma': ',', 'hyphen': '-',
    'period': '.', 'slash': '/', 'colon': ':', 'semicolon': ';', 'less': '<', 'equal': '=', 'greater': '>', 'question': '?',
    'at': '@', 'bracketleft': '[', 'backslash': '\\', 'bracketright': ']', 'asciicircum': '^', 'underscore': '_',
    'grave': '`', 'braceleft': '{', 'bar': '|', 'braceright': '}', 'asciitilde': '~', 'quoteleft': '‘',
    'quoteright': '’', 'quotedblleft': '“', 'quotedblright': '”', 'quotesinglbase': '‚',
    'quotedblbase': '„', 'endash': '–', 'emdash': '—', 'bullet': '•', 'ellipsis': '…',
    'Euro': '€', 'germandbls': 'ß', 'ae': 'æ', 'AE': 'Æ', 'oe': 'œ', 'OE': 'Œ',
    'oslash': 'ø', 'Oslash': 'Ø', 'fi': 'fi', 'fl': 'fl', 'ff': 'ff', 'ffi': 'ffi', 'ffl': 'ffl',
    'degree': '°', 'copyright': '©', 'registered': '®', 'trademark': '™', 'section': '§',
    'paragraph': '¶', 'minus': '−', 'multiply': '×', 'divide': '÷', 'arrowright': '→',
    'arrowleft': '←', 'nbspace': ' ', 'guillemotleft': '«', 'guillemotright': '»',
    'periodcentered': '·', 'dagger': '†', 'daggerdbl': '‡', 'perthousand': '‰', 'sterling': '£',
    'yen': '¥', 'cent': '¢', 'mu': 'µ', 'dotlessi': 'ı', 'eth': 'ð', 'Eth': 'Ð',
    'thorn': 'þ', 'Thorn': 'Þ', 'exclamdown': '¡', 'questiondown': '¿', 'plusminus': '±',
    'zero': '0', 'one': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5', 'six': '6', 'seven': '7', 'eight': '8',
    'nine': '9',
}
_ACCENTS = {'acute': 'ACUTE', 'grave': 'GRAVE', 'circumflex': 'CIRCUMFLEX', 'dieresis': 'DIAERESIS', 'tilde': 'TILDE',
            'ring': 'RING ABOVE', 'cedilla': 'CEDILLA', 'caron': 'CARON'}


def glyph_text(name):
    """Unicode text of a glyph name (Adobe Glyph List subset: letters, digits, punctuation, Latin accents,
    uniXXXX / uXXXX[XX]); None when unknown."""
    base = name.split('.', 1)[0].split('_', 1)[0]
    if base in _GLYPHS:
        return _GLYPHS[base]
    if len(base) == 1 and base.isascii() and base.isalpha():
        return base
    m = re.fullmatch(r'uni([0-9A-Fa-f]{4})+', base)
    if m:
        try:
            return ''.join(chr(int(base[i:i + 4], 16)) for i in range(3, len(base), 4))
        except ValueError:
            return None
    m = re.fullmatch(r'u([0-9A-Fa-f]{4,6})', base)
    if m and int(m.group(1), 16) <= 0x10FFFF:
        return chr(int(m.group(1), 16))
    for suffix, accent in _ACCENTS.items():
        if base.endswith(suffix) and len(base) == len(suffix) + 1 and base[0].isascii() and base[0].isalpha():
            letter = base[0]
            case = 'CAPITAL' if letter.isupper() else 'SMALL'
            try:
                return unicodedata.lookup('LATIN %s LETTER %s WITH %s' % (case, letter.upper(), accent))
            except KeyError:
                return None
    return None


class _CMap:
    def __init__(self):
        self.ranges = []      # (lo bytes, hi bytes)
        self.map = {}         # code bytes -> text

    def lengths(self):
        found = {len(lo) for lo, _ in self.ranges} or {len(k) for k in self.map} or {1}
        return sorted(found)

    def decode(self, data):
        text, unknown, i = [], 0, 0
        lengths = self.lengths()
        while i < len(data):
            length = None
            for n in lengths:
                code = data[i:i + n]
                if len(code) != n:
                    continue
                if self.ranges:
                    if any(len(lo) == n and all(lo[k] <= code[k] <= hi[k] for k in range(n)) for lo, hi in self.ranges):
                        length = n
                        break
                elif code in self.map:
                    length = n
                    break
            if length is None:
                length = lengths[0]
            code = data[i:i + length]
            value = self.map.get(code)
            if value is None:
                unknown += 1
            else:
                text.append(value)
            i += length
        return ''.join(text), unknown


def _utf16(raw):
    return raw.decode('utf-16-be', errors='replace') if len(raw) % 2 == 0 else raw.decode('latin-1')


def parse_cmap(data):
    cmap = _CMap()
    pos, operands, count = 0, [], 0
    while True:
        try:
            value, pos = token(data, pos)
        except _Parse:
            break
        if pos == -1:
            break
        if not isinstance(value, Op):
            operands.append(value)
            continue
        if value == 'endcodespacerange':
            pairs = [x for x in operands if isinstance(x, bytes)]
            for lo, hi in zip(pairs[0::2], pairs[1::2]):
                if len(lo) == len(hi) and 1 <= len(lo) <= 4:
                    cmap.ranges.append((lo, hi))
        elif value == 'endbfchar':
            for src, dst in zip(operands[0::2], operands[1::2]):
                if isinstance(src, bytes) and src:
                    if isinstance(dst, bytes):
                        cmap.map[src] = _utf16(dst)
                    elif isinstance(dst, Name) and glyph_text(dst) is not None:
                        cmap.map[src] = glyph_text(dst)
                    count += 1
        elif value == 'endbfrange':
            for k in range(0, len(operands) - 2, 3):
                lo, hi, dst = operands[k:k + 3]
                if not (isinstance(lo, bytes) and isinstance(hi, bytes) and len(lo) == len(hi) and lo):
                    continue
                a, b = int.from_bytes(lo, 'big'), int.from_bytes(hi, 'big')
                if b < a or b - a > 0xFFFF:
                    continue
                count += b - a + 1
                if count > MAX_CMAP_ENTRIES:
                    fail('PDF_LIMIT', 'ToUnicode CMap too large')
                for offset in range(b - a + 1):
                    code = (a + offset).to_bytes(len(lo), 'big')
                    if isinstance(dst, list):
                        if offset < len(dst) and isinstance(dst[offset], bytes):
                            cmap.map[code] = _utf16(dst[offset])
                    elif isinstance(dst, bytes) and dst:
                        start = int.from_bytes(dst, 'big') + offset
                        cmap.map[code] = _utf16(start.to_bytes(len(dst), 'big'))
        if count > MAX_CMAP_ENTRIES:
            fail('PDF_LIMIT', 'ToUnicode CMap too large')
        operands = []
    return cmap


class Font:
    """How one font maps shown bytes to text (see the module doc for what is decoded)."""

    def __init__(self, doc, desc):
        self.cmap = None
        self.table = None
        self.two_byte = False
        self.decodable = True
        desc = desc if isinstance(desc, dict) else {}
        subtype = doc.resolve(desc.get('Subtype'))
        to_unicode = doc.resolve(desc.get('ToUnicode'))
        if isinstance(to_unicode, Stream):
            data = doc.decode(to_unicode)
            if data is not None:
                self.cmap = parse_cmap(data)
        encoding = doc.resolve(desc.get('Encoding'))
        if subtype == 'Type0':
            self.two_byte = True
            if self.cmap is None:
                if isinstance(encoding, Name) and ('UCS2' in encoding or 'UTF16' in encoding):
                    self.table = 'utf16'
                else:
                    self.decodable = False   # Identity-H without ToUnicode: glyph ids, not characters
            return
        base, differences = None, {}
        if isinstance(encoding, Name):
            base = str(encoding)
        elif isinstance(encoding, dict):
            base = doc.resolve(encoding.get('BaseEncoding'))
            code = None
            for item in _as_list(doc.resolve(encoding.get('Differences'))):
                if type(item) is int:
                    code = item
                elif isinstance(item, Name) and code is not None:
                    if 0 <= code <= 255:
                        differences[code] = glyph_text(item)
                    code += 1
        codec = {'WinAnsiEncoding': 'cp1252', 'MacRomanEncoding': 'mac_roman'}.get(str(base) if base else '', 'standard')
        base_font = str(doc.resolve(desc.get('BaseFont')) or '')
        symbolic = any(s in base_font for s in ('Symbol', 'Dingbats', 'Wingdings')) and not differences
        table = {}
        for code in range(256):
            if code in differences:
                table[code] = differences[code]
                continue
            if symbolic:
                table[code] = None
                continue
            if codec == 'standard':
                table[code] = _STANDARD_DIFF.get(code, chr(code) if 32 <= code < 127 else None)
            else:
                try:
                    table[code] = bytes([code]).decode(codec)
                except UnicodeDecodeError:
                    table[code] = None
                if code < 32 and table[code] is not None and code not in (9, 10, 13):
                    table[code] = None
        self.table = table

    def decode(self, data):
        """(text, number of glyphs that could not be mapped)."""
        if self.cmap is not None and self.two_byte:
            return self.cmap.decode(data)
        if self.cmap is not None:   # simple font: ToUnicode first, then the font's own encoding
            out, unknown = [], 0
            for b in data:
                value = self.cmap.map.get(bytes([b]))
                if value is None and isinstance(self.table, dict):
                    value = self.table.get(b)
                if value is None:
                    unknown += 1
                else:
                    out.append(value)
            return ''.join(out), unknown
        if not self.decodable:
            return '', len(data) // 2 if self.two_byte else len(data)
        if self.table == 'utf16':
            return _utf16(data), 0
        return self._table(data)

    def _table(self, data):
        out, unknown = [], 0
        for b in data:
            value = self.table.get(b)
            if value is None:
                unknown += 1
            else:
                out.append(value)
        return ''.join(out), unknown


# ------------------------------------------------------------ document

class Document:
    def __init__(self, data):
        self.data = data
        self.objects = {}
        self.budget = _Budget()
        self.trailers = []
        self.active = set()
        self._fonts = {}
        self._offsets = None
        if b'%PDF-' not in data[:1024]:
            fail('DOCUMENT_TYPE', 'Not a PDF file')
        self._scan()
        self._trailers()
        for trailer in self.trailers:
            if 'Encrypt' in trailer:
                fail('PDF_ENCRYPTED', 'Encrypted PDF: export an unencrypted copy to review it')
        self._object_streams()

    # -- objects
    def _scan(self):
        data, pos, count = self.data, 0, 0
        while True:
            m = _OBJ.search(data, pos)
            if not m:
                break
            count += 1
            if count > MAX_OBJECTS:
                fail('PDF_LIMIT', 'Too many PDF objects')
            num = int(m.group(1))
            try:
                value, end = value_at(data, m.end())
            except _Parse:
                pos = m.end()
                continue
            if end == -1:
                break
            after = _skip(data, end)
            if isinstance(value, dict) and data[after:after + 6] == b'stream':
                start = after + 6
                if data[start:start + 2] == b'\r\n':
                    start += 2
                elif data[start:start + 1] in (b'\n', b'\r'):
                    start += 1
                raw, end = self._stream_data(value, start)
                value = Stream(value, raw)
            self.objects[num] = value
            if isinstance(value, Stream) and value.dict.get('Type') == 'XRef':
                self.trailers.append(value.dict)
            pos = max(end, m.end())

    def _stream_data(self, dictionary, start):
        length = dictionary.get('Length')
        if isinstance(length, Ref):
            length = self._direct_int(length.num)
        if type(length) is int and 0 <= length <= len(self.data) - start:
            tail = _skip(self.data, start + length)
            if self.data[tail:tail + 9] == b'endstream':
                return self.data[start:start + length], tail + 9
        end = self.data.find(b'endstream', start)
        if end == -1:
            return self.data[start:], len(self.data)
        raw = self.data[start:end]
        if raw.endswith(b'\r\n'):
            raw = raw[:-2]
        elif raw.endswith((b'\n', b'\r')):
            raw = raw[:-1]
        return raw, end + 9

    def _direct_int(self, num):
        """Value of ``num 0 obj <int> endobj`` (an indirect stream /Length), possibly defined later in the file."""
        if num in self.objects and type(self.objects[num]) is int:
            return self.objects[num]
        if self._offsets is None:   # one pass over the file, built on first need
            self._offsets = {}
            for m in _OBJ.finditer(self.data):
                self._offsets.setdefault(int(m.group(1)), []).append(m.end())
        for offset in reversed(self._offsets.get(num, [])):
            try:
                value, _ = token(self.data, offset)
            except _Parse:
                continue
            if type(value) is int:
                return value
        return None

    def _trailers(self):
        for m in re.finditer(rb'trailer[\x00\t\n\x0c\r ]*<<', self.data):
            try:
                value, _ = value_at(self.data, m.end() - 2)
            except _Parse:
                continue
            if isinstance(value, dict):
                self.trailers.append(value)

    def _object_streams(self):
        streams = [(n, o) for n, o in sorted(self.objects.items()) if isinstance(o, Stream) and o.dict.get('Type') == 'ObjStm']
        for _num, stream in streams:
            data = self.decode(stream)
            first, n = stream.dict.get('First'), stream.dict.get('N')
            if data is None or type(first) is not int or type(n) is not int or not 0 <= n <= MAX_OBJECTS:
                continue
            header, pos = [], 0
            try:
                for _ in range(2 * n):
                    value, pos = token(data[:first], pos)
                    header.append(value)
            except _Parse:
                continue
            for objnum, offset in zip(header[0::2], header[1::2]):
                if type(objnum) is not int or type(offset) is not int or objnum in self.objects:
                    continue
                if len(self.objects) >= MAX_OBJECTS:
                    fail('PDF_LIMIT', 'Too many PDF objects')
                try:
                    value, _ = value_at(data, first + offset)
                except _Parse:
                    continue
                self.objects[objnum] = value

    def resolve(self, value, depth=0):
        while isinstance(value, Ref):
            depth += 1
            if depth > MAX_DEPTH:
                return None
            value = self.objects.get(value.num)
        return value

    def decode(self, stream):
        """Decoded bytes of a stream with text filters, or None when a filter is not supported or fails."""
        filters = [str(self.resolve(f)) for f in _as_list(self.resolve(stream.dict.get('Filter')))]
        parms = [self.resolve(p) for p in _as_list(self.resolve(stream.dict.get('DecodeParms')))]
        data = stream.raw
        try:
            for i, name in enumerate(filters):
                kind = TEXT_FILTERS.get(name)
                if kind is None:
                    return None
                parm = parms[i] if i < len(parms) and isinstance(parms[i], dict) else {}
                if kind == 'flate':
                    data = _unpredict(_inflate(data), parm)
                elif kind == 'lzw':
                    data = _unpredict(_lzw(data, parm.get('EarlyChange', 1)), parm)
                elif kind == 'hex':
                    data, _ = _hex(data + b'>', 0)
                elif kind == 'a85':
                    data = _a85(data)
                else:
                    data = _run_length(data)
        except _Parse:
            return None
        self.budget.charge(len(data))
        return data

    # -- structure
    def catalog(self):
        for trailer in reversed(self.trailers):
            root = self.resolve(trailer.get('Root'))
            if isinstance(root, dict):
                return root
        for _, obj in sorted(self.objects.items()):
            if isinstance(obj, dict) and obj.get('Type') == 'Catalog':
                return obj
        fail('DOCUMENT_TYPE', 'PDF has no document catalog')

    def pages(self):
        catalog = self.catalog()
        for key in ('AA', 'AcroForm'):
            if key in catalog:
                self.active.add(key)
        names = self.resolve(catalog.get('Names'))
        for key in ('JavaScript', 'EmbeddedFiles'):
            if isinstance(names, dict) and key in names:
                self.active.add(key)
        root = self.resolve(catalog.get('Pages'))
        pages, seen = [], set()
        stack = [(root, None)]
        while stack:
            node, inherited = stack.pop()
            if not isinstance(node, dict) or id(node) in seen:
                continue
            seen.add(id(node))
            resources = self.resolve(node.get('Resources')) if 'Resources' in node else inherited
            kids = self.resolve(node.get('Kids'))
            if node.get('Type') == 'Pages' or (isinstance(kids, list) and node.get('Type') != 'Page'):
                for kid in reversed(kids if isinstance(kids, list) else []):
                    stack.append((self.resolve(kid), resources))
                continue
            if 'AA' in node:
                self.active.add('AA')
            pages.append((node, resources if isinstance(resources, dict) else {}))
            if len(pages) > MAX_PAGES:
                fail('PDF_LIMIT', 'PDF has more than %d pages' % MAX_PAGES)
        if not pages:
            fail('DOCUMENT_TYPE', 'PDF has no readable page')
        for obj in self.objects.values():
            d = obj.dict if isinstance(obj, Stream) else obj
            if isinstance(d, dict):
                for key in ('JavaScript', 'JS', 'EmbeddedFile', 'Launch', 'RichMedia', 'XFA'):
                    if key in d or d.get('S') == key or d.get('Type') == key:
                        self.active.add(key)
        return pages

    def font(self, resources, name):
        fonts = self.resolve(resources.get('Font')) if isinstance(resources, dict) else None
        ref = fonts.get(str(name)) if isinstance(fonts, dict) else None
        key = ref if isinstance(ref, Ref) else id(ref)
        if key not in self._fonts:
            desc = self.resolve(ref)
            self._fonts[key] = Font(self, desc) if isinstance(desc, dict) else None
        return self._fonts[key]


# ------------------------------------------------------------ content streams

_PAINT = {'S', 's', 'f', 'F', 'f*', 'B', 'B*', 'b', 'b*', 'sh'}
_EI = re.compile(rb'[\x00\t\n\x0c\r ]EI(?=[\x00\t\n\x0c\r /\[<(]|$)')


class _Page:
    def __init__(self):
        self.parts = []
        self.images = []          # image XObject streams (in drawing order)
        self.inline_images = 0
        self.vector_paths = 0
        self.undecoded = 0
        self.unreadable_streams = 0

    def sep(self):
        if self.parts and not self.parts[-1].endswith(' '):
            self.parts.append(' ')

    def show(self, font, data):
        if font is None:
            self.undecoded += len(data)
            return
        text, unknown = font.decode(data)
        self.undecoded += unknown
        if text:
            self.parts.append(text)


def _content(doc, resources, data, page, depth, forms):
    pos, operands, fonts = 0, [], [None]
    while True:
        try:
            value, pos = value_at(data, pos)
        except _Parse:
            page.unreadable_streams += 1
            return
        if pos == -1:
            return
        if not isinstance(value, Op):
            operands.append(value)
            if len(operands) > 4096:
                operands = operands[-64:]
            continue
        op = str(value)
        if op == 'BI':
            page.inline_images += 1
            idx = data.find(b'ID', pos)
            m = _EI.search(data, idx + 2) if idx != -1 else None
            if not m:
                return
            pos = m.end()
        elif op == 'q':
            fonts.append(fonts[-1])
        elif op == 'Q':
            if len(fonts) > 1:
                fonts.pop()
        elif op == 'BT':
            page.sep()
        elif op == 'Tf' and len(operands) >= 2:
            fonts[-1] = doc.font(resources, operands[-2])
        elif op == 'Tj' and operands and isinstance(operands[-1], bytes):
            page.show(fonts[-1], operands[-1])
        elif op in ("'", '"') and operands and isinstance(operands[-1], bytes):
            page.sep()
            page.show(fonts[-1], operands[-1])
        elif op == 'TJ' and operands and isinstance(operands[-1], list):
            for item in operands[-1]:
                if isinstance(item, bytes):
                    page.show(fonts[-1], item)
                elif type(item) in (int, float) and item <= WORD_GAP:
                    page.sep()
        elif op in ('Td', 'TD', 'Tm', 'T*'):
            page.sep()
        elif op in _PAINT:
            page.vector_paths += 1
        elif op == 'Do' and operands and isinstance(operands[-1], Name):
            xobjects = doc.resolve(resources.get('XObject')) if isinstance(resources, dict) else None
            ref = xobjects.get(str(operands[-1])) if isinstance(xobjects, dict) else None
            target = doc.resolve(ref)
            if isinstance(target, Stream):
                subtype = target.dict.get('Subtype')
                if subtype == 'Image':
                    page.images.append(target)
                elif subtype == 'Form' and depth < MAX_FORM_DEPTH and id(target) not in forms:
                    decoded = doc.decode(target)
                    if decoded is None:
                        page.unreadable_streams += 1
                    else:
                        inner = doc.resolve(target.dict.get('Resources'))
                        page.sep()
                        _content(doc, inner if isinstance(inner, dict) else resources, decoded, page, depth + 1,
                                 forms | {id(target)})
                        page.sep()
        operands = []


def _normalize(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def read(source):
    """Parse a PDF (path or bytes). Returns {'sha256', 'pages': [{number, text, images, inline_images,
    vector_paths, undecoded_glyphs, unreadable_streams}], 'active_content': [...], 'image_streams': {n: [Stream]}}.
    Page text is normalized as the PPTX intake text is (NFKC, case-folded, single spaces)."""
    if isinstance(source, (bytes, bytearray)):
        data = bytes(source)
    else:
        path = Path(source)
        if path.suffix.lower() != '.pdf' or not path.is_file():
            fail('DOCUMENT_TYPE', 'Expected a local .pdf file')
        if path.stat().st_size > MAX_PDF_BYTES:
            fail('DOCUMENT_LIMIT', 'PDF larger than 30 MiB')
        data = path.read_bytes()
    if len(data) > MAX_PDF_BYTES:
        fail('DOCUMENT_LIMIT', 'PDF larger than 30 MiB')
    try:
        doc = Document(data)
        rows, streams = [], {}
        for number, (node, resources) in enumerate(doc.pages(), 1):
            page = _Page()
            for content in _as_list(doc.resolve(node.get('Contents'))):
                content = doc.resolve(content)
                if not isinstance(content, Stream):
                    continue
                decoded = doc.decode(content)
                if decoded is None:
                    page.unreadable_streams += 1
                    continue
                _content(doc, resources, decoded, page, 0, frozenset())
                page.sep()
            text = _normalize(''.join(page.parts))
            rows.append({'number': number, 'text': text, 'images': len(page.images), 'inline_images': page.inline_images,
                         'vector_paths': page.vector_paths, 'undecoded_glyphs': page.undecoded,
                         'unreadable_streams': page.unreadable_streams})
            streams[number] = page.images
    except RecursionError:
        fail('PDF_LIMIT', 'PDF structure nested too deeply')
    return {'sha256': hashlib.sha256(data).hexdigest(), 'pages': rows, 'active_content': sorted(doc.active),
            'image_streams': streams, '_doc': doc}


def page_texts(source):
    """{page number: normalized text} for every page (empty text for a page without extractable text)."""
    return {row['number']: row['text'] for row in read(source)['pages']}


def page_gaps(row):
    """What the intake did not read on one page (empty dict: nothing)."""
    gaps = {}
    if row['images']:
        gaps['picture'] = row['images']
    if row['inline_images']:
        gaps['inline_image'] = row['inline_images']
    if row['vector_paths']:
        gaps['vector_drawing'] = row['vector_paths']
    if row['undecoded_glyphs']:
        gaps['undecoded_glyphs'] = row['undecoded_glyphs']
    if row['unreadable_streams']:
        gaps['unreadable_stream'] = row['unreadable_streams']
    return gaps


def inventory(source):
    """Per page: text extracted or not, and what was not read. Also the active content found (never processed)."""
    parsed = read(source)
    pages = {}
    for row in parsed['pages']:
        pages[row['number']] = {'text_extracted': bool(row['text']), 'not_extracted': page_gaps(row),
                                'likely_scanned': not row['text'] and bool(row['images'] or row['inline_images'])}
    return {'pages': pages, 'active_content': parsed['active_content']}


def gaps(source):
    """Report rows for pages carrying content the intake did not read; empty for a text-only PDF."""
    inv = inventory(source)
    rows = [{'page': n, 'no_text': not p['text_extracted'], 'likely_scanned': p['likely_scanned'],
             'not_extracted': dict(sorted(p['not_extracted'].items()))}
            for n, p in sorted(inv['pages'].items()) if p['not_extracted'] or not p['text_extracted']]
    return {'pages': rows, 'active_content': inv['active_content']}


# ------------------------------------------------------------ images (for visual_units)

def _png(width, height, colour_type, rows):
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xFFFFFFFF)
    header = struct.pack('>IIBBBBB', width, height, 8, colour_type, 0, 0, 0)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header) + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b'')


def image_bytes(doc, stream):
    """(bytes, media type) of an image XObject that can be sent as is (JPEG) or losslessly re-wrapped as PNG
    (8-bit DeviceGray / DeviceRGB, Flate), else (None, reason)."""
    d = stream.dict
    filters = [str(doc.resolve(f)) for f in _as_list(doc.resolve(d.get('Filter')))]
    if filters == ['DCTDecode'] or filters == ['DCT']:
        return stream.raw, 'image/jpeg'
    width, height, bpc = doc.resolve(d.get('Width')), doc.resolve(d.get('Height')), doc.resolve(d.get('BitsPerComponent'))
    space = doc.resolve(d.get('ColorSpace'))
    if isinstance(space, list) and space and space[0] == 'ICCBased':
        profile = doc.resolve(space[1]) if len(space) > 1 else None
        n = profile.dict.get('N') if isinstance(profile, Stream) else None
        space = Name('DeviceGray') if n == 1 else Name('DeviceRGB') if n == 3 else space
    components = {'DeviceGray': 1, 'G': 1, 'DeviceRGB': 3, 'RGB': 3}.get(space) if isinstance(space, Name) else None
    if (filters not in (['FlateDecode'], ['Fl']) or components is None or bpc != 8 or d.get('ImageMask')
            or 'Decode' in d or type(width) is not int or type(height) is not int or not 0 < width * height <= MAX_IMAGE_PIXELS):
        return None, 'FORMAT_NOT_SENDABLE'
    parms = doc.resolve(d.get('DecodeParms'))
    parms = parms[0] if isinstance(parms, list) and parms else parms
    predictor = parms.get('Predictor', 1) if isinstance(parms, dict) else 1
    try:
        raw = _inflate(stream.raw)
    except _Parse:
        return None, 'FORMAT_NOT_SENDABLE'
    doc.budget.charge(len(raw))
    row = width * components
    if predictor >= 10:
        if len(raw) < (row + 1) * height:
            return None, 'FORMAT_NOT_SENDABLE'
        rows = raw[:(row + 1) * height]    # PDF PNG-predicted rows are PNG scanlines already
    elif predictor in (1, None):
        if len(raw) < row * height:
            return None, 'FORMAT_NOT_SENDABLE'
        rows = b''.join(b'\0' + raw[i * row:(i + 1) * row] for i in range(height))
    else:
        return None, 'FORMAT_NOT_SENDABLE'
    return _png(width, height, 0 if components == 1 else 2, rows), 'image/png'


def visual_pages(parsed):
    """Pages that carry visuals (pictures, inline images, vector drawings) or no text (likely scanned)."""
    return [row['number'] for row in parsed['pages']
            if row['images'] or row['inline_images'] or row['vector_paths'] or not row['text']]
