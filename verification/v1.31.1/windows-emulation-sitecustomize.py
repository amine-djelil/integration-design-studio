"""Emulate Windows text I/O defaults on Linux: CRLF on text write, cp1252 when no encoding."""
import builtins, io, os
_open = io.open
def _win_open(file, mode='r', buffering=-1, encoding=None, errors=None, newline=None, closefd=True, opener=None):
    if 'b' not in mode:
        if encoding is None or encoding == 'locale':
            encoding = 'cp1252'
        if newline is None and any(c in mode for c in 'wax+'):
            newline = '\r\n'
    return _open(file, mode, buffering, encoding, errors, newline, closefd, opener)
builtins.open = _win_open
io.open = _win_open
import pathlib
_rt, _wt = pathlib.Path.read_text, pathlib.Path.write_text
def _read_text(self, encoding=None, errors=None, newline=None):
    with _win_open(self, 'r', encoding=encoding, errors=errors, newline=newline) as f:
        return f.read()
def _write_text(self, data, encoding=None, errors=None, newline=None):
    with _win_open(self, 'w', encoding=encoding, errors=errors, newline=newline) as f:
        return f.write(data)
pathlib.Path.read_text, pathlib.Path.write_text = _read_text, _write_text
_sep_str = pathlib.PurePath.__str__
