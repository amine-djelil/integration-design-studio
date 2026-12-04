"""A small, strict reader of OLE2 / Compound File Binary files (MS-CFB), enough to read Outlook ``.msg`` messages
(v1.32, email intake), plus the two decoders an Outlook body may need: compressed RTF (LZFu, MS-OXRTFCP) and a
plain-text rendering of RTF for the common case.

Stdlib only, nothing executed. Every structure is bounded and checked before use, and anything unexpected is refused
with ``DOCUMENT_TYPE`` (malformed) or ``DOCUMENT_LIMIT`` (too large), never guessed:

- header: signature, byte order, version 3 (512-byte sectors) or 4 (4096-byte sectors), mini sector size 64, mini
  stream cutoff 4096;
- FAT, DIFAT and MiniFAT: sector numbers must point inside the file; a chain that loops or exceeds the number of
  sectors of the file is refused (``MAX_SECTORS`` sectors in all);
- directory: at most ``MAX_ENTRIES`` entries; the sibling/child tree is walked with loop detection and a depth limit;
- streams: at most ``MAX_STREAM_BYTES`` each; the chain must hold exactly the sectors its declared size needs
  (``ENDOFCHAIN`` as the start sector only for an empty stream), for FAT and MiniFAT streams alike.
"""
import struct
import zlib

from .model import fail

SIGNATURE = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
MAX_SECTORS = 1 << 20            # sectors of one file (512 MiB with 512-byte sectors: far above the source limit)
MAX_ENTRIES = 8192               # directory entries
MAX_STREAM_BYTES = 30 * 1024 * 1024
MAX_TREE_DEPTH = 32
FREESECT, ENDOFCHAIN, FATSECT, DIFSECT = 0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFD, 0xFFFFFFFC
MAXREGSECT = 0xFFFFFFFA
NOSTREAM = 0xFFFFFFFF
STORAGE, STREAM, ROOT = 1, 2, 5


def _bad(message):
    fail('DOCUMENT_TYPE', 'Malformed compound file: ' + message)


class Entry:
    __slots__ = ('index', 'name', 'type', 'left', 'right', 'child', 'start', 'size', 'children')

    def __init__(self, index, name, kind, left, right, child, start, size):
        self.index, self.name, self.type = index, name, kind
        self.left, self.right, self.child = left, right, child
        self.start, self.size = start, size
        self.children = {}


class CompoundFile:
    """Parsed compound file: ``root`` (an :class:`Entry` whose ``children`` map names to entries) and ``read(entry)``."""

    def __init__(self, data):
        if len(data) < 512 or data[:8] != SIGNATURE:
            _bad('signature')
        self.data = data
        (minor, major, order, sector_shift, mini_shift) = struct.unpack_from('<HHHHH', data, 0x18)
        if order != 0xFFFE:
            _bad('byte order')
        if (major, sector_shift) not in ((3, 9), (4, 12)) or mini_shift != 6:
            _bad('version or sector size')
        self.sector_size = 1 << sector_shift
        self.mini_size = 64
        (dir_sectors, fat_sectors, first_dir, _txn, cutoff, first_minifat, minifat_sectors, first_difat,
         difat_sectors) = struct.unpack_from('<IIIIIIIII', data, 0x28)
        if cutoff != 4096:
            _bad('mini stream cutoff')
        body = len(data) - self.sector_size if major == 4 else len(data) - 512
        self.sector_count = max(0, (body + self.sector_size - 1) // self.sector_size)
        if self.sector_count > MAX_SECTORS:
            fail('DOCUMENT_LIMIT', 'Compound file with too many sectors')
        if fat_sectors > self.sector_count or difat_sectors > self.sector_count or minifat_sectors > self.sector_count:
            _bad('sector counts')
        # DIFAT: 109 entries in the header, then a chain of DIFAT sectors.
        difat = list(struct.unpack_from('<109I', data, 0x4C))
        per = self.sector_size // 4
        sector, seen = first_difat, set()
        for _ in range(difat_sectors):
            if sector >= self.sector_count or sector in seen:
                _bad('DIFAT chain')
            seen.add(sector)
            values = struct.unpack_from('<%dI' % per, self._sector(sector))
            difat.extend(values[:-1])
            sector = values[-1]
        fat_list = [s for s in difat if s != FREESECT][:fat_sectors]
        if len(fat_list) != fat_sectors or any(s >= self.sector_count for s in fat_list):
            _bad('FAT sectors')
        self.fat = []
        for s in fat_list:
            self.fat.extend(struct.unpack_from('<%dI' % per, self._sector(s)))
        self.fat = self.fat[:self.sector_count]
        # Directory (a regular chain), then the root's mini stream and the MiniFAT.
        directory = self._chain_bytes(first_dir, self.fat, self.sector_count, self._sector)
        if len(directory) // 128 > MAX_ENTRIES:
            fail('DOCUMENT_LIMIT', 'Compound file with too many directory entries')
        self.entries = []
        for index in range(len(directory) // 128):
            raw = directory[index * 128:(index + 1) * 128]
            name_len = struct.unpack_from('<H', raw, 0x40)[0]
            kind = raw[0x42]
            left, right, child = struct.unpack_from('<III', raw, 0x44)
            start = struct.unpack_from('<I', raw, 0x74)[0]
            size = struct.unpack_from('<Q', raw, 0x78)[0]
            if major == 3:
                size &= 0xFFFFFFFF
            if kind == 0:
                self.entries.append(None)
                continue
            if kind not in (STORAGE, STREAM, ROOT) or name_len > 64 or name_len % 2:
                _bad('directory entry')
            name = raw[:max(0, name_len - 2)].decode('utf-16-le', 'replace')
            self.entries.append(Entry(index, name, kind, left, right, child, start, size))
        if not self.entries or self.entries[0] is None or self.entries[0].type != ROOT:
            _bad('root entry')
        self.root = self.entries[0]
        self.minifat = []
        if minifat_sectors:
            raw = self._chain_bytes(first_minifat, self.fat, self.sector_count, self._sector, sectors=minifat_sectors)
            self.minifat = list(struct.unpack_from('<%dI' % (len(raw) // 4), raw))
        if self.root.size > MAX_STREAM_BYTES:
            fail('DOCUMENT_LIMIT', 'Compound file mini stream too large')
        self.ministream = self._chain_bytes(self.root.start, self.fat, self.sector_count, self._sector,
                                            self.root.size)[:self.root.size]
        if len(self.ministream) < self.root.size:
            _bad('mini stream shorter than declared')
        self._tree(self.root, set(), 0)

    def _sector(self, number):
        offset = (number + 1) * self.sector_size
        if number >= self.sector_count or offset + self.sector_size > len(self.data) + self.sector_size:
            _bad('sector outside the file')
        chunk = self.data[offset:offset + self.sector_size]
        return chunk + b'\0' * (self.sector_size - len(chunk))

    def _mini(self, number):
        offset = number * self.mini_size
        if offset + self.mini_size > len(self.ministream) + self.mini_size or offset >= max(len(self.ministream), 1):
            _bad('mini sector outside the mini stream')
        chunk = self.ministream[offset:offset + self.mini_size]
        return chunk + b'\0' * (self.mini_size - len(chunk))

    @staticmethod
    def _chain(start, table, limit, needed=None):
        chain, seen, sector = [], set(), start
        while sector != ENDOFCHAIN:
            if sector > MAXREGSECT or sector >= len(table) or sector >= limit:
                _bad('sector chain')
            if sector in seen:
                _bad('sector chain loops')
            seen.add(sector)
            chain.append(sector)
            if len(chain) > limit:
                _bad('sector chain longer than the file')
            if needed is not None and len(chain) > needed:
                _bad('stream chain longer than its declared size')
            sector = table[sector]
        return chain

    def _chain_bytes(self, start, table, limit, reader, size=None, sectors=None):
        """Bytes of the chain from ``start``. With ``size`` (a stream), the chain must hold exactly the sectors that
        size needs (the last one may be partly used): an empty stream only, and every non-empty stream starts on a
        sector (review F-05: a non-empty stream starting at ENDOFCHAIN was read as empty). With ``sectors`` (the MiniFAT),
        the chain must have exactly that many sectors."""
        unit = self.sector_size if reader == self._sector else self.mini_size
        if size == 0:
            return b''
        if size is not None and size > MAX_STREAM_BYTES:
            fail('DOCUMENT_LIMIT', 'Compound file stream too large')
        needed = sectors if size is None else (size + unit - 1) // unit
        if start == ENDOFCHAIN:
            if needed:
                _bad('stream without sectors for its declared size')
            return b''
        chain = self._chain(start, table, limit, needed)
        if needed is not None and len(chain) != needed:
            _bad('stream shorter than its declared size')
        if len(chain) * unit > MAX_STREAM_BYTES + unit:
            fail('DOCUMENT_LIMIT', 'Compound file stream too large')
        if reader == self._sector:
            # A file cut short: every sector of the chain must be in the file, the last one at least up to the end of
            # the stream's data (counter-review observation: the reader padded missing bytes with zeros).
            last_used = unit if size is None else size - (len(chain) - 1) * unit
            for position, sector in enumerate(chain):
                needed_bytes = last_used if position == len(chain) - 1 else unit
                if (sector + 1) * unit + needed_bytes > len(self.data):
                    _bad('stream data cut off by the end of the file')
        return b''.join(reader(s) for s in chain)

    def _tree(self, storage, seen, depth):
        if depth > MAX_TREE_DEPTH:
            fail('DOCUMENT_LIMIT', 'Compound file storages nested too deeply')
        stack = [storage.child]
        while stack:
            index = stack.pop()
            if index == NOSTREAM:
                continue
            if index >= len(self.entries) or self.entries[index] is None or index in seen or index == 0:
                _bad('directory tree')
            seen.add(index)
            entry = self.entries[index]
            storage.children[entry.name.upper()] = entry
            stack.extend((entry.left, entry.right))
            if entry.type == STORAGE:
                self._tree(entry, seen, depth + 1)
            elif entry.child != NOSTREAM:
                _bad('stream with children')

    def read(self, entry):
        """Bytes of a stream entry (mini stream below the cutoff), checked against its declared size."""
        if entry.type != STREAM:
            _bad('not a stream')
        if entry.size > MAX_STREAM_BYTES:
            fail('DOCUMENT_LIMIT', 'Compound file stream too large')
        if entry.size < 4096:
            data = self._chain_bytes(entry.start, self.minifat, len(self.minifat), self._mini, entry.size)
        else:
            data = self._chain_bytes(entry.start, self.fat, self.sector_count, self._sector, entry.size)
        return data[:entry.size]

    def extents(self, entry):
        """[(offset, length)] of a stream's bytes in the file, in stream order (exactly ``entry.size`` bytes, less the
        part of a last sector the file does not hold). Used to overwrite a stream in place (the Bcc removal of
        :func:`iaf.email_documents.without_bcc`), without changing the structure of the file."""
        if entry.type != STREAM:
            _bad('not a stream')
        if entry.size == 0:
            return []
        if entry.size > MAX_STREAM_BYTES:
            fail('DOCUMENT_LIMIT', 'Compound file stream too large')
        if entry.size < 4096:
            unit, needed = self.mini_size, (entry.size + self.mini_size - 1) // self.mini_size
            if entry.start == ENDOFCHAIN:
                _bad('stream without sectors for its declared size')
            chain = self._chain(entry.start, self.minifat, len(self.minifat), needed)
            root = self._chain(self.root.start, self.fat, self.sector_count) if self.root.size else []
            places = []
            for mini in chain:
                position = mini * unit
                if position + unit > len(self.ministream) + unit or position // self.sector_size >= len(root):
                    _bad('mini sector outside the mini stream')
                places.append((root[position // self.sector_size] + 1) * self.sector_size + position % self.sector_size)
        else:
            unit, needed = self.sector_size, (entry.size + self.sector_size - 1) // self.sector_size
            if entry.start == ENDOFCHAIN:
                _bad('stream without sectors for its declared size')
            chain = self._chain(entry.start, self.fat, self.sector_count, needed)
            places = [(s + 1) * self.sector_size for s in chain]
        if len(chain) != needed:
            _bad('stream shorter than its declared size')
        out, remaining = [], entry.size
        for offset in places:
            length = min(unit, remaining, max(0, len(self.data) - offset))
            if length:
                out.append((offset, length))
            remaining -= min(unit, remaining)
        return out


def is_compound(data):
    return data[:8] == SIGNATURE


# ------------------------------------------------------------ compressed RTF (MS-OXRTFCP)

_PREBUF = (b'{\\rtf1\\ansi\\mac\\deff0\\deftab720{\\fonttbl;}{\\f0\\fnil \\froman \\fswiss \\fmodern \\fscript '
           b'\\fdecor MS Sans SerifSymbolArialTimes New RomanCourier{\\colortbl\\red0\\green0\\blue0\r\n\\par '
           b'\\pard\\plain\\f0\\fs20\\b\\i\\u\\tab\\tx')
MAX_RTF_BYTES = 8 * 1024 * 1024


def ms_crc32(data):
    """The CRC of MS-OXRTFCP 2.1.3.2 (CRC-32 table, initial value 0, no final inversion)."""
    return zlib.crc32(data, 0xFFFFFFFF) ^ 0xFFFFFFFF


def decompress_rtf(data):
    """RTF text of a PR_RTF_COMPRESSED value (LZFu or uncompressed MELA); ``None`` when it is not well formed."""
    if len(data) < 16:
        return None
    comp_size, raw_size, comp_type, crc = struct.unpack_from('<IIII', data, 0)
    if comp_size != len(data) - 4 or raw_size > MAX_RTF_BYTES:
        return None
    payload = data[16:]
    if comp_type == 0x414C454D:          # 'MELA': stored; MS-OXRTFCP: CRC 0, RAWDATA of exactly RAWSIZE bytes
        return payload if crc == 0 and len(payload) == raw_size else None
    if comp_type != 0x75465A4C or ms_crc32(payload) != crc:   # 'LZFu'
        return None
    window = bytearray(4096)
    window[:len(_PREBUF)] = _PREBUF
    write = len(_PREBUF)
    out = bytearray()
    pos = 0
    # Review F-06: the decompressed text must be exactly RAWSIZE bytes (a shorter or longer one is refused, never cut).
    while pos < len(payload):
        control = payload[pos]
        pos += 1
        for bit in range(8):
            if pos >= len(payload):
                return bytes(out) if len(out) == raw_size else None
            if control & (1 << bit):
                if pos + 2 > len(payload):
                    return None
                token = (payload[pos] << 8) | payload[pos + 1]
                pos += 2
                offset, length = token >> 4, (token & 0xF) + 2
                if offset == write:
                    return bytes(out) if len(out) == raw_size else None
                for i in range(length):
                    byte = window[(offset + i) % 4096]
                    out.append(byte)
                    window[write] = byte
                    write = (write + 1) % 4096
            else:
                byte = payload[pos]
                pos += 1
                out.append(byte)
                window[write] = byte
                write = (write + 1) % 4096
            if len(out) > raw_size:
                return None
    return bytes(out) if len(out) == raw_size else None


# ------------------------------------------------------------ RTF to plain text (common case)

# Destinations whose content is not body text (font and colour tables, metadata, pictures, objects, fields' codes...).
_SKIP_DESTINATIONS = {'fonttbl', 'colortbl', 'stylesheet', 'info', 'pict', 'object', 'header', 'footer', 'headerl',
                      'headerr', 'headerf', 'footerl', 'footerr', 'footerf', 'fldinst', 'listtable', 'listoverridetable',
                      'rsidtbl', 'generator', 'themedata', 'colorschememapping', 'latentstyles', 'datastore',
                      'xmlnstbl', 'mmathPr', 'pgdsctbl', 'filetbl', 'revtbl', 'footnote', 'annotation', 'atnid',
                      'atnauthor', 'bkmkstart', 'bkmkend', 'nonshppict', 'shppict', 'blipuid', 'xe', 'tc'}
_BREAKS = {'par': '\n', 'line': '\n', 'sect': '\n', 'page': '\n', 'row': '\n', 'tab': ' ', 'cell': ' | ',
           'emdash': '—', 'endash': '–', 'bullet': '•', 'lquote': '‘', 'rquote': '’',
           'ldblquote': '“', 'rdblquote': '”', '~': ' ', '_': '-', '-': ''}


def rtf_text(rtf, max_depth=200):
    """(text, gaps) of an RTF document: groups, control words, ``\\'hh`` (code page of ``\\ansicpg``) and ``\\uN``
    are handled; pictures, objects, headers, footers, footnotes and other destinations are skipped (counted in
    ``gaps``). ``None`` when the input is not RTF."""
    if not rtf.lstrip()[:5] == b'{\\rtf':
        return None
    text = rtf.decode('latin-1')
    codec = 'cp1252'
    out = []
    gaps = {}
    stack = []                      # (skip, uc)
    skip, uc, pending_skip = False, 1, 0
    i, n = 0, len(text)
    group_start = False
    while i < n:
        ch = text[i]
        if ch == '{':
            stack.append((skip, uc))
            if len(stack) > max_depth:
                return None
            group_start = True
            i += 1
            continue
        if ch == '}':
            if not stack:
                return None
            skip, uc = stack.pop()
            group_start = False
            i += 1
            continue
        if ch == '\\':
            if i + 1 >= n:
                break
            nxt = text[i + 1]
            if nxt in '\\{}':
                if not skip:
                    if pending_skip:
                        pending_skip -= 1
                    else:
                        out.append(nxt)
                i += 2
                group_start = False
                continue
            if nxt == "'":
                hexa = text[i + 2:i + 4]
                i += 4
                if pending_skip:
                    pending_skip -= 1
                elif not skip:
                    try:
                        out.append(bytes([int(hexa, 16)]).decode(codec, 'replace'))
                    except ValueError:
                        return None
                group_start = False
                continue
            if nxt == '*':
                # \* destination: unknown to a reader, ignored with its group.
                if group_start:
                    skip = True
                i += 2
                continue
            j = i + 1
            while j < n and text[j].isalpha():
                j += 1
            word = text[i + 1:j]
            k = j
            if k < n and (text[k] == '-' or text[k].isdigit()):
                k += 1
                while k < n and text[k].isdigit():
                    k += 1
            param = text[j:k]
            if k < n and text[k] == ' ':
                k += 1
            i = k
            if not word:
                # control symbol (\~, \-, \_ ...)
                symbol = text[j] if j < n else ''
                i = j + 1
                if not skip and symbol in _BREAKS:
                    out.append(_BREAKS[symbol])
                group_start = False
                continue
            if word == 'ansicpg' and param.lstrip('-').isdigit():
                codec = 'utf-8' if param == '65001' else 'cp' + param
                try:
                    ''.encode(codec)
                except LookupError:
                    codec = 'cp1252'
            elif word == 'uc' and param.lstrip('-').isdigit():
                uc = max(0, int(param))
            elif word == 'u' and param.lstrip('-').isdigit():
                value = int(param)
                value = value + 65536 if value < 0 else value
                if not skip and value < 0x110000 and not 0xD800 <= value < 0xE000:
                    out.append(chr(value))
                pending_skip = uc
            elif word in _SKIP_DESTINATIONS and group_start:
                if not skip and word in ('pict', 'object', 'shppict', 'nonshppict'):
                    kind = 'picture' if 'pict' in word else 'embedded_object'
                    gaps[kind] = gaps.get(kind, 0) + 1
                elif not skip and word in ('header', 'footer', 'headerl', 'headerr', 'headerf', 'footerl', 'footerr', 'footerf'):
                    gaps['header_footer'] = 1
                elif not skip and word == 'footnote':
                    gaps['footnote'] = gaps.get('footnote', 0) + 1
                skip = True
            elif not skip and word in _BREAKS:
                out.append(_BREAKS[word])
            group_start = False
            continue
        if ch in '\r\n':
            i += 1
            continue
        if not skip:
            if pending_skip:
                pending_skip -= 1
            else:
                out.append(ch)
        group_start = False
        i += 1
    return ''.join(out), gaps
