"""Recover to a NEW state directory. Never replace the failed database."""
from contextlib import closing
from pathlib import Path
import sqlite3
import sys

from ops.backup import snapshot


def restore(backup, directory):
    if backup.is_symlink() or not backup.is_file():
        raise ValueError("Expected regular backup file")
    with closing(sqlite3.connect(backup.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        tables={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "incidents" not in tables or db.execute("PRAGMA integrity_check").fetchone()!=("ok",):
            raise ValueError("Invalid incident backup")
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Inconsistent references")
    directory.mkdir(mode=0o700,exist_ok=False)
    snapshot(backup,directory/"sentrix.db")
    return directory/"sentrix.db"


if __name__=="__main__":
    restore(Path(sys.argv[1]),Path(sys.argv[2]))
