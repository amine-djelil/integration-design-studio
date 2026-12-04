"""Test-only launcher for tests/ui/ui_formats_e2e.mjs: the local app with downloads enabled (--allow-downloads) and an
injected HTTPS transport that serves the synthetic multi-format fixtures from a fictional host. No network: the transport
answers like a web server and logs, one JSON line per request, what would have left the machine (URL, header names).

Usage: python tests/ui/formats_server.py <root> <log.jsonl>   (prints the app's JSON status line)
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from iaf.web import server  # noqa: E402

FX = Path(__file__).resolve().parents[2] / 'iaf/fixtures/documents'
TYPES = {'.md': 'text/markdown', '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
         '.html': 'text/html; charset=utf-8', '.odt': 'application/vnd.oasis.opendocument.text', '.eml': 'message/rfc822'}


def main():
    root, log = sys.argv[1], Path(sys.argv[2])
    os.environ.pop('IAF_CONFLUENCE_URL', None)
    os.environ.pop('IAF_CONFLUENCE_TOKEN', None)

    def send(url, headers, timeout):
        with log.open('a', encoding='utf-8', newline='\n') as handle:
            handle.write(json.dumps({'url': url, 'header_names': sorted(headers)}) + '\n')
        name = url.rsplit('/', 1)[-1]
        path = FX / name
        if not url.startswith('https://docs.example.invalid/specs/') or not path.is_file():
            return 404, {}, b''
        return 200, {'content-type': TYPES.get(path.suffix, 'application/octet-stream')}, path.read_bytes()

    # Trusted-local (not --demo): downloads are refused on a synthetic-only server; the root is a temporary folder.
    http = server(root, allow_downloads=True, link_send=send)
    print(json.dumps({'url': 'http://127.0.0.1:' + str(http.server_port), 'downloads': 'ENABLED_TEST_TRANSPORT'}), flush=True)
    try:
        http.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        http.server_close()


if __name__ == '__main__':
    main()
