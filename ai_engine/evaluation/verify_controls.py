"""Recheck recorded model input partitions and saved encoder ordering."""
from hashlib import sha256
import json
import numpy as np
import pandas as pd
from ai_engine.config.config import MODEL_DIR
from ai_engine.evaluation.controlled import partition
from ai_engine.evaluation.raw_control import reconstruct
from ai_engine.evaluation.raw_sample import TARGET
from ai_engine.inference import predict as predictor


def check():
    schema = list(predictor.stage1_features)
    saved = {}
    for name in ("stage1", "dos", "ddos", "bruteforce"):
        model = getattr(predictor, name+"_model")
        labels = getattr(predictor, name+"_encoder").classes_
        features = list(getattr(predictor, name+"_features"))
        if features != schema or len(features)!=model.n_features_in_ or not np.array_equal(model.classes_,np.arange(len(labels))):
            raise ValueError(name)
        names = model.booster_.feature_name() if hasattr(model,"booster_") else list(model.feature_names_in_)
        if names != schema and names != [x.replace(" ","_") for x in schema]:
            raise ValueError("Feature name or order mismatch")
        saved[name]=dict(model=type(model).__name__, labels=labels.tolist(),
                         names_match=names==schema, normalized_names_match=names==[x.replace(" ","_") for x in schema])
    if len({sha256(p.read_bytes()).hexdigest() for p in MODEL_DIR.glob("*feature_columns.pkl")}) != 1:
        raise ValueError("Different schema bytes")
    runs=[]
    for extended, folder in enumerate(("20261227T182607Z","20261227T182718Z")):
        report = json.loads((TARGET.parent/"controlled"/folder/"report.json").read_text())
        if sha256(TARGET.read_bytes()).hexdigest()!=report["sha256"]:
            raise ValueError("Manifest mismatch")
        df, audit = reconstruct(bool(extended))
        x, parts, stats = partition(df,bool(extended))
        if parts != [report[k] for k in ("train","validation","test")] or stats["retained"] != report["audit"]["retained"]:
            raise ValueError("Recorded split differs")
        keys = [set(pd.util.hash_pandas_object(x.loc[rows],index=False)) for rows in parts]
        if len(set.union(*keys))!=stats["retained"]:
            raise ValueError("Repeated input")
        runs.append(keys)
    return dict(saved=saved, overlap=[[len(a&b) for b in runs[1]] for a in runs[0]])


if __name__=="__main__":
    output=check()
    print(output)
    with (TARGET.parent/"control_verification.json").open("w") as out:
        json.dump(output,out,indent=2)
