#!/usr/bin/env python3
"""Nightly backup of the nutsweb SQLite database.

Uses SQLite's online backup API, so it is safe while the web app and the fetch
job are writing. The copy is verified with PRAGMA integrity_check before it is
gzipped, then older backups beyond BACKUP_KEEP are pruned.

    /srv/nutsweb/app/.venv/bin/python deploy/backup_db.py

Runs as the service user, which owns the database. Environment:
    DATABASE_PATH  defaults to the sqlite path in DATABASE_URL
    BACKUP_DIR     default /var/backups/nutsweb
    BACKUP_KEEP    default 14
"""

import gzip
import os
import sqlite3
import sys
import time
from pathlib import Path

BACKUP_DIR = Path(os.environ.get("BACKUP_DIR", "/var/backups/nutsweb"))
KEEP = int(os.environ.get("BACKUP_KEEP", "14"))
CHUNK = 1024 * 1024


def database_path() -> Path:
    if explicit := os.environ.get("DATABASE_PATH"):
        return Path(explicit)
    url = os.environ.get("DATABASE_URL", "")
    if url.startswith("sqlite:///"):
        return Path(url[len("sqlite:///") :])
    return Path("/var/lib/nutsweb/db.sqlite3")


def main() -> int:
    source = database_path()
    if not source.is_file():
        print(f"error: {source} does not exist", file=sys.stderr)
        return 1

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    plain = BACKUP_DIR / f"db-{time.strftime('%Y%m%d-%H%M%S')}.sqlite3"
    packed = plain.with_suffix(".sqlite3.gz")

    src = sqlite3.connect(source)
    dst = sqlite3.connect(plain)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    check = sqlite3.connect(plain)
    try:
        result = check.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        check.close()
    if result != "ok":
        print(f"error: integrity_check on {plain.name} failed: {result}", file=sys.stderr)
        plain.unlink(missing_ok=True)
        return 1

    with plain.open("rb") as raw, gzip.open(packed, "wb", compresslevel=6) as gz:
        while chunk := raw.read(CHUNK):
            gz.write(chunk)
    plain.unlink()

    backups = sorted(BACKUP_DIR.glob("db-*.sqlite3.gz"))
    for old in backups[:-KEEP]:
        old.unlink()
        print(f"pruned {old.name}")

    kept = min(len(backups), KEEP)
    print(f"backup {packed.name} ({packed.stat().st_size / 1e6:.1f} MB), {kept} kept")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
