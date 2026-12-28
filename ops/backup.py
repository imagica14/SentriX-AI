"""Online SQLite backup to a new private file, with integrity verification."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys


def snapshot(source, destination):
    if not source.is_file():
        raise FileNotFoundError(source)
    os.close(os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro", uri=True)) as src, \
            closing(sqlite3.connect(destination)) as dst:
        src.backup(dst)
        if dst.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise RuntimeError("Backup failed integrity verification")


if __name__ == "__main__":
    snapshot(Path(os.environ["SENTRIX_DB"]), Path(sys.argv[1]))
