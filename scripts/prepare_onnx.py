"""Generate a private source overlay and a separate immutable model mount."""
import hashlib
import json
from pathlib import Path
import sys
from backend.inventory import ROOT,verify

MODELS={"final_stage1_family_classifier.pkl":"stage1.onnx",
        "final_stage2_dos_specialist.pkl":"dos.onnx"}


def overlay(dest):
    dest.mkdir(parents=True,exist_ok=False)
    for name,digest in json.loads((ROOT/"ops/source-lock.json").read_text()).items():
        if not name.endswith(".py"):
            continue
        source=(ROOT/name).read_bytes()
        if hashlib.sha256(source).hexdigest()!=digest:
            raise ValueError("Original source lock mismatch")
        code=source.decode().replace("import joblib","from backend.portable import load_verified")
        code=code.replace("joblib.load(","load_verified(")
        if name.endswith("/predict.py"):
            if code.count("load_verified(")!=12:
                raise ValueError("Unexpected loading contract")
            code+="\nPORTABLE_PROFILE = True\n"
        path=dest/name
        path.parent.mkdir(exist_ok=True,parents=True)
        path.write_text(code)
    (dest/"ai_engine/__init__.py").touch()
    audit="ai_engine/explainability/family_audit.py"
    (dest/audit).write_bytes((ROOT/audit).read_bytes())


def export(folder):
    import joblib
    import io
    from ai_engine.evaluation.onnx_parity import convert
    verify()
    source=ROOT/"ai_engine/saved_models/models"
    folder.mkdir(parents=True,exist_ok=False)
    digests={}
    for name,digest in json.loads((ROOT/"ops/models.json").read_text()).items():
        raw=(source/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=digest:
            raise ValueError("Artifact changed")
        if name in MODELS:
            raw=convert(joblib.load(io.BytesIO(raw)).booster_)
            name=MODELS[name]
        (folder/name).write_bytes(raw)
        digests[name]=hashlib.sha256(raw).hexdigest()
    lock=ROOT/"ops/onnx-models.json"
    if lock.exists():
        if json.loads(lock.read_text())!=digests:
            raise ValueError("Conversion differs from approved manifest")
    else:
        with lock.open("x") as f:
            json.dump(digests,f,indent=2,sort_keys=True)


if __name__=="__main__":
    {"overlay":overlay,"export":export}[sys.argv[1]](Path(sys.argv[2]))
