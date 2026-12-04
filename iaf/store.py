"""Append-only local artifact store with transitive integrity and portable bundles."""
import contextlib
import datetime
import getpass
import os
from pathlib import Path
import tempfile
import time
import uuid

from .model import (FrameworkError, CONTENTS, ID, REF, canonical, digest, expect,
                    fail, loads, read_json, ref_of, unique_refs, validate, validate_artifact)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


# Windows refuses to replace a file, or move a folder, while another thread or process holds a handle on it
# (a reader of the file, a lock file inside the folder). Such a sharing violation is transient: retry for a short
# while before giving up. Elsewhere one attempt is enough.
REPLACE_RETRY_DELAYS = (0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.8) if os.name == 'nt' else ()
# Windows error codes: 32 sharing violation, 33 lock violation (a handle is open: busy); 5 access denied, which a
# folder move also reports while a file inside is open, but which is a real permission refusal when it persists.
SHARING_ERRORS = (32, 33)
RETRIED_ERRORS = (5, 32, 33)


def replace_with_retry(source, target, busy_code=None):
    """os.replace, retried on Windows while a handle is open on the file or inside the folder. If a sharing or lock
    violation persists, raise ``busy_code`` (a conflict the caller can retry) when given. Any other error, including
    an access refusal that persists (review N-04), is raised as it is, with its code."""
    for delay in REPLACE_RETRY_DELAYS + (None,):
        try:
            return os.replace(source, target)
        except PermissionError as exc:
            code = getattr(exc, 'winerror', None)
            if code not in RETRIED_ERRORS:
                raise
            if delay is None:
                if busy_code and code in SHARING_ERRORS:
                    fail(busy_code, 'The dossier is in use by another request; try again')
                raise
            time.sleep(delay)


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".iaf-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(canonical(value) + b"\n")
            stream.flush()
            os.fsync(stream.fileno())
        replace_with_retry(temp, path, 'WORKSPACE_BUSY')
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


@contextlib.contextmanager
def waiting_lock(target):
    """Blocking OS lock on ``target`` (kept, never unlinked). T-F06: serialises the
    archive/restore folder moves of one root so that a lost race is a clean refusal."""
    handle = open(target, 'a+b')
    try:
        if os.name == 'nt':
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            if os.name == 'nt':
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)
    finally:
        handle.close()


class Store:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.objects = self.root / "objects"
        self.config = read_json(self.root / "workspace.json")
        validate(self.config, {"type": "object", "required": ["schema", "instance", "reviewers", "mode"],
            "additionalProperties": False, "properties": {
                "schema": {"const": "workspace/1.0"}, "instance": {"type": "string", "minLength": 1},
                "reviewers": {"type": "object", "additionalProperties": True},
                "mode": {"enum": ["local", "demonstration"]}}})
        for actor, roles in self.config["reviewers"].items():
            if not actor.strip() or not isinstance(roles, list) or not roles or any(r != "architect" for r in roles):
                fail("CONFIG_INVALID", "Reviewer roles must be nonempty lists of architect")
        self._in_transaction = False
        self._created = []

    @classmethod
    def initialize(cls, root, demonstration=False):
        root = Path(root).resolve()
        if (root / "workspace.json").exists() or (root / "objects").exists():
            fail("ALREADY_INITIALIZED", "Workspace already exists")
        root.mkdir(parents=True, exist_ok=True)
        atomic_json(root / "workspace.json", {"schema": "workspace/1.0", "instance": str(uuid.uuid4()),
                                              "reviewers": {getpass.getuser(): ["architect"]},
                                              "mode": "demonstration" if demonstration else "local"})
        (root / "objects").mkdir()
        (root / ".gitignore").write_text(".iaf.lock\n.iaf-*\n", encoding="utf-8", newline='\n')
        return cls(root)

    def path(self, kind, identifier, revision):
        if kind not in CONTENTS:
            fail("CONTRACT_INVALID", "Unknown artifact kind")
        validate(identifier, ID)
        if type(revision) is not int or revision < 1:
            fail("CONTRACT_INVALID", "Invalid revision")
        path = self.objects / kind / identifier / (str(revision) + ".json")
        if not path.resolve().is_relative_to(self.objects.resolve()):
            fail("PATH_ESCAPE", "Object path escapes the store")
        return path

    @contextlib.contextmanager
    def transaction(self):
        if self._in_transaction:
            fail("TRANSACTION_NESTED", "Nested writes are not supported")
        # T-D06: an OS lock on a persistent file. The OS releases it when the process dies,
        # so an interrupted writer no longer leaves a lock that blocks the workspace forever.
        # The file itself is kept (unlinking it could let two writers hold different inodes).
        handle = open(self.root / ".iaf.lock", "a+b")
        try:
            try:
                if os.name == "nt":
                    import msvcrt
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                fail("WORKSPACE_BUSY", "Another writer holds this workspace; retry when it has finished")
            self._in_transaction = True
            self._created = []
            try:
                yield self
            except BaseException:
                for p in reversed(self._created):
                    p.unlink(missing_ok=True)
                raise
            finally:
                self._created = []
                self._in_transaction = False
                if os.name == "nt":
                    import msvcrt
                    handle.seek(0)
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(handle, fcntl.LOCK_UN)
        finally:
            handle.close()

    def all_refs(self, kind=None):
        refs = []
        for path in sorted(self.objects.glob("*/*/*.json")):
            if kind is not None and path.parent.parent.name != kind:
                continue
            a = read_json(path)
            validate_artifact(a)
            if self.path(a["kind"], a["id"], a["revision"]) != path:
                fail("INTEGRITY_ERROR", "Artifact identity differs from its path")
            refs.append(ref_of(a))
        return refs

    def latest(self, kind, identifier):
        self.path(kind, identifier, 1)
        paths = list((self.objects / kind / identifier).glob("*.json"))
        if not paths:
            return None
        try:
            revision = max(int(p.stem) for p in paths)
        except ValueError:
            fail("INTEGRITY_ERROR", "Invalid object filename")
        a = read_json(self.path(kind, identifier, revision))
        validate_artifact(a)
        if (a["kind"], a["id"], a["revision"]) != (kind, identifier, revision):
            fail("INTEGRITY_ERROR", "Latest object identity mismatch")
        return ref_of(a)

    def get(self, ref):
        validate(ref, REF)
        path = self.path(ref["kind"], ref["id"], ref["revision"])
        if not path.exists():
            fail("REFERENCE_MISSING", "Missing " + self.token(ref))
        a = read_json(path)
        validate_artifact(a)
        if ref_of(a) != ref:
            fail("INTEGRITY_ERROR", "Reference digest or identity mismatch: " + self.token(ref))
        return a

    @staticmethod
    def token(ref):
        return f'{ref["kind"]}/{ref["id"]}@{ref["revision"]}'

    def resolve(self, token):
        try:
            kind, rest = token.split("/", 1)
            identifier, revision = rest.rsplit("@", 1)
            path = self.path(kind, identifier, int(revision))
        except (ValueError, TypeError):
            fail("REFERENCE_INVALID", "Use Kind/id@revision")
        if not path.exists():
            fail("REFERENCE_MISSING", "Missing " + token)
        a = read_json(path)
        ref = ref_of(a)
        self.get(ref)
        if self.token(ref) != token:
            fail("INTEGRITY_ERROR", "Token identity mismatch")
        return ref

    def closure(self, roots):
        found = {}
        visiting = set()
        def visit(ref):
            key = canonical(ref)
            if key in visiting:
                fail("LINEAGE_CYCLE", "Cyclic dependency graph")
            if key in found:
                return
            visiting.add(key)
            a = self.get(ref)
            for link in a["links"]:
                visit(link)
            visiting.remove(key)
            found[key] = a
        try:
            for root in roots:
                visit(root)
        except RecursionError:
            fail("LINEAGE_DEPTH", "Dependency graph exceeds supported depth")
        return list(found.values())

    def put(self, kind, identifier, content, links=()):
        if not self._in_transaction:
            fail("TRANSACTION_REQUIRED", "Writes require a transaction")
        links = unique_refs(links)
        self.closure(links)
        previous = self.latest(kind, identifier)
        if previous:
            old = self.get(previous)
            if old["content"] == content and old["links"] == links:
                return previous
        revision = previous["revision"] + 1 if previous else 1
        a = {"schema_version": "1.0", "kind": kind, "id": identifier, "revision": revision,
             "created_at": now(), "links": links, "content": content}
        validate_artifact(a)
        path = self.path(kind, identifier, revision)
        if path.exists():
            fail("REVISION_CONFLICT", "Refusing to overwrite an existing revision")
        atomic_json(path, a)
        self._created.append(path)
        return ref_of(a)

    def bundle(self, roots):
        artifacts = self.closure(roots)
        artifacts.sort(key=lambda a: (a["kind"], a["id"], a["revision"]))
        payload = {"schema": "bundle/1.0", "roots": unique_refs(roots), "artifacts": artifacts}
        return {"payload": payload, "sha256": digest(payload)}

    def import_bundle(self, bundle):
        validate(bundle, {"type": "object", "required": ["payload", "sha256"],
                          "additionalProperties": False, "properties": {"payload": {}, "sha256": {"type": "string"}}})
        payload = bundle["payload"]
        validate(payload, {"type": "object", "required": ["schema", "roots", "artifacts"],
            "additionalProperties": False, "properties": {"schema": {"const": "bundle/1.0"},
                "roots": {"type": "array", "items": REF, "minItems": 1},
                "artifacts": {"type": "array", "items": {}, "minItems": 1}}})
        if digest(payload) != bundle["sha256"]:
            fail("INTEGRITY_ERROR", "Bundle checksum mismatch")
        if len(payload["artifacts"]) > 10000:
            fail("BUNDLE_LIMIT", "Too many artifacts")
        incoming = {}
        for a in payload["artifacts"]:
            validate_artifact(a)
            key = (a["kind"], a["id"], a["revision"])
            if key in incoming:
                fail("BUNDLE_INVALID", "Duplicate artifact identity")
            incoming[key] = a
        # Verify every link before performing any write, even if the target store has it.
        def lookup(ref):
            a = incoming.get((ref["kind"], ref["id"], ref["revision"]))
            if a is None or ref_of(a) != ref:
                fail("BUNDLE_INVALID", "Bundle is not a self-contained, consistent closure")
        for a in incoming.values():
            for r in a["links"]:
                lookup(r)
        for r in payload["roots"]:
            lookup(r)
        with self.transaction():
            for a in incoming.values():
                path = self.path(a["kind"], a["id"], a["revision"])
                if path.exists():
                    if read_json(path) != a:
                        fail("REVISION_CONFLICT", "Existing revision has different content")
                    continue
                atomic_json(path, a)
                self._created.append(path)
            # Includes cycle detection and all transitive integrity checks.
            actual = self.closure(payload["roots"])
            if len(actual) != len(incoming):
                fail("BUNDLE_INVALID", "Unreachable extra artifacts in bundle")
        return payload["roots"]
