"""Visual units of a PPTX, DOCX or PDF (v1.31: and of ODT, ODP, ODS, XLSX packages) for LLM reading (v1.29, chantier 2: the LLM reads, the human validates).

The deterministic intake reads shape text and chart data caches only; pictures, unread charts, SmartArt, groups of shapes and
connectors are reported as NOT read. This module collects what an LLM may read instead, as image
units pinned by SHA-256, and never interprets them itself:

- ``embedded``: the pictures stored in the package (``ppt/media``, ``word/media``) referenced from a
  slide or from the DOCX body, with their location (slide number, or heading-delimited section number
  as in ``llm_assist.index_document``), alt text and size. PNG, JPEG and GIF are sendable; EMF, WMF,
  SVG, TIFF, BMP and other formats are reported as not sendable.
- ``rendered``: the embedded pictures plus a PNG rendering, made by a local LibreOffice (``soffice``),
  of each slide (PPTX) or page (DOCX) that carries visuals (pictures, charts, SmartArt, embedded objects,
  groups of shapes, connectors). Rendering is opt-in, runs in a temporary directory with its own profile,
  under a timeout, on a sanitized copy whose external relationships are removed (LibreOffice is not
  asked to fetch anything). Without ``soffice`` only the embedded pictures are collected, and this is
  reported. LibreOffice is an optional tool found on the machine, never a dependency of IAF.

Limits are enforced by refusing, never by resampling: at most ``MAX_IMAGES`` images, ``MAX_IMAGE_BYTES``
each and ``MAX_TOTAL_BYTES`` in all. Everything not sent is listed with a reason.
"""
import hashlib
import os
import posixpath
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from .architecture_assessment import _rels, _slide_parts, safe_xml, slide_inventory
from .model import fail

MODES = ('none', 'embedded', 'rendered')
MAX_IMAGES = 40
MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_TOTAL_BYTES = 24 * 1024 * 1024
MAX_SOURCE_BYTES = 30 * 1024 * 1024
MAX_RENDER_COPY_BYTES = 512 * 1024 * 1024   # disk used by the single-slide copies of one render
MAX_ALT_TEXT = 500
RENDER_TIMEOUT = 180
SENDABLE = ('image/png', 'image/jpeg', 'image/gif')
NOT_SENDABLE_REASON = 'FORMAT_NOT_SENDABLE'

_A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'
_P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
_R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
_W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
_WP = '{http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing}'
_V = '{urn:schemas-microsoft-com:vml}'
_PIC = '{http://schemas.openxmlformats.org/drawingml/2006/picture}'
_EXTERNAL_REL = re.compile(rb'<(?:\w+:)?Relationship\b[^>]*\bTargetMode\s*=\s*["\']External["\'][^>]*/>')
_SLD_ID = re.compile(rb'<(?:\w+:)?sldId\b[^>]*/>')


# ------------------------------------------------------------ formats

def sniff(data):
    """Media type from the bytes themselves (file extensions are not trusted)."""
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return 'image/png'
    if data.startswith(b'\xff\xd8\xff'):
        return 'image/jpeg'
    if data[:6] in (b'GIF87a', b'GIF89a'):
        return 'image/gif'
    if data[:4] == b'\x01\x00\x00\x00' and data[40:44] == b' EMF':
        return 'image/x-emf'
    if data[:4] in (b'\xd7\xcd\xc6\x9a', b'\x01\x00\x09\x00', b'\x02\x00\x09\x00'):
        return 'image/x-wmf'
    head = data[:512].lstrip().lower()
    if head.startswith(b'<svg') or (head.startswith(b'<?xml') and b'<svg' in data[:2048].lower()):
        return 'image/svg+xml'
    if data[:4] in (b'II*\x00', b'MM\x00*'):
        return 'image/tiff'
    if data[:2] == b'BM':
        return 'image/bmp'
    return 'application/octet-stream'


def dimensions(data, media_type):
    """(width, height) in pixels when cheaply known from the header, else (None, None)."""
    try:
        if media_type == 'image/png' and data[12:16] == b'IHDR':
            return struct.unpack('>II', data[16:24])
        if media_type == 'image/gif':
            return struct.unpack('<HH', data[6:10])
        if media_type == 'image/jpeg':
            i = 2
            while i + 9 < len(data):
                if data[i] != 0xFF:
                    i += 1
                    continue
                marker = data[i + 1]
                if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                    i += 2
                    continue
                length = struct.unpack('>H', data[i + 2:i + 4])[0]
                if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                    height, width = struct.unpack('>HH', data[i + 5:i + 9])
                    return width, height
                i += 2 + length
    except struct.error:
        pass
    return None, None


# ------------------------------------------------------------ LibreOffice

def find_soffice():
    """Path of a local LibreOffice, or None. IAF_SOFFICE may name it explicitly ('' disables rendering)."""
    configured = os.environ.get('IAF_SOFFICE')
    if configured is not None:
        return configured if configured and Path(configured).is_file() and os.access(configured, os.X_OK) else None
    for name in ('soffice', 'libreoffice'):
        found = shutil.which(name)
        if found:
            return found
    return None


def capabilities():
    """What the UI needs to offer the options: render availability, limits and sendable formats."""
    return {'render_available': find_soffice() is not None, 'modes': list(MODES),
            'limits': {'max_images': MAX_IMAGES, 'max_image_bytes': MAX_IMAGE_BYTES, 'max_total_bytes': MAX_TOTAL_BYTES},
            'sendable_formats': list(SENDABLE)}


def _soffice(binary, args, workdir, timeout):
    """Run LibreOffice headless with a throw-away profile; no shell, bounded time, no inherited proxies."""
    profile = Path(workdir) / 'profile'
    env = {'HOME': str(workdir), 'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'LANG': 'C.UTF-8',
           'TMPDIR': str(workdir)}
    command = [binary, '--headless', '--invisible', '--norestore', '--nologo', '--nodefault', '--nolockcheck',
               '-env:UserInstallation=' + profile.as_uri()] + args
    try:
        subprocess.run(command, cwd=str(workdir), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return 'RENDER_TIMEOUT'
    except OSError:
        return 'RENDER_FAILED'
    return 'OK'


def _sanitized_members(path):
    """Package members with external relationships removed (the renderer is never asked to fetch)."""
    with ZipFile(path) as z:
        infos = z.infolist()
        if len(infos) > 3000 or sum(i.file_size for i in infos) > 400 * 1024 * 1024:
            fail('VISUAL_LIMIT', 'Package too large to render')
        members = []
        for info in infos:
            data = z.read(info.filename)
            if info.filename.endswith('.rels'):
                data = _EXTERNAL_REL.sub(b'', data)
            members.append((info.filename, data))
    return members


def _write_zip(path, members):
    with ZipFile(path, 'w', ZIP_DEFLATED) as out:
        for name, data in members:
            out.writestr(name, data)


def _single_slide_copy(members, position):
    """Copy of the deck whose slide list keeps only the slide at this position (1-based)."""
    out = []
    for name, data in members:
        if name == 'ppt/presentation.xml':
            seen = [0]

            def keep(match):
                seen[0] += 1
                return match.group(0) if seen[0] == position else b''
            data = _SLD_ID.sub(keep, data)
        out.append((name, data))
    return out


def _render_slides(source, positions, binary, timeout):
    """{position: png bytes}, status. One LibreOffice run converts every single-slide copy."""
    with tempfile.TemporaryDirectory(prefix='iaf-render-') as folder:
        folder = Path(folder)
        members = _sanitized_members(source)
        if sum(len(d) for _, d in members) * len(positions) > MAX_RENDER_COPY_BYTES:
            return {}, 'RENDER_SKIPPED_TOO_LARGE'
        inputs = []
        for position in positions:
            target = folder / ('slide-%03d.pptx' % position)
            _write_zip(target, _single_slide_copy(members, position))
            inputs.append(str(target))
        status = _soffice(binary, ['--convert-to', 'png', '--outdir', str(folder / 'out')] + inputs, folder, timeout)
        if status != 'OK':
            return {}, status
        images = {}
        for position in positions:
            png = folder / 'out' / ('slide-%03d.png' % position)
            if png.is_file():
                images[position] = png.read_bytes()
        return images, 'RENDERED' if images else 'RENDER_FAILED'


def _page_has_visuals(root):
    if next(root.iter(_P + 'pic'), None) is not None or next(root.iter(_P + 'cxnSp'), None) is not None:
        return True
    for shape in root.iter(_P + 'sp'):
        text = ''.join(t.text or '' for t in shape.iter(_A + 't')).strip()
        if not text and shape.find('.//' + _A + 'custGeom') is not None:
            return True
    return False


def _render_pages(source, binary, timeout, wanted):
    """DOCX: sanitized copy -> PDF -> one-slide-per-page presentation -> PNG of the pages carrying visuals."""
    with tempfile.TemporaryDirectory(prefix='iaf-render-') as folder:
        folder = Path(folder)
        copy = folder / 'document.docx'
        _write_zip(copy, _sanitized_members(source))
        status = _soffice(binary, ['--convert-to', 'pdf', '--outdir', str(folder / 'pdf'), str(copy)], folder, timeout)
        pdf = folder / 'pdf' / 'document.pdf'
        if status != 'OK' or not pdf.is_file():
            return {}, [], status if status != 'OK' else 'RENDER_FAILED'
        status = _soffice(binary, ['--infilter=impress_pdf_import', '--convert-to', 'pptx', '--outdir', str(folder / 'pages'),
                                   str(pdf)], folder, timeout)
        pages = folder / 'pages' / 'document.pptx'
        if status != 'OK' or not pages.is_file():
            return {}, [], status if status != 'OK' else 'RENDER_FAILED'
        try:
            with ZipFile(pages) as z:
                parts = _slide_parts(z)
                visual_pages = [n for n, part in parts.items() if _page_has_visuals(safe_xml(z.read(part)))]
        except (BadZipFile, ElementTree.ParseError, KeyError, ValueError):
            return {}, [], 'RENDER_FAILED'
        selected = visual_pages[:wanted]
        if not selected:
            return {}, visual_pages, 'NO_VISUAL_PAGE'
        images, status = _render_slides(pages, selected, binary, timeout)
        return images, visual_pages, status


# ------------------------------------------------------------ embedded pictures

def _alt(text):
    text = ' '.join((text or '').split())
    return text[:MAX_ALT_TEXT]


def _pptx_pictures(path):
    """[(slide, member, alt_text or '')] in slide order, plus external picture links and visual slides."""
    pictures, external, visual_slides = [], [], []
    inventory = slide_inventory(path)['slides']
    with ZipFile(path) as z:
        for number, part in _slide_parts(z).items():
            root = safe_xml(z.read(part))
            rels = _rels(z, part)
            alt = {}
            for pic in root.iter(_P + 'pic'):
                descr = pic.find('.//' + _P + 'cNvPr')
                for blip in pic.iter(_A + 'blip'):
                    alt[id(blip)] = _alt(descr.get('descr') if descr is not None else '')
            for blip in root.iter(_A + 'blip'):
                for attr in (_R + 'embed', _R + 'link'):
                    rid = blip.get(attr)
                    if not rid or rid not in rels:
                        continue
                    _kind, target, is_external = rels[rid]
                    if is_external or attr == _R + 'link':
                        external.append({'location': {'slide': number}, 'reason': 'EXTERNAL_LINK_NOT_FETCHED'})
                    else:
                        pictures.append((number, target, alt.get(id(blip), '')))
            counts = inventory[number]['not_extracted']
            groups = next(root.iter(_P + 'grpSp'), None) is not None
            connectors = next(root.iter(_P + 'cxnSp'), None) is not None
            if any(counts.get(k) for k in ('picture', 'chart', 'diagram', 'embedded_object')) or groups or connectors:
                visual_slides.append(number)
    return pictures, external, visual_slides


def _docx_pictures(path):
    """[(section, member, alt_text)] with the section numbering of llm_assist._docx_sections, plus
    external links and whether the body carries any drawing (pictures, shapes, SmartArt, charts)."""
    pictures, external = [], []
    has_drawing = False
    with ZipFile(path) as z:
        if len(z.infolist()) > 3000:
            fail('VISUAL_LIMIT', 'Too many package members')
        root = safe_xml(z.read('word/document.xml'))
        rels = _rels(z, 'word/document.xml')
        number, current = 1, False
        for paragraph in root.iter(_W + 'p'):
            text = ' '.join(n.text or '' for n in paragraph.iter() if n.tag == _W + 't').strip()
            style = paragraph.find('.//' + _W + 'pStyle')
            is_heading = style is not None and str(style.get(_W + 'val', '')).lower().startswith(('heading', 'titre'))
            if is_heading and current:
                number += 1
                current = False
            if text:
                current = True
            for drawing in list(paragraph.iter(_W + 'drawing')) + list(paragraph.iter(_W + 'pict')):
                has_drawing = True
                doc_pr = drawing.find('.//' + _WP + 'docPr')
                alt = _alt(doc_pr.get('descr') if doc_pr is not None else '')
                refs = [(b.get(_R + 'embed'), b.get(_R + 'link')) for b in drawing.iter(_A + 'blip')]
                refs += [(v.get(_R + 'id'), None) for v in drawing.iter(_V + 'imagedata')]
                for embed, link in refs:
                    for rid, linked in ((embed, False), (link, True)):
                        if not rid or rid not in rels:
                            continue
                        _kind, target, is_external = rels[rid]
                        if is_external or linked:
                            external.append({'location': {'section': number}, 'reason': 'EXTERNAL_LINK_NOT_FETCHED'})
                        else:
                            pictures.append((number, target, alt))
    return pictures, external, has_drawing


# ------------------------------------------------------------ collection

def _unit(data, *, origin, location_kind, number, part=None, alt_text=''):
    media_type = sniff(data)
    width, height = dimensions(data, media_type)
    unit = {'origin': origin, 'location_kind': location_kind, 'locations': [number], 'media_type': media_type,
            'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'width': width, 'height': height,
            'data': data}
    if part:
        unit['part'] = part
    unit['alt_text'] = [alt_text] if alt_text else []
    return unit


def collect(path, mode, *, soffice=None, timeout=RENDER_TIMEOUT):
    """Visual units of a PPTX/DOCX/PDF: {'mode', 'images': [...with 'data' bytes], 'not_sent': [...], 'render': {...}}.

    ``soffice``: path of LibreOffice for ``rendered`` (default: found on the machine); ``False`` forces
    the embedded-only path (as when LibreOffice is absent)."""
    if mode not in MODES:
        fail('VISUAL_MODE', 'visuals must be one of: ' + ', '.join(MODES))
    path = Path(path)
    suffix = path.suffix.lower()
    from .documents import EXTENSIONS
    if suffix not in EXTENSIONS:
        fail('DOCUMENT_TYPE', 'Visual reading supports: ' + ', '.join(sorted(EXTENSIONS)))
    if not path.is_file() or path.stat().st_size > MAX_SOURCE_BYTES:
        fail('DOCUMENT_LIMIT', 'Missing source or source larger than 30 MiB')
    result = {'mode': mode, 'images': [], 'not_sent': [], 'render': {'status': 'NOT_REQUESTED'}}
    if mode == 'none':
        return result
    if suffix not in ('.pptx', '.docx', '.pdf'):
        return _finish(result, _document_candidates(path, mode, result))
    kind = 'slide' if suffix == '.pptx' else 'section'
    if suffix == '.pdf':
        return _finish(result, *_pdf_candidates(path, mode, soffice, timeout, result))
    try:
        if suffix == '.pptx':
            pictures, external, visual_locations = _pptx_pictures(path)
        else:
            pictures, external, has_drawing = _docx_pictures(path)
            visual_locations = []
        result['not_sent'].extend(external)
        candidates = []   # (sort key, unit or not-sent row)
        by_sha = {}
        with ZipFile(path) as z:
            for number, member, alt in pictures:
                try:
                    info = z.getinfo(member)
                except KeyError:
                    result['not_sent'].append({'location': {kind: number}, 'part': member, 'reason': 'MISSING_PART'})
                    continue
                if info.file_size > MAX_IMAGE_BYTES:
                    result['not_sent'].append({'location': {kind: number}, 'part': member, 'reason': 'IMAGE_TOO_LARGE',
                                               'bytes': info.file_size})
                    continue
                data = z.read(member)
                sha = hashlib.sha256(data).hexdigest()
                if sha in by_sha:   # same picture again: one unit, several locations
                    unit = by_sha[sha]
                    if number not in unit['locations']:
                        unit['locations'].append(number)
                    if alt and alt not in unit['alt_text']:
                        unit['alt_text'].append(alt)
                    continue
                unit = _unit(data, origin='embedded_picture', location_kind=kind, number=number, part=member, alt_text=alt)
                by_sha[sha] = unit
                candidates.append(((number, 0, len(candidates)), unit))
    except (BadZipFile, ElementTree.ParseError, KeyError, ValueError, RuntimeError) as exc:
        fail('DOCUMENT_TYPE', 'Document could not be parsed for visuals: ' + type(exc).__name__)
    if mode == 'rendered':
        binary = find_soffice() if soffice is None else (soffice or None)
        if not binary:
            result['render'] = {'status': 'SOFFICE_NOT_AVAILABLE'}
        elif suffix == '.pptx':
            wanted = visual_locations[:MAX_IMAGES]
            images, status = _render_slides(path, wanted, binary, timeout) if wanted else ({}, 'NO_VISUAL_SLIDE')
            result['render'] = {'status': status, 'requested': wanted}
            for number in wanted:
                if number in images:
                    candidates.append(((number, 1, 0), _unit(images[number], origin='rendered_slide', location_kind='slide',
                                                             number=number)))
                elif status == 'RENDERED':
                    result['not_sent'].append({'location': {'slide': number}, 'reason': 'RENDER_FAILED'})
            for number in visual_locations[MAX_IMAGES:]:
                result['not_sent'].append({'location': {'slide': number}, 'reason': 'IMAGE_LIMIT'})
        elif not has_drawing:
            result['render'] = {'status': 'NO_VISUAL_PAGE'}
        else:
            images, pages, status = _render_pages(path, binary, timeout, MAX_IMAGES)
            result['render'] = {'status': status, 'requested': pages[:MAX_IMAGES]}
            for number in pages[:MAX_IMAGES]:
                if number in images:
                    candidates.append(((10 ** 6 + number, 1, 0), _unit(images[number], origin='rendered_page',
                                                                       location_kind='page', number=number)))
                elif status == 'RENDERED':
                    result['not_sent'].append({'location': {'page': number}, 'reason': 'RENDER_FAILED'})
            for number in pages[MAX_IMAGES:]:
                result['not_sent'].append({'location': {'page': number}, 'reason': 'IMAGE_LIMIT'})
    return _finish(result, candidates)


def _pdf_candidates(path, mode, soffice, timeout, result):
    """PDF (v1.30): the pictures drawn on each page (JPEG as stored; 8-bit grey/RGB Flate images re-wrapped
    losslessly as PNG; other encodings listed as not sendable) and, in ``rendered`` mode, a PNG of each page
    that carries visuals or no text (likely scanned), made by a local LibreOffice. Location kind ``page``."""
    from . import pdf_text
    parsed = pdf_text.read(path)
    doc = parsed['_doc']
    candidates, by_sha = [], {}
    for number, streams in sorted(parsed['image_streams'].items()):
        for stream in streams:
            data, media_type = pdf_text.image_bytes(doc, stream)
            if data is None:
                result['not_sent'].append({'location': {'page': number}, 'reason': media_type})
                continue
            if len(data) > MAX_IMAGE_BYTES:
                result['not_sent'].append({'location': {'page': number}, 'reason': 'IMAGE_TOO_LARGE', 'bytes': len(data)})
                continue
            sha = hashlib.sha256(data).hexdigest()
            if sha in by_sha:
                if number not in by_sha[sha]['locations']:
                    by_sha[sha]['locations'].append(number)
                continue
            unit = _unit(data, origin='embedded_picture', location_kind='page', number=number)
            by_sha[sha] = unit
            candidates.append(((number, 0, len(candidates)), unit))
    for row in parsed['pages']:
        if row['inline_images']:
            result['not_sent'].append({'location': {'page': row['number']}, 'reason': 'INLINE_IMAGE_NOT_EXTRACTED'})
    if mode == 'rendered':
        binary = find_soffice() if soffice is None else (soffice or None)
        wanted = pdf_text.visual_pages(parsed)
        if not binary:
            result['render'] = {'status': 'SOFFICE_NOT_AVAILABLE'}
        elif not wanted:
            result['render'] = {'status': 'NO_VISUAL_PAGE'}
        else:
            selected = wanted[:MAX_IMAGES]
            images, status = _render_pdf_pages(path, selected, binary, timeout)
            result['render'] = {'status': status, 'requested': selected}
            for number in selected:
                if number in images:
                    candidates.append(((number, 1, 0), _unit(images[number], origin='rendered_page', location_kind='page',
                                                             number=number)))
                elif status == 'RENDERED':
                    result['not_sent'].append({'location': {'page': number}, 'reason': 'RENDER_FAILED'})
            for number in wanted[MAX_IMAGES:]:
                result['not_sent'].append({'location': {'page': number}, 'reason': 'IMAGE_LIMIT'})
    return (candidates,)


def _document_candidates(path, mode, result):
    """v1.31, the other types of ``iaf.documents``: the pictures stored in an ODT, ODP, ODS or XLSX package, at the
    location the intake gives them (section, slide, sheet). Pictures of Markdown and HTML are links: never fetched.
    No rendering is made for these types (``rendered`` keeps the embedded pictures and says so)."""
    from .documents import read
    parsed = read(path)
    candidates, by_sha = [], {}
    if mode == 'rendered':
        result['render'] = {'status': 'NOT_SUPPORTED_FOR_TYPE'}
    if parsed['type'] in ('md', 'html'):
        for unit in parsed['units']:
            if unit.get('not_extracted', {}).get('picture'):
                result['not_sent'].append({'location': {unit['kind']: unit['number']}, 'reason': 'EXTERNAL_LINK_NOT_FETCHED'})
        return candidates
    if parsed['type'] in ('eml', 'msg'):
        return _email_candidates(parsed, result)
    with ZipFile(path) as z:
        for row in parsed['visual_candidates']:
            kind, number = next(iter(row['location'].items()))
            if row.get('external'):
                result['not_sent'].append({'location': row['location'], 'reason': 'EXTERNAL_LINK_NOT_FETCHED'})
                continue
            member = row['part']
            try:
                info = z.getinfo(member)
            except KeyError:
                result['not_sent'].append({'location': row['location'], 'part': member, 'reason': 'MISSING_PART'})
                continue
            if info.file_size > MAX_IMAGE_BYTES:
                result['not_sent'].append({'location': row['location'], 'part': member, 'reason': 'IMAGE_TOO_LARGE',
                                           'bytes': info.file_size})
                continue
            data = z.read(member)
            sha = hashlib.sha256(data).hexdigest()
            if sha in by_sha:
                unit = by_sha[sha]
                if number not in unit['locations']:
                    unit['locations'].append(number)
                if row.get('alt') and row['alt'] not in unit['alt_text']:
                    unit['alt_text'].append(_alt(row['alt']))
                continue
            unit = _unit(data, origin='embedded_picture', location_kind=kind, number=number, part=member,
                         alt_text=_alt(row.get('alt', '')))
            by_sha[sha] = unit
            candidates.append(((number, 0, len(candidates)), unit))
    return candidates


def _email_candidates(parsed, result):
    """v1.32, email messages: the ``cid:`` pictures of an HTML body (location ``part`` 2) and the pictures attached
    to the message (location ``attachment`` N), from the decoded MIME parts; remote pictures are never fetched. The
    pictures inside an attachment that is itself a document are not collected (listed, reason
    ``IN_ATTACHMENT_NOT_COLLECTED``): read that attachment as its own source to send them."""
    from .email_documents import location_with, walk_attachments
    candidates, by_sha = [], {}
    for row in parsed['visual_candidates']:
        kind, number = next(iter(row['location'].items()))
        if row.get('external'):
            result['not_sent'].append({'location': row['location'], 'reason': 'EXTERNAL_LINK_NOT_FETCHED'})
            continue
        data = row['data']
        if len(data) > MAX_IMAGE_BYTES:
            result['not_sent'].append({'location': row['location'], 'reason': 'IMAGE_TOO_LARGE', 'bytes': len(data)})
            continue
        sha = hashlib.sha256(data).hexdigest()
        if sha in by_sha and by_sha[sha]['location_kind'] == kind:
            unit = by_sha[sha]
            if number not in unit['locations']:
                unit['locations'].append(number)
            continue
        unit = _unit(data, origin='embedded_picture', location_kind=kind, number=number, alt_text=_alt(row.get('alt', '')))
        by_sha.setdefault(sha, unit)
        candidates.append(((number if kind == 'part' else 10 ** 6 + number, 0, len(candidates)), unit))
    for path, row in walk_attachments(parsed):
        doc = row.get('document')
        if doc and doc['visual_candidates'] or (doc and doc['type'] in ('pdf', 'pptx', 'docx')
                                                and any(u.get('not_extracted', {}).get('picture') or u.get('not_extracted', {}).get('inline_image')
                                                        for u in doc['units'])):
            result['not_sent'].append({'location': location_with(path, {}), 'reason': 'IN_ATTACHMENT_NOT_COLLECTED'})
    return candidates


def _render_pdf_pages(source, pages, binary, timeout):
    """PDF -> one-slide-per-page presentation (LibreOffice PDF import) -> PNG of the selected pages."""
    with tempfile.TemporaryDirectory(prefix='iaf-render-') as folder:
        folder = Path(folder)
        copy = folder / 'document.pdf'
        copy.write_bytes(Path(source).read_bytes())
        status = _soffice(binary, ['--infilter=impress_pdf_import', '--convert-to', 'pptx', '--outdir', str(folder / 'pages'),
                                   str(copy)], folder, timeout)
        converted = folder / 'pages' / 'document.pptx'
        if status != 'OK' or not converted.is_file():
            return {}, status if status != 'OK' else 'RENDER_FAILED'
        return _render_slides(converted, pages, binary, timeout)


def _finish(result, candidates):
    total = 0
    counters = {'embedded_picture': 0}
    for _key, unit in sorted(candidates, key=lambda row: row[0]):
        location = {unit['location_kind']: unit['locations'][0]}
        row = {'location': location, 'media_type': unit['media_type'], 'bytes': unit['bytes'], 'sha256': unit['sha256']}
        if 'part' in unit:
            row['part'] = unit['part']
        if unit['media_type'] not in SENDABLE:
            result['not_sent'].append({**row, 'reason': NOT_SENDABLE_REASON})
        elif unit['bytes'] > MAX_IMAGE_BYTES:
            result['not_sent'].append({**row, 'reason': 'IMAGE_TOO_LARGE'})
        elif len(result['images']) >= MAX_IMAGES:
            result['not_sent'].append({**row, 'reason': 'IMAGE_LIMIT'})
        elif total + unit['bytes'] > MAX_TOTAL_BYTES:
            result['not_sent'].append({**row, 'reason': 'TOTAL_LIMIT'})
        else:
            if unit['origin'] == 'embedded_picture':
                counters['embedded_picture'] += 1
                unit['id'] = 'img-%03d' % counters['embedded_picture']
            else:
                unit['id'] = '%s-%03d' % (unit['location_kind'], unit['locations'][0])
            total += unit['bytes']
            result['images'].append(unit)
    result['images'].sort(key=lambda u: (u['origin'] != 'embedded_picture', u['id']))
    result['not_sent'].sort(key=lambda r: (sorted(r['location'].items()), r.get('part', ''), r['reason']))
    return result


def refs(collected):
    """Image references for a request: everything except the bytes."""
    keys = ('id', 'origin', 'location_kind', 'locations', 'media_type', 'bytes', 'sha256', 'width', 'height', 'part', 'alt_text')
    return [{k: u[k] for k in keys if k in u} for u in collected['images']]


def extension(media_type):
    return {'image/png': 'png', 'image/jpeg': 'jpg', 'image/gif': 'gif'}[media_type]


def file_name(ref):
    return ref['id'] + '.' + extension(ref['media_type'])


def check_ref(ref):
    """Closed shape of an image reference in a request (also used when a request file is read back)."""
    allowed = {'id', 'origin', 'location_kind', 'locations', 'media_type', 'bytes', 'sha256', 'width', 'height', 'part', 'alt_text'}
    if (not isinstance(ref, dict) or not {'id', 'origin', 'location_kind', 'locations', 'media_type', 'bytes', 'sha256'} <= set(ref)
            or set(ref) - allowed
            or not isinstance(ref['id'], str) or not re.fullmatch(r'(img|slide|page)-[0-9]{3}', ref['id'])
            or ref['origin'] not in ('embedded_picture', 'rendered_slide', 'rendered_page')
            or ref['location_kind'] not in ('slide', 'section', 'page', 'sheet', 'part', 'attachment')   # v1.32: part, attachment (emails)
            or not isinstance(ref['locations'], list) or not 1 <= len(ref['locations']) <= 500
            or any(type(n) is not int or n < 1 for n in ref['locations'])
            or ref['media_type'] not in SENDABLE
            or type(ref['bytes']) is not int or not 0 < ref['bytes'] <= MAX_IMAGE_BYTES
            or not isinstance(ref['sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', ref['sha256'])):
        fail('VISUAL_CONTRACT', 'Invalid image reference in the request')
    return ref


def _verified(ref, data, total):
    if hashlib.sha256(data).hexdigest() != ref['sha256'] or len(data) != ref['bytes'] or sniff(data) != ref['media_type']:
        fail('VISUAL_PIN', 'Image differs from its pinned SHA-256: ' + ref['id'])
    total += len(data)
    if total > MAX_TOTAL_BYTES:
        fail('VISUAL_LIMIT', 'Images exceed the total size limit')
    image = {'id': ref['id'], 'media_type': ref['media_type'], 'data': data, 'sha256': ref['sha256'],
             'label': 'Image %s (%s %s)' % (ref['id'], ref['location_kind'], ', '.join(str(n) for n in ref['locations']))}
    return image, total


def load_images(request_refs, folder):
    """Read the image files written next to a request and verify each one against its pinned SHA-256."""
    folder = Path(folder)
    images, total = [], 0
    if not isinstance(request_refs, list) or len(request_refs) > MAX_IMAGES:
        fail('VISUAL_LIMIT', 'Too many images in the request')
    for ref in request_refs:
        check_ref(ref)
        path = folder / file_name(ref)
        if not path.is_file() or path.is_symlink() or path.stat().st_size > MAX_IMAGE_BYTES:
            fail('VISUAL_MISSING', 'Image file missing or oversized: ' + file_name(ref))
        image, total = _verified(ref, path.read_bytes(), total)
        images.append(image)
    return images


def images_from_payload(request_refs, supplied):
    """v1.30 (Studio server call): the images the page received from the prepare step, sent back as
    ``[{'id', 'content_base64'}]`` in the request's order, each verified against its pinned SHA-256."""
    import base64
    import binascii
    if not isinstance(request_refs, list) or len(request_refs) > MAX_IMAGES:
        fail('VISUAL_LIMIT', 'Too many images in the request')
    if (not isinstance(supplied, list) or len(supplied) != len(request_refs)
            or any(not isinstance(x, dict) or set(x) != {'id', 'content_base64'} for x in supplied)):
        fail('VISUAL_MISSING', 'Send back exactly the images pinned in the request ({id, content_base64}, same order)')
    images, total = [], 0
    for ref, item in zip(request_refs, supplied):
        check_ref(ref)
        encoded = item['content_base64']
        if item['id'] != ref['id'] or not isinstance(encoded, str) or len(encoded) > MAX_IMAGE_BYTES * 4 // 3 + 8:
            fail('VISUAL_MISSING', 'Image missing, out of order or oversized: ' + str(ref['id']))
        try:
            data = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError):
            fail('VISUAL_PIN', 'Invalid image encoding: ' + ref['id'])
        image, total = _verified(ref, data, total)
        images.append(image)
    return images
