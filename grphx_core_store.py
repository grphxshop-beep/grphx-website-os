"""Operations Core SQLite authority with an independently retained commit fence."""
from contextlib import closing, contextmanager
import fcntl
from hashlib import sha256
from pathlib import Path
import hmac
import json
import math
import os
import stat
import re
import sqlite3
from uuid import uuid4


class Denied(PermissionError):
    """A fail-closed Core reason without customer or credential material."""


class Store:
    def __init__(self, database, witness, *, external_fence=None):
        self.database = Path(database).resolve()
        self.witness = Path(witness).resolve()
        self.external_fence = external_fence
        if self.database == self.witness:
            raise ValueError("INDEPENDENT_WITNESS_REQUIRED")

    @staticmethod
    def connect(path, mode="rw"):
        db = sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True, timeout=10)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA synchronous=FULL")
        return db

    def initialize(self, schema, bootstrap):
        """Create local images. An external fence must be provisioned separately."""
        if self.database.exists() or self.witness.exists():
            raise ValueError("REFUSE_AUTHORITY_REINITIALIZATION")
        stamp = (uuid4().hex, 0, uuid4().hex)
        for path in (self.database, self.witness):
            with path.open("xb"):
                pass
            path.chmod(0o600)
        with closing(self.connect(self.database)) as primary, closing(self.connect(self.witness)) as witness:
            for db in (primary, witness):
                db.execute("PRAGMA journal_mode=WAL")
                db.execute("CREATE TABLE stamp (identity TEXT NOT NULL, seq INTEGER NOT NULL, token TEXT NOT NULL)")
                db.execute("INSERT INTO stamp VALUES (?,?,?)", stamp)
                db.commit()
            primary.executescript(schema)
            with primary:
                bootstrap(primary)

    @staticmethod
    def stamp(db):
        rows = db.execute("SELECT identity,seq,token FROM stamp").fetchall()
        if len(rows) != 1:
            raise Denied("AUTHORITY_UNVERIFIED")
        return tuple(rows[0])

    @staticmethod
    def _digest_row(row):
        # Tag reals and blobs so their encodings cannot collide with integers or text.
        values = []
        for value in row:
            if value is None or type(value) in (int, str):
                values.append(value)
            elif type(value) is float and math.isfinite(value):
                values.append(["real", value.hex()])
            elif type(value) is bytes:
                values.append(["blob", value.hex()])
            else:
                raise Denied("UNSUPPORTED_AUTHORITY_VALUE")
        return json.dumps(values, ensure_ascii=True, separators=(",", ":")).encode("ascii")

    @staticmethod
    def logical_digest(db):
        """Hash the main catalog and typed row multisets from one SQLite snapshot."""
        if db.text_factory is not str:
            raise Denied("UNSUPPORTED_AUTHORITY_VALUE")
        digest = sha256(b"grphx-authority-logical-v1\n")
        try:
            owns_snapshot = not db.in_transaction
            if owns_snapshot:
                db.execute("BEGIN")
            try:
                with closing(db.cursor()) as cursor:
                    cursor.row_factory = None
                    # Catalog definitions survive changes to physical root pages.
                    catalog = cursor.execute("SELECT type,name,tbl_name,sql FROM main.sqlite_schema").fetchall()
                    for row in sorted(map(Store._digest_row, catalog)):
                        digest.update(b"schema " + row + b"\n")
                    # Virtual tables can depend on module state outside the catalog.
                    if any(row[2] in ("virtual", "shadow") for row in cursor.execute("PRAGMA main.table_list")):
                        raise Denied("UNSUPPORTED_AUTHORITY_SCHEMA")
                    for name in sorted(row[1] for row in catalog if row[0] == "table"):
                        digest.update(b"table " + Store._digest_row((name,)) + b"\n")
                        quoted = '"' + name.replace('"', '""') + '"'
                        rows = cursor.execute(f"SELECT * FROM main.{quoted} NOT INDEXED")
                        for row in sorted(map(Store._digest_row, rows)):
                            digest.update(b"row " + row + b"\n")
            finally:
                if owns_snapshot:
                    db.execute("ROLLBACK")
        except (sqlite3.Error, UnicodeError):
            raise Denied("AUTHORITY_DIGEST_UNAVAILABLE") from None
        return digest.hexdigest()

    @staticmethod
    def _snapshot_state(path):
        # immutable SQLite ignores journals. Require standalone, offline images.
        for suffix in ("-wal", "-journal"):
            try:
                if Path(str(path) + suffix).stat().st_size:
                    raise Denied("PENDING_JOURNAL")
            except FileNotFoundError:
                pass
        if not path.is_file():
            raise Denied("MISSING_SNAPSHOT")
        info = path.stat()
        return info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns

    @staticmethod
    def _valid_recovery_stamp(stamp):
        if type(stamp) is not tuple or len(stamp) != 3:
            return False
        identity, seq, token = stamp
        return (type(seq) is int and 0 <= seq < 2**63
                and all(type(value) is str and re.fullmatch("[0-9a-f]{32}", value)
                        for value in (identity, token)))

    def assess_recovery(self, tenant, account, *, expected_stamp=None):
        """Inspect offline images only. A match never authorizes release."""
        if not all(isinstance(value, str) and value.strip() for value in (tenant, account)):
            return "BLOCKED"
        if not self._valid_recovery_stamp(expected_stamp):
            return "BLOCKED"
        paths = self.database, self.witness
        try:
            before = tuple(map(self._snapshot_state, paths))
            if before[0][:2] == before[1][:2]:
                return "BLOCKED"
            with closing(self.connect(self.database, "ro&immutable=1")) as db, closing(
                self.connect(self.witness, "ro&immutable=1")
            ) as witness:
                for image in (db, witness):
                    image.execute("PRAGMA trusted_schema=OFF")
                    image.execute("PRAGMA query_only=ON")
                    if ([tuple(row) for row in image.execute("PRAGMA integrity_check")] != [("ok",)]
                            or image.execute("PRAGMA foreign_key_check").fetchone()):
                        return "BLOCKED"
                    stamp = self.stamp(image)
                    if not self._valid_recovery_stamp(stamp) or stamp != expected_stamp:
                        return "BLOCKED"
                if db.execute("SELECT 1 FROM tenant_halt WHERE halted IS NOT 1 LIMIT 1").fetchone():
                    return "BLOCKED"
                scope = db.execute("""
                    SELECT a.tenant, a.id, h.halted FROM account a
                    JOIN tenant_halt h ON h.tenant=a.tenant
                    WHERE a.tenant=? AND a.id=?
                """, (tenant, account))
                if [tuple(row) for row in scope] != [(tenant, account, 1)]:
                    return "BLOCKED"
                # Do not let a clean account hide uncertainty elsewhere in the image.
                if db.execute("""
                    SELECT 1 FROM outbox WHERE state IS NULL OR
                    state NOT IN ('pending','cancelled','delivered','failed')
                    OR (state='pending' AND attempt IS NOT NULL) LIMIT 1
                """).fetchone():
                    return "BLOCKED"
            if tuple(map(self._snapshot_state, paths)) == before:
                return "MATCHED_HALTED"
        except (Denied, OSError, sqlite3.Error):
            pass
        return "BLOCKED"

    def _independent_images(self):
        try:
            if os.path.samestat(self.database.stat(), self.witness.stat()):
                raise Denied("INDEPENDENT_WITNESS_REQUIRED")
        except Denied:
            raise
        except OSError as exc:
            raise Denied("AUTHORITY_STORAGE_UNAVAILABLE") from exc

    @staticmethod
    def _external_call(fence, method, rejection, *args):
        try:
            result = getattr(fence, method)(*args)
        except Exception:
            raise Denied("EXTERNAL_FENCE_UNAVAILABLE") from None
        if result is not True:
            raise Denied(rejection)

    def _check(self, db, witness):
        self._independent_images()
        observed = self.stamp(db)
        if not self._valid_recovery_stamp(observed):
            raise Denied("AUTHORITY_UNVERIFIED")
        if self.stamp(witness) != observed:
            raise Denied("AUTHORITY_WITNESS_MISMATCH")
        fence = self.external_fence
        digest = None
        if fence is not None:
            digest = self.logical_digest(db)
            self._external_call(fence, "require", "EXTERNAL_FENCE_MISMATCH", observed, digest)
        return observed, digest, fence

    @contextmanager
    def read(self):
        try:
            self._independent_images()
            with closing(self.connect(self.database, "ro")) as db, closing(
                self.connect(self.witness, "ro")
            ) as witness, db:
                db.execute("BEGIN")
                self._check(db, witness)
                yield db
        except sqlite3.Error as exc:
            raise Denied("AUTHORITY_STORAGE_UNAVAILABLE") from exc

    @contextmanager
    def transaction(self, *, fault=None):
        published = False
        try:
            self._independent_images()
            with closing(self.connect(self.database)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                with closing(self.connect(self.witness)) as witness, witness:
                    witness.execute("BEGIN IMMEDIATE")
                    old_stamp, old_digest, fence = self._check(db, witness)
                    if fence is None:
                        before = db.total_changes, db.execute("PRAGMA main.schema_version").fetchone()[0]
                        yield db
                        if before == (db.total_changes, db.execute("PRAGMA main.schema_version").fetchone()[0]):
                            return
                    else:
                        # Only the store may end this transaction, including implicit commits.
                        db.set_authorizer(self._authorize_transaction_body)
                        try:
                            yield db
                        finally:
                            db.set_authorizer(None)
                        if not db.in_transaction or self.stamp(db) != old_stamp:
                            raise Denied("AUTHORITY_UNVERIFIED")
                        if self.logical_digest(db) == old_digest:
                            return
                    identity, seq, _ = old_stamp
                    new_stamp = (identity, seq + 1, uuid4().hex)
                    if not self._valid_recovery_stamp(new_stamp):
                        raise Denied("AUTHORITY_UNVERIFIED")
                    db.execute("UPDATE stamp SET seq=?,token=? WHERE identity=?", (*new_stamp[1:], identity))
                    if fence is not None:
                        if self.stamp(db) != new_stamp:
                            raise Denied("AUTHORITY_UNVERIFIED")
                        self._external_call(fence, "publish", "EXTERNAL_FENCE_CAS_REJECTED",
                                            old_stamp, old_digest, new_stamp, self.logical_digest(db))
                        published = True
                    if fault == "before_witness":
                        raise Denied("SIMULATED_INTERRUPT")
                    witness.execute("UPDATE stamp SET seq=?,token=? WHERE identity=?", (*new_stamp[1:], identity))
                    if published and self.stamp(witness) != new_stamp:
                        raise Denied("AUTHORITY_COMMIT_UNCERTAIN")
                if fault == "after_witness":
                    raise Denied("AUTHORITY_COMMIT_UNCERTAIN")
        except sqlite3.Error as exc:
            if published:
                raise Denied("AUTHORITY_COMMIT_UNCERTAIN") from exc
            raise Denied("AUTHORITY_STORAGE_UNAVAILABLE") from exc

    @staticmethod
    def _authorize_transaction_body(action, _name, _value, database, _source):
        if action in (sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH) or database == "temp":
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK


class AppendOnlyWitness:
    """Passive staging checkpoints for one tenant, account and source identity.

    Keep the key and latest returned head independently of the file. Publish
    heads with external CAS before relying on them. Never infer a lost pin
    from local rows. The private directory must stay under trusted control.
    """

    _schema = ("CREATE TABLE checkpoint (position INTEGER PRIMARY KEY, "
               "journal TEXT NOT NULL, tenant TEXT NOT NULL, account TEXT NOT NULL, "
               "identity TEXT NOT NULL, seq INTEGER NOT NULL, token TEXT NOT NULL, "
               "digest TEXT NOT NULL, previous TEXT NOT NULL, head TEXT NOT NULL)")

    def __init__(self, path, *, key, tenant, account):
        self.path = Path(path)
        if (not self.path.is_absolute() or ".." in self.path.parts
                or type(key) is not bytes or len(key) < 32
                or not all(type(s) is str and s.strip() and "\x00" not in s
                           for s in (tenant, account))):
            raise Denied("INVALID_WITNESS_CONFIGURATION")
        self._key = key
        self._scope = (tenant, account)

    @staticmethod
    def _hex(value, length=64):
        return (type(value) is str and len(value) == length
                and re.fullmatch("[0-9a-f]+", value))

    def _check_path(self, *, creating=False):
        parent = self.path.parent
        directory = parent.lstat()
        if (parent.resolve(strict=True) != parent or not stat.S_ISDIR(directory.st_mode)
                or directory.st_uid != os.geteuid() or stat.S_IMODE(directory.st_mode) != 0o700):
            raise Denied("UNSAFE_WITNESS_DIRECTORY")
        for suffix in ("-wal", "-shm", "-journal"):
            try:
                Path(str(self.path) + suffix).lstat()
            except FileNotFoundError:
                continue
            raise Denied("WITNESS_SIDECAR")
        if creating:
            os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600))
        info = self.path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o600):
            raise Denied("UNSAFE_WITNESS_FILE")
        return info.st_dev, info.st_ino

    @contextmanager
    def _open(self, *, write=False, creating=False):
        try:
            inode = self._check_path(creating=creating)
            with closing(Store.connect(self.path, "rw" if write else "ro")) as db, db:
                db.execute("PRAGMA trusted_schema=OFF")
                if (db.execute("PRAGMA journal_mode").fetchone()[0] != "delete"
                        or self._check_path() != inode):
                    raise Denied("UNSAFE_WITNESS_STORAGE")
                db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
                if creating:
                    db.execute(self._schema)
                yield db
            if self._check_path() != inode:
                raise Denied("WITNESS_REPLACED")
        except Denied:
            raise
        except (sqlite3.Error, OSError, ValueError, RuntimeError) as exc:
            raise Denied("WITNESS_UNAVAILABLE") from exc

    def _mac(self, fields):
        payload = json.dumps(["grphx-checkpoint-v1", *fields], separators=(",", ":"))
        return hmac.digest(self._key, payload.encode("ascii"), "sha256").hex()

    def _validate(self, stamp, source_digest, prior):
        if not Store._valid_recovery_stamp(stamp) or not self._hex(source_digest):
            raise Denied("INVALID_CHECKPOINT")
        if prior and (stamp[0] != prior[0] or stamp[1] <= prior[1]):
            raise Denied("SOURCE_FORK_OR_REPLAY")

    def _scan(self, db, expected_head):
        if not self._hex(expected_head):
            raise Denied("WITNESS_PIN_REQUIRED")
        if ([tuple(r) for r in db.execute("PRAGMA integrity_check")] != [("ok",)]
                or [tuple(r) for r in db.execute("SELECT type,name,sql FROM sqlite_schema")]
                != [("table", "checkpoint", self._schema)]):
            raise Denied("INVALID_WITNESS_DATABASE")
        prior = journal = None
        head = "0" * 64
        for index, row in enumerate(db.execute("SELECT * FROM checkpoint ORDER BY position")):
            stamp = tuple(row[4:7])
            self._validate(stamp, row[7], prior)
            if (row[0] != index or not self._hex(row[1], 32)
                    or (journal is not None and row[1] != journal)
                    or row[2:4] != self._scope or row[8] != head
                    or not self._hex(row[9]) or not hmac.compare_digest(self._mac(row[:9]), row[9])):
                raise Denied("INVALID_WITNESS_CHAIN")
            prior, journal, head = stamp, row[1], row[9]
        if prior is None or not hmac.compare_digest(head, expected_head):
            raise Denied("WITNESS_PIN_MISMATCH")
        return index, journal, prior, row[7]

    def _insert(self, db, fields):
        head = self._mac(fields)
        db.execute("INSERT INTO checkpoint VALUES (?,?,?,?,?,?,?,?,?,?)", (*fields, head))
        return head

    def bootstrap(self, stamp, source_digest):
        """Exclusively create a journal with its first authenticated checkpoint."""
        self._validate(stamp, source_digest, None)
        with self._open(write=True, creating=True) as db:
            return self._insert(db, (0, uuid4().hex, *self._scope, *stamp, source_digest, "0" * 64))

    def verify(self, *, expected_head):
        """Return (stamp, source_digest) only after verifying the pinned chain."""
        with self._open() as db:
            return self._scan(db, expected_head)[2:]

    def append(self, stamp, source_digest, *, expected_head):
        """Compare and append atomically within this file. Reject all replays."""
        with self._open(write=True) as db:
            index, journal, prior, _ = self._scan(db, expected_head)
            self._validate(stamp, source_digest, prior)
            return self._insert(db, (index + 1, journal, *self._scope, *stamp,
                                     source_digest, expected_head))


@contextmanager
def _private_file(directory, name, *, create=False):
    flags = os.O_RDWR | os.O_CREAT | os.O_EXCL if create else os.O_RDONLY
    fd = os.open(name, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=directory)
    try:
        def check():
            info = os.fstat(fd)
            named = os.stat(name, dir_fd=directory, follow_symlinks=False)
            if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                    or info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o600
                    or not os.path.samestat(info, named)):
                raise Denied("UNSAFE_PIN_FILE")
        check()
        yield fd, check
        check()
    finally:
        os.close(fd)


class _PinLock:
    """Use a dedicated, independently retained directory with trusted ancestors."""

    def __init__(self, lock_path, witness):
        self.lock_path = Path(lock_path)
        self.witness = witness
        if (not self.lock_path.is_absolute() or ".." in self.lock_path.parts
                or not self.lock_path.name or self.lock_path.parent == witness.path.parent):
            raise Denied("INVALID_PIN_DIRECTORY")

    @contextmanager
    def _locked(self, *, bootstrap=False):
        parent = self.lock_path.parent
        try:
            directory = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                def check_directory():
                    info = os.fstat(directory)
                    if (info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700
                            or parent.resolve(strict=True) != parent
                            or not os.path.samestat(info, parent.lstat())
                            or os.path.samestat(info, self.witness.path.parent.stat())):
                        raise Denied("UNSAFE_PIN_DIRECTORY")
                check_directory()
                with _private_file(directory, self.lock_path.name, create=bootstrap) as (fd, check):
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    check()
                    if bootstrap:
                        os.fsync(fd)
                        os.fsync(directory)
                    yield directory
                    check_directory()
            finally:
                os.close(directory)
        except Denied:
            raise
        except Exception as exc:
            raise Denied("PIN_UNAVAILABLE") from exc

    def _advance(self, old, new, read, write):
        current = read()
        if not all(AppendOnlyWitness._hex(h) for h in (old, new, current)):
            raise Denied("WITNESS_PIN_REQUIRED")
        if not hmac.compare_digest(current, old):
            return False
        with self.witness._open() as db:
            index, *_ = self.witness._scan(db, new)
            previous, = db.execute("SELECT previous FROM checkpoint WHERE position=?", (index,)).fetchone()
            if not index or previous != old:
                raise Denied("INVALID_PIN_ADVANCE")
            if write(new) is False:
                raise Denied("PIN_PUBLICATION_FAILED")
            observed = read()
            if not AppendOnlyWitness._hex(observed) or not hmac.compare_digest(observed, new):
                raise Denied("PIN_PUBLICATION_FAILED")
        return True


class LockedPinCAS(_PinLock):
    """All writers must share this lock. Callbacks must be scope-bound to
    authenticated storage with synchronous durable writes and fresh reads.
    """

    def __init__(self, lock_path, *, witness, read_pin, write_pin):
        super().__init__(lock_path, witness)
        if not callable(read_pin) or not callable(write_pin):
            raise Denied("INVALID_PIN_CALLBACK")
        self._read, self._write = read_pin, write_pin

    def bootstrap(self):
        """Provision the lock once for an already independently provisioned pin."""
        with self._locked(bootstrap=True):
            self.witness.verify(expected_head=self._read())

    def read(self):
        with self._locked():
            head = self._read()
            self.witness.verify(expected_head=head)
            return head

    def cas(self, old, new):
        with self._locked():
            return self._advance(old, new, self._read, self._write)


class DurableHeadPin(_PinLock):
    """File CAS. Keep the key and pin outside the witness rollback domain.
    Joint rollback of both files requires an independent external anchor.
    """

    def __init__(self, path, *, witness, key):
        self.path = Path(path)
        super().__init__(self.path.with_name(self.path.name + ".lock"), witness)
        if type(key) is not bytes or len(key) < 32:
            raise Denied("INVALID_PIN_KEY")
        self._key = key

    def _record(self, head):
        if not AppendOnlyWitness._hex(head):
            raise Denied("WITNESS_PIN_REQUIRED")
        payload = json.dumps(["grphx-pin-v1", *self.witness._scope, head]).encode("ascii")
        return head.encode("ascii") + hmac.digest(self._key, payload, "sha256")

    def _read(self, directory):
        with _private_file(directory, self.path.name) as (fd, _):
            data = os.read(fd, 97)
            head = data[:64].decode("ascii")
            if not hmac.compare_digest(data, self._record(head)):
                raise Denied("INVALID_PIN_MAC")
            return head

    def _write(self, directory, head, *, expected):
        name = self.path.name if expected is None else "." + uuid4().hex
        with _private_file(directory, name, create=True) as (fd, _):
            record = self._record(head)
            if os.write(fd, record) != len(record):
                raise Denied("SHORT_PIN_WRITE")
            os.fsync(fd)
        if expected is not None:
            if self._read(directory) != expected:
                raise Denied("PIN_CHANGED")
            os.replace(name, self.path.name, src_dir_fd=directory, dst_dir_fd=directory)
        os.fsync(directory)

    def bootstrap(self, head):
        """Only the explicitly trusted genesis head may initialize a fresh pair."""
        with self._locked(bootstrap=True) as directory, self.witness._open() as db:
            if self.witness._scan(db, head)[0] != 0:
                raise Denied("PIN_GENESIS_REQUIRED")
            self._write(directory, head, expected=None)
            if self._read(directory) != head:
                raise Denied("PIN_PUBLICATION_FAILED")

    def read(self):
        with self._locked() as directory:
            head = self._read(directory)
            self.witness.verify(expected_head=head)
            return head

    def cas(self, old, new):
        with self._locked() as directory:
            return self._advance(old, new, lambda: self._read(directory),
                                 lambda head: self._write(directory, head, expected=old))


class CheckpointFollower:
    """Follow an already provisioned witness. Callbacks are bound to its scope.

    read_source() authenticates a read-only snapshot and returns exactly
    tenant, account, stamp and source_digest in a dict. read_pin() returns
    the trusted current head. cas_pin(old, new) must atomically publish
    only against old and return True only on durable success.
    """

    def __init__(self, witness, *, read_source, read_pin, cas_pin):
        if not all(callable(fn) for fn in (read_source, read_pin, cas_pin)):
            raise Denied("INVALID_FOLLOWER_CONFIGURATION")
        self._witness = witness
        self._read_source = read_source
        self._read_pin = read_pin
        self._cas_pin = cas_pin

    def _current(self, expected):
        pin = self._read_pin()
        if not self._witness._hex(pin) or not hmac.compare_digest(pin, expected):
            raise Denied("WITNESS_PIN_MISMATCH")

    def poll(self):
        """Return True for a published advance, False for an exact repeat."""
        try:
            witness = self._witness
            head = self._read_pin()
            prior, digest = witness.verify(expected_head=head)
            snapshot = self._read_source()
            if (type(snapshot) is not dict
                    or snapshot.keys() != {"tenant", "account", "stamp", "source_digest"}
                    or any(type(snapshot[k]) is not str for k in ("tenant", "account"))
                    or (snapshot["tenant"], snapshot["account"]) != witness._scope):
                raise Denied("INVALID_SOURCE_SCOPE")
            stamp, source_digest = snapshot["stamp"], snapshot["source_digest"]
            witness._validate(stamp, source_digest, None)
            self._current(head)
            if (stamp, source_digest) == (prior, digest):
                witness.verify(expected_head=head)
                return False
            new = witness.append(stamp, source_digest, expected_head=head)
            # A failed publication intentionally leaves an unpinned suffix.
            if self._cas_pin(head, new) is not True:
                raise Denied("WITNESS_PIN_CAS_FAILED")
            self._current(new)
            witness.verify(expected_head=new)
            return True
        except Denied:
            raise
        except Exception as exc:
            raise Denied("CHECKPOINT_UNAVAILABLE") from exc

    def run(self, *, polls, interval, sleep):
        """Poll immediately, sleeping only between successful polls."""
        if (type(polls) is not int or polls <= 0 or not callable(sleep)
                or type(interval) not in (int, float) or not 0 < interval < float("inf")):
            raise Denied("INVALID_POLL_SCHEDULE")
        advances = 0
        for index in range(polls):
            if index:
                sleep(interval)
            advances += self.poll()
        return advances
