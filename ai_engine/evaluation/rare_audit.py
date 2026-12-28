"""Check the two low-diversity labels against both previous clean samples."""
from hashlib import file_digest
from io import BytesIO
import json

import pandas as pd
import numpy as np
from ai_engine.config.config import RAW_DATASET, SAMPLE_DATASET
from ai_engine.evaluation.raw_sample import TARGET
from ai_engine.preprocessing.preprocess import EXPECTED_FEATURES


def keys(df):
    x = df[list(EXPECTED_FEATURES)].astype("float32").replace(-0.,0.)
    return pd.util.hash_pandas_object(x.loc[np.isfinite(x).all(axis=1)], index=False)


def inspect():
    manifest = json.loads(TARGET.read_text())
    blocked = set(keys(pd.concat([pd.read_csv(SAMPLE_DATASET / filename) for filename in
                          ("sentrix_retest_clean.csv", "sentrix_large_validation_clean.csv")])))
    observed = {}
    for label in ("FTP-BruteForce", "DoS attacks-SlowHTTPTest"):
        refs = {}
        for name, meta in manifest["files"].items():
            if label not in meta["counts"]:
                continue
            with (RAW_DATASET/"CICIDS2018"/name).open("rb") as stream:
                if file_digest(stream,"sha256").hexdigest()!=meta["sha256"]:
                    raise ValueError("Capture checksum mismatch")
                stream.seek(0)
                header = stream.readline()
                offset = len(header)
                chunk, locs = [], []
                def drain():
                    if chunk:
                        frame = pd.read_csv(BytesIO(header+b"".join(chunk)))
                        for idx,key in keys(frame).items():
                            if key not in blocked:
                                refs.setdefault(key,locs[idx])
                        chunk.clear()
                        locs.clear()
                for line, raw in enumerate(stream,2):
                    if raw.rstrip().endswith(b","+label.encode()):
                        chunk.append(raw)
                        locs.append((name,line,offset))
                        if len(chunk)==5000:
                            drain()
                    offset+=len(raw)
                drain()
        observed[label]=dict(eligible_unique=len(refs),refs=list(refs.values()))
    return observed


if __name__=="__main__":
    result=inspect()
    with TARGET.with_name("rare_manifest.json").open("x") as out:
        json.dump(result,out)
    print({k:v["eligible_unique"] for k,v in result.items()})
