"""Synthetic retry experiment. No real accounts or logs. Run from the repository root. Writes a new output file."""
import json
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from pathlib import Path


def sample(seed, n):
    rng = np.random.default_rng(seed)
    automation = rng.integers(0, 2, n)
    failures = 1 + rng.poisson(1.5 + 3 * automation)
    seconds = np.maximum(1, np.rint(rng.lognormal(3.1 - automation, .95)))
    devices = 1 + rng.poisson(.18 + automation * .6)
    features = np.column_stack([failures, seconds, np.minimum(failures + 1, devices)])
    return features, automation


x, y = sample(295, 4000)
model = LogisticRegression(max_iter=500).fit(x, y)
test, truth = sample(296, 1000)
pred = model.predict(test)
data = {"features":["failures","medianSeconds","devices"],"intercept":model.intercept_[0],
        "weights":model.coef_[0].tolist(), "train":len(y),"test":len(truth),
        "confusion":confusion_matrix(truth,pred).tolist(), "macroF1":f1_score(truth,pred,average="macro")}
with Path("retry.json").open("x") as out: out.write(json.dumps(data,indent=2)+"\n")
print(data)
print(model.predict_proba([[4,8,2],[1,38,1],[8,3,3]]))
