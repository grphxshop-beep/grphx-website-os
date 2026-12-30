"""Synthetic, non-customer, read-only HTTP storage qualification probe."""
import hashlib
import json
import os
import secrets
from grphx_external_witness import WitnessLedger
import sqlite3
import threading
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

MOUNT = Path("/var/data")
FIXTURE = "synthetic-only-storage-qualification-v1"
FIXTURE_HASH = hashlib.sha256(FIXTURE.encode()).hexdigest()
WITNESS_ROOT = MOUNT / "external-witness-qualification"
WITNESS_SCOPE = "studio-fixture"


def actual_mount(path):
    try:
        with open("/proc/self/mountinfo", encoding="utf-8") as handle:
            mounted = any(line.split()[4] == str(path) for line in handle if len(line.split()) > 5)
        return mounted and path.is_dir() and path.stat().st_dev != path.parent.stat().st_dev
    except OSError:
        return False


def boot(path):
    with closing(sqlite3.connect(path / "qualification.sqlite3")) as db, db:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("CREATE TABLE IF NOT EXISTS proof (id INTEGER PRIMARY KEY CHECK(id=1), marker TEXT NOT NULL, fixture_hash TEXT NOT NULL, boots INTEGER NOT NULL)")
        db.execute("INSERT OR IGNORE INTO proof VALUES (1, ?, ?, 0)", (secrets.token_hex(16), FIXTURE_HASH))
        db.execute("UPDATE proof SET boots=boots+1 WHERE id=1")
        marker, fixture_hash, boots = db.execute("SELECT marker, fixture_hash, boots FROM proof WHERE id=1").fetchone()
        if fixture_hash != FIXTURE_HASH or db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RuntimeError("synthetic ledger integrity failure")
    return {"fixture_sha256": fixture_hash, "marker": marker, "boots": boots, "integrity": "ok"}


def main():
    if not actual_mount(MOUNT):
        raise SystemExit("FATAL: expected separate persistent mount missing; no fallback")
    proof = boot(MOUNT)
    proof.update({"boot_id": secrets.token_hex(16), "halt": True, "customer_data": False, "provider_sends": 0, "mount": "verified"})
    witness_lock = threading.Lock()
    ledger = None
    def get_ledger():
        nonlocal ledger
        with witness_lock:
            if ledger is None:
                ledger = WitnessLedger(WITNESS_ROOT, WITNESS_SCOPE, minimum_credential_generation=1, minimum_credential_pin=(1, "abafa1ae61a0e2d62f91cf27378726359d1138fb25b9bfd1d884e3db85e11ddb"))
            return ledger
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/health":
                payload = {"ok": True, "halt": True, "mount": "verified"}
            elif self.path == "/proof":
                payload = proof
            else:
                self.send_error(404)
                return
            body = json.dumps(payload, separators=(",", ":")).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def do_POST(self):
            if self.path != "/v1/witness":
                self.send_error(404)
                return
            self.connection.settimeout(5)
            try:
                if (len(self.headers.get_all("Content-Length", [])) != 1
                        or len(self.headers.get_all("Authorization", [])) != 1
                        or self.headers.get("Transfer-Encoding") is not None
                        or self.headers.get("Content-Type") != "application/json"):
                    raise ValueError
                size = int(self.headers["Content-Length"])
                authorization = self.headers["Authorization"]
                if not 0 < size <= 4096 or not authorization.startswith("Bearer ") or len(authorization) > 256:
                    raise ValueError
                def unique(pairs):
                    output = {}
                    for key, value in pairs:
                        if key in output:
                            raise ValueError
                        output[key] = value
                    return output
                request = json.loads(self.rfile.read(size), object_pairs_hook=unique)
                result = get_ledger().handle(request, authorization[7:])
                body = json.dumps(result, separators=(",", ":"), allow_nan=False).encode()
                if len(body) > 4096:
                    raise ValueError
            except Exception:
                self.close_connection = True
                self.send_error(403)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        def log_message(self, *_):
            pass
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "10000"))), Handler).serve_forever()


if __name__ == "__main__":
    main()
