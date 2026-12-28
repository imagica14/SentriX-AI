"""Bounded per-label reservoir. Retain row provenance without duplicating captures."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from random import Random
import json

from ai_engine.config.config import RAW_DATASET, ROOT_DIR

TARGET = ROOT_DIR / "results/benchmark/raw_manifest.json"


def scan(files, limit=1200, seed=53):
    rng = Random(seed)
    counts = Counter()
    refs = defaultdict(list)
    manifest = {}
    for path in sorted(files):
        digest = sha256()
        per_file = Counter()
        with path.open("rb") as stream:
            header = stream.readline()
            if not header.strip().endswith(b",Label"):
                raise ValueError(path.name)
            digest.update(header)
            offset = len(header)
            for line, raw in enumerate(stream, 2):
                digest.update(raw)
                label = raw.rsplit(b",", 1)[-1].strip().decode("utf-8")
                per_file[label] += 1
                if label and label != "Label":
                    counts[label] += 1
                    i = counts[label]
                    slot = i-1 if i <= limit else rng.randrange(i)
                    if slot < limit:
                        ref = (path.name, line, offset)
                        if slot == len(refs[label]):
                            refs[label].append(ref)
                        else:
                            refs[label][slot] = ref
                offset += len(raw)
        manifest[path.name] = dict(sha256=digest.hexdigest(), counts=per_file)
        print(path.name, dict(per_file), flush=True)
    return dict(files=manifest, counts=counts, refs=refs, limit=limit, seed=seed)


if __name__ == "__main__":
    result = scan((RAW_DATASET / "CICIDS2018").glob("*.csv"))
    if not result["files"]:
        raise FileNotFoundError("Missing raw captures")
    with TARGET.open("x") as out:
        json.dump(result, out)
