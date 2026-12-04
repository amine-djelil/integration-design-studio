"""Email messages in the unified intake (v1.32): ``.eml`` (RFC 5322 / MIME) and ``.msg`` (Outlook, compound file).

An email is read as two units of kind ``part`` and a list of attachments:

- ``part 1`` (title ``Headers``): From, To, Cc, Date and Subject, shown as **document data** (RFC 2047 encoded words
  decoded). The Bcc is removed at intake, before storage (:func:`without_bcc`): it is never stored, shown, exported or
  sent, and the gap ``bcc_removed_at_intake`` says so; the other header fields (routing, ``X-`` fields...) are
  counted, not read.
- ``part 2`` (title ``Body``): the text/plain body when there is one, otherwise the text/html body through the HTML
  reader of :mod:`iaf.documents` (no remote resource is fetched; ``cid:`` pictures become visual candidates). An
  Outlook message with an RTF body only is decompressed (LZFu) and rendered as plain text for the common case;
  otherwise ``rtf_not_read`` is reported.
- ``attachments``: each one is read by the same intake as its own sub-document (type checked against its content,
  as for any source), with the same limits, at most ``MAX_DEPTH`` levels deep (an attachment of an attached email).
  Pictures are visual candidates, not text. Evidence cites an attachment unit with ``{"attachment": N, <its unit key>:
  M}`` (``"attachment": [N, K]`` for an attachment of an attached email), e.g. ``{"attachment": 2, "page": 3}``.

Encrypted parts (S/MIME enveloped data, PGP/MIME, inline PGP messages) are reported as not read. Signatures (S/MIME,
PGP) are reported and **never verified**: a signed message is read as an unsigned one would be. Nothing is executed.
"""
import codecs
import datetime
import hashlib
import re
import struct
from collections import defaultdict
from email import policy as email_policy
from email.parser import BytesParser
from html.parser import HTMLParser

from .model import FrameworkError, fail

MAX_DEPTH = 2                      # attachment of an attached email: read; one level more: not read
MAX_ATTACHMENTS = 50               # per message; the others are counted, not read
MAX_ATTACHMENT_BYTES = 8 * 1024 * 1024
MAX_ATTACHMENT_TOTAL = 30 * 1024 * 1024     # decoded attachments of one source, all levels together
MAX_MIME_PARTS = 500
MAX_MIME_NESTING = 30
MAX_HEADER_SCAN = 64 * 1024
MAX_NAME = 180
SHOWN = (('from', 'From'), ('to', 'To'), ('cc', 'Cc'), ('date', 'Date'), ('subject', 'Subject'))
_FIELD = re.compile(rb'^([!-9;-~]+)[ \t]*:')
# A Bcc field name still at the start of a header line after scrubbing, possibly behind control bytes, a NUL or a
# byte-order mark (UTF-8 EF BB BF; in the one-byte-per-unit view of UTF-16 text, any non-ASCII unit is 0x80).
# Review N-01: such a line was not parsed as a field, so it was neither removed nor caught. Fail closed instead.
_LEFT_BCC = re.compile(rb'(?:^|[\r\n])[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\xff]*(?:resent-)?bcc[ \t]*:', re.IGNORECASE)
_REFUSED_DEFECTS = ('NoBoundaryInMultipartDefect', 'StartBoundaryNotFoundDefect', 'MultipartInvariantViolationDefect')
SIGNATURE_TYPES = ('application/pkcs7-signature', 'application/x-pkcs7-signature', 'application/pgp-signature')
SMIME_TYPES = ('application/pkcs7-mime', 'application/x-pkcs7-mime')
IMAGE_MAGIC = ((b'\x89PNG\r\n\x1a\n', 'image/png'), (b'\xff\xd8\xff', 'image/jpeg'), (b'GIF87a', 'image/gif'),
               (b'GIF89a', 'image/gif'), (b'BM', 'image/bmp'))


# ------------------------------------------------------------ detection

def looks_like_eml(body):
    """True when the bytes start with an RFC 5322 header block (field lines and folded continuations, then a blank
    line) carrying ``From`` and at least one of ``Date``, ``Message-ID`` or ``MIME-Version``. The extension is
    never enough: a ``.eml`` without such headers is not an email for the intake."""
    head = body[:MAX_HEADER_SCAN]
    names, ended = set(), False
    for line in re.split(rb'\r?\n', head):
        if line in (b'', b'\r'):
            ended = bool(names)
            break
        if line[:1] in (b' ', b'\t'):
            if not names:
                return False
            continue
        match = _FIELD.match(line)
        if not match:
            return False
        names.add(match.group(1).lower())
        if len(names) > 1000:
            return False
    if not ended and len(body) > MAX_HEADER_SCAN:
        return False
    return b'from' in names and bool(names & {b'date', b'message-id', b'mime-version'})


def looks_like_msg(cf):
    """An Outlook message: a compound file whose root holds the MAPI property stream and property streams."""
    names = cf.root.children
    return '__PROPERTIES_VERSION1.0' in names and any(n.startswith('__SUBSTG1.0_') for n in names)


def _image_type(data, media_type):
    for magic, kind in IMAGE_MAGIC:
        if data.startswith(magic):
            return kind
    return media_type if media_type.startswith('image/') else None


# ------------------------------------------------------------ Bcc removal at intake (review F-01)

BCC_FIELDS = (b'bcc', b'resent-bcc')
BCC_TOMBSTONE = 'X-IAF-Bcc-Removed'          # the field left in place of a removed Bcc field (no value kept)
_TOMBSTONE_LINE = (BCC_TOMBSTONE + ': at intake').encode('ascii')
MAX_BCC_DEPTH = 16                           # emails attached to emails, all formats together
MAX_BCC_PARTS = 4 * MAX_MIME_PARTS
_PR_DISPLAY_BCC, _PR_TRANSPORT_HEADERS, _PR_RECIPIENT_TYPE, _MAPI_BCC = 0x0E02, 0x007D, 0x0C150003, 3


def without_bcc(data):
    """``(bytes, removed)``: an email (``.eml`` or ``.msg``, recognised by its content as the intake does) without its
    Bcc, before anything is stored, hashed or read; any other document is returned unchanged (``removed`` False).

    - ``.eml``: every ``Bcc`` and ``Resent-Bcc`` header field (with its folded continuation lines) is replaced by the
      line ``X-IAF-Bcc-Removed: at intake`` (no value kept), in the top-level header block and in every MIME part,
      attached messages (``message/rfc822``) and emails attached as files (base64 or quoted-printable, re-encoded
      with the same line length and line ends) included. Every other byte is kept as it is (CRLF or LF alike).
    - ``.msg``: the display Bcc (``PR_DISPLAY_BCC``) and every stream of a Bcc recipient (``PR_RECIPIENT_TYPE`` =
      ``MAPI_BCC``) are overwritten with zeros, and the Bcc fields of the transport headers (``0x007D``) are blanked,
      in place (same length, compound file structure unchanged), embedded messages and emails attached by value
      included.

    Refused (``DOCUMENT_TYPE`` / ``DOCUMENT_LIMIT``) when the Bcc cannot be removed for sure, or when a removed Bcc
    recipient (address, or display name of 5 characters or more) still appears anywhere in the bytes kept: nothing is
    stored."""
    return _without_bcc(bytes(data), 0, False)


def fingerprint(data):
    """SHA-256 of a source as the intake keeps it: an email without its Bcc (any other document: its bytes)."""
    return hashlib.sha256(without_bcc(data)[0]).hexdigest()


def _without_bcc(data, depth, in_place):
    if depth > MAX_BCC_DEPTH:
        fail('DOCUMENT_LIMIT', 'Emails attached too deeply to remove their Bcc')
    from .cfb import is_compound
    if is_compound(data):
        from .cfb import CompoundFile
        try:
            cf = CompoundFile(data)
            if not looks_like_msg(cf):
                return data, False
        except FrameworkError:
            return data, False                 # not an Outlook message for the intake either (legacy Office)
        except (struct.error, IndexError, ValueError, OverflowError):
            return data, False
        out = bytearray(data)
        sink = []
        try:
            removed = _msg_scrub(cf, cf.root, out, depth, sink)
        except (struct.error, IndexError, ValueError, KeyError, OverflowError, UnicodeError) as exc:
            fail('DOCUMENT_TYPE', 'Outlook message whose Bcc cannot be removed: ' + type(exc).__name__)
        _check_no_residue(bytes(out), _identities(sink))
        return bytes(out), removed
    if looks_like_eml(data):
        counter = [0, []]
        result, removed = _eml_scrub(data, depth, in_place, counter)
        _check_no_bcc(result)
        _check_no_residue(result, _identities(counter[1], header=True))
        if in_place and len(result) != len(data):
            fail('DOCUMENT_TYPE', 'Attached email whose Bcc cannot be removed in place')
        return result, removed
    return data, False


def _lines(data):
    return data.splitlines(keepends=True)


def _eol(line, default=b'\r\n'):
    for end in (b'\r\n', b'\n', b'\r'):
        if line.endswith(end):
            return end
    return default


def _fields(header_lines):
    """[(lower-case name or None, [lines])]: header fields with their folded continuation lines."""
    fields = []
    for line in header_lines:
        if line[:1] in (b' ', b'\t') and fields:
            fields[-1][1].append(line)
            continue
        match = _FIELD.match(line)
        fields.append((match.group(1).lower() if match else None, [line]))
    return fields


def _unfolded(lines):
    return b' '.join(line.rstrip(b'\r\n').strip() for line in lines)


def _blank(lines, tombstone):
    """Same-length replacement of a field: the tombstone (or ``X:``) on the first line, spaces after; ends kept."""
    out = []
    for i, line in enumerate(lines):
        end = _eol(line, b'')
        width = len(line) - len(end)
        if i == 0:
            mark = tombstone + b':' if width >= len(tombstone) + 1 else b'X:'
            out.append((mark + b' ' * max(0, width - len(mark)))[:width] + end)
        else:
            out.append(b' ' * width + end)
    return out


def _eml_scrub(data, depth, in_place, counter):
    """One MIME entity (a message or a part): its header block, then its body (parts and attached emails)."""
    counter[0] += 1
    if counter[0] > MAX_BCC_PARTS:
        fail('DOCUMENT_LIMIT', 'Too many MIME parts to remove the Bcc')
    if depth > MAX_BCC_DEPTH + MAX_MIME_NESTING:
        fail('DOCUMENT_LIMIT', 'MIME parts nested too deeply to remove the Bcc')
    lines = _lines(data)
    end = next((i for i, line in enumerate(lines) if line.rstrip(b'\r\n') == b''), len(lines))
    header, rest = lines[:end], lines[end:]
    removed = False
    kept, ctype, cte = [], b'', b''
    for name, field in _fields(header):
        if name in BCC_FIELDS:
            removed = True
            counter[1].append(_unfolded(field).split(b':', 1)[-1].decode('latin-1'))
            if in_place:
                kept.extend(_blank(field, BCC_TOMBSTONE.encode('ascii')))
            else:
                kept.append(_TOMBSTONE_LINE + _eol(field[0]))
            continue
        if name == b'content-type' and not ctype:
            ctype = _unfolded(field)
        elif name == b'content-transfer-encoding' and not cte:
            cte = _unfolded(field).split(b':', 1)[-1].strip().lower()
        kept.extend(field)
    if _LEFT_BCC.search(b''.join(kept)):
        fail('DOCUMENT_TYPE', 'Email header block with a Bcc field that cannot be removed for sure')
    if not rest:
        return b''.join(kept), removed
    separator, body = rest[0], b''.join(rest[1:])
    body, inner = _body_scrub(ctype, cte, body, depth, in_place, counter)
    return b''.join(kept) + separator + body, removed or inner


def _content_type(raw):
    from email.message import Message
    message = Message()
    value = raw.split(b':', 1)[-1].strip().decode('latin-1') if raw else 'text/plain'
    try:
        message['Content-Type'] = value
        return message.get_content_type(), message.get_boundary()
    except (ValueError, TypeError, IndexError):
        return 'text/plain', None


def _body_scrub(ctype_raw, cte, body, depth, in_place, counter):
    ctype, boundary = _content_type(ctype_raw)
    if ctype.startswith('multipart/') and isinstance(boundary, str) and boundary:
        marker = b'--' + boundary.encode('latin-1', 'replace')
        lines = _lines(body)
        delimiters = [i for i, line in enumerate(lines) if line.rstrip(b'\r\n').rstrip(b' \t') in (marker, marker + b'--')]
        if not delimiters:
            return body, False
        out, removed = list(lines[:delimiters[0] + 1]), False
        for here, after in zip(delimiters, delimiters[1:] + [None]):
            if lines[here].rstrip(b'\r\n').rstrip(b' \t') == marker + b'--':
                out.extend(lines[here + 1:])       # the epilogue, as it is
                break
            segment = b''.join(lines[here + 1:after] if after is not None else lines[here + 1:])
            new, changed = _eml_scrub(segment, depth + 1, in_place, counter)
            removed = removed or changed
            out.append(new)
            if after is not None:
                out.append(lines[after])
        return b''.join(out), removed
    if cte in (b'base64', b'quoted-printable'):
        return _encoded_scrub(cte, body, depth, in_place)
    if ctype == 'message/rfc822':
        return _eml_scrub(body, depth + 1, in_place, counter)
    if body[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1' or looks_like_eml(body):
        return _without_bcc(body, depth + 1, in_place)
    return body, False


def _encoded_scrub(cte, body, depth, in_place):
    """A base64 or quoted-printable part: decoded, its Bcc removed when it is an email, re-encoded only then."""
    import binascii
    import quopri
    import base64
    stripped = body.rstrip(b'\r\n')
    tail = body[len(stripped):]
    lines = _lines(stripped)
    try:
        decoded = binascii.a2b_base64(stripped) if cte == b'base64' else quopri.decodestring(stripped)
    except (binascii.Error, ValueError):
        return body, False
    new, removed = _without_bcc(decoded, depth + 1, in_place)
    if not removed:
        return body, False
    eol = _eol(lines[0]) if lines else b'\r\n'
    if cte == b'base64':
        width = max(4, len(lines[0].rstrip(b'\r\n'))) if lines else 76
        width -= width % 4
        text = base64.b64encode(new)
        encoded = eol.join(text[i:i + width] for i in range(0, len(text), width))
    else:
        encoded = quopri.encodestring(new).replace(b'\r\n', b'\n').replace(b'\n', eol)
        encoded = encoded.rstrip(b'\r\n')
    result = encoded + tail
    if in_place and len(result) != len(body):
        fail('DOCUMENT_TYPE', 'Attached email whose Bcc cannot be removed in place')
    return result, True


def _check_no_bcc(data):
    """The email parser must find no Bcc left, at any level (a guard on the textual removal above)."""
    try:
        message = BytesParser(policy=email_policy.compat32).parsebytes(data)
    except Exception:  # noqa: BLE001 - the intake refuses it later; nothing to check here
        return
    stack, seen = [message], 0
    while stack:
        part = stack.pop()
        seen += 1
        if seen > MAX_BCC_PARTS:
            fail('DOCUMENT_LIMIT', 'Too many MIME parts to remove the Bcc')
        if any(k.lower() in ('bcc', 'resent-bcc') for k in part.keys()):
            fail('DOCUMENT_TYPE', 'Email whose Bcc cannot be removed for sure')
        payload = part.get_payload()
        if isinstance(payload, list):
            stack.extend(p for p in payload if hasattr(p, 'keys'))


def _msg_scrub(cf, storage, out, depth, sink):
    """Bcc of one Outlook message storage (and of what it embeds) overwritten in ``out``, in place."""
    from .cfb import STORAGE, STREAM
    removed = False

    def overwrite(entry, new):
        position = 0
        for offset, length in cf.extents(entry):
            out[offset:offset + length] = new[position:position + length]
            position += length

    def zero(entry, keep=False):
        if entry.type != STREAM or not entry.size:
            return False
        value = cf.read(entry)
        if not value.strip(b'\0'):
            return False
        if keep:
            sink.append(_decoded(value, entry.name[-4:]))
        overwrite(entry, b'\0' * entry.size)
        return True
    for kind in (PT_UNICODE, PT_STRING8):
        entry = storage.children.get('__SUBSTG1.0_%04X%s' % (_PR_DISPLAY_BCC, kind))
        if entry is not None:
            removed = zero(entry, True) or removed
        entry = storage.children.get('__SUBSTG1.0_%04X%s' % (_PR_TRANSPORT_HEADERS, kind))
        if entry is not None and entry.type == STREAM and entry.size:
            raw = cf.read(entry)
            new = _transport_scrub(raw, kind == PT_UNICODE, sink)
            if new != raw:
                overwrite(entry, new)
                removed = True
    for name, entry in sorted(storage.children.items()):
        if name.startswith('__RECIP_VERSION1.0_#') and entry.type == STORAGE:
            kind = _long(_props(cf, entry, 8), _PR_RECIPIENT_TYPE)
            if kind is not None and kind & 0xFF == _MAPI_BCC:
                for child_name, child in sorted(entry.children.items()):
                    if child_name != '__PROPERTIES_VERSION1.0':
                        removed = zero(child, child_name[-4:] in (PT_UNICODE, PT_STRING8)) or removed
        elif name.startswith('__ATTACH_VERSION1.0_#') and entry.type == STORAGE:
            embedded = entry.children.get('__SUBSTG1.0_3701000D')
            if embedded is not None and embedded.type == STORAGE:
                if depth + 1 > MAX_BCC_DEPTH:
                    fail('DOCUMENT_LIMIT', 'Emails attached too deeply to remove their Bcc')
                removed = _msg_scrub(cf, embedded, out, depth + 1, sink) or removed
            value = entry.children.get('__SUBSTG1.0_37010102')
            if value is not None and value.type == STREAM and value.size:
                raw = cf.read(value)
                new, changed = _without_bcc(raw, depth + 1, True)
                if changed:
                    if len(new) != len(raw):
                        fail('DOCUMENT_TYPE', 'Attached email whose Bcc cannot be removed in place')
                    overwrite(value, new)
                    removed = True
    return removed


def _transport_scrub(raw, unicode, sink=None):
    """Transport headers (an RFC 5322 header block) with their Bcc fields blanked, same byte length."""
    if unicode:
        text = raw.decode('utf-16-le', 'surrogatepass') if len(raw) % 2 == 0 else None
        if text is None:
            return raw
        data = text.encode('utf-16-le', 'surrogatepass')
        # Work on one byte per code unit (ASCII-compatible): field names and line ends are ASCII.
        units = [data[i:i + 2] for i in range(0, len(data), 2)]
        narrow = bytes(u[0] if u[1] == 0 and u[0] < 128 else 0x80 for u in units)
    else:
        units, narrow = None, raw
    # Transport headers may end their lines with CRLF, LF or a lone CR (review CR-01): split on all three.
    lines = re.split(rb'(?<=\n)|(?<=\r)(?!\n)', narrow)
    fields = _fields([line for line in lines if line])
    changed, rebuilt = False, []
    for name, field in fields:
        if name in BCC_FIELDS:
            changed = True
            if sink is not None:          # field value, ASCII only here (addresses); names come from the recipients
                sink.append(_unfolded(field).split(b':', 1)[-1].replace(b'\x80', b' ').decode('latin-1'))
            rebuilt.extend(_blank(field, BCC_TOMBSTONE.encode('ascii')))
        else:
            rebuilt.extend(field)
    flat = b''.join(rebuilt) if changed else narrow
    # Fail closed: a Bcc field name still at the start of a line, whatever the separator or spacing, refuses the email.
    if _LEFT_BCC.search(flat):
        fail('DOCUMENT_TYPE', 'Email transport headers with a Bcc field that cannot be removed for sure')
    if not changed:
        return raw
    if unicode:
        return b''.join(bytes([flat[i], 0]) if flat[i] != narrow[i] else units[i] for i in range(len(units)))
    return flat


_ADDRESS = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
MIN_BCC_NAME = 5                              # shorter Bcc display names are not searched (too likely elsewhere)


def _decoded(value, kind):
    if kind == PT_UNICODE:
        return value.decode('utf-16-le', 'replace')
    return value.decode('latin-1')


def _identities(values, header=False):
    """What identifies the removed Bcc recipients: their addresses, and their display names of 5 characters or more."""
    found = set()
    for value in values:
        value = value.replace('\0', ' ')
        if header:
            from email.header import decode_header, make_header
            try:
                value = str(make_header(decode_header(value)))
            except (ValueError, LookupError, UnicodeError):
                pass
        for address in _ADDRESS.findall(value):
            found.add(address.strip('.'))
        rest = _ADDRESS.sub(' ', value)
        for name in re.split(r'[;,<>"()\[\]\r\n\t]+', rest):
            name = ' '.join(name.split()).strip("'. ")
            if len(name) >= MIN_BCC_NAME and any(c.isalnum() for c in name):
                found.add(name)
    return found


def _check_no_residue(data, identities):
    """Fail closed (review of 1.32.6): after the Bcc is removed, none of its recipients may remain anywhere in the
    bytes kept, whatever the place (another property, free space of the compound file, a copy in the body). The search
    ignores ASCII case and covers 8-bit and UTF-16 text."""
    if not identities:
        return
    haystack = data.lower()
    for identity in identities:
        needle = identity.lower()
        forms = {needle.encode('utf-8'), needle.encode('utf-16-le')}
        try:
            forms.add(needle.encode('latin-1'))
        except UnicodeError:
            pass
        if any(form.lower() in haystack for form in forms):
            fail('DOCUMENT_TYPE', 'Email whose Bcc recipient also appears elsewhere in the file: it is refused so that '
                 'no Bcc is kept')


# ------------------------------------------------------------ shared pieces

def _clean(value):
    """Header text as data: surrogate-escaped bytes decoded (UTF-8, else Windows-1252), whitespace collapsed."""
    from .documents import decode_text
    if any('\udc80' <= ch <= '\udcff' for ch in value):
        raw = value.encode('utf-8', 'surrogateescape')
        try:
            value = decode_text(raw)[0]
        except FrameworkError:
            value = raw.decode('latin-1')
    return ' '.join(value.replace('\x00', ' ').split())


def _safe_name(name, number):
    name = str(name or '').replace('\x00', '')
    name = re.split(r'[\\/]', name)[-1]
    name = ''.join(ch for ch in name if ch >= ' ' and ch != '\x7f').strip()[:MAX_NAME]
    return name or ('attachment-%d' % number)


class _Images(HTMLParser):
    """``img`` sources and alt texts of an HTML body (to map ``cid:`` references; nothing is fetched)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == 'img':
            values = {(k or '').lower(): (v or '') for k, v in attrs}
            self.images.append((values.get('src', '').strip(), ' '.join(values.get('alt', '').split())[:500]))

    handle_startendtag = handle_starttag


def _html_images(text):
    parser = _Images()
    try:
        parser.feed(text)
        parser.close()
    except (AssertionError, ValueError, RecursionError):
        return []
    return parser.images


def _body_unit(text, html, gaps, active):
    """The body unit (part 2) from decoded text; HTML goes through the HTML reader of the intake."""
    from .documents import _looks_like_html, _unit, read_html
    not_read = defaultdict(int)
    if html:
        source = text if _looks_like_html(text) else '<html><body>' + text + '</body></html>'
        try:
            parsed = read_html(source.encode('utf-8'))
        except FrameworkError:
            parsed = None
        if parsed is None:
            raw = ''
        else:
            raw = ' '.join(u['raw'] for u in parsed['units'])
            for unit in parsed['units']:
                for key, value in unit.get('not_extracted', {}).items():
                    not_read[key] += value
            for key, value in parsed['gaps'].items():
                gaps[key] += value
            active.update(parsed['active_content'])
    else:
        raw = text
    if '-----BEGIN PGP MESSAGE-----' in text:
        not_read['pgp_encrypted_text'] += 1
    if '-----BEGIN PGP SIGNED MESSAGE-----' in text:
        gaps['signature'] += 1
    return _unit('part', 2, 'Body', raw, dict(not_read))


def _assemble(kind, data, sha, header_lines, shown, body, gaps, active, visuals, attachments, encoding, signed):
    from .documents import _unit
    units = [_unit('part', 1, 'Headers', '\n'.join(header_lines)), body]
    for row in attachments:
        if row.get('document'):
            active.update(row['document']['active_content'])
    result = {'type': kind, 'unit_kind': 'part', 'sha256': sha, 'units': units,
              'gaps': dict(sorted((k, v) for k, v in gaps.items() if v)), 'active_content': sorted(active),
              'visual_candidates': visuals, 'charts': {}, 'rows': {}, 'cells': {},
              'email': shown, 'attachments': attachments}
    if encoding:
        result['encoding'] = encoding
    if signed:
        result['signature'] = 'NOT_VERIFIED'
    return result


def read_attachment(number, name, media_type, data, depth, budget, *, kind=None, inline=False):
    """One attachment, read by the same intake as its own sub-document (or reported as not read, with a reason)."""
    from . import documents
    name = _safe_name(name, number)
    row = {'number': number, 'name': name, 'media_type': (media_type or 'application/octet-stream')[:120],
           'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
    if inline:
        row['inline'] = True

    def not_read(reason, detail=None):
        row.update(status='NOT_READ', reason=reason)
        if detail:
            row['detail'] = str(detail)[:300]
        return row
    if depth > MAX_DEPTH:
        return not_read('DEPTH_LIMIT')
    if len(data) > MAX_ATTACHMENT_BYTES:
        return not_read('SIZE_LIMIT')
    budget['bytes'] += len(data)
    if budget['bytes'] > MAX_ATTACHMENT_TOTAL:
        return not_read('SIZE_LIMIT')
    if not data:
        return not_read('EMPTY')
    picture = _image_type(data, row['media_type'])
    if kind is None:
        detected = documents.detect(data)
        suffix = ('.' + name.rsplit('.', 1)[1].lower()) if '.' in name else ''
        if picture and suffix not in documents.EXTENSIONS:
            row['media_type'] = picture
            return not_read('PICTURE')
        if detected == 'legacy-office':
            return not_read('LEGACY_OFFICE')
        if suffix in documents.EXTENSIONS:
            try:
                kind = documents.check_type(name, data)
            except FrameworkError as exc:
                return not_read('TYPE_MISMATCH', exc)
        elif detected in documents.TYPES:
            kind = detected
        elif detected == 'text':
            kind = {'text/html': 'html', 'text/markdown': 'md', 'text/x-markdown': 'md', 'text/plain': 'txt'}.get(row['media_type'])
            if kind is None:
                return not_read('UNSUPPORTED_TYPE')
        else:
            return not_read('UNSUPPORTED_TYPE')
    try:
        parsed = documents._read_bytes(data, kind, depth, budget)
    except FrameworkError as exc:
        return not_read(exc.code, exc)
    budget['units'] += len(parsed['units'])
    if budget['units'] > documents.MAX_UNITS:
        return not_read('UNIT_LIMIT')
    row.update(status='READ', type=parsed['type'], unit_kind=parsed['unit_kind'], document=parsed)
    return row


# ------------------------------------------------------------ .eml (RFC 5322 / MIME)

def _part_text(part, gaps):
    """(text, encoding) of a text part: the declared charset when it decodes the bytes, else the intake fallback."""
    from .documents import decode_text
    payload = part.get_payload(decode=True) or b''
    charset = part.get_content_charset()
    if charset:
        try:
            codecs.lookup(charset)
            return payload.decode(charset), charset.lower()
        except (LookupError, UnicodeError):
            gaps['charset_not_matching'] += 1
    try:
        return decode_text(payload)
    except FrameworkError:
        gaps['body_not_text'] += 1
        return '', None


def read_eml(body, depth=0, budget=None):
    from .documents import MAX_TEXT_BYTES
    budget = budget if budget is not None else {'bytes': 0, 'units': 0}
    if not looks_like_eml(body):
        fail('DOCUMENT_TYPE', 'Email headers expected (From, and Date, Message-ID or MIME-Version)')
    try:
        message = BytesParser(policy=email_policy.default).parsebytes(body)
    except Exception:  # noqa: BLE001 - any parser failure is a malformed message
        fail('DOCUMENT_TYPE', 'Unreadable email message')
    gaps, active = defaultdict(int), set()
    leaves, signed = [], [False]
    count = [0]

    def walk(part, parent, nesting):
        count[0] += 1
        if count[0] > MAX_MIME_PARTS:
            fail('DOCUMENT_LIMIT', 'Too many MIME parts (limit ' + str(MAX_MIME_PARTS) + ')')
        if nesting > MAX_MIME_NESTING:
            fail('DOCUMENT_LIMIT', 'MIME parts nested too deeply')
        names = {type(d).__name__ for d in part.defects}
        if names & set(_REFUSED_DEFECTS):
            fail('DOCUMENT_TYPE', 'Malformed MIME structure (' + sorted(names & set(_REFUSED_DEFECTS))[0] + ')')
        gaps['mime_defect'] += len(part.defects)
        ctype = part.get_content_type()
        if ctype == 'message/rfc822':
            leaves.append((part, parent))
            return
        if part.is_multipart():
            if ctype == 'multipart/encrypted':
                gaps['encrypted_part'] += 1
                return
            if ctype == 'multipart/signed':
                signed[0] = True
            for child in part.iter_parts():
                walk(child, ctype, nesting + 1)
            return
        leaves.append((part, parent))
    try:
        walk(message, None, 0)
        try:
            chosen = message.get_body(preferencelist=('plain', 'html'))
        except (KeyError, LookupError, ValueError):
            chosen = None
        shown, lines = {}, []
        for key, label in SHOWN:
            try:
                # The date as written (the parsed form would be reformatted); the others decoded (RFC 2047).
                value = (next((v for k, v in message.raw_items() if k.lower() == 'date'), None) if key == 'date'
                         else message.get(key))
            except (ValueError, TypeError, IndexError):
                value = None
                gaps['header_not_readable'] += 1
            if value is not None and str(value).strip():
                text = _clean(str(value))
                shown[key] = text
                lines.append(label + ': ' + text)
        known = {k for k, _l in SHOWN} | {'bcc', BCC_TOMBSTONE.lower()}
        if message.get('bcc') is not None:
            gaps['bcc_not_shown'] = 1
        if message.get(BCC_TOMBSTONE) is not None:
            gaps['bcc_removed_at_intake'] = 1
        gaps['other_headers'] = sum(1 for k in message.keys() if k.lower() not in known)
        encoding = None
        text, html_text = '', False
        if chosen is not None and chosen.get_content_type() in ('text/plain', 'text/html'):
            text, encoding = _part_text(chosen, gaps)
            html_text = chosen.get_content_type() == 'text/html'
            if len(text.encode('utf-8', 'replace')) > MAX_TEXT_BYTES:
                fail('DOCUMENT_LIMIT', 'Email body larger than 8 MiB')
        body_unit = _body_unit(text, html_text, gaps, active)
        cids = {}
        visuals = []
        if html_text:
            for src, alt in _html_images(text):
                if src.lower().startswith('cid:'):
                    cids.setdefault(src[4:].strip().strip('<>'), alt)
                elif src:
                    visuals.append({'location': {'part': 2}, 'external': True})
        attachments, over = [], 0
        for part, parent in leaves:
            if part is chosen:
                continue
            ctype = part.get_content_type()
            disposition = part.get_content_disposition()
            if ctype in SIGNATURE_TYPES:
                signed[0] = True
                gaps['signature'] += 1
                continue
            if ctype in SMIME_TYPES:
                gaps['smime_part'] += 1
                continue
            if ctype in ('application/pgp-encrypted',):
                gaps['encrypted_part'] += 1
                continue
            if (ctype in ('text/plain', 'text/html') and parent == 'multipart/alternative' and disposition != 'attachment'):
                gaps['alternative_body'] += 1
                continue
            content_id = (part.get('content-id') or '').strip().strip('<>')
            if ctype == 'message/rfc822':
                inner = part.get_payload()
                cte = str(part.get('content-transfer-encoding') or '').strip().lower()
                if cte in ('base64', 'quoted-printable') and isinstance(inner, list) and inner:
                    # Not allowed by RFC 2046 but found in practice: the parser kept the encoded text as the body.
                    import binascii
                    import quopri
                    encoded = inner[0].as_bytes(policy=email_policy.default)
                    try:
                        data = binascii.a2b_base64(encoded) if cte == 'base64' else quopri.decodestring(encoded)
                    except (binascii.Error, ValueError):
                        data = b''
                else:
                    data = inner[0].as_bytes(policy=email_policy.default) if isinstance(inner, list) and inner else b''
            else:
                data = part.get_payload(decode=True) or b''
            if content_id and content_id in cids and _image_type(data, ctype):
                media = _image_type(data, ctype)
                visuals.append({'location': {'part': 2}, 'data': data, 'media_type': media, 'alt': cids[content_id],
                                'content_id': content_id[:200]})
                continue
            if not data and not part.get_filename() and ctype.startswith('text/'):
                continue           # an empty text part: nothing to read
            if len(attachments) >= MAX_ATTACHMENTS:
                over += 1
                continue
            number = len(attachments) + 1
            try:
                name = part.get_filename()
            except (ValueError, TypeError, LookupError):
                name = None
            if not name and ctype == 'message/rfc822':
                name = 'message-%d.eml' % number
            row = read_attachment(number, name, ctype, data, depth + 1, budget,
                                  kind='eml' if ctype == 'message/rfc822' else None, inline=disposition == 'inline')
            if row.get('reason') == 'PICTURE':
                visuals.append({'location': {'attachment': number}, 'data': data, 'media_type': row['media_type'], 'alt': ''})
            attachments.append(row)
        if over:
            gaps['attachments_over_limit'] = over
    except FrameworkError:
        raise
    except (LookupError, ValueError, TypeError, AttributeError, IndexError, AssertionError, UnicodeError) as exc:
        fail('DOCUMENT_TYPE', 'Unreadable email message: ' + type(exc).__name__)
    return _assemble('eml', body, hashlib.sha256(body).hexdigest(), lines, shown, body_unit, gaps, active, visuals,
                     attachments, encoding, signed[0])


# ------------------------------------------------------------ .msg (Outlook)

PT_UNICODE, PT_STRING8, PT_BINARY, PT_OBJECT = '001F', '001E', '0102', '000D'
_ATTACH_BY_VALUE, _ATTACH_EMBEDDED, _ATTACH_OLE = 1, 5, 6


def _props(cf, storage, header):
    from .cfb import STREAM
    entry = storage.children.get('__PROPERTIES_VERSION1.0')
    if entry is None or entry.type != STREAM:
        return {}
    raw = cf.read(entry)
    out = {}
    for offset in range(header, len(raw) - 15, 16):
        tag = struct.unpack_from('<I', raw, offset)[0]
        out[tag] = raw[offset + 8:offset + 16]
    return out


def _long(props, tag):
    value = props.get(tag)
    return struct.unpack_from('<I', value)[0] if value else None


def _codec(page):
    if page in (None, 0):
        return None
    name = {65001: 'utf-8', 20127: 'ascii', 28591: 'latin-1', 1200: 'utf-16-le'}.get(page, 'cp%d' % page)
    try:
        codecs.lookup(name)
    except LookupError:
        return None
    return name


def _stream(cf, storage, prop, kind):
    from .cfb import STREAM
    entry = storage.children.get('__SUBSTG1.0_%04X%s' % (prop, kind))
    return cf.read(entry) if entry is not None and entry.type == STREAM else None


def _text8(raw, codec, gaps):
    from .documents import decode_text
    if codec:
        try:
            return raw.decode(codec)
        except UnicodeError:
            gaps['charset_not_matching'] += 1
    try:
        return decode_text(raw)[0]
    except FrameworkError:
        return raw.decode('latin-1')


def _string(cf, storage, prop, codec, gaps):
    raw = _stream(cf, storage, prop, PT_UNICODE)
    if raw is not None:
        return raw.decode('utf-16-le', 'replace').split('\x00', 1)[0]
    raw = _stream(cf, storage, prop, PT_STRING8)
    if raw is not None:
        return _text8(raw, codec, gaps).split('\x00', 1)[0]
    return None


def _filetime(value):
    if not value:
        return None
    ticks = struct.unpack_from('<Q', value)[0]
    if not ticks or ticks > 2650467743999999999:          # after 9999-12-31
        return None
    moment = datetime.datetime(1601, 1, 1) + datetime.timedelta(microseconds=ticks // 10)
    return moment.strftime('%Y-%m-%dT%H:%M:%SZ')


def _msg_bcc_state(cf, storage):
    """``bcc_removed_at_intake`` when the Bcc of this message was overwritten at intake (:func:`without_bcc`),
    ``bcc_not_shown`` when a Bcc is still stored (never read), else None."""
    from .cfb import STORAGE, STREAM
    state = None
    for kind in (PT_UNICODE, PT_STRING8):
        entry = storage.children.get('__SUBSTG1.0_%04X%s' % (_PR_DISPLAY_BCC, kind))
        if entry is not None and entry.type == STREAM:
            if cf.read(entry).strip(b'\0'):
                return 'bcc_not_shown'
            state = 'bcc_removed_at_intake' if entry.size else state
        entry = storage.children.get('__SUBSTG1.0_%04X%s' % (_PR_TRANSPORT_HEADERS, kind))
        if entry is not None and entry.type == STREAM:
            raw = cf.read(entry)
            text = raw.decode('utf-16-le', 'replace') if kind == PT_UNICODE else raw.decode('latin-1')
            if re.search(r'(?im)^' + BCC_TOMBSTONE + ':', text):
                state = 'bcc_removed_at_intake'
    for name, entry in storage.children.items():
        if name.startswith('__RECIP_VERSION1.0_#') and entry.type == STORAGE:
            kind = _long(_props(cf, entry, 8), _PR_RECIPIENT_TYPE)
            if kind is not None and kind & 0xFF == _MAPI_BCC:
                streams = [c for n, c in entry.children.items() if n != '__PROPERTIES_VERSION1.0' and c.type == STREAM]
                if any(cf.read(c).strip(b'\0') for c in streams):
                    return 'bcc_not_shown'
                if any(c.size for c in streams):
                    state = 'bcc_removed_at_intake'
    return state


def read_msg(body, depth=0, budget=None):
    from .cfb import CompoundFile
    budget = budget if budget is not None else {'bytes': 0, 'units': 0}
    try:
        cf = CompoundFile(body)
    except (struct.error, IndexError, ValueError, OverflowError) as exc:
        fail('DOCUMENT_TYPE', 'Malformed compound file: ' + type(exc).__name__)
    if not looks_like_msg(cf):
        fail('DOCUMENT_TYPE', 'Compound file without an Outlook message (MAPI property streams expected)')
    return _msg(cf, cf.root, 32, hashlib.sha256(body).hexdigest(), depth, budget, body)


def _msg(cf, storage, header, sha, depth, budget, data=b''):
    from .cfb import STORAGE, decompress_rtf, rtf_text
    from .documents import MAX_TEXT_BYTES
    gaps, active = defaultdict(int), set()
    try:
        props = _props(cf, storage, header)
        codec = _codec(_long(props, 0x3FFD0003)) or _codec(_long(props, 0x3FDE0003))
        subject = _string(cf, storage, 0x0037, codec, gaps)
        sender_name = _string(cf, storage, 0x0C1A, codec, gaps)
        sender = _string(cf, storage, 0x5D01, codec, gaps) or _string(cf, storage, 0x0C1F, codec, gaps)
        if sender_name and sender and sender_name != sender:
            sender_text = sender_name + ' <' + sender + '>'
        else:
            sender_text = sender_name or sender
        values = {'from': sender_text, 'to': _string(cf, storage, 0x0E04, codec, gaps),
                  'cc': _string(cf, storage, 0x0E03, codec, gaps),
                  'date': _filetime(props.get(0x00390040)) or _filetime(props.get(0x0E060040)), 'subject': subject}
        shown, lines = {}, []
        for key, label in SHOWN:
            if values[key] and values[key].strip():
                text = _clean(values[key])
                shown[key] = text
                lines.append(label + ': ' + text)
        bcc = _msg_bcc_state(cf, storage)
        if bcc:
            gaps[bcc] = 1
        message_class = (_string(cf, storage, 0x001A, codec, gaps) or '').upper()
        signed = 'SMIME' in message_class and 'SIGNED' in message_class
        if 'SMIME' in message_class and not signed:
            gaps['smime_part'] += 1
        # Body: plain text, else HTML, else compressed RTF (decompressed and rendered as text, common case only).
        encoding = None
        text, html = _string(cf, storage, 0x1000, codec, gaps), False
        if text is None:
            raw_html = _stream(cf, storage, 0x1013, PT_BINARY)
            if raw_html is not None:
                text = _text8(raw_html, _codec(_long(props, 0x3FDE0003)) or codec, gaps).split('\x00', 1)[0]
                html = True
            else:
                text = _string(cf, storage, 0x1013, codec, gaps)
                html = text is not None
        if text is None:
            rtf = _stream(cf, storage, 0x1009, PT_BINARY)
            if rtf is not None:
                plain = decompress_rtf(rtf)
                rendered = rtf_text(plain) if plain is not None else None
                if rendered is None:
                    gaps['rtf_not_read'] += 1
                else:
                    text = rendered[0]
                    for key, value in rendered[1].items():
                        gaps[key] += value
                    gaps['rtf_formatting'] = 1
        text = text or ''
        if len(text.encode('utf-8', 'replace')) > MAX_TEXT_BYTES:
            fail('DOCUMENT_LIMIT', 'Email body larger than 8 MiB')
        if text:
            encoding = codec or 'utf-16-le'
        body_unit = _body_unit(text, html, gaps, active)
        cids, visuals = {}, []
        if html:
            for src, alt in _html_images(text):
                if src.lower().startswith('cid:'):
                    cids.setdefault(src[4:].strip().strip('<>'), alt)
                elif src:
                    visuals.append({'location': {'part': 2}, 'external': True})
        attachments, over = [], 0
        names = sorted(n for n, e in storage.children.items() if n.startswith('__ATTACH_VERSION1.0_#') and e.type == STORAGE)
        for name in names:
            entry = storage.children[name]
            aprops = _props(cf, entry, 8)
            method = _long(aprops, 0x37050003)
            filename = (_string(cf, entry, 0x3707, codec, gaps) or _string(cf, entry, 0x3704, codec, gaps)
                        or _string(cf, entry, 0x3001, codec, gaps))
            mime = (_string(cf, entry, 0x370E, codec, gaps) or 'application/octet-stream').strip().lower()
            content_id = (_string(cf, entry, 0x3712, codec, gaps) or '').strip().strip('<>')
            data = _stream(cf, entry, 0x3701, PT_BINARY)
            obj = entry.children.get('__SUBSTG1.0_3701000D')
            if mime in SMIME_TYPES or (filename or '').lower() == 'smime.p7m':
                gaps['smime_part' if not signed else 'signature'] += 1
                continue
            if mime in SIGNATURE_TYPES:
                gaps['signature'] += 1
                signed = True
                continue
            if data is not None and content_id and content_id in cids and _image_type(data, mime):
                visuals.append({'location': {'part': 2}, 'data': data, 'media_type': _image_type(data, mime),
                                'alt': cids[content_id], 'content_id': content_id[:200]})
                continue
            if len(attachments) >= MAX_ATTACHMENTS:
                over += 1
                continue
            number = len(attachments) + 1
            if obj is not None and obj.type == STORAGE and method in (_ATTACH_EMBEDDED, None):
                row = {'number': number, 'name': _safe_name(filename or ('message-%d.msg' % number), number),
                       'media_type': 'application/vnd.ms-outlook', 'embedded_message': True}
                if depth + 1 > MAX_DEPTH:
                    row.update(status='NOT_READ', reason='DEPTH_LIMIT')
                else:
                    try:
                        inner = _msg(cf, obj, 24, None, depth + 1, budget)
                    except FrameworkError as exc:
                        row.update(status='NOT_READ', reason=exc.code, detail=str(exc)[:300])
                    else:
                        budget['units'] += len(inner['units'])
                        row.update(status='READ', type='msg', unit_kind='part', document=inner)
                attachments.append(row)
                continue
            if obj is not None or method == _ATTACH_OLE:
                attachments.append({'number': number, 'name': _safe_name(filename, number), 'media_type': mime[:120],
                                    'status': 'NOT_READ', 'reason': 'OLE_OBJECT'})
                continue
            if data is None:
                reason = 'BY_REFERENCE' if method in (2, 3, 4, 7) else 'NO_DATA'
                attachments.append({'number': number, 'name': _safe_name(filename, number), 'media_type': mime[:120],
                                    'status': 'NOT_READ', 'reason': reason})
                continue
            row = read_attachment(number, filename, mime, data, depth + 1, budget)
            if row.get('reason') == 'PICTURE':
                visuals.append({'location': {'attachment': number}, 'data': data, 'media_type': row['media_type'], 'alt': ''})
            attachments.append(row)
        if over:
            gaps['attachments_over_limit'] = over
        recipients = sum(1 for n in storage.children if n.startswith('__RECIP_VERSION1.0_#'))
        if recipients:
            gaps['recipient_details'] = recipients
    except FrameworkError:
        raise
    except (struct.error, IndexError, ValueError, KeyError, OverflowError, UnicodeError) as exc:
        fail('DOCUMENT_TYPE', 'Unreadable Outlook message: ' + type(exc).__name__)
    if sha is None:
        sha = hashlib.sha256(('\n'.join(lines) + '\n' + body_unit['raw']).encode('utf-8')).hexdigest()
    return _assemble('msg', data, sha, lines, shown, body_unit, gaps, active, visuals, attachments, encoding, signed)


# ------------------------------------------------------------ views

def attachment_label(path):
    return '.'.join(str(n) for n in path)


def walk_attachments(parsed, path=()):
    """(path, row) for every attachment, depth first (path: the attachment numbers from the top message)."""
    for row in parsed.get('attachments', []):
        here = path + (row['number'],)
        yield here, row
        if row.get('document'):
            yield from walk_attachments(row['document'], here)


def location_with(path, location):
    """An attachment location: ``{"attachment": N}`` or ``[N, K]`` for nested ones, plus the inner unit key."""
    inner = dict(location)
    if 'attachment' in inner:
        nested = inner.pop('attachment')
        path = tuple(path) + tuple(nested if isinstance(nested, list) else [nested])
    return {'attachment': path[0] if len(path) == 1 else list(path), **inner}


def resolve(parsed, attachment):
    """(row, document) of the attachment an evidence item cites; (None, None) when there is no such attachment."""
    path = attachment if isinstance(attachment, list) else [attachment]
    doc, row = parsed, None
    for number in path:
        row = next((r for r in (doc or {}).get('attachments', []) if r['number'] == number), None)
        if row is None:
            return None, None
        doc = row.get('document')
    return row, doc
