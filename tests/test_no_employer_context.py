"""The repository stays organization-neutral: no employer-specific names, programs, teams or internal tools.

Every tracked file is scanned, binary or text, and so is the text of every member of every tracked
ZIP container (.pptx, .docx, .xlsx, .zip). Nothing is excluded, this file included. The patterns are
stored ROT13-encoded so that this file does not itself spell the names it guards against.
"""
import codecs
import io
from pathlib import Path
import re
import subprocess
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]

# ROT13 of the case-insensitive regular expressions (decoded at import time).
_ENCODED = (
    "\\oy['\u2019]?be[ér]ny\\o",   # employer name, with or without apostrophe / accent
    '\\oarb\\o',                    # program name (whole word)
    '\\ouvc\\o',                    # team / platform name (whole word, also inside ids such as x-y-z)
    'rfo ?i2',                      # internal ESB name and its tooling repository
    'ornhgl ?grpu',                 # business unit name
    '\\oognc\\o',                   # internal platform acronym
)
PATTERN = re.compile('|'.join(codecs.decode(p, 'rot13') for p in _ENCODED), re.IGNORECASE)


def tracked_files():
    try:
        out = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True).stdout
        return [ROOT / name for name in out.decode('utf-8').split('\0') if name]
    except (OSError, subprocess.CalledProcessError):
        # Outside a git checkout (an extracted archive): every file except git data and interpreter caches,
        # whose bytecode can embed ZIP signatures without being an archive.
        return [p for p in ROOT.rglob('*') if p.is_file() and not {'.git', '__pycache__'} & set(p.relative_to(ROOT).parts)]


def _texts(label, data, depth=0):
    yield label, data.decode('utf-8', 'replace')
    if depth < 2 and zipfile.is_zipfile(io.BytesIO(data)):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            for member in archive.namelist():
                yield label + '!' + member, member
                yield from _texts(label + '!' + member, archive.read(member), depth + 1)


def hits():
    found = []
    for path in tracked_files():
        if not path.is_file():
            continue
        for label, text in _texts(path.relative_to(ROOT).as_posix(), path.read_bytes()):
            for match in PATTERN.finditer(text):
                found.append(f'{label}: {text[max(0, match.start() - 30):match.end() + 30]!r}')
    return found


class NoEmployerContextTests(unittest.TestCase):
    def test_patterns_detect_their_targets(self):
        for sample in ('x ' + codecs.decode('UVC', 'rot13') + ' y', 'boundary=' + codecs.decode('uvc', 'rot13') + '-to-erp',
                       codecs.decode('rfoi2xvg', 'rot13'), codecs.decode('Ornhgl Grpu', 'rot13'),
                       codecs.decode("Y\u2019Beény", 'rot13'), codecs.decode('Yberny', 'rot13'),
                       'the ' + codecs.decode('ARB', 'rot13') + ' program'):
            self.assertRegex(sample, PATTERN)
        for neutral in ('relationship-type', 'shipment', 'neon', 'chip', 'integration platform', 'legacy ESB v1'):
            self.assertNotRegex(neutral, PATTERN)

    def test_no_tracked_file_or_archive_member_names_the_employer_context(self):
        found = hits()
        self.assertEqual(found, [], '\n'.join(found[:50]))


if __name__ == '__main__':
    unittest.main()
