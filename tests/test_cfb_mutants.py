"""Review F-05 / F-06: malformed compound files and compressed RTF bodies are refused with a structured error (or
reported ``rtf_not_read``), fast, never read as a shorter document. Mutants are built from the synthetic fixtures
(iaf/fixtures/documents/spec.msg and tools/build_document_fixtures.py), byte by byte."""
import struct
import sys
import time
import unittest
from pathlib import Path

from iaf import cfb, documents
from iaf.model import FrameworkError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import build_document_fixtures as builder  # noqa: E402

MSG = (ROOT / 'iaf/fixtures/documents/spec.msg').read_bytes()
BUDGET = 3.0          # seconds per mutant (the fixtures are a few KiB: a refusal is immediate)
RTF = b'{\\rtf1\\ansi\\ansicpg1252\\pard A design note over SFTP.\\par}'


def entry_offset(data, name, storage=None):
    """File offset of the directory entry ``name`` (the fixtures' directory is one contiguous run of sectors)."""
    cf = cfb.CompoundFile(bytes(data))
    entry = (storage(cf) if storage else cf.root).children[name]
    first_dir = struct.unpack_from('<I', data, 0x30)[0]
    return (first_dir + 1) * 512 + entry.index * 128, entry, cf


def refused(test, data, codes=('DOCUMENT_TYPE', 'DOCUMENT_LIMIT')):
    start = time.monotonic()
    with test.assertRaises(FrameworkError) as caught:
        documents.read(bytes(data), 'msg')
    test.assertIn(caught.exception.code, codes)
    test.assertLess(time.monotonic() - start, BUDGET)
    return caught.exception


def big_message():
    """A message whose body stream is above the mini stream cutoff (regular FAT sectors)."""
    return bytearray(builder.msg_bytes({0x0037: 'Big', 0x1000: 'Orders flow over HTTPS. ' * 300}))


class StreamSizeTests(unittest.TestCase):
    """F-05: the chain of a stream must hold exactly the sectors its declared size needs."""

    def test_fixture_reads(self):
        self.assertEqual(documents.read(MSG, 'msg')['email']['subject'], 'Order integration — design summary')
        self.assertIn('Orders flow over HTTPS.', documents.read(bytes(big_message()), 'msg')['units'][1]['raw'])

    def test_non_empty_mini_stream_starting_at_endofchain(self):
        data = bytearray(MSG)
        offset, entry, _cf = entry_offset(data, '__SUBSTG1.0_0037001F')
        self.assertGreater(entry.size, 0)
        struct.pack_into('<I', data, offset + 0x74, cfb.ENDOFCHAIN)
        self.assertIn('declared size', str(refused(self, data)))

    def test_non_empty_fat_stream_starting_at_endofchain(self):
        data = big_message()
        offset, entry, _cf = entry_offset(data, '__SUBSTG1.0_1000001F')
        self.assertGreaterEqual(entry.size, 4096)
        struct.pack_into('<I', data, offset + 0x74, cfb.ENDOFCHAIN)
        refused(self, data)

    def test_empty_stream_at_endofchain_is_valid(self):
        data = builder.msg_bytes({0x0037: 'Empty body', 0x1000: ''})
        self.assertEqual(documents.read(data, 'msg')['units'][1]['raw'], '')

    def test_declared_size_beyond_the_chain(self):
        for name, data in (('__SUBSTG1.0_0037001F', bytearray(MSG)), ('__SUBSTG1.0_1000001F', big_message())):
            offset, entry, _cf = entry_offset(data, name)
            unit = 64 if entry.size < 4096 else 512
            longer = bytearray(data)
            # One byte more than the sectors of the chain hold (the slack of the last sector is already used up).
            struct.pack_into('<Q', longer, offset + 0x78, (entry.size + unit - 1) // unit * unit + 1)
            refused(self, longer)

    def test_declared_size_larger_than_the_file(self):
        data = big_message()
        offset, _entry, _cf = entry_offset(data, '__SUBSTG1.0_1000001F')
        struct.pack_into('<Q', data, offset + 0x78, 20 * 1024 * 1024)
        refused(self, data)
        struct.pack_into('<Q', data, offset + 0x78, cfb.MAX_STREAM_BYTES + 1)
        self.assertEqual(refused(self, data).code, 'DOCUMENT_LIMIT')

    def test_chain_much_longer_than_the_declared_size(self):
        data = big_message()
        offset, entry, _cf = entry_offset(data, '__SUBSTG1.0_1000001F')
        struct.pack_into('<Q', data, offset + 0x78, 4096)        # the chain holds more sectors than 4096 bytes need
        self.assertGreater(entry.size, 4096 + 512)
        refused(self, data)
        data = bytearray(MSG)
        offset, entry, _cf = entry_offset(data, '__SUBSTG1.0_1000001F')
        self.assertGreater(entry.size, 64)
        struct.pack_into('<Q', data, offset + 0x78, 1)          # a mini chain of several sectors for 1 byte
        refused(self, data)


class StructureMutantTests(unittest.TestCase):
    """Loops and out-of-range sectors fail fast with a structured error."""

    def test_fat_cycle(self):
        data = big_message()
        _offset, entry, cf = entry_offset(data, '__SUBSTG1.0_1000001F')
        fat_sector = struct.unpack_from('<I', data, 0x4C)[0]
        second = cf.fat[entry.start]
        self.assertLess(second, cfb.MAXREGSECT)
        struct.pack_into('<I', data, (fat_sector + 1) * 512 + second * 4, entry.start)     # second -> first: a loop
        self.assertIn('loops', str(refused(self, data)))

    def test_minifat_out_of_range(self):
        data = bytearray(MSG)
        _offset, entry, _cf = entry_offset(data, '__SUBSTG1.0_0037001F')
        first_minifat = struct.unpack_from('<I', data, 0x3C)[0]
        struct.pack_into('<I', data, (first_minifat + 1) * 512 + entry.start * 4, 0x00FFFFFF)
        refused(self, data)

    def test_minifat_cycle(self):
        data = bytearray(MSG)
        _offset, entry, _cf = entry_offset(data, '__SUBSTG1.0_1000001F')
        first_minifat = struct.unpack_from('<I', data, 0x3C)[0]
        struct.pack_into('<I', data, (first_minifat + 1) * 512 + entry.start * 4, entry.start)
        refused(self, data)

    def test_directory_loop(self):
        data = bytearray(MSG)
        offset, entry, cf = entry_offset(data, '__SUBSTG1.0_0037001F')
        struct.pack_into('<I', data, offset + 0x48, cf.root.child)     # right sibling back to the first child
        self.assertIn('directory tree', str(refused(self, data)))
        data = bytearray(MSG)
        offset, entry, _cf = entry_offset(data, '__SUBSTG1.0_0037001F')
        struct.pack_into('<I', data, offset + 0x44, entry.index)        # left sibling: itself
        refused(self, data)

    def test_directory_chain_into_the_header_space(self):
        data = bytearray(MSG)
        struct.pack_into('<I', data, 0x30, 0x7FFFFFF0)
        refused(self, data)

    def test_mutants_also_refused_at_intake(self):
        """The Bcc removal at intake reads the same structure: a mutant is refused there or by the reader, never stored
        as read."""
        from iaf.email_documents import without_bcc
        data = bytearray(MSG)
        offset, _entry, _cf = entry_offset(data, '__SUBSTG1.0_0E02001F')
        struct.pack_into('<I', data, offset + 0x74, cfb.ENDOFCHAIN)
        with self.assertRaises(FrameworkError) as caught:
            without_bcc(bytes(data))
        self.assertEqual(caught.exception.code, 'DOCUMENT_TYPE')


def rtf_message(value):
    return builder.msg_bytes({0x0037: 'RTF'}, extra={'__substg1.0_10090102': value})


def mela(rtf, raw_size=None, crc=0):
    return struct.pack('<IIII', len(rtf) + 12, len(rtf) if raw_size is None else raw_size, 0x414C454D, crc) + rtf


class TruncatedFileTests(unittest.TestCase):
    """Counter-review observation: a file cut short. Every sector a stream uses must be in the file, the last one at
    least up to the end of the stream's data; cutting only unused padding loses nothing and changes nothing."""

    def read(self, data):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'cut.msg'
            path.write_bytes(data)
            return documents.read(path)

    def test_cuts_into_data_are_refused_and_padding_cuts_change_nothing(self):
        whole = self.read(MSG)
        refused = 0
        for cut in range(1, len(MSG) - 512, 97):
            try:
                result = self.read(MSG[:-cut])
            except FrameworkError as exc:
                self.assertIn(exc.code, ('DOCUMENT_TYPE', 'DOCUMENT_LIMIT'))
                refused += 1
                continue
            self.assertEqual(result['units'], whole['units'], cut)
        self.assertGreater(refused, 0)


class CompressedRtfTests(unittest.TestCase):
    """F-06: the decompressed text is exactly RAWSIZE bytes, for LZFu and for MELA (CRC 0, MS-OXRTFCP 2.1.3.1.1)."""

    def body(self, value):
        doc = documents.read(rtf_message(value), 'msg')
        return doc['units'][1]['raw'], doc['gaps'].get('rtf_not_read')

    def test_valid_bodies_read(self):
        self.assertEqual(cfb.decompress_rtf(builder.lzfu_literal(RTF)), RTF)
        self.assertEqual(cfb.decompress_rtf(mela(RTF)), RTF)
        self.assertEqual(self.body(builder.lzfu_literal(RTF)), ('A design note over SFTP.', None))
        self.assertEqual(self.body(mela(RTF)), ('A design note over SFTP.', None))

    def test_lzfu_raw_size_larger_or_smaller(self):
        good = builder.lzfu_literal(RTF)
        comp, raw, kind, crc = struct.unpack_from('<IIII', good)
        for size in (raw + 500, raw + 1, raw - 1, 0):
            bad = struct.pack('<IIII', comp, size, kind, crc) + good[16:]    # the CRC of the payload still matches
            self.assertIsNone(cfb.decompress_rtf(bad), size)
            self.assertEqual(self.body(bad), ('', 1), size)

    def test_lzfu_truncated_payload(self):
        good = builder.lzfu_literal(RTF)

        def framed(payload):
            return struct.pack('<IIII', len(payload) + 12, len(RTF), 0x75465A4C, cfb.ms_crc32(payload)) + payload
        # Without its end reference, the text is complete: exactly RAWSIZE bytes, read.
        self.assertEqual(cfb.decompress_rtf(framed(good[16:-2])), RTF)
        # One literal less (valid CRC of the shorter payload): shorter than RAWSIZE, refused, never a partial text.
        self.assertIsNone(cfb.decompress_rtf(framed(good[16:-3])))
        self.assertEqual(self.body(framed(good[16:-3])), ('', 1))

    def test_mela_size_and_crc(self):
        for bad in (mela(RTF, raw_size=len(RTF) + 50), mela(RTF, raw_size=len(RTF) - 1), mela(RTF, crc=cfb.ms_crc32(RTF))):
            self.assertIsNone(cfb.decompress_rtf(bad))
            self.assertEqual(self.body(bad), ('', 1))


if __name__ == '__main__':
    unittest.main()
