"""Build the synthetic PDF fixture of the PDF intake (iaf/fixtures/pdf/), byte for byte reproducible.

Stdlib only (FlateDecode streams written as stored deflate blocks): no timestamp, no random identifier, no tool version
in the file. ``python tools/build_pdf_fixture.py`` rewrites ``synthetic-design.pdf`` and
``synthetic-assessment.json``; ``--check`` only compares them with what it would write.

The writer helpers (``pdf_bytes``, ``stream``) are also used by the tests to build small PDFs.
"""
import argparse
import hashlib
import json
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'iaf' / 'fixtures' / 'pdf'


def _value(v):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if v is None:
        return 'null'
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, Raw):
        return v.text
    if isinstance(v, str):
        return '/' + v
    if isinstance(v, list):
        return '[' + ' '.join(_value(x) for x in v) + ']'
    if isinstance(v, dict):
        return '<< ' + ' '.join('/' + k + ' ' + _value(x) for k, x in v.items()) + ' >>'
    raise TypeError(type(v))


class Raw:
    """Text written as is (references ``3 0 R``, strings ``(abc)``, hex ``<00>``)."""
    def __init__(self, text):
        self.text = text


def ref(n):
    return Raw('%d 0 R' % n)


def stored_zlib(data):
    """zlib stream made of stored (uncompressed) deflate blocks: the bytes never depend on the zlib build."""
    out = bytearray(b'\x78\x01')
    blocks = [data[i:i + 65535] for i in range(0, len(data), 65535)] or [b'']
    for index, block in enumerate(blocks):
        out.append(1 if index == len(blocks) - 1 else 0)
        out += len(block).to_bytes(2, 'little') + (len(block) ^ 0xFFFF).to_bytes(2, 'little') + block
    return bytes(out + zlib.adler32(data).to_bytes(4, 'big'))


def stream(dictionary, data, compress=True):
    """(dict, bytes) of a stream object; FlateDecode (stored deflate blocks) unless compress is False."""
    body = stored_zlib(data) if compress else data
    d = dict(dictionary)
    if compress:
        d['Filter'] = 'FlateDecode'
    d['Length'] = len(body)
    return (d, body)


def pdf_bytes(objects, root=1, trailer_extra=None):
    """A classic PDF 1.4 file. ``objects``: {number: dict | Raw | (dict, stream bytes)}, numbered from 1."""
    out = bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
    offsets = {}
    for number in sorted(objects):
        offsets[number] = len(out)
        obj = objects[number]
        out += b'%d 0 obj\n' % number
        if isinstance(obj, tuple):
            out += _value(obj[0]).encode('latin-1') + b'\nstream\n' + obj[1] + b'\nendstream'
        else:
            out += _value(obj).encode('latin-1')
        out += b'\nendobj\n'
    size = max(objects) + 1
    xref = len(out)
    out += b'xref\n0 %d\n0000000000 65535 f \n' % size
    for number in range(1, size):
        out += (b'%010d 00000 n \n' % offsets[number]) if number in offsets else b'0000000000 65535 f \n'
    trailer = {'Size': size, 'Root': ref(root), **(trailer_extra or {})}
    out += b'trailer\n' + _value(trailer).encode('latin-1') + b'\nstartxref\n%d\n%%%%EOF\n' % xref
    return bytes(out)


def pdf_string(text):
    """A literal PDF string in WinAnsi (cp1252) with ( ) \\ escaped."""
    raw = text.encode('cp1252')
    return '(' + ''.join('\\' + chr(b) if b in b'()\\' else chr(b) if 32 <= b < 127 else '\\%03o' % b for b in raw) + ')'


_FONT = {   # 5x7 bitmap glyphs, enough for the scanned-page caption
    'R': ['11110', '10001', '10001', '11110', '10100', '10010', '10001'],
    'E': ['11111', '10000', '10000', '11110', '10000', '10000', '11111'],
    'T': ['11111', '00100', '00100', '00100', '00100', '00100', '00100'],
    'Y': ['10001', '10001', '01010', '00100', '00100', '00100', '00100'],
    '3': ['11110', '00001', '00001', '01110', '00001', '00001', '11110'],
    'H': ['10001', '10001', '10001', '11111', '10001', '10001', '10001'],
    'N': ['10001', '11001', '10101', '10011', '10001', '10001', '10001'],
    'P': ['11110', '10001', '10001', '11110', '10000', '10000', '10000'],
    'A': ['01110', '10001', '10001', '11111', '10001', '10001', '10001'],
    'K': ['10001', '10010', '10100', '11000', '10100', '10010', '10001'],
    'X': ['10001', '10001', '01010', '00100', '01010', '10001', '10001'],
    ' ': ['00000'] * 7,
}
SCAN_CAPTION = 'RETRY 3X THEN PARK'


def _gray_scan(width, height, caption=SCAN_CAPTION, scale=3):
    """A 'scanned page' picture: light speckled background, a frame and a caption drawn as pixels
    (text that only a reader of the image can see; the PDF carries no text for it)."""
    ink = set()
    x0, y0 = 12, (height - 7 * scale) // 2
    for i, char in enumerate(caption):
        for gy, line in enumerate(_FONT[char]):
            for gx, bit in enumerate(line):
                if bit == '1':
                    for dy in range(scale):
                        for dx in range(scale):
                            ink.add((x0 + (i * 6 + gx) * scale + dx, y0 + gy * scale + dy))
    rows = bytearray()
    for y in range(height):
        for x in range(width):
            edge = x < 3 or y < 3 or x >= width - 3 or y >= height - 3
            rows.append(30 if (x, y) in ink else 60 if edge else 235 - (x * 7 + y * 3) % 9)
    return bytes(rows)


TO_UNICODE = b"""/CIDInit /ProcSet findresource begin
12 dict begin
begincmap
/CMapName /IAF-Synthetic-Arrows def
/CMapType 2 def
1 begincodespacerange
<00> <FF>
endcodespacerange
2 beginbfchar
<01> <2192>
<02> <20AC>
endbfchar
endcmap
CMapName currentdict /CMap defineresource pop
end
end
"""


def build():
    page_ids = [3, 4, 5, 6, 7]
    contents = {}
    # Page 1: plain text (Tj, TJ with a word gap, T*, an escaped parenthesis).
    contents[1] = '\n'.join([
        'BT /F1 18 Tf 72 720 Td ' + pdf_string('Synthetic order integration - design summary') + ' Tj ET',
        'BT /F1 11 Tf 16 TL 72 680 Td',
        pdf_string('Orders flow from the web shop to the ERP over HTTPS.') + ' Tj T*',
        '[' + pdf_string('Acknowledgement is') + ' -320 ' + pdf_string('synchronous and returned within 2 seconds.') + '] TJ T*',
        pdf_string('Partner files are sent by SFTP (nightly batch).') + ' Tj T*',
        pdf_string('Errors are retried three times, then parked for an operator.') + ' Tj',
        'ET'])
    # Page 2: scanned-like page, an image and no text at all.
    contents[2] = 'q 464 0 0 60 74 600 cm /Im1 Do Q'
    # Page 3: table-like page, a grid of lines and one text object per cell.
    cells = [['ID', 'Source', 'Target', 'Protocol'], ['IF-01', 'Web shop', 'ERP', 'HTTPS'],
             ['IF-02', 'ERP', 'Warehouse', 'SFTP'], ['IF-03', 'ERP', 'Bank', 'MFT']]
    grid = ['0.5 w']
    for r in range(len(cells) + 1):
        grid.append('72 %d m 540 %d l S' % (700 - 24 * r, 700 - 24 * r))
    for c in range(5):
        grid.append('%d 700 m %d %d l S' % (72 + 117 * c, 72 + 117 * c, 700 - 24 * len(cells)))
    text = ['BT /F1 14 Tf 72 730 Td ' + pdf_string('Interface inventory') + ' Tj ET']
    for r, row in enumerate(cells):
        for c, cell in enumerate(row):
            text.append('BT /F1 10 Tf %d %d Td %s Tj ET' % (78 + 117 * c, 684 - 24 * r, pdf_string(cell)))
    contents[3] = '\n'.join(grid + text)
    # Page 4: non-ASCII text (WinAnsi accents) and a font whose ToUnicode CMap maps two codes to an arrow and the euro sign.
    contents[4] = '\n'.join([
        'BT /F1 14 Tf 72 720 Td ' + pdf_string('Résumé (synthetic, French)') + ' Tj ET',
        'BT /F1 11 Tf 16 TL 72 690 Td',
        pdf_string('Les commandes reçues à Zürich sont traitées en moins de 5 s.') + ' Tj T*',
        pdf_string('Données à caractère personnel : aucune (jeu de données fictif).') + ' Tj T*',
        '/F2 11 Tf (Web shop \\001 ERP: 3 \\002 per 1000 orders) Tj',
        'ET'])
    # Page 5: a composite font without ToUnicode (glyph ids only): counted as undecoded, never guessed.
    contents[5] = '\n'.join([
        'BT /F1 12 Tf 72 720 Td ' + pdf_string('Appendix: glyphs that cannot be decoded') + ' Tj ET',
        'BT /F3 12 Tf 72 690 Td <00120034002A> Tj ET'])
    objects = {
        1: {'Type': 'Catalog', 'Pages': ref(2)},
        2: {'Type': 'Pages', 'Kids': [ref(n) for n in page_ids], 'Count': len(page_ids)},
        8: {'Type': 'Font', 'Subtype': 'Type1', 'BaseFont': 'Helvetica', 'Encoding': 'WinAnsiEncoding'},
        9: {'Type': 'Font', 'Subtype': 'Type1', 'BaseFont': 'Helvetica', 'Encoding': 'WinAnsiEncoding', 'ToUnicode': ref(10)},
        10: stream({}, TO_UNICODE),
        11: {'Type': 'Font', 'Subtype': 'Type0', 'BaseFont': 'IAFSyntheticCID', 'Encoding': 'Identity-H',
             'DescendantFonts': [ref(12)]},
        12: {'Type': 'Font', 'Subtype': 'CIDFontType2', 'BaseFont': 'IAFSyntheticCID',
             'CIDSystemInfo': {'Registry': Raw('(Adobe)'), 'Ordering': Raw('(Identity)'), 'Supplement': 0}},
        13: stream({'Type': 'XObject', 'Subtype': 'Image', 'Width': 348, 'Height': 45, 'ColorSpace': 'DeviceGray',
                    'BitsPerComponent': 8}, _gray_scan(348, 45)),
        19: {'Title': Raw('(Synthetic PDF fixture - IAF intake)'), 'Producer': Raw('(tools/build_pdf_fixture.py)')},
    }
    fonts = {'F1': ref(8), 'F2': ref(9), 'F3': ref(11)}
    for index, number in enumerate(page_ids, 1):
        content_id = 13 + index
        resources = {'Font': fonts}
        if index == 2:
            resources = {'XObject': {'Im1': ref(13)}}
        objects[number] = {'Type': 'Page', 'Parent': ref(2), 'MediaBox': [0, 0, 612, 792], 'Resources': resources,
                           'Contents': ref(content_id)}
        objects[content_id] = stream({}, contents[index].encode('latin-1'))
    return pdf_bytes(objects, trailer_extra={'Info': ref(19)})


def assessment(sha):
    reference = {'title': 'EIP pattern documentation',
                 'url': 'https://www.enterpriseintegrationpatterns.com/patterns/messaging/RequestReply.html',
                 'relationship': 'conceptual-reference', 'authors': ['Gregor Hohpe', 'Bobby Woolf'],
                 'locator': 'Request-Reply', 'source_version': 'Unversioned EIP web page (catalogue v1.6)',
                 'checked_on': '2026-11-01', 'access_status': 'accessed',
                 'interpretation': 'IAF proposal to require a documented architecture argument; not a mandatory external policy.',
                 'reuse_limit': 'Conceptual source only; architecture approval and target-specific constraints remain open.'}
    scope = {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound'}
    return {
        'schema': 'architecture-assessment/0.1', 'id': 'synthetic-pdf-orders', 'title': 'Synthetic PDF design — fictional review case',
        'classification': 'synthetic', 'source_sha256': sha,
        'claims': [
            {'id': 'pdf-transport', 'subject': 'orders', 'attribute': 'transport', 'scope': scope, 'value': 'HTTPS',
             'evidence': [{'page': 1, 'kind': 'text', 'quote': 'Orders flow from the web shop to the ERP over HTTPS.'}]},
            {'id': 'pdf-ack', 'subject': 'orders', 'attribute': 'acknowledgement', 'scope': scope, 'value': 'synchronous',
             'evidence': [{'page': 1, 'kind': 'text', 'quote': 'Acknowledgement is synchronous'}]},
            {'id': 'pdf-table-row', 'subject': 'warehouse-files', 'attribute': 'transport',
             'scope': {'phase': 'TO_BE', 'flow': 'warehouse-files', 'boundary': 'erp-outbound'}, 'value': 'SFTP',
             'evidence': [{'page': 3, 'kind': 'text', 'quote': 'IF-02 ERP Warehouse SFTP'}]},
            {'id': 'pdf-latency', 'subject': 'orders', 'attribute': 'latency', 'scope': scope, 'value': '5 s',
             'evidence': [{'page': 4, 'kind': 'text', 'quote': 'commandes reçues à Zürich sont traitées en moins de 5 s'}]},
            {'id': 'pdf-scan', 'subject': 'orders', 'attribute': 'error_handling', 'scope': scope, 'value': 'see scanned page',
             'evidence': [{'page': 2, 'kind': 'visual'}]},
            {'id': 'pdf-not-found', 'subject': 'orders', 'attribute': 'retry', 'scope': scope, 'value': 'five times',
             'evidence': [{'page': 1, 'kind': 'text', 'quote': 'retried five times'}]},
        ],
        'controls': [{'id': 'ack', 'title': 'Acknowledgement contract', 'priority': 'P0', 'owner': 'architect',
                      'question': 'What does successful receipt mean?',
                      'required_facts': [{'subject': 'orders', 'attribute': 'acknowledgement', 'scope': scope}],
                      'references': [reference]}],
        'reconciliations': [],
    }


def outputs():
    pdf = build()
    sha = hashlib.sha256(pdf).hexdigest()
    return {'synthetic-design.pdf': pdf,
            'synthetic-assessment.json': (json.dumps(assessment(sha), ensure_ascii=False, indent=2) + '\n').encode('utf-8')}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--check', action='store_true', help='Compare only; exit 1 on a difference')
    args = parser.parse_args(argv)
    drift = []
    for name, content in outputs().items():
        path = TARGET / name
        if args.check:
            if not path.is_file() or path.read_bytes() != content:
                drift.append(name)
        else:
            TARGET.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    if drift:
        print('PDF fixture drift: ' + ', '.join(drift), file=sys.stderr)
        return 1
    print(json.dumps({'pdf_sha256': hashlib.sha256(outputs()['synthetic-design.pdf']).hexdigest(), 'checked': args.check}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
