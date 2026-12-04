"""Build the synthetic multi-format intake fixtures (iaf/fixtures/documents/), byte for byte reproducible.

Stdlib only. ZIP packages are written with stored (uncompressed) members and a fixed timestamp, so no byte
depends on the zlib build or on the clock. ``python tools/build_document_fixtures.py`` rewrites the files;
``--check`` only compares them with what it would write. The content is fictional (web shop, ERP,
warehouse); see the README for what each file must and must not yield.

The package writers (``zip_bytes``, ``odf``, ``xlsx``) are also used by the tests to build variants, and so are the
email writers (v1.32): ``mime_message`` (an RFC 5322 / MIME message assembled by hand, fixed boundaries), ``cfb_bytes``
(a small compound file writer: version 3, 512-byte sectors, FAT and MiniFAT, no timestamp), ``msg_bytes`` (an Outlook
message on top of it) and ``lzfu_literal`` (compressed RTF made of literal tokens only, MS-OXRTFCP).
"""
import argparse
import base64
import struct
import sys
import zipfile
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'iaf' / 'fixtures' / 'documents'
STAMP = (1980, 1, 1, 0, 0, 0)
# 1x1 PNG (a picture the intake must report as not read, and list as a visual candidate).
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==')


def zip_bytes(members):
    """members: [(name, bytes or str)], written in order, stored, fixed timestamp."""
    blob = BytesIO()
    with zipfile.ZipFile(blob, 'w', zipfile.ZIP_STORED) as z:
        for name, data in members:
            info = zipfile.ZipInfo(name, date_time=STAMP)
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            info.create_system = 3  # Unix, on every OS: zipfile defaults to 0 on Windows, which changes the bytes
            z.writestr(info, data.encode('utf-8') if isinstance(data, str) else data)
    return blob.getvalue()


MARKDOWN = """# Order integration — design summary

Orders flow from the web shop to the ERP over HTTPS.
The **acknowledgement** is synchronous and returned within *2 seconds*.

## Error handling

Failed deliveries are retried 3 times, then parked in the `orders.dlq` queue.
See the [runbook](https://example.invalid/runbook) for the parking procedure.

![Target diagram](diagram.png)

## Interface catalogue

| ID | Source | Target | Protocol |
|----|--------|--------|----------|
| IF-01 | web shop | ERP | HTTPS |
| IF-02 | ERP | warehouse | SFTP |

```json
{"order_id": "A-1", "amount": 12.5}
```

Setext heading
--------------

The warehouse confirms each shipment with an event.
"""

TEXT = ("Order integration notes (synthetic)\n"
        "\n"
        "Orders flow from the web shop to the ERP over HTTPS.\n"
        "The ERP acknowledges each order within 2 seconds.\n"
        "\n"
        "Stock levels are published hourly to the warehouse.\n"
        "\n"
        "Les commandes reçues à Zürich sont traitées la nuit.\n")

HTML = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>Order integration (wiki export)</title>
<style>p { color: red; }</style>
<script>document.write('INJECTED SCRIPT TEXT');</script>
</head>
<body>
<h1>Order integration</h1>
<p>Orders flow from the web shop to the ERP over HTTPS.</p>
<p onclick="alert(1)">The acknowledgement is synchronous.</p>
<div hidden>Hidden draft: use FTP instead.</div>
<h2>Interface catalogue</h2>
<table>
<tr><th>ID</th><th>Source</th><th>Target</th><th>Protocol</th></tr>
<tr><td>IF-01</td><td>web shop</td><td>ERP</td><td>HTTPS</td></tr>
<tr><td>IF-02</td><td>ERP</td><td>warehouse</td><td>SFTP</td></tr>
</table>
<img src="https://example.invalid/diagram.png" alt="Target diagram">
<iframe src="https://example.invalid/embed">Frame text never read</iframe>
<h2>Error handling</h2>
<p>Failed deliveries are retried 3 times &amp; then parked.</p>
<script>var secret = 'SCRIPT BODY';</script>
</body></html>
"""

_ODF_NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
           'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
           'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
           'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" '
           'xmlns:presentation="urn:oasis:names:tc:opendocument:xmlns:presentation:1.0" '
           'xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" '
           'xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" '
           'xmlns:xlink="http://www.w3.org/1999/xlink" office:version="1.3"')
_ODF_MIME = {'odt': 'application/vnd.oasis.opendocument.text', 'odp': 'application/vnd.oasis.opendocument.presentation',
             'ods': 'application/vnd.oasis.opendocument.spreadsheet'}


def odf(kind, styles, body, extra=()):
    content = ('<?xml version="1.0" encoding="UTF-8"?><office:document-content ' + _ODF_NS + '>'
               '<office:automatic-styles>' + styles + '</office:automatic-styles><office:body>' + body
               + '</office:body></office:document-content>')
    manifest = ('<?xml version="1.0" encoding="UTF-8"?><manifest:manifest '
                'xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.3">'
                '<manifest:file-entry manifest:full-path="/" manifest:media-type="' + _ODF_MIME[kind] + '"/>'
                '<manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>')
    return zip_bytes([('mimetype', _ODF_MIME[kind]), ('content.xml', content), ('META-INF/manifest.xml', manifest), *extra])


ODT_BODY = ('<office:text>'
            '<text:h text:outline-level="1">Order integration</text:h>'
            '<text:p>Orders flow from the web shop to the ERP<text:s/>over HTTPS.<text:note text:note-class="footnote">'
            '<text:note-citation>1</text:note-citation><text:note-body><text:p>Footnote never read.</text:p></text:note-body>'
            '</text:note></text:p>'
            '<text:p>The acknowledgement is <text:span>synchronous</text:span>.</text:p>'
            '<text:h text:outline-level="1">Target diagram</text:h>'
            '<text:p><draw:frame draw:name="diagram"><draw:image xlink:href="Pictures/diagram.png"/>'
            '<svg:desc>Target diagram</svg:desc></draw:frame></text:p>'
            '<text:p>Failed deliveries are retried 3 times.</text:p>'
            '<table:table table:name="Interfaces"><table:table-row><table:table-cell><text:p>IF-01</text:p></table:table-cell>'
            '<table:table-cell><text:p>SFTP to the warehouse</text:p></table:table-cell></table:table-row></table:table>'
            '</office:text>')

ODP_STYLES = ('<style:style style:name="dp1" style:family="drawing-page"><style:drawing-page-properties/></style:style>'
              '<style:style style:name="dp2" style:family="drawing-page">'
              '<style:drawing-page-properties presentation:visibility="hidden"/></style:style>')
ODP_BODY = ('<office:presentation>'
            '<draw:page draw:name="Context" draw:style-name="dp1">'
            '<draw:frame presentation:class="title"><draw:text-box><text:p>Order integration</text:p></draw:text-box></draw:frame>'
            '<draw:frame><draw:text-box><text:p>Orders flow from the web shop to the ERP over HTTPS.</text:p></draw:text-box></draw:frame>'
            '<presentation:notes><draw:frame><draw:text-box><text:p>Speaker note never read.</text:p></draw:text-box></draw:frame>'
            '</presentation:notes></draw:page>'
            '<draw:page draw:name="Discarded" draw:style-name="dp2">'
            '<draw:frame><draw:text-box><text:p>Hidden option: nightly FTP batch.</text:p></draw:text-box></draw:frame></draw:page>'
            '<draw:page draw:name="Target" draw:style-name="dp1">'
            '<draw:frame><draw:image xlink:href="Pictures/diagram.png"/><svg:title>Target diagram</svg:title></draw:frame>'
            '<draw:custom-shape><text:p>EventHub topic orders.v1</text:p></draw:custom-shape>'
            '<draw:frame><draw:object xlink:href="./Object 1"/></draw:frame></draw:page>'
            '</office:presentation>')

ODS_STYLES = ('<style:style style:name="ta1" style:family="table"><style:table-properties table:display="true"/></style:style>'
              '<style:style style:name="ta2" style:family="table"><style:table-properties table:display="false"/></style:style>')
ODS_BODY = ('<office:spreadsheet>'
            '<table:table table:name="Interfaces" table:style-name="ta1">'
            '<table:table-row><table:table-cell><text:p>ID</text:p></table:table-cell><table:table-cell><text:p>Protocol</text:p></table:table-cell></table:table-row>'
            '<table:table-row><table:table-cell><text:p>IF-01</text:p></table:table-cell><table:table-cell><text:p>HTTPS</text:p></table:table-cell></table:table-row>'
            '<table:table-row><table:table-cell table:formula="of:=1+1" office:value-type="float" office:value="2"><text:p>2</text:p></table:table-cell>'
            '<table:table-cell table:formula="of:=[.Z9]"/></table:table-row>'
            '</table:table>'
            '<table:table table:name="Draft" table:style-name="ta2"><table:table-row><table:table-cell><text:p>Hidden sheet text</text:p>'
            '</table:table-cell></table:table-row></table:table>'
            '</office:spreadsheet>')

_CT = 'http://schemas.openxmlformats.org/package/2006/content-types'
_REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
_DOC = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
_SML = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'


def xlsx(sheets, shared, *, extra=(), states=None, sheet_rels=None):
    """sheets: [(name, sheetData-and-cols XML)]; shared: [str]; states: {index: 'hidden'}; sheet_rels: {index: rels XML}."""
    states = states or {}
    sheet_rels = sheet_rels or {}
    overrides = ''.join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.openxmlformats-'
                        'officedocument.spreadsheetml.worksheet+xml"/>' % (i + 1) for i in range(len(sheets)))
    types = ('<?xml version="1.0" encoding="UTF-8"?><Types xmlns="' + _CT + '">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
             '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.'
             'spreadsheetml.sheet.main+xml"/>' + overrides + '</Types>')
    root_rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="' + _REL + '"><Relationship Id="rId1" '
                 'Type="' + _DOC + '/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    listing = ''.join('<sheet name="%s" sheetId="%d"%s r:id="rId%d"/>' % (name, i + 1,
                      ' state="%s"' % states[i] if i in states else '', i + 1) for i, (name, _x) in enumerate(sheets))
    workbook = ('<?xml version="1.0" encoding="UTF-8"?><workbook xmlns="' + _SML + '" xmlns:r="' + _DOC + '">'
                '<sheets>' + listing + '</sheets></workbook>')
    wb_rels = ('<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="' + _REL + '">'
               + ''.join('<Relationship Id="rId%d" Type="%s/worksheet" Target="worksheets/sheet%d.xml"/>' % (i + 1, _DOC, i + 1)
                         for i in range(len(sheets)))
               + '<Relationship Id="rIdS" Type="' + _DOC + '/sharedStrings" Target="sharedStrings.xml"/></Relationships>')
    strings = ('<?xml version="1.0" encoding="UTF-8"?><sst xmlns="' + _SML + '" count="%d" uniqueCount="%d">' % (len(shared), len(shared))
               + ''.join('<si><t xml:space="preserve">' + s + '</t></si>' for s in shared) + '</sst>')
    members = [('[Content_Types].xml', types), ('_rels/.rels', root_rels), ('xl/workbook.xml', workbook),
               ('xl/_rels/workbook.xml.rels', wb_rels), ('xl/sharedStrings.xml', strings)]
    for i, (_name, data) in enumerate(sheets):
        members.append(('xl/worksheets/sheet%d.xml' % (i + 1), '<?xml version="1.0" encoding="UTF-8"?><worksheet xmlns="'
                        + _SML + '" xmlns:r="' + _DOC + '">' + data + '</worksheet>'))
        if i in sheet_rels:
            members.append(('xl/worksheets/_rels/sheet%d.xml.rels' % (i + 1), sheet_rels[i]))
    return zip_bytes(members + list(extra))


XLSX_SHARED = ['ID', 'Source', 'Target', 'Protocol', 'IF-01', 'web shop', 'ERP', 'HTTPS', 'IF-02', 'warehouse', 'SFTP',
               'Hidden draft row', 'Hidden sheet: use FTP', 'Owner']
_XDR_NS = 'http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing'
_A_NS = 'http://schemas.openxmlformats.org/drawingml/2006/main'
XLSX_SHEET1 = ('<sheetData>'
               '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="s"><v>2</v></c><c r="D1" t="s"><v>3</v></c></row>'
               '<row r="2"><c r="A2" t="s"><v>4</v></c><c r="B2" t="s"><v>5</v></c><c r="C2" t="s"><v>6</v></c><c r="D2" t="s"><v>7</v></c></row>'
               '<row r="3"><c r="A3" t="s"><v>8</v></c><c r="B3" t="s"><v>6</v></c><c r="C3" t="s"><v>9</v></c><c r="D3" t="s"><v>10</v></c></row>'
               '<row r="4" hidden="1"><c r="A4" t="s"><v>11</v></c></row>'
               '<row r="5"><c r="A5"><f>2*3</f><v>6</v></c><c r="B5"><f>SUM(Z1:Z9)</f></c><c r="C5" t="inlineStr"><is><t>inline note</t></is></c>'
               '<c r="D5" t="b"><v>1</v></c></row>'
               '</sheetData><drawing r:id="rIdD"/>')
XLSX_SHEET2 = '<sheetData><row r="1"><c r="A1" t="s"><v>12</v></c></row></sheetData>'
XLSX_SHEET3 = '<sheetData><row r="1"><c r="A1" t="s"><v>13</v></c><c r="B1" t="str"><v>Integration team</v></c></row></sheetData>'
XLSX_DRAWING = ('<?xml version="1.0" encoding="UTF-8"?><xdr:wsDr xmlns:xdr="' + _XDR_NS + '" xmlns:a="' + _A_NS + '" '
                'xmlns:r="' + _DOC + '"><xdr:oneCellAnchor><xdr:pic><xdr:nvPicPr><xdr:cNvPr id="2" name="Picture 1" '
                'descr="Target diagram"/></xdr:nvPicPr><xdr:blipFill><a:blip r:embed="rIdP"/></xdr:blipFill></xdr:pic>'
                '</xdr:oneCellAnchor></xdr:wsDr>')


# ------------------------------------------------------------ email messages (v1.32)

def _b64_lines(data):
    text = base64.b64encode(data).decode('ascii')
    return '\r\n'.join(text[i:i + 76] for i in range(0, len(text), 76))


def mime_part(headers, body):
    """One MIME part: [(name, value)] header fields, then the body (str, CRLF line ends)."""
    return '\r\n'.join(name + ': ' + value for name, value in headers) + '\r\n\r\n' + body


def multipart(subtype, boundary, parts, extra=()):
    head = [('Content-Type', 'multipart/' + subtype + '; boundary="' + boundary + '"'), *extra]
    body = ''.join('--' + boundary + '\r\n' + part + '\r\n' for part in parts) + '--' + boundary + '--\r\n'
    return head, body


def mime_message(headers, content_headers, body):
    """A complete message: top-level header fields, then the content part's own fields and body."""
    return (mime_part(list(headers) + list(content_headers), body)).encode('utf-8')


def attachment_part(media_type, name, data, disposition='attachment', content_id=None):
    headers = [('Content-Type', media_type + '; name="' + name + '"'), ('Content-Transfer-Encoding', 'base64'),
               ('Content-Disposition', disposition + '; filename="' + name + '"')]
    if content_id:
        headers.append(('Content-ID', '<' + content_id + '>'))
    return mime_part(headers, _b64_lines(data))


def attachment_pdf():
    """A three-page PDF attachment (page 3 carries the retry rule cited by the email assessment)."""
    sys.path.insert(0, str(ROOT / 'tools'))
    from build_pdf_fixture import pdf_bytes, pdf_string, ref, stream
    texts = {1: 'Order integration - design attachment', 2: 'Interfaces: IF-01 web shop to ERP (HTTPS).',
             3: 'Errors are retried three times, then parked for an operator.'}
    objects = {1: {'Type': 'Catalog', 'Pages': ref(2)},
               2: {'Type': 'Pages', 'Kids': [ref(3), ref(4), ref(5)], 'Count': 3},
               9: {'Type': 'Font', 'Subtype': 'Type1', 'BaseFont': 'Helvetica', 'Encoding': 'WinAnsiEncoding'}}
    for page in (1, 2, 3):
        objects[2 + page] = {'Type': 'Page', 'Parent': ref(2), 'MediaBox': [0, 0, 612, 792],
                             'Resources': {'Font': {'F1': ref(9)}}, 'Contents': ref(5 + page)}
        objects[5 + page] = stream({}, ('BT /F1 12 Tf 72 720 Td ' + pdf_string(texts[page]) + ' Tj ET').encode('latin-1'))
    return pdf_bytes(objects)


EML_XLSX_SHEET = ('<sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>3</v></c></row>'
                  '<row r="2"><c r="A2" t="s"><v>4</v></c><c r="B2" t="s"><v>7</v></c></row></sheetData>')
EML_HTML = ('<!DOCTYPE html>\r\n<html><head><meta charset="utf-8"><title>Order integration</title></head><body>\r\n'
            '<h1>Order integration</h1>\r\n'
            '<p>Orders flow from the web shop to the ERP over HTTPS.</p>\r\n'
            '<p><img src="cid:diagram.png@fictional.example" alt="Target diagram"></p>\r\n'
            '<p>The acknowledgement is synchronous. Details: see the attachments.</p>\r\n'
            '<img src="https://tracker.example.invalid/pixel.gif" alt="">\r\n'
            '</body></html>')


def spec_eml():
    """HTML body with an inline cid picture and a remote one (never fetched), an XLSX and a 3-page PDF attachment, an
    RFC 2047 subject and sender name, and a Bcc field (removed at intake, before storage)."""
    related = multipart('related', 'rel-0001', [
        mime_part([('Content-Type', 'text/html; charset="utf-8"'), ('Content-Transfer-Encoding', '7bit')], EML_HTML),
        attachment_part('image/png', 'diagram.png', PNG, 'inline', 'diagram.png@fictional.example')])
    mixed = multipart('mixed', 'mix-0001', [
        mime_part(*related),
        attachment_part('application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'interfaces.xlsx',
                        xlsx([('Interfaces', EML_XLSX_SHEET)], XLSX_SHARED)),
        attachment_part('application/pdf', 'design.pdf', attachment_pdf())])
    headers = [('From', '=?ISO-8859-1?Q?Ren=E9e_Martin?= <renee.martin@shop.example.invalid>'),
               ('To', 'Integration team <integration@erp.example.invalid>'),
               ('Cc', 'warehouse@example.invalid'),
               ('Bcc', 'archive@example.invalid'),
               ('Date', 'Mon, 2 Nov 2026 09:30:00 +0100'),
               ('Subject', '=?UTF-8?Q?Order_integration_=E2=80=94_design_summary?='),
               ('Message-ID', '<spec-0001@shop.example.invalid>'),
               ('MIME-Version', '1.0'),
               ('X-Fictional', 'synthetic fixture')]
    return mime_message(headers, mixed[0], mixed[1])


ENDOFCHAIN, FREESECT, FATSECT, NOSTREAM = 0xFFFFFFFE, 0xFFFFFFFF, 0xFFFFFFFD, 0xFFFFFFFF


def cfb_bytes(tree):
    """A compound file (MS-CFB version 3) from ``tree``: {name: bytes (stream) | dict (storage)}. Streams below 4096
    bytes go to the mini stream. Children of a storage are sorted (length, then upper case) and chained as right
    siblings. No timestamp, no CLSID: the bytes depend on the tree only."""
    entries = [{'name': 'Root Entry', 'type': 5, 'children': [], 'data': None}]

    def add(node, parent):
        for name in sorted(node, key=lambda n: (len(n), n.upper())):
            value = node[name]
            index = len(entries)
            entries.append({'name': name, 'type': 1 if isinstance(value, dict) else 2, 'children': [],
                            'data': None if isinstance(value, dict) else bytes(value)})
            entries[parent]['children'].append(index)
            if isinstance(value, dict):
                add(value, index)
    add(tree, 0)
    mini, minifat = bytearray(), []
    big = []                                       # (entry index, data)
    for index, entry in enumerate(entries):
        data = entry['data']
        if data is None:
            entry['start'], entry['size'] = 0, 0
        elif not data:
            entry['start'], entry['size'] = ENDOFCHAIN, 0
        elif len(data) < 4096:
            start = len(mini) // 64
            count = (len(data) + 63) // 64
            mini += data + b'\0' * (count * 64 - len(data))
            minifat.extend(list(range(start + 1, start + count)) + [ENDOFCHAIN])
            entry['start'], entry['size'] = start, len(data)
        else:
            entry['size'] = len(data)
            big.append((index, data))
    for entry in entries:
        entry.update(left=NOSTREAM, right=NOSTREAM, child=NOSTREAM)
    for entry in entries:
        kids = entry['children']
        if kids:
            entry['child'] = kids[0]
            for a, b in zip(kids, kids[1:]):
                entries[a]['right'] = b
    blobs = [('big', index, data) for index, data in big]
    if mini:
        blobs.append(('mini', 0, bytes(mini)))
    directory_count = (len(entries) + 3) // 4 * 4
    blobs.append(('dir', 0, b'\0' * (directory_count * 128)))
    minifat_raw = struct.pack('<%dI' % len(minifat), *minifat) if minifat else b''
    if minifat_raw:
        minifat_raw += b'\xff' * (-len(minifat_raw) % 512)
        blobs.append(('minifat', 0, minifat_raw))
    starts, fat, sector = {}, [], 0
    for kind, index, data in blobs:
        count = (len(data) + 511) // 512
        starts[(kind, index)] = (sector, count)
        fat.extend(list(range(sector + 1, sector + count)) + [ENDOFCHAIN])
        sector += count
    fat_sectors = 1
    while (sector + fat_sectors) > fat_sectors * 128:
        fat_sectors += 1
    fat.extend([FATSECT] * fat_sectors)
    fat.extend([FREESECT] * (fat_sectors * 128 - len(fat)))
    for kind, index, _data in blobs:
        if kind == 'big':
            entries[index]['start'] = starts[(kind, index)][0]
    entries[0]['start'] = starts[('mini', 0)][0] if mini else ENDOFCHAIN
    entries[0]['size'] = len(mini)
    directory = bytearray()
    for entry in entries:
        name = entry['name'].encode('utf-16-le')
        record = bytearray(128)
        record[:len(name)] = name
        struct.pack_into('<HBB', record, 0x40, len(name) + 2, entry['type'], 1)
        struct.pack_into('<III', record, 0x44, entry['left'], entry['right'], entry['child'])
        struct.pack_into('<IQ', record, 0x74, entry['start'], entry['size'])
        directory += record
    for _ in range(directory_count - len(entries)):
        record = bytearray(128)
        struct.pack_into('<III', record, 0x44, NOSTREAM, NOSTREAM, NOSTREAM)
        directory += record
    body = bytearray()
    for kind, index, data in blobs:
        data = bytes(directory) if kind == 'dir' else data
        body += data + b'\0' * (-len(data) % 512)
    body += struct.pack('<%dI' % len(fat), *fat)
    header = bytearray(512)
    header[:8] = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
    struct.pack_into('<HHHHH', header, 0x18, 0x3E, 3, 0xFFFE, 9, 6)
    first_minifat = starts[('minifat', 0)][0] if minifat_raw else ENDOFCHAIN
    struct.pack_into('<IIIIIIIII', header, 0x28, 0, fat_sectors, starts[('dir', 0)][0], 0, 4096, first_minifat,
                     starts[('minifat', 0)][1] if minifat_raw else 0, ENDOFCHAIN, 0)
    difat = [sector + i for i in range(fat_sectors)] + [FREESECT] * (109 - fat_sectors)
    struct.pack_into('<109I', header, 0x4C, *difat)
    return bytes(header + body)


def _props(header, fixed):
    """A MAPI property stream: ``header`` bytes, then 16-byte entries (tag, flags 6, 8-byte value) for fixed values."""
    out = bytearray(header)
    for tag, value in fixed:
        out += struct.pack('<II', tag, 6) + value.ljust(8, b'\0')
    return bytes(out)


def _filetime(year, month, day, hour, minute):
    import datetime
    delta = datetime.datetime(year, month, day, hour, minute) - datetime.datetime(1601, 1, 1)
    return struct.pack('<Q', (delta.days * 86400 + delta.seconds) * 10 ** 7)


def _u(text):
    return text.encode('utf-16-le')


def msg_bytes(strings, attachments=(), *, fixed=(), recipients=(), extra=None):
    """An Outlook message: ``strings`` {property id (int): str} as PT_UNICODE streams; ``attachments``
    [{prop id: str | bytes | dict}] (bytes as PT_BINARY, dict as an embedded storage), attach method 1 unless given."""
    tree = {'__substg1.0_%04X001F' % prop: _u(value) for prop, value in strings.items()}
    for number, attachment in enumerate(attachments):
        node = {}
        method = 1
        for prop, value in attachment.items():
            if prop == 'method':
                method = value
            elif isinstance(value, dict):
                node['__substg1.0_%04X000D' % prop] = value
            elif isinstance(value, bytes):
                node['__substg1.0_%04X0102' % prop] = value
            else:
                node['__substg1.0_%04X001F' % prop] = _u(value)
        node['__properties_version1.0'] = _props(b'\0' * 8, [(0x37050003, struct.pack('<I', method))])
        tree['__attach_version1.0_#%08X' % number] = node
    for number, (name, address) in enumerate(recipients):
        tree['__recip_version1.0_#%08X' % number] = {'__substg1.0_3001001F': _u(name), '__substg1.0_3003001F': _u(address),
                                                     '__properties_version1.0': _props(b'\0' * 8, [])}
    tree['__nameid_version1.0'] = {}
    header = b'\0' * 8 + struct.pack('<IIII', len(recipients), len(attachments), len(recipients), len(attachments)) + b'\0' * 8
    tree['__properties_version1.0'] = _props(header, fixed)
    tree.update(extra or {})
    return cfb_bytes(tree)


def lzfu_literal(rtf):
    """PR_RTF_COMPRESSED bytes of ``rtf`` (LZFu, literal tokens only, then the end reference)."""
    import zlib
    tokens = [bytes([b]) for b in rtf]
    end = (207 + len(rtf)) % 4096
    payload = bytearray()
    for i in range(0, len(tokens) + 1, 8):
        group = tokens[i:i + 8]
        control = 0
        chunk = b''.join(group)
        if len(group) < 8:                       # the end reference closes the last group
            control = 1 << len(group)
            chunk += bytes([end >> 4, (end & 0xF) << 4])
        payload += bytes([control]) + chunk
    crc = zlib.crc32(bytes(payload), 0xFFFFFFFF) ^ 0xFFFFFFFF
    return struct.pack('<IIII', len(payload) + 12, len(rtf), 0x75465A4C, crc) + bytes(payload)


MSG_ATTACHMENT = ('# Interface catalogue\n\n| ID | Source | Target | Protocol |\n|----|--------|--------|----------|\n'
                  '| IF-01 | web shop | ERP | HTTPS |\n\n## Error handling\n\nFailed deliveries are retried 3 times.\n')


def spec_msg():
    """A plain-text body, sender, To, Cc, a display Bcc (removed at intake, before storage), a date, and one Markdown
    attachment."""
    return msg_bytes({0x001A: 'IPM.Note', 0x0037: 'Order integration \u2014 design summary',
                      0x0C1A: 'Ren\u00e9e Martin', 0x5D01: 'renee.martin@shop.example.invalid',
                      0x0E04: 'Integration team', 0x0E03: 'warehouse@example.invalid', 0x0E02: 'archive@example.invalid',
                      0x1000: 'Orders flow from the web shop to the ERP over HTTPS.\r\nThe acknowledgement is synchronous.\r\n'},
                     [{0x3707: 'interfaces.md', 0x3704: 'INTERF~1.MD', 0x370E: 'text/markdown',
                       0x3701: MSG_ATTACHMENT.encode('utf-8')}],
                     fixed=[(0x00390040, _filetime(2026, 11, 2, 8, 30))],
                     recipients=[('Integration team', 'integration@erp.example.invalid')])


# ------------------------------------------------------------ Bcc canaries (review F-01; built in memory by the tests)

def canary_nested_eml(canary, eol='\r\n'):
    """A small email with a Bcc (the canary), to be attached to another message."""
    head = [('From', 'inner@example.invalid'), ('To', 'erp@example.invalid'), ('Bcc', 'inner-' + canary),
            ('Date', 'Tue, 3 Nov 2026 10:00:00 +0000'), ('Subject', 'Inner note'), ('MIME-Version', '1.0'),
            ('Content-Type', 'text/plain; charset="utf-8"')]
    return mime_part(head, 'The inner note says the ERP answers synchronously.' + eol).replace('\r\n', eol).encode('utf-8')


def canary_msg(canary, *, with_eml=True, eol='\r\n', bcc='Bcc'):
    """An Outlook message carrying the canary in every place a Bcc can be: the display Bcc, a Bcc recipient (one
    address stream above the mini stream cutoff, so in regular sectors), folded transport headers, an embedded
    message (attach method 5) with its own display Bcc, and an email attached by value."""
    inner = {'__properties_version1.0': _props(b'\0' * 24, []), '__substg1.0_0037001F': _u('Embedded note'),
             '__substg1.0_0E02001F': _u('embedded-' + canary), '__substg1.0_1000001F': _u('The embedded note body.')}
    attachments = [{'method': 5, 0x3707: 'embedded.msg', 0x3701: inner}]
    if with_eml:
        attachments.append({0x3707: 'nested.eml', 0x370E: 'message/rfc822', 0x3701: canary_nested_eml(canary)})
    # ``eol``: line ends of the transport headers (CRLF, LF or a lone CR); ``bcc``: spelling of the field name.
    transport = ('Received: from relay.example.invalid' + eol + bcc + ': first@example.invalid,' + eol + ' transport-'
                 + canary + eol + 'X-Fictional: synthetic' + eol + eol)
    bcc_recipient = {'__substg1.0_3001001F': _u('Hidden ' + canary),
                     '__substg1.0_3003001F': _u('x' * 2100 + '-' + canary),
                     '__properties_version1.0': _props(b'\0' * 8, [(0x0C150003, struct.pack('<I', 3))])}
    return msg_bytes({0x001A: 'IPM.Note', 0x0037: 'Canary message', 0x0C1A: 'Ana', 0x5D01: 'ana@shop.example.invalid',
                      0x0E04: 'Integration team', 0x0E02: 'display-' + canary, 0x007D: transport,
                      0x1000: 'Orders flow over HTTPS to the ERP.\r\n'},
                     attachments, fixed=[(0x00390040, _filetime(2026, 11, 2, 8, 30))],
                     recipients=[('Integration team', 'integration@erp.example.invalid')],
                     extra={'__recip_version1.0_#00000001': bcc_recipient})


def canary_eml(canary, eol='\r\n'):
    """An email carrying the canary in a top-level Bcc, a folded Resent-Bcc, an attached message (message/rfc822),
    an email attached as a base64 file, and an Outlook message attached as a base64 file. ``eol``: CRLF or LF."""
    body = mime_part([('Content-Type', 'text/plain; charset="utf-8"')], 'Orders flow over HTTPS to the ERP.\r\n')
    rfc822 = mime_part([('Content-Type', 'message/rfc822'), ('Content-Disposition', 'attachment; filename="forwarded.eml"')],
                       canary_nested_eml(canary).decode('utf-8'))
    parts = [body, rfc822, attachment_part('application/octet-stream', 'nested.eml', canary_nested_eml(canary)),
             attachment_part('application/vnd.ms-outlook', 'nested.msg', canary_msg(canary, with_eml=False))]
    head, text = multipart('mixed', 'canary-0001', parts)
    headers = [('From', 'Ana <ana@shop.example.invalid>'), ('To', 'erp@example.invalid'), ('Bcc', 'top-' + canary),
               ('Date', 'Tue, 3 Nov 2026 10:00:00 +0000'), ('Subject', 'Canary email'),
               ('Resent-Bcc', 'someone@example.invalid,\r\n\tfolded-' + canary), ('Message-ID', '<canary@example.invalid>'),
               ('MIME-Version', '1.0')]
    return mime_message(headers, head, text).replace(b'\r\n', eol.encode('ascii'))


def build():
    files = {
        'spec.md': MARKDOWN.encode('utf-8'),
        'spec.txt': TEXT.encode('cp1252'),
        'spec.html': HTML.encode('utf-8'),
        'spec.odt': odf('odt', '', ODT_BODY, [('Pictures/diagram.png', PNG)]),
        'spec.odp': odf('odp', ODP_STYLES, ODP_BODY, [('Pictures/diagram.png', PNG)]),
        'spec.ods': odf('ods', ODS_STYLES, ODS_BODY),
        'spec.xlsx': xlsx([('Interfaces', XLSX_SHEET1), ('Draft', XLSX_SHEET2), ('Owners', XLSX_SHEET3)], XLSX_SHARED,
                          states={1: 'hidden'},
                          sheet_rels={0: '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="' + _REL + '">'
                                         '<Relationship Id="rIdD" Type="' + _DOC + '/drawing" Target="../drawings/drawing1.xml"/>'
                                         '</Relationships>'},
                          extra=[('xl/drawings/drawing1.xml', XLSX_DRAWING),
                                 ('xl/drawings/_rels/drawing1.xml.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships '
                                  'xmlns="' + _REL + '"><Relationship Id="rIdP" Type="' + _DOC + '/image" '
                                  'Target="../media/image1.png"/></Relationships>'),
                                 ('xl/media/image1.png', PNG)]),
        'spec.eml': spec_eml(),
        'spec.msg': spec_msg(),
    }
    return files


SCOPE = {'phase': 'TO_BE', 'flow': 'orders', 'boundary': 'erp-inbound'}
CONTROL = {
    'id': 'transport', 'title': 'Transport of the orders', 'priority': 'P1', 'owner': 'architect',
    'question': 'Which transport carries the orders to the ERP?',
    'required_facts': [{'subject': 'orders', 'attribute': 'transport', 'scope': SCOPE}],
    'references': [{'title': 'EIP pattern documentation',
                    'url': 'https://www.enterpriseintegrationpatterns.com/patterns/messaging/MessageChannel.html',
                    'relationship': 'conceptual-reference', 'authors': ['Gregor Hohpe', 'Bobby Woolf'],
                    'locator': 'Message Channel', 'source_version': 'Unversioned EIP web page (catalogue v1.6)',
                    'checked_on': '2026-11-01', 'access_status': 'accessed',
                    'interpretation': 'IAF proposal to require a documented transport; not a mandatory external policy.',
                    'reuse_limit': 'Conceptual source only; architecture approval remains open.'}]}
# (file, claim id, evidence location, quote, expected status): one present quotation and one in content not read.
CLAIMS = {
    'spec.md': [({'section': 1}, 'Orders flow from the web shop to the ERP over HTTPS.', 'QUOTE_PRESENT'),
                ({'section': 2}, 'Target diagram', 'QUOTE_NOT_FOUND')],
    'spec.txt': [({'block': 1}, 'Orders flow from the web shop to the ERP over HTTPS.', 'QUOTE_PRESENT'),
                 ({'block': 1}, 'Les commandes re\u00e7ues \u00e0 Z\u00fcrich', 'QUOTE_PRESENT')],
    'spec.html': [({'section': 1}, 'Orders flow from the web shop to the ERP over HTTPS.', 'QUOTE_PRESENT'),
                  ({'section': 1}, 'use FTP instead', 'QUOTE_NOT_FOUND')],
    'spec.odt': [({'section': 1}, 'Orders flow from the web shop to the ERP over HTTPS.', 'QUOTE_PRESENT'),
                 ({'section': 1}, 'Footnote never read', 'QUOTE_NOT_FOUND')],
    'spec.odp': [({'slide': 1}, 'Orders flow from the web shop to the ERP over HTTPS.', 'QUOTE_PRESENT'),
                 ({'slide': 2}, 'nightly FTP batch', 'QUOTE_NOT_FOUND')],
    'spec.ods': [({'sheet': 1, 'row': 2}, 'IF-01 | HTTPS', 'QUOTE_PRESENT'),
                 ({'sheet': 2}, 'Hidden sheet text', 'QUOTE_NOT_FOUND')],
    'spec.xlsx': [({'sheet': 1, 'cell': 'D2'}, 'HTTPS', 'QUOTE_PRESENT'),
                  ({'sheet': 2}, 'use FTP', 'QUOTE_NOT_FOUND')],
    # v1.32: email messages; the Bcc field is removed at intake, and a third claim cites a unit of an attachment.
    'spec.eml': [({'part': 2}, 'Orders flow from the web shop to the ERP over HTTPS.', 'QUOTE_PRESENT'),
                 ({'part': 1}, 'archive@example.invalid', 'QUOTE_NOT_FOUND'),
                 ({'attachment': 2, 'page': 3}, 'retried three times, then parked', 'QUOTE_PRESENT')],
    'spec.msg': [({'part': 2}, 'Orders flow from the web shop to the ERP over HTTPS.', 'QUOTE_PRESENT'),
                 ({'part': 1}, 'archive@example.invalid', 'QUOTE_NOT_FOUND'),
                 ({'attachment': 1, 'section': 2}, 'Failed deliveries are retried 3 times.', 'QUOTE_PRESENT')],
}


def assessment(name, data):
    """A synthetic assessment pinned to one fixture: claims ``<type>-present`` and ``<type>-not-read``."""
    sys.path.insert(0, str(ROOT))
    from iaf.email_documents import fingerprint   # review F-01: an email is pinned without its Bcc, as kept
    kind = name.rsplit('.', 1)[1]
    claims = []
    for (location, quote, _status), suffix in zip(CLAIMS[name], ('present', 'not-read', 'attachment')):
        if suffix == 'attachment':       # v1.32 (emails): a quotation in a unit of an attachment
            claims.append({'id': kind + '-' + suffix, 'subject': 'orders', 'attribute': 'retries', 'scope': SCOPE,
                           'value': '3' if kind == 'msg' else 'three', 'evidence': [{**location, 'kind': 'text', 'quote': quote}]})
            continue
        claims.append({'id': kind + '-' + suffix, 'subject': 'orders', 'attribute': 'transport' if suffix == 'present' else 'fallback',
                       'scope': SCOPE, 'value': 'HTTPS' if suffix == 'present' else 'FTP',
                       'evidence': [{**location, 'kind': 'text', 'quote': quote}]})
    return {'schema': 'architecture-assessment/0.1', 'id': 'synthetic-' + kind + '-orders',
            'title': 'Synthetic ' + kind.upper() + ' design - fictional review case', 'classification': 'synthetic',
            'source_sha256': fingerprint(data), 'claims': claims, 'controls': [CONTROL], 'reconciliations': []}


def all_files():
    import json
    files = build()
    for name in CLAIMS:
        files['assessment-' + name.rsplit('.', 1)[1] + '.json'] = (
            json.dumps(assessment(name, files[name]), ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8')
    return files


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    files = all_files()
    drift = [name for name, data in files.items()
             if not (TARGET / name).is_file() or (TARGET / name).read_bytes() != data]
    if args.check:
        if drift:
            print('Document fixture drift: ' + ', '.join(drift))
            return 1
        print('Document fixtures: reproducible')
        return 0
    TARGET.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (TARGET / name).write_bytes(data)
    print('Wrote ' + ', '.join(sorted(files)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
