"""Recompute all holdout confusion matrices from numeric checkpoints without pickle."""
import json
import numpy as np
from scipy.special import expit
from sklearn.metrics import confusion_matrix
from .cic17 import ROOT, prepare, FEATURES

def replay(folder):
    import torch
    torch.set_num_threads(1)
    data,audit=prepare()
    metrics=json.loads((folder/"metrics.json").read_text())
    if audit["sha256"]!=metrics["archive"] or FEATURES!=metrics["features"]:
        raise ValueError("Different data or features")
    x,y,_=data["test"]
    for model in ("last","mean","lstm"):
        with np.load(folder/(model+".npz"),allow_pickle=False) as weights:
            z=((x-weights["mean"])/weights["scale"]).astype("float32")
            if model=="lstm":
                layer=torch.nn.LSTM(len(FEATURES),12,batch_first=True)
                head=torch.nn.Linear(12,1)
                for i,module in enumerate((layer,head)):
                    module.load_state_dict({k:torch.from_numpy(weights[f"{i}_{k}"]) for k in module.state_dict()})
                with torch.no_grad():
                    scores=head(layer(torch.from_numpy(z))[0][:,-1]).flatten().sigmoid().numpy()
            else:
                inputs=z[:,-1] if model=="last" else z.mean(axis=1)
                scores=expit(inputs@weights["coef"].T+weights["bias"]).ravel()
            cm=confusion_matrix(y,scores>=weights["cutoff"]).tolist()
            if cm!=metrics["models"][model]["confusion"]:
                raise ValueError(f"Checkpoint mismatch for {model}")
            print(model,cm)

if __name__=="__main__":
    replay(ROOT/"results/cic17-sequence")
