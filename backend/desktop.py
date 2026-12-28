"""Read data-only models with the original probability interface."""
from pathlib import Path
import json
import numpy as np
from backend.portable import NAMES, Model, checked


class Forest:
    n_features_in_ = 78

    def __init__(self, trees):
        self.trees = [{k:np.asarray(v) for k,v in tree.items()} for tree in trees]
        self.classes_ = np.arange(self.trees[0]["votes"].shape[1])

    def predict_proba(self, frame):
        x = np.asarray(frame, dtype=np.float32)
        if x.ndim != 2 or x.shape[1] != 78 or not np.isfinite(x).all():
            raise ValueError("Expected 78 finite values")
        scores = np.zeros((len(x),len(self.classes_)))
        for t in self.trees:
            nodes = np.zeros(len(x), dtype=int)
            while True:
                rows = np.flatnonzero(t["left"][nodes] >= 0)
                if not rows.size:
                    break
                idx = nodes[rows]
                left = x[rows,t["feature"][idx]] <= t["threshold"][idx]
                nodes[rows] = np.where(left,t["left"][idx],t["right"][idx])
            votes = t["votes"][nodes]
            scores += votes / votes.sum(axis=1,keepdims=True)
        return scores / len(self.trees)


def load_verified(path):
    name = NAMES.get(path.name)
    if name:
        return Model(checked(name),6 if name=="stage1.onnx" else 4)
    if "bruteforce_specialist" in path.name:
        from xgboost import XGBClassifier
        model = XGBClassifier(n_jobs=1)
        model.load_model(bytearray(checked(path.stem+".ubj")))
        return model
    data = json.loads(checked(path.stem+".json"))
    if "encoder" in path.name:
        from sklearn.preprocessing import LabelEncoder
        encoder = LabelEncoder()
        encoder.classes_ = np.asarray(data)
        return encoder
    if "ddos_specialist" in path.name:
        return Forest(data)
    return data
