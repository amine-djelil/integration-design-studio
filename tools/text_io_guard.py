"""Platform-neutral text I/O guard, used by tools/check.py.

Windows defaults to the locale code page (cp1252) and CRLF for text I/O. Files read or written with those
defaults change bytes, which breaks SHA-256 pins, and child-process output is decoded with the wrong code page.
Every text entry point must therefore state its encoding, and every text write its newline.

The check is syntactic: it cannot know the type of an object, so `x.open('r')` on any object is treated as a
file open. Asking for an explicit encoding there is harmless; skipping it would hide real cases.

Import aliases are resolved per scope (module, class, function). Dynamic forms are out of reach of a syntactic
check and are not followed: getattr(subprocess, 'run'), importlib.import_module(...), functools.partial(...).
"""
import ast

# module.open(path, mode, ...): the mode is the second positional argument, as for the builtin
MODULE_OPENERS = {'io', 'codecs', 'gzip', 'bz2', 'lzma'}
# module.open(...) that never takes a text mode in this position
NOT_FILE_OPENERS = {'tarfile', 'zipfile', 'webbrowser', 'wave', 'dbm', 'shelve', 'os'}
SUBPROCESS_CALLS = {'run', 'Popen', 'check_output', 'call', 'check_call'}


def _mode(node, index, keywords):
    mode = node.args[index] if len(node.args) > index else keywords.get('mode')
    return mode


def _is_text_mode(mode):
    return isinstance(mode, ast.Constant) and isinstance(mode.value, str) and 'b' not in mode.value


def _writes(mode):
    return bool(set(mode.value) & set('wax+'))


def _true(value):
    return isinstance(value, ast.Constant) and value.value is True


TEMPFILE_TEXT = {'NamedTemporaryFile', 'TemporaryFile', 'SpooledTemporaryFile'}


SCOPES = (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


def _own_nodes(scope):
    """The nodes of one scope, without descending into the functions and classes it defines."""
    stack = list(ast.iter_child_nodes(scope))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, SCOPES):
            stack.extend(ast.iter_child_nodes(node))


def _scope_imports(scope):
    """Names bound by the imports of one scope (review N-03: aliases follow their scope, so an import inside one
    function never changes what a name means in another). ``import subprocess as sp`` -> {'sp': ('module',
    'subprocess')}; ``from subprocess import run as r`` -> {'r': ('function', 'subprocess', 'run')}."""
    names = {}
    for node in _own_nodes(scope):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    names[alias.asname] = ('module', alias.name.split('.')[0])
                else:
                    first = alias.name.split('.')[0]
                    names[first] = ('module', first)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            for alias in node.names:
                names[alias.asname or alias.name] = ('function', node.module.split('.')[0], alias.name)
    return names


def _calls_with_scope(tree):
    """Every call of the file with the import bindings visible where it is made (innermost scope first)."""
    pending = [(tree, ())]
    while pending:
        scope, outer = pending.pop()
        visible = (_scope_imports(scope),) + outer
        for node in _own_nodes(scope):
            if isinstance(node, SCOPES):
                pending.append((node, visible))
            elif isinstance(node, ast.Call):
                yield node, visible


def _lookup(visible, name):
    for names in visible:
        if name in names:
            return names[name]
    return None


def text_io_errors(tree, rel):
    found = []
    for node, visible in _calls_with_scope(tree):
        keywords = {k.arg: k.value for k in node.keywords if k.arg}
        func = node.func
        owner = func.value.id if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) else None
        bound = _lookup(visible, owner) if owner else None
        if bound and bound[0] == 'module':
            owner = bound[1]
        elif bound:
            owner = None  # a name bound to an imported function, not a module
        name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ''
        bound = _lookup(visible, func.id) if isinstance(func, ast.Name) else None
        if bound and bound[0] == 'function':
            # A function imported by name (``from subprocess import run``) is checked as ``module.function``.
            owner, name = bound[1], bound[2]
            if name == 'open' and owner not in MODULE_OPENERS:
                continue  # ``from tarfile import open`` and similar: not a text file opener
            func = ast.Attribute(value=ast.Name(id=owner), attr=name)
        where = f'{rel}:{node.lineno}'
        if name in TEMPFILE_TEXT and owner == 'tempfile':
            mode = _mode(node, 0, keywords)
            if _is_text_mode(mode) and ('encoding' not in keywords or (_writes(mode) and 'newline' not in keywords)):
                found.append(f"{where}: text-mode tempfile needs encoding='utf-8' (and newline when writing)")
            continue
        if name == 'write_text':
            if 'encoding' not in keywords or 'newline' not in keywords:
                found.append(f"{where}: write_text needs encoding='utf-8' and newline='\\n'")
        elif name == 'read_text':
            if 'encoding' not in keywords and not node.args:
                found.append(f"{where}: read_text needs encoding='utf-8'")
        elif name == 'fdopen' and owner == 'os':
            mode = _mode(node, 1, keywords) or ast.Constant('r')
            if _is_text_mode(mode) and ('encoding' not in keywords or (_writes(mode) and 'newline' not in keywords)):
                found.append(f"{where}: text-mode os.fdopen needs encoding='utf-8' (and newline when writing)")
        elif name == 'open' and owner not in NOT_FILE_OPENERS:
            if isinstance(func, ast.Name) or owner in MODULE_OPENERS:
                mode = _mode(node, 1, keywords) or ast.Constant('r')
            else:  # Path.open(mode) and look-alikes
                mode = _mode(node, 0, keywords)
                if mode is None:
                    if node.args:
                        continue
                    mode = ast.Constant('r')  # Path.open() reads text by default
            if owner in {'gzip', 'bz2', 'lzma'} and _is_text_mode(mode) and 't' not in mode.value:
                continue  # these default to binary
            if _is_text_mode(mode) and ('encoding' not in keywords or (_writes(mode) and 'newline' not in keywords)):
                found.append(f"{where}: text-mode open needs encoding='utf-8' (and newline when writing)")
        elif name in SUBPROCESS_CALLS and owner == 'subprocess':
            text = _true(keywords.get('text')) or _true(keywords.get('universal_newlines'))
            if text and 'encoding' not in keywords:
                found.append(f"{where}: subprocess text output needs encoding='utf-8' (the child must write UTF-8)")
    return found
