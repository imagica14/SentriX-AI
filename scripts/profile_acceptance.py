"""Isolated ASGI and attribution regression. No live sockets or production state."""
import asyncio
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import tempfile,json,os,secrets,sys,time
import numpy as np
import pandas as pd


async def run(tmp):
    portable=os.getenv("SENTRIX_PROFILE")=="onnx"
    token=secrets.token_urlsafe(36)
    if portable:
        users=tmp/"users"
        users.write_text(json.dumps({r:dict(role=r,token=token if r=="analyst" else secrets.token_urlsafe(36))
                                     for r in ("analyst","admin","viewer")}))
        os.environ.update(SENTRIX_MODE="staging",SENTRIX_HOST="test.invalid",SENTRIX_USERS_FILE=str(users))
    else:
        os.environ["SENTRIX_MODE"]="local"
    os.environ["SENTRIX_DB"]=str(tmp/"cases.db")
    os.environ.pop("SENTRIX_FEED",None)
    from backend.main import app
    from ai_engine.inference import predict as engine
    from ai_engine.preprocessing.preprocess import preprocess_dataframe
    from sklearn.metrics import f1_score
    assert bool(getattr(engine,"PORTABLE_PROFILE",False))==portable
    async def request(path,body=None,method=None):
        messages=[]
        headers=[(b"host",b"test.invalid" if portable else b"localhost")]
        if portable:
            headers.append((b"authorization",b"Basic "+b64encode(("analyst:"+token).encode())))
        if isinstance(body,str):
            body=('--flowfile\r\nContent-Disposition: form-data; name="file"; filename="sample.csv"\r\n'
                  'Content-Type: text/csv\r\n\r\n'+body+'\r\n--flowfile--\r\n').encode()
            headers.append((b"content-type",b"multipart/form-data; boundary=flowfile"))
        elif body is not None:
            body=json.dumps(body).encode()
            headers.append((b"content-type",b"application/json"))
        body=body or b""
        headers.append((b"content-length",str(len(body)).encode()))
        async def receive():
            return dict(type="http.request",body=body)
        async def send(message):
            messages.append(message)
        await app(dict(type="http",path=path,method=method or ("POST" if body else "GET"),
                       scheme="https",headers=headers,query_string=b"",http_version="1.1"),receive,send)
        content=b"".join(m.get("body",b"") for m in messages)
        return messages[0]["status"],content if path.endswith(".pdf") else json.loads(content)
    data=pd.read_csv("datasets/sample/sentrix_retest_clean.csv")
    x=data.drop(columns=["Attack_Label","Attack_Family"])
    batch=data.groupby("Attack_Label").head(4).drop(columns=["Attack_Label","Attack_Family"])
    summary=dict(profile="onnx" if portable else "native",scope="Local retest. Unknown training overlap.",api=[])
    assert (await request("/predict","bogus\n1\n"))[0]==422
    assert (await request("/predict","Dst Port,extra\n80,abc\n"))[0]==200
    for sample in (batch.iloc[:1],batch):
        start=time.perf_counter()
        code,response=await request("/predict",sample.to_csv(index=False))
        assert code==200,code
        rows=response["results"]
        assert len(rows)==len(sample)
        keys=("predicted_family","predicted_attack","stage1_confidence","stage2_confidence",
              "final_confidence","risk_level","review_required","ambiguity_level")
        digest=sha256(json.dumps([[r[k] for k in keys] for r in rows]).encode()).hexdigest()
        summary["api"].append(dict(rows=len(rows),seconds=time.perf_counter()-start,digest=digest))
    assert (await request("/predict",batch.to_csv(index=False)))[1]["incidents_created"]==0
    families=set()
    for row in rows:
        e=row["model_evidence"]
        if e["scope"]=="specialist" or portable:
            assert e["verified"] and e["score_error"]<1e-5
        if e["scope"]=="specialist" and e["family"] not in families:
            families.add(e["family"])
            url="/incidents/"+str(row["incident"]["incident_id"])
            assert (await request(url+"/report"))[1]["model_evidence"]==e
            assert (await request(url+"/brief.pdf"))[1].startswith(b"%PDF")
            assert (await request(url+"/status",dict(status="FALSE_POSITIVE",analyst_notes="Isolated replay"),"PUT"))[0]==200
            assert (await request(url+"/report"))[1]["status"]=="FALSE_POSITIVE"
    assert families=={"DDoS","DoS","Brute Force"}
    processed=preprocess_dataframe(x)
    if portable:
        from backend.services.group_effects import explain_groups
        code,record=await request("/explain/family",processed.iloc[:12].to_dict("records"))
        assert code==200 and record["method"]=="GROUP_SHAPLEY_32"
        for name,model in (("family",engine.stage1_model),("dos",engine.dos_model)):
            base=processed if name=="family" else processed[data.Attack_Family=="DoS"]
            sample=base.sample(n=min(100,len(base)),random_state=42)
            probs=model.predict_proba(sample)
            args=(model,sample,probs.argmax(axis=1),probs.max(axis=1))
            t=time.perf_counter()
            first=explain_groups(*args)
            elapsed=time.perf_counter()-t
            assert first==explain_groups(*args)
            second=explain_groups(*args,baseline=base.drop(sample.index).median())
            summary[name]=dict(rows=len(first),repeat_exact=True,seconds=elapsed,
                max_residual=max(r["score_error"] for r in first),
                mean_coalition_mae=float(np.mean([r["coalition_mae"] for r in first])),
                baseline_top_agreement=float(np.mean([a["features"][0]["feature"]==b["features"][0]["feature"]
                                                      for a,b in zip(first,second)])))
        assert "lightgbm" not in sys.modules
    t=time.perf_counter()
    y=engine.sentrix_predict(x)
    summary.update(rows=len(y),inference_seconds=time.perf_counter()-t,
        decision_digest=sha256(y.to_csv(index=False).encode()).hexdigest(),
        family_macro=float(f1_score(data.Attack_Family,y.Predicted_Family,average="macro")),
        attack_macro=float(f1_score(data.Attack_Label,y.Predicted_Attack,average="macro")))
    if portable:
        ref=json.loads(Path("results/profile-native.json").read_text())
        assert ref["decision_digest"]==summary["decision_digest"]
        assert [a["digest"] for a in ref["api"]]==[a["digest"] for a in summary["api"]]
    print(summary)
    with Path(sys.argv[1]).open("x") as f:
        json.dump(summary,f,indent=2)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as d:
        asyncio.run(run(Path(d)))
