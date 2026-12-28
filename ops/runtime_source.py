"""Validate and provision the five pre-existing private runtime files into a clean worktree."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

LOCK = Path(__file__).with_name("source-lock.json")


def provision(source, target):
    verified = {}
    for name, digest in json.loads(LOCK.read_text()).items():
        path = source/name
        if not path.resolve().is_relative_to(source.resolve()) or not (target/name).resolve().is_relative_to(target.resolve()):
            raise ValueError("Path escaped runtime root")
        if path.is_symlink() or sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError(f"Unapproved runtime file: {name}")
        dest = target/name
        if dest.exists():
            if dest.is_symlink() or sha256(dest.read_bytes()).hexdigest()!=digest:
                raise ValueError(f"Refusing to overwrite {name}")
        else:
            verified[dest] = path.read_bytes()
            if sha256(verified[dest]).hexdigest()!=digest:
                raise ValueError("Source changed during verification")
    for dest, data in verified.items():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as f:
            f.write(data)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    provision(args.source, args.target)
