"""The platform-neutral text I/O guard itself (tools/text_io_guard.py), and the CLI writing UTF-8 to pipes."""
import ast
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from text_io_guard import text_io_errors  # noqa: E402


def flagged(source):
    return [line.split(': ', 1)[1] for line in text_io_errors(ast.parse(source), 'x.py')]


class TextIoGuardTests(unittest.TestCase):
    def test_missing_encodings_are_flagged(self):
        cases = {
            "Path('a').write_text('x', encoding='utf-8')": 'write_text',
            "Path('a').read_text()": 'read_text',
            "open('a')": 'open',
            "open('a', 'w', encoding='utf-8')": 'open',
            "io.open('a', 'w')": 'open',
            "codecs.open('a', 'r')": 'open',
            "Path('a').open('a', encoding='utf-8')": 'open',
            "os.fdopen(fd, 'w')": 'fdopen',
            "os.fdopen(fd)": 'fdopen',
            "Path('a').open()": 'open',
            "subprocess.run(['x'], text=True)": 'subprocess',
            "subprocess.Popen(['x'], universal_newlines=True)": 'subprocess',
            "subprocess.check_output(['x'], text=True)": 'subprocess',
            # Review CR-03: import aliases and temporary files.
            "from subprocess import run\nrun(['x'], text=True)": 'subprocess',
            "from subprocess import run as go\ngo(['x'], text=True)": 'subprocess',
            "import subprocess as sp\nsp.run(['x'], text=True)": 'subprocess',
            "import os as filesystem\nfilesystem.fdopen(fd, 'w')": 'fdopen',
            "from os import fdopen\nfdopen(fd, 'w')": 'fdopen',
            "from io import open as io_open\nio_open('a', 'w')": 'open',
            "import codecs as c\nc.open('a', 'r')": 'open',
            "tempfile.NamedTemporaryFile(mode='w')": 'tempfile',
            "import tempfile as t\nt.TemporaryFile('w+')": 'tempfile',
            "from tempfile import SpooledTemporaryFile\nSpooledTemporaryFile(mode='w', encoding='utf-8')": 'tempfile',
        }
        for source, kind in cases.items():
            with self.subTest(source=source):
                found = flagged(source)
                self.assertEqual(len(found), 1, found)
                self.assertIn(kind, found[0])

    def test_explicit_or_binary_io_passes(self):
        for source in (
            "Path('a').write_text('x', encoding='utf-8', newline='\\n')",
            "Path('a').read_text(encoding='utf-8')",
            "open('a', 'rb')",
            "open('a', encoding='utf-8')",
            "open('a', 'w', encoding='utf-8', newline='\\n')",
            "io.open('a', 'rb')",
            "os.fdopen(fd, 'wb')",
            "os.fdopen(fd, 'w', encoding='utf-8', newline='\\n')",
            "subprocess.run(['x'], text=True, encoding='utf-8')",
            "subprocess.run(['x'], capture_output=True)",
            "gzip.open('a')",
            "zipfile.ZipFile(b).open(member)",
            "tarfile.open('a', 'r:gz')",
            "webbrowser.open('http://localhost')",
            "from subprocess import run\nrun(['x'], text=True, encoding='utf-8')",
            "import subprocess as sp\nsp.run(['x'])",
            "from tarfile import open as tar_open\ntar_open('a.tgz', 'r:gz')",
            "tempfile.NamedTemporaryFile()",
            "tempfile.NamedTemporaryFile(mode='wb')",
            "tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\\n')",
        ):
            with self.subTest(source=source):
                self.assertEqual(flagged(source), [])

    def test_aliases_follow_their_scope(self):
        # Review N-03: an import in one function never changes what a name means in another.
        hidden = ("import subprocess\n"
                  "def a():\n    import math as subprocess\n    return subprocess.sqrt(4)\n"
                  "def b():\n    return subprocess.run(['x'], text=True)\n")
        self.assertEqual(len(flagged(hidden)), 1)
        self.assertIn('subprocess', flagged(hidden)[0])
        local = ("def a():\n    import subprocess as sp\n    return sp.run(['x'], text=True)\n"
                 "def b():\n    import math as sp\n    return sp.run(1)\n")
        self.assertEqual(len(flagged(local)), 1)
        inner = "import math as subprocess\ndef a():\n    import subprocess\n    return subprocess.run(['x'], text=True)\n"
        self.assertEqual(len(flagged(inner)), 1)
        outer_only = "import math as subprocess\ndef a():\n    return subprocess.run(['x'], text=True)\n"
        self.assertEqual(flagged(outer_only), [])
        imported_function = ("from subprocess import run\n"
                             "def a():\n    from os import getcwd as run\n    return run()\n"
                             "def b():\n    return run(['x'], text=True)\n")
        self.assertEqual(len(flagged(imported_function)), 1)

    def test_repository_is_clean(self):
        result = subprocess.run([sys.executable, str(ROOT / 'tools/check.py')], cwd=ROOT, capture_output=True,
                                text=True, encoding='utf-8')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class CliPipeEncodingTests(unittest.TestCase):
    def test_cli_reconfigures_a_non_utf8_pipe(self):
        # A Windows pipe: stdout is a cp1252 TextIOWrapper. The CLI must switch it to UTF-8 before printing.
        from iaf import cli
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding='cp1252')
        stream.isatty = lambda: False
        saved = sys.stdout
        sys.stdout = stream
        try:
            cli._utf8_pipes()
            print(json.dumps({'arrow': '→ ≤'}, ensure_ascii=False))
            stream.flush()
        finally:
            sys.stdout = saved
        self.assertEqual(json.loads(raw.getvalue().decode('utf-8'))['arrow'], '→ ≤')

    def test_consoles_and_replaced_streams_are_left_alone(self):
        from iaf import cli
        saved = sys.stdout
        sys.stdout = io.StringIO()
        try:
            cli._utf8_pipes()  # no reconfigure on StringIO: must not raise
            self.assertIsInstance(sys.stdout, io.StringIO)
        finally:
            sys.stdout = saved


if __name__ == '__main__':
    unittest.main()
