#!/usr/bin/env python3
"""
GRPHX™ P0.5 Complete Encrypted Backup, Manifest & Automated Restore Verification Shield
========================================================================================
Fixes EVERY P0.5 backup gap:
  1. Auto-discovers ALL SQLite databases across `scratch/` and workspace root (orders, inventory,
     inbox, outbox, approvals, consent/suppression, IG DM, drop launch, VIP drop, cart recovery,
     NDR shield, finance, creator seeding, trends, trust ledger — ZERO missed DBs!).
  2. Uses SQLite online `.backup()` API for atomic crash-consistent snapshots while live agents write.
  3. Embeds `manifest.json` with SHA-256 checksums, byte sizes, schema version, and per-DB row counts.
  4. Encrypts archive with AES-256-CBC (PBKDF2 200,000 iterations) via `openssl` whenever a passphrase
     is available (from `GRPHX_BACKUP_PASSPHRASE` env var or macOS Keychain service `grphx-backup-key`).
  5. Automatically executes an isolated **Restore & Integrity Verification Drill** (decrypt -> unzip ->
     verify every SHA-256 -> run `PRAGMA integrity_check` on EVERY restored DB) and records result to
     `scratch/backups/last_restore_verification.json`.

Usage:
  python3 tools/grphx_autopilot/backup_ledgers.py
  python3 tools/grphx_autopilot/backup_ledgers.py --verify-only <archive_path>
"""

import argparse
import datetime
import glob
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import zipfile
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
LOCAL_BACKUP_DIR = ROOT / "scratch" / "backups"
SSD_BACKUP_DIR = Path("/Volumes/GRPHX_AI/GRPHX_Backups")
RESTORE_STATUS_PATH = LOCAL_BACKUP_DIR / "last_restore_verification.json"
RETENTION_DAYS = 30
IST = ZoneInfo("Asia/Kolkata")
BACKUP_FORMAT_VERSION = "v4.0"

EXTRA_FILE_TARGETS = [
    "tools/grphx_trust/india_policy.json",
    "tools/grphx_trust/grphx_size_charts.json",
    "scratch/finance_reports/grphx_books.beancount",
    "scratch/finance_reports/FINANCE_PNL_REPORT.md",
    "scratch/social_reports/weekly_calendar_current.json",
    "scratch/command_center_state.json",
    "scratch/sovereign_ai/grphx_skill_memory.json",
    "scratch/meta_reports/shopify_catalog.json",
]


def _now_ist() -> str:
    return datetime.datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S IST")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _discover_all_sqlite_dbs() -> list[Path]:
    found = []
    seen = set()
    for base in (ROOT / "scratch", ROOT):
        if not base.exists():
            continue
        it = base.rglob("*.db") if base != ROOT else base.glob("*.db")
        for p in sorted(it):
            if not p.is_file():
                continue
            rel = str(p.relative_to(ROOT))
            if rel.startswith("scratch/backups/") or rel in seen:
                continue
            seen.add(rel)
            found.append(p)
    return found


def _inspect_sqlite_db(db_path: Path) -> dict:
    con = sqlite3.connect(str(db_path))
    try:
        ic = con.execute("PRAGMA integrity_check").fetchone()[0]
        tables = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall()]
        total_rows = 0
        for t in tables:
            try:
                total_rows += int(con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0])
            except Exception:
                pass
        return {"integrity_check": ic, "tables": sorted(tables), "total_rows": total_rows}
    finally:
        con.close()


def _resolve_passphrase(explicit: str = "") -> str:
    if explicit:
        return explicit
    env_pw = (os.environ.get("GRPHX_BACKUP_PASSPHRASE") or "").strip()
    if env_pw:
        return env_pw
    # Check macOS Keychain (authorized local credential store — no secret on disk)
    try:
        res = subprocess.run(
            ["security", "find-generic-password", "-s", "grphx-backup-key", "-w"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except Exception:
        pass
    return ""


def _encrypt_file(src_zip: Path, dst_enc: Path, passphrase: str) -> None:
    env = dict(os.environ)
    env["GRPHX_ENC_PW"] = passphrase
    subprocess.run(
        [
            "openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-iter", "200000", "-salt",
            "-in", str(src_zip), "-out", str(dst_enc), "-pass", "env:GRPHX_ENC_PW",
        ],
        check=True,
        capture_output=True,
        env=env,
    )


def _decrypt_file(src_enc: Path, dst_zip: Path, passphrase: str) -> None:
    env = dict(os.environ)
    env["GRPHX_ENC_PW"] = passphrase
    subprocess.run(
        [
            "openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "200000",
            "-in", str(src_enc), "-out", str(dst_zip), "-pass", "env:GRPHX_ENC_PW",
        ],
        check=True,
        capture_output=True,
        env=env,
    )


def verify_backup_archive(archive_path: Path, passphrase: str = "") -> dict:
    """Automated isolated Restore & Integrity Verification Drill."""
    archive_path = Path(archive_path)
    encrypted = archive_path.name.endswith(".enc")
    pw = _resolve_passphrase(passphrase) if encrypted else ""

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        zip_to_test = archive_path
        if encrypted:
            if not pw:
                return {"ok": False, "verdict": "BLOCKED", "error": "PASSPHRASE_REQUIRED_FOR_ENCRYPTED_ARCHIVE"}
            zip_to_test = tmp / "decrypted.zip"
            _decrypt_file(archive_path, zip_to_test, pw)

        unpack_dir = tmp / "restored"
        unpack_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zip_to_test, "r") as zf:
            zf.extractall(unpack_dir)

        manifest_p = unpack_dir / "manifest.json"
        if not manifest_p.exists():
            return {"ok": False, "verdict": "NEGATIVE", "error": "MANIFEST_MISSING"}

        manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
        sha_mismatches = []
        db_failures = []
        dbs_verified = 0
        files_verified = 0

        for item in manifest.get("files") or []:
            rel = item["arcname"]
            restored = unpack_dir / rel
            if not restored.exists():
                sha_mismatches.append(f"MISSING:{rel}")
                continue
            actual_sha = _sha256_file(restored)
            if actual_sha != item["sha256"]:
                sha_mismatches.append(f"SHA_MISMATCH:{rel}")
                continue
            files_verified += 1
            if rel.endswith(".db"):
                info = _inspect_sqlite_db(restored)
                if info["integrity_check"] != "ok":
                    db_failures.append(f"{rel}:{info['integrity_check']}")
                else:
                    dbs_verified += 1

        ok = (len(sha_mismatches) == 0) and (len(db_failures) == 0) and (dbs_verified > 0)
        result = {
            "verified_at_ist": _now_ist(),
            "archive": str(archive_path),
            "encrypted": encrypted,
            "ok": ok,
            "verdict": "VERIFIED" if ok else "NEGATIVE",
            "files_verified": files_verified,
            "dbs_verified": dbs_verified,
            "sha_mismatches": sha_mismatches,
            "db_integrity_failures": db_failures,
            "backup_created_at": manifest.get("created_at_ist"),
        }
        LOCAL_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
        RESTORE_STATUS_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result


def prune_old_archives(directory: Path) -> None:
    if not directory.is_dir():
        return
    archives = sorted(
        list(directory.glob("grphx_backup_*.zip")) + list(directory.glob("grphx_backup_*.zip.enc")),
        key=lambda p: p.stat().st_mtime,
    )
    if len(archives) > RETENTION_DAYS:
        for old in archives[:-RETENTION_DAYS]:
            try:
                old.unlink()
            except Exception:
                pass


def run_backup(passphrase: str = "", out_dir: Path | None = None, verify_restore: bool = True) -> dict:
    target_dir = Path(out_dir) if out_dir else LOCAL_BACKUP_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now(IST).strftime("%Y-%m-%d_%H%M%S")
    pw = _resolve_passphrase(passphrase)

    sqlite_dbs = _discover_all_sqlite_dbs()
    manifest_files = []

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        plain_zip = tmp / f"grphx_backup_{ts}.zip"
        with zipfile.ZipFile(plain_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for src in sqlite_dbs:
                rel = str(src.relative_to(ROOT))
                snap = tmp / f"snap_{len(manifest_files)}_{src.name}"
                src_conn = sqlite3.connect(str(src))
                dst_conn = sqlite3.connect(str(snap))
                src_conn.backup(dst_conn)
                dst_conn.close()
                src_conn.close()
                db_meta = _inspect_sqlite_db(snap)
                zf.write(snap, arcname=rel)
                manifest_files.append({
                    "arcname": rel,
                    "type": "sqlite",
                    "size_bytes": snap.stat().st_size,
                    "sha256": _sha256_file(snap),
                    **db_meta,
                })

            for rel in EXTRA_FILE_TARGETS:
                src = ROOT / rel
                if not src.exists():
                    continue
                zf.write(src, arcname=rel)
                manifest_files.append({
                    "arcname": rel,
                    "type": "file",
                    "size_bytes": src.stat().st_size,
                    "sha256": _sha256_file(src),
                })

            manifest = {
                "backup_format_version": BACKUP_FORMAT_VERSION,
                "created_at_ist": _now_ist(),
                "sqlite_db_count": len(sqlite_dbs),
                "total_files": len(manifest_files),
                "encrypted": bool(pw),
                "files": manifest_files,
            }
            zf.writestr("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False))

        if pw:
            final_path = target_dir / f"grphx_backup_{ts}.zip.enc"
            _encrypt_file(plain_zip, final_path, pw)
            encrypted = True
        else:
            final_path = target_dir / f"grphx_backup_{ts}.zip"
            shutil.copy2(plain_zip, final_path)
            encrypted = False

    prune_old_archives(target_dir)

    mirrored = False
    if out_dir is None and Path("/Volumes/GRPHX_AI").is_dir():
        try:
            SSD_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            shutil.copy2(final_path, SSD_BACKUP_DIR / final_path.name)
            prune_old_archives(SSD_BACKUP_DIR)
            mirrored = True
        except Exception:
            pass

    restore_check = verify_backup_archive(final_path, passphrase=pw) if verify_restore else None
    size_kb = round(final_path.stat().st_size / 1024.0, 1)
    summary = {
        "ok": True if (not restore_check or restore_check["ok"]) else False,
        "archive": str(final_path),
        "size_kb": size_kb,
        "encrypted": encrypted,
        "sqlite_dbs_backed_up": len(sqlite_dbs),
        "total_items": len(manifest_files),
        "ssd_mirrored": mirrored,
        "restore_verification": restore_check,
    }
    print(
        f"BACKUP_{'VERIFIED' if summary['ok'] else 'FAILED'} | File={final_path.name} ({size_kb} KB) | "
        f"Encrypted={'AES-256-PBKDF2' if encrypted else 'UNENCRYPTED_SET_KEYCHAIN'} | "
        f"SQLite_DBs={len(sqlite_dbs)} | Items={len(manifest_files)} | "
        f"Restore_Check={restore_check['verdict'] if restore_check else 'SKIPPED'} | "
        f"SSD={'YES' if mirrored else 'UNMOUNTED'}"
    )
    return summary


def main():
    ap = argparse.ArgumentParser(description="GRPHX™ P0.5 Encrypted Backup & Restore Verification")
    ap.add_argument("--verify-only", default="", help="Verify an existing .zip or .zip.enc archive")
    ap.add_argument("--passphrase", default="", help="Optional encryption/decryption passphrase")
    args = ap.parse_args()
    if args.verify_only:
        res = verify_backup_archive(Path(args.verify_only), passphrase=args.passphrase)
        print(json.dumps(res, indent=2))
    else:
        run_backup(passphrase=args.passphrase, verify_restore=True)


if __name__ == "__main__":
    main()
