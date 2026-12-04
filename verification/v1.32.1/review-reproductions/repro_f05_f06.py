import struct, sys, zlib
sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[1] + '/tools')
import build_document_fixtures as b
from iaf import cfb, documents
from iaf.model import FrameworkError
msg = bytearray((b.TARGET / 'spec.msg').read_bytes())
cf = cfb.CompoundFile(bytes(msg))
e = cf.root.children['__SUBSTG1.0_0037001F']
# locate directory entry offset: directory chain start
first_dir = struct.unpack_from('<I', msg, 0x30)[0]
off = (first_dir + 1) * 512 + e.index * 128
struct.pack_into('<I', msg, off + 0x74, 0xFFFFFFFE)
try:
    d = documents.read(bytes(msg), 'msg')
    print('F05 accepted; subject:', d['email'].get('subject'), 'gaps', d['gaps'])
except FrameworkError as x:
    print('F05 refused', x.code, x)
# F-06
rtf = b'{\\rtf1 A design note.\\par}'
good = b.lzfu_literal(rtf)
comp, raw, typ, crc = struct.unpack_from('<IIII', good)
bad = struct.pack('<IIII', comp, 527, typ, crc) + good[16:]
print('F06 lzfu good', cfb.decompress_rtf(good))
print('F06 lzfu raw_size 527 ->', cfb.decompress_rtf(bad))
mela = struct.pack('<IIII', 12 + len(rtf), len(rtf) + 50, 0x414C454D, 0) + rtf
print('F06 MELA raw_size larger ->', cfb.decompress_rtf(mela))
mela2 = struct.pack('<IIII', 12 + len(rtf), len(rtf), 0x414C454D, 1234) + rtf
print('F06 MELA crc nonzero ->', cfb.decompress_rtf(mela2))
