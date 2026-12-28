"""Reconstruct the deterministic manifest in memory and exclude the previous pilot."""
from collections import defaultdict
from hashlib import file_digest, sha256
from io import BytesIO
import json
import pandas as pd
from threadpoolctl import threadpool_limits
from ai_engine.config.config import RAW_DATASET, SAMPLE_DATASET
from ai_engine.evaluation.raw_sample import TARGET
from ai_engine.evaluation.controlled import main, stage1_features
from ai_engine.evaluation.build_retest_dataset import FAMILY_MAPPING


def reconstruct(extended=False):
    manifest = json.loads(TARGET.read_text())
    if extended:
        rare = TARGET.with_name("rare_manifest.json")
        for label, item in json.loads(rare.read_text()).items():
            manifest["refs"][label] = item["refs"]
    grouped = defaultdict(list)
    mapping = dict(FAMILY_MAPPING, **{"Brute Force -Web":"Brute Force", "Brute Force -XSS":"Brute Force"})
    for label, refs in manifest["refs"].items():
        if label not in mapping:
            continue
        for name, line, offset in refs:
            grouped[name].append((offset, label))
    frames = []
    for name in sorted(grouped):
        with (RAW_DATASET / "CICIDS2018" / name).open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != manifest["files"][name]["sha256"]:
                raise ValueError("Source capture changed")
            source.seek(0)
            data = BytesIO(source.readline())
            data.seek(0, 2)
            for offset, label in sorted(grouped[name]):
                source.seek(offset)
                row = source.readline()
                if row.rsplit(b",", 1)[-1].strip().decode() != label:
                    raise ValueError("Incorrect manifest label")
                data.write(row)
            data.seek(0)
            frames.append(pd.read_csv(data))
    frame = pd.concat(frames, ignore_index=True).rename(columns={"Label":"Attack_Label"})
    frame["Attack_Family"] = frame.Attack_Label.map(mapping)
    if frame.Attack_Family.isna().any():
        raise ValueError("Unexpected family")
    def keys(df):
        return pd.util.hash_pandas_object(df[list(stage1_features)].astype("float32").replace(-0.,0.), index=False)
    previous = pd.concat([pd.read_csv(SAMPLE_DATASET / filename) for filename in
                          ("sentrix_retest_clean.csv", "sentrix_large_validation_clean.csv")])
    overlap = keys(frame).isin(keys(previous))
    audit = dict(prior_overlap=int(overlap.sum()), pre_exclusion=len(frame),
        unsupported={k:v for k,v in manifest["counts"].items() if k not in mapping})
    if extended:
        audit["rare_sha256"] = sha256(rare.read_bytes()).hexdigest()
    audit["exclusion_sources"] = {name:sha256((SAMPLE_DATASET/name).read_bytes()).hexdigest() for name in
                                    ("sentrix_retest_clean.csv", "sentrix_large_validation_clean.csv")}
    return frame.loc[~overlap], audit


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        import argparse
        parser = argparse.ArgumentParser()
        parser.add_argument("--extended", action="store_true")
        data, audit = reconstruct(parser.parse_args().extended)
        print(data.Attack_Label.value_counts(), flush=True)
        main(data, TARGET, audit)
