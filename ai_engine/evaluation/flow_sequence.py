"""Offline, source-scoped next active bin classification. CPU only."""
import json
from time import perf_counter
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score, brier_score_loss
from .cic17 import ROOT, prepare, FEATURES

def threshold(y, scores):
    if set(y)!={0,1}:
        raise ValueError("Need positive and negative validation windows")
    return max((float(t) for t in np.arange(1,100)/100),
               key=lambda t:(f1_score(y,scores>=t,average="macro"),t))

def run(folder):
    import torch
    from torch import nn
    torch.set_num_threads(1)
    torch.manual_seed(17)
    torch.use_deterministic_algorithms(True)
    data,audit=prepare()
    if audit!= {k:v for k,v in json.loads((ROOT/"results/cic17-audit.json").read_text()).items() if k!="ingested"}:
        raise ValueError("Audit mismatch")
    folder.mkdir(exist_ok=False)
    x,y,_=data["train"]
    mean=x.mean(axis=(0,1))
    scale=x.std(axis=(0,1)).clip(min=1e-6)
    train,val,test=[((data[s][0]-mean)/scale).astype("float32") for s in ("train","validation","test")]
    vy,ty=data["validation"][1],data["test"][1]
    results=dict(archive=audit["sha256"],torch=torch.__version__,seed=17,features=FEATURES,models={})
    candidates={}
    for name,reduce in [("last",lambda z:z[:,-1]),("mean",lambda z:z.mean(axis=1))]:
        lr=LogisticRegression(class_weight="balanced",max_iter=500).fit(reduce(train),y)
        candidates[name]=(lambda z,m=lr,r=reduce:m.predict_proba(r(z))[:,1],
                          dict(coef=lr.coef_,bias=lr.intercept_))
    layer=nn.LSTM(len(FEATURES),12,batch_first=True)
    head=nn.Linear(12,1)
    def logits(z):
        return head(layer(z)[0][:,-1]).flatten()
    params=list(layer.parameters())+list(head.parameters())
    opt=torch.optim.Adam(params,lr=.003)
    loss=nn.BCEWithLogitsLoss(pos_weight=torch.tensor((len(y)-sum(y))/sum(y),dtype=torch.float32))
    inputs=torch.from_numpy(train)
    labels=torch.tensor(y,dtype=torch.float32)
    for epoch in range(10):
        for batch in torch.randperm(len(y)).split(128):
            opt.zero_grad()
            loss(logits(inputs[batch]),labels[batch]).backward()
            nn.utils.clip_grad_norm_(params,1.)
            opt.step()
    @torch.no_grad()
    def predict(z):
        return logits(torch.from_numpy(z)).sigmoid().numpy()
    candidates["lstm"]=(predict,{f"{i}_{k}":v.numpy() for i,m in enumerate((layer,head)) for k,v in m.state_dict().items()})
    for name,(predictor,weights) in candidates.items():
        scores=predictor(val)
        cutoff=threshold(vy,scores)
        path=folder/(name+".npz")
        np.savez(path,mean=mean,scale=scale,cutoff=cutoff,**weights)
        results["models"][name]=dict(cutoff=cutoff,bytes=path.stat().st_size,
            validation_macro=f1_score(vy,scores>=cutoff,average="macro"))
    results["validation_choice"]=max(candidates,key=lambda k:results["models"][k]["validation_macro"])
    for name,(predictor,_) in candidates.items():
        entry=results["models"][name]
        start=perf_counter()
        scores=predictor(test)
        elapsed=perf_counter()-start
        pred=scores>=entry["cutoff"]
        cm=confusion_matrix(ty,pred)
        entry.update(batch_ms=1000*elapsed,brier=brier_score_loss(ty,scores),confusion=cm.tolist(),
            fpr=float(cm[0,1]/cm[0].sum()),report=classification_report(ty,pred,output_dict=True,zero_division=0))
        print(name,entry["validation_macro"],entry["report"]["macro avg"],cm)
    (folder/"metrics.json").write_text(json.dumps(results,indent=2)+"\n")

if __name__=="__main__":
    import sys
    run(Path(sys.argv[1]))
