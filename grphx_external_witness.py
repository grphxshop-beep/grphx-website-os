"""External signed witness for the exact current authority stamp and digest.

WitnessClient runs beside the authority. WitnessLedger runs on a separate host
with only the standard library and an OpenSSL 3+ executable. A publication
whose response is lost leaves the ledger ahead of the authority. That state is
refused, never repaired here.
"""
from contextlib import closing, contextmanager
import hashlib
import hmac
import http.client
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import ssl
import stat
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlsplit

from grphx_core_store import Denied, Store

PROTOCOL = "grphx-witness-v1"
MAX_BYTES = 4096
_REQUIRE = {"protocol", "op", "scope", "nonce", "stamp", "digest"}
_PUBLISH = {"protocol", "op", "scope", "nonce", "old_stamp", "old_digest", "new_stamp", "new_digest"}
_SPKI = bytes.fromhex("302a300506032b6570032100")  # DER prefix of a raw Ed25519 public key


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _matches(pattern, value):
    return type(value) is str and re.fullmatch(pattern, value) is not None


def _hex(value, length=64):
    return _matches(f"[0-9a-f]{{{length}}}", value)


def _scope(value):
    return _matches(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}", value)


def _token(value):
    return _matches(r"[A-Za-z0-9._~+/=-]{32,512}", value)


def _state(stamp, digest):
    return Store._valid_recovery_stamp(stamp) and _hex(digest)


def _consecutive(old, new):
    return new[0] == old[0] and new[1] == old[1] + 1 and new[2] != old[2]


def _signed_bytes(purpose, value):
    return f"{PROTOCOL}/{purpose}\n".encode("ascii") + _canonical(value)


class WitnessClient:
    """Accept only the pinned key's signature over this call's own nonce and state."""

    def __init__(self, scope, public_key_hex, exchange):
        if not _scope(scope) or not _hex(public_key_hex) or not callable(exchange):
            raise Denied("INVALID_WITNESS_CONFIGURATION")
        self._scope = scope
        self._public_key = bytes.fromhex(public_key_hex)
        self._exchange = exchange

    def require(self, stamp, digest):
        """Return True only if the ledger's current state is exactly this one."""
        if not _state(stamp, digest):
            raise Denied("INVALID_WITNESS_STATE")
        return self._prove("require", stamp, digest, {"stamp": list(stamp), "digest": digest})

    def publish(self, old_stamp, old_digest, new_stamp, new_digest):
        """Return True only after a durable compare-and-swap. A denial is not proof of no change."""
        if (not _state(old_stamp, old_digest) or not _state(new_stamp, new_digest)
                or not _consecutive(old_stamp, new_stamp)):
            raise Denied("INVALID_WITNESS_STATE")
        return self._prove("publish", new_stamp, new_digest, {
            "old_stamp": list(old_stamp), "old_digest": old_digest,
            "new_stamp": list(new_stamp), "new_digest": new_digest})

    def _prove(self, op, stamp, digest, state):
        common = {"protocol": PROTOCOL, "op": op, "scope": self._scope, "nonce": secrets.token_hex(32)}
        request = {**common, **state}
        expected = {**common, "request": hashlib.sha256(_canonical(request)).hexdigest(),
                    "stamp": list(stamp), "digest": digest}
        try:
            verified = self._verify(self._exchange(request), expected)
        except Exception:
            # The cause may hold a URL, credential or remote text.
            verified = False
        if verified is not True:
            raise Denied("EXTERNAL_WITNESS_UNVERIFIED")
        return True

    def _verify(self, response, expected):
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        if type(response) is not dict or response.keys() != expected.keys() | {"head", "signature"}:
            return False
        signed = {name: value for name, value in response.items() if name != "signature"}
        if (not _hex(response["head"]) or not _hex(response["signature"], 128)
                or _canonical(signed) != _canonical({**expected, "head": response["head"]})):
            return False
        Ed25519PublicKey.from_public_bytes(self._public_key).verify(
            bytes.fromhex(response["signature"]), _signed_bytes("response", signed))
        return True


def _unique_object(pairs):
    value = dict(pairs)
    if len(value) != len(pairs):
        raise ValueError
    return value


def http_witness_client(url, scope, public_key_hex, token, timeout=5):
    """HTTPS client. No redirects, proxies or retries; timeout bounds the whole exchange."""
    try:
        if not _matches(r"https://[!-~]+", url) or not _token(token):
            raise ValueError
        parts = urlsplit(url)
        host, port = parts.hostname, parts.port
        if not host or "@" in parts.netloc or "?" in url or "#" in url:
            raise ValueError
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 60:
            raise ValueError
        context = ssl.create_default_context()
    except (ValueError, OSError):
        raise Denied("INVALID_WITNESS_CONFIGURATION") from None
    path = parts.path or "/"

    def post(body, deadline):
        connection = http.client.HTTPSConnection(host, port, timeout=timeout, context=context)
        try:
            connection.connect()
            if time.monotonic() >= deadline:
                return None  # The caller has already failed: do not publish behind its back.
            connection.request("POST", path, body, {
                "Authorization": "Bearer " + token, "Content-Type": "application/json",
                "Accept": "application/json", "Connection": "close"})
            response = connection.getresponse()
            if (response.status != 200 or response.headers.get_content_type() != "application/json"
                    or response.getheader("Content-Encoding", "identity") != "identity"):
                return None
            data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                return None
            return json.loads(data.decode("utf-8"), object_pairs_hook=_unique_object)
        finally:
            connection.close()

    def exchange(request):
        # Socket timeouts restart on every byte and never cover DNS, so wait on a thread instead.
        result = []
        deadline = time.monotonic() + timeout

        def run():
            try:
                result.append(post(_canonical(request), deadline))
            except Exception:
                pass  # No result is a denial. Details could contain the credential.
        worker = threading.Thread(target=run, name="grphx-witness", daemon=True)
        worker.start()
        worker.join(timeout)
        if not result:
            raise Denied("EXTERNAL_WITNESS_UNAVAILABLE")
        return result[0]

    return WitnessClient(scope, public_key_hex, exchange)


class WitnessLedger:
    """Append-only signed history for one scope in one private directory.

    Only an administrator calls bootstrap. Nothing here resets, repairs or
    re-creates state. A rollback of the whole directory is invisible to a
    restarted ledger; clients detect it because their own state is newer.
    """

    _schema = {
        "config": "CREATE TABLE config (scope TEXT NOT NULL, token_digest TEXT NOT NULL, public_key TEXT NOT NULL)",
        "history": "CREATE TABLE history (position INTEGER PRIMARY KEY, op TEXT NOT NULL, nonce TEXT NOT NULL UNIQUE, "
                   "identity TEXT NOT NULL, seq INTEGER NOT NULL, token TEXT NOT NULL, digest TEXT NOT NULL, "
                   "previous TEXT NOT NULL, head TEXT NOT NULL, signature TEXT NOT NULL)",
    }

    def __init__(self, root, scope):
        if not _scope(scope):
            raise Denied("INVALID_WITNESS_CONFIGURATION")
        self._attach(root)
        self._files = None
        self._seen = None
        with self._sanitized():
            self._files = self._check_files()
            self.public_key_hex = self._public_key()
            with closing(self._connect()) as db:
                db.execute("BEGIN IMMEDIATE")
                self._config = tuple(db.execute("SELECT * FROM config").fetchone() or ())
                if len(self._config) != 3 or self._config[::2] != (scope, self.public_key_hex):
                    raise Denied("INVALID_WITNESS_LEDGER")
                if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise Denied("INVALID_WITNESS_LEDGER")
                self._verify(db)

    def _attach(self, root):
        self._root = Path(root)
        if not self._root.is_absolute() or ".." in self._root.parts:
            raise Denied("UNSAFE_WITNESS_STORAGE")
        self._database = self._root / "witness.db"
        self._key = self._root / "witness.key"
        self._lock = threading.Lock()

    @classmethod
    def bootstrap(cls, root, scope, token_digest, stamp, digest):
        """Create a new root holding a new key and exactly this first state. Local administrators only."""
        if not _scope(scope) or not _hex(token_digest) or not _state(stamp, digest):
            raise Denied("INVALID_WITNESS_CONFIGURATION")
        ledger = cls.__new__(cls)
        ledger._attach(root)
        with cls._sanitized():
            parent = ledger._root.parent
            if parent.resolve(strict=True) != parent:
                raise Denied("UNSAFE_WITNESS_STORAGE")
            try:
                os.mkdir(ledger._root, 0o700)
            except FileExistsError:
                raise Denied("WITNESS_ALREADY_EXISTS") from None
            os.chmod(ledger._root, 0o700)
            cls._create(ledger._key, cls._openssl("genpkey", "-algorithm", "ED25519"))
            cls._create(ledger._database, b"")
            ledger._config = scope, token_digest, ledger._public_key()
            with closing(ledger._connect()) as db:
                db.execute("BEGIN IMMEDIATE")
                for statement in cls._schema.values():
                    db.execute(statement)
                db.execute("INSERT INTO config VALUES (?,?,?)", ledger._config)
                ledger._insert(db, 0, "bootstrap", secrets.token_hex(32), stamp, digest, "0" * 64)
                db.execute("COMMIT")
            cls._sync(ledger._root)
            cls._sync(parent)
        return cls(root, scope)

    def handle(self, request, bearer):
        """Authenticate, then answer one request with a signed proof of the current state."""
        presented = hashlib.sha256(bearer.encode("ascii")).hexdigest() if _token(bearer) else ""
        if not hmac.compare_digest(presented, self._config[1]):
            raise Denied("WITNESS_UNAUTHORIZED")
        before, after = self._parse(request)
        with self._sanitized(), self._lock:
            if self._check_files() != self._files:
                raise Denied("UNSAFE_WITNESS_STORAGE")
            with closing(self._connect()) as db:
                db.execute("BEGIN IMMEDIATE")
                if self._check_files() != self._files:
                    raise Denied("UNSAFE_WITNESS_STORAGE")
                position, head, current = self._verify(db)
                if current != before or after and not _consecutive(before[0], after[0]):
                    raise Denied("WITNESS_STALE_OR_FORKED")
                if after:
                    position += 1
                    head = self._insert(db, position, "publish", request["nonce"], *after, head)
                stamp, digest = after or before
                response = {name: request[name] for name in ("protocol", "op", "scope", "nonce")}
                response.update(request=hashlib.sha256(_canonical(request)).hexdigest(),
                                stamp=list(stamp), digest=digest, head=head)
                # Sign first, so that a signer failure leaves nothing committed.
                response["signature"] = self._sign("response", response)
                db.execute("COMMIT" if after else "ROLLBACK")
            if after:
                # FULL does not sync the directory after the rollback journal is unlinked.
                self._sync(self._root)
                self._seen = position, head
            return response

    def _parse(self, request):
        """Return the claimed current state and, for a publication, the next one."""
        if type(request) is not dict:
            raise Denied("INVALID_WITNESS_REQUEST")
        op = request.get("op")
        fields = {"require": _REQUIRE, "publish": _PUBLISH}.get(op) if type(op) is str else None
        if request.keys() != fields or request["protocol"] != PROTOCOL or not _hex(request["nonce"]):
            raise Denied("INVALID_WITNESS_REQUEST")
        if request["scope"] != self._config[0]:
            raise Denied("WITNESS_SCOPE_MISMATCH")
        states = []
        for prefix in ("old_", "new_") if op == "publish" else ("",):
            stamp, digest = request[prefix + "stamp"], request[prefix + "digest"]
            if type(stamp) is not list or not _state(tuple(stamp), digest):
                raise Denied("INVALID_WITNESS_REQUEST")
            states.append((tuple(stamp), digest))
        return states[0], states[1] if op == "publish" else None

    @staticmethod
    @contextmanager
    def _sanitized():
        try:
            yield
        except Denied:
            raise
        except (sqlite3.Error, OSError, ValueError, TypeError, RuntimeError):
            raise Denied("WITNESS_UNAVAILABLE") from None

    @staticmethod
    def _create(path, content):
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "wb") as stream:
            os.fchmod(fd, 0o600)
            stream.write(content)
            stream.flush()
            os.fsync(fd)

    @staticmethod
    def _sync(directory):
        fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _check_files(self):
        """Return the inodes of the root, database and key once all are private."""
        def private(path, kind, mode):
            info = path.lstat()
            if (not kind(info.st_mode) or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != mode
                    or kind is stat.S_ISREG and info.st_nlink != 1):
                raise Denied("UNSAFE_WITNESS_STORAGE")
            return info.st_dev, info.st_ino
        try:
            if self._root.resolve(strict=True) != self._root:
                raise Denied("UNSAFE_WITNESS_STORAGE")
            found = (private(self._root, stat.S_ISDIR, 0o700), private(self._database, stat.S_ISREG, 0o600),
                     private(self._key, stat.S_ISREG, 0o600))
        except (OSError, RuntimeError):
            raise Denied("UNSAFE_WITNESS_STORAGE") from None
        for suffix in ("-wal", "-shm"):
            if os.path.lexists(f"{self._database}{suffix}"):
                raise Denied("UNSAFE_WITNESS_STORAGE")
        try:
            # Another writer's live journal, or an interrupted one SQLite must roll back.
            private(Path(f"{self._database}-journal"), stat.S_ISREG, 0o600)
        except FileNotFoundError:
            pass
        return found

    def _connect(self):
        db = sqlite3.connect(self._database.as_uri() + "?mode=rw", uri=True, timeout=3, isolation_level=None)
        try:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("PRAGMA fullfsync=ON")
            if (db.execute("PRAGMA journal_mode").fetchone() != ("delete",)
                    or db.execute("PRAGMA synchronous").fetchone() != (2,)):
                raise Denied("UNSAFE_WITNESS_STORAGE")
        except BaseException:
            db.close()
            raise
        return db

    @staticmethod
    def _head(config, fields):
        return hashlib.sha256(_signed_bytes("history", [*config, *fields])).hexdigest()

    def _insert(self, db, position, op, nonce, stamp, digest, previous):
        fields = position, op, nonce, *stamp, digest, previous
        head = self._head(self._config, fields)
        db.execute("INSERT INTO history VALUES (?,?,?,?,?,?,?,?,?,?)", (*fields, head, self._sign("head", head)))
        return head

    def _verify(self, db):
        """Check the chain from the last state this instance saw to a signed tail."""
        schema = {tuple(row) for row in db.execute("SELECT type,name,sql FROM sqlite_schema")}
        if (schema != {("index", "sqlite_autoindex_history_1", None),
                       *(("table", name, sql) for name, sql in self._schema.items())}
                or db.execute("SELECT * FROM config").fetchall() != [self._config]):
            raise Denied("INVALID_WITNESS_LEDGER")
        start = self._seen[0] if self._seen else 0
        prior = row = None
        for index, row in enumerate(db.execute(
                "SELECT * FROM history WHERE position>=? ORDER BY position", (start,)), start):
            stamp, digest = tuple(row[3:6]), row[6]
            if (row[0] != index or not _state(stamp, digest)
                    or row[1] != ("publish" if index else "bootstrap")
                    or not index and row[7] != "0" * 64
                    or prior and (row[7] != prior[8] or not _consecutive(prior[3:6], stamp))
                    or row[8] != self._head(self._config, row[:8])
                    or not prior and self._seen and row[8] != self._seen[1]):
                raise Denied("INVALID_WITNESS_LEDGER")
            prior = row
        # Ed25519 is deterministic, so signing again verifies the stored signature.
        if row is None or not hmac.compare_digest(self._sign("head", row[8]).encode(), str(row[9]).encode()):
            raise Denied("INVALID_WITNESS_LEDGER")
        self._seen = row[0], row[8]
        return row[0], row[8], (stamp, digest)

    @staticmethod
    def _openssl(*arguments):
        executable = shutil.which("openssl")
        if not executable:
            raise Denied("WITNESS_SIGNER_UNAVAILABLE")
        try:
            done = subprocess.run([os.path.abspath(executable), *arguments], stdin=subprocess.DEVNULL,
                                  capture_output=True, timeout=3, check=False,
                                  env={"PATH": os.defpath, "LC_ALL": "C", "OPENSSL_CONF": os.devnull})
        except (OSError, subprocess.SubprocessError):
            raise Denied("WITNESS_SIGNER_UNAVAILABLE") from None
        if done.returncode:
            raise Denied("WITNESS_SIGNER_UNAVAILABLE")
        return done.stdout

    def _public_key(self):
        der = self._openssl("pkey", "-in", str(self._key), "-pubout", "-outform", "DER")
        if len(der) != len(_SPKI) + 32 or not der.startswith(_SPKI):
            raise Denied("WITNESS_SIGNER_UNAVAILABLE")
        return der[len(_SPKI):].hex()

    def _sign(self, purpose, value):
        # One-shot Ed25519 needs a regular input file. mkstemp makes it new and 0600.
        with tempfile.NamedTemporaryFile(prefix=".sign-", dir=self._root) as message:
            message.write(_signed_bytes(purpose, value))
            message.flush()
            signature = self._openssl("pkeyutl", "-sign", "-rawin", "-inkey", str(self._key), "-in", message.name)
        if len(signature) != 64:
            raise Denied("WITNESS_SIGNER_UNAVAILABLE")
        return signature.hex()
