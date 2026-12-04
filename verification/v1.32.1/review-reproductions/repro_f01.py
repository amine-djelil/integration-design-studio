import base64, io, sys, tempfile, zipfile, json
from pathlib import Path
sys.path.insert(0, sys.argv[1])
sys.path.insert(0, sys.argv[1] + '/tools')
import build_document_fixtures as b
from iaf.pilot import Pilot, demo_input
CANARY = b'zz-bcc-canary-7f3a@example.invalid'
head = [('From', 'a@example.invalid'), ('To', 'b@example.invalid'), ('Bcc', CANARY.decode()),
        ('Date', 'Tue, 3 Nov 2026 10:00:00 +0000'), ('Subject', 'S'), ('MIME-Version', '1.0'),
        ('Content-Type', 'text/plain; charset="utf-8"')]
eml = b.mime_part(head, 'Orders flow over HTTPS.\r\n').encode()
root = Path(tempfile.mkdtemp())
p = Pilot(root)
data = demo_input(); data['source_document'] = {'name': 'm.eml', 'content_base64': base64.b64encode(eml).decode()}
proj = p.create(data)
z = zipfile.ZipFile(io.BytesIO(p.export(proj['id'])))
inp = json.loads(z.read('input.json'))
src = base64.b64decode(inp['source_document']['content_base64'])
print('BCC_in_export_input_decoded', CANARY in src)
hits = [str(f) for f in root.rglob('*') if f.is_file() and CANARY in f.read_bytes()]
print('BCC_files_under_root', len(hits))
