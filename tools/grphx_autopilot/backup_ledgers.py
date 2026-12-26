#!/usr/bin/env python3
"""
GRPHX Automated Daily Database & Accounting Ledger Backup Shield.
- Uses SQLite online backup API (safe even while live agents are writing)
- Bundles all 7 SQLite ledgers + Beancount books + Social Calendar + Command Center state into a timestamped ZIP
- Stores locally in scratch/backups/ AND mirrors to /Volumes/GRPHX_AI/GRPHX_Backups/ if external SSD is mounted
- Keeps 30 days rolling retention automatically
"""

import datetime
import glob
import os
import shutil
import sqlite3
import tempfile
import zipfile

ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"
LOCAL_BACKUP_DIR = os.path.join(ROOT, "scratch", "backups")
SSD_BACKUP_DIR = "/Volumes/GRPHX_AI/GRPHX_Backups"
RETENTION_DAYS = 30

SQLITE_TARGETS = [
    "scratch/finance_reports/finance_pnl.db",
    "scratch/order_concierge/order_lifecycle_ledger.db",
    "scratch/cart_recovery/recovery_ledger.db",
    "scratch/ndr_shield/ndr_shield_ledger.db",
    "scratch/creator_seeding/seeding_ledger.db",
    "scratch/inventory_reports/inventory_history.db",
    "scratch/wa_concierge/inbox_ledger.db",
    "grphx_loyalty_ledger.db",
]

FILE_TARGETS = [
    "scratch/finance_reports/grphx_books.beancount",
    "scratch/finance_reports/FINANCE_PNL_REPORT.md",
    "scratch/social_reports/weekly_calendar_current.json",
    "scratch/command_center_state.json",
]


def prune_old_zips(directory):
    if not os.path.isdir(directory):
        return
    zips = sorted(glob.glob(os.path.join(directory, "grphx_backup_*.zip")))
    if len(zips) > RETENTION_DAYS:
        for old in zips[:-RETENTION_DAYS]:
            try:
                os.remove(old)
            except Exception:
                pass


def run_backup():
    os.makedirs(LOCAL_BACKUP_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
    zip_name = f"grphx_backup_{ts}.zip"
    local_zip = os.path.join(LOCAL_BACKUP_DIR, zip_name)

    backed_up = []
    with tempfile.TemporaryDirectory() as tmpdir:
        with zipfile.ZipFile(local_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel in SQLITE_TARGETS:
                src = os.path.join(ROOT, rel)
                if not os.path.exists(src):
                    continue
                tmp_db = os.path.join(tmpdir, os.path.basename(rel))
                src_conn = sqlite3.connect(src)
                dst_conn = sqlite3.connect(tmp_db)
                src_conn.backup(dst_conn)
                dst_conn.close()
                src_conn.close()
                zf.write(tmp_db, arcname=rel)
                backed_up.append(rel)

            for rel in FILE_TARGETS:
                src = os.path.join(ROOT, rel)
                if os.path.exists(src):
                    zf.write(src, arcname=rel)
                    backed_up.append(rel)

    prune_old_zips(LOCAL_BACKUP_DIR)
    size_kb = round(os.path.getsize(local_zip) / 1024.0, 1)

    mirrored = False
    if os.path.isdir("/Volumes/GRPHX_AI"):
        try:
            os.makedirs(SSD_BACKUP_DIR, exist_ok=True)
            shutil.copy2(local_zip, os.path.join(SSD_BACKUP_DIR, zip_name))
            prune_old_zips(SSD_BACKUP_DIR)
            mirrored = True
        except Exception:
            pass

    print(
        f"BACKUP_OK | File={zip_name} ({size_kb} KB) | Items={len(backed_up)} | "
        f"Local={LOCAL_BACKUP_DIR} | SSD_Mirror={'YES' if mirrored else 'UNMOUNTED'}"
    )
    return local_zip


if __name__ == "__main__":
    run_backup()
