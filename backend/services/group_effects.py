"""Exact Shapley values for a five-player feature replacement game on probabilities."""
from math import comb
import numpy as np

NAMES=("Port and protocol","Timing","Flags and windows","Lengths and bytes","Other flow statistics")
MASKS=(np.arange(32)[:,None] >> np.arange(5)) & 1


def group(name):
    key=name.lower()
    if key in ("dst port","protocol"):
        return 0
    if any(k in key for k in ("duration","iat","active","idle")):
        return 1
    if any(k in key for k in ("flag","win ","cnt","psh","urg")):
        return 2
    if any(k in key for k in ("len","byt","size")):
        return 3
    return 4


def contributions(scores):
    effects=[]
    for j in range(5):
        before=np.flatnonzero(MASKS[:,j]==0)
        weight=np.array([1/(5*comb(4,int(n))) for n in MASKS[before].sum(axis=1)])
        effects.append((scores[:,before+(1<<j)]-scores[:,before])@weight)
    return np.column_stack(effects)


def explain_groups(model,frame,targets,expected,baseline=None):
    ids=np.array([group(str(c)) for c in frame.columns])
    mask=MASKS[:,ids].astype(bool)
    reference=np.zeros(len(ids)) if baseline is None else np.asarray(baseline)
    rows=frame.to_numpy(dtype=np.float64)
    output=[]
    for start in range(0,len(frame),64):
        block=rows[start:start+64]
        hybrids=np.where(mask[None,:,:],block[:,None,:],reference)
        p=model.predict_proba(hybrids.reshape(-1,len(ids)))
        scores=p[np.arange(len(p)),np.repeat(targets[start:start+64],32)].reshape(-1,32)
        effects=contributions(scores)
        residual=np.abs(scores-(scores[:,0,None]+effects@MASKS.T))
        for i,vector in enumerate(effects):
            total=float(scores[i,0]+vector.sum())
            error=abs(total-float(expected[start+i]))
            if not np.isfinite(error) or error>1e-9:
                raise ArithmeticError("Group reconstruction failed")
            output.append(dict(method="GROUP_SHAPLEY_32",units="probability",verified=True,
                base=float(scores[i,0]),total=total,score_error=error,remainder=0.,
                reference="zero vector" if baseline is None else "supplied reference median",
                limitation="Group effects depend on the reference. In the retest study, DoS top groups agreed only 5% across references. Do not use rankings as causal evidence.",
                coalition_mae=float(residual[i].mean()),features=[
                    dict(feature=NAMES[j],importance=float(abs(vector[j])),contribution=float(vector[j]))
                    for j in np.argsort(-np.abs(vector))]))
    return output
