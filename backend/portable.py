"""Opt-in CPU ONNX inference. Only verified bytes may reach any deserializer."""
from hashlib import sha256
from importlib.util import find_spec
from pathlib import Path
import io,json,os
import joblib
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
NAMES={"final_stage1_family_classifier.pkl":"stage1.onnx","final_stage2_dos_specialist.pkl":"dos.onnx"}


def directory():
    return Path(os.environ["SENTRIX_ONNX_MODELS"])


def manifest():
    if os.getenv("SENTRIX_DESKTOP")=="1" and os.getenv("SENTRIX_MODE")=="local":
        return json.loads((ROOT/"ops/desktop-hashes.json").read_text())
    return json.loads((ROOT/"ops/onnx-models.json").read_text())


def checked(name):
    path=directory()/name
    expected=manifest()[name]
    if path.is_symlink() or not path.is_file() or path.stat().st_size>10_000_000:
        raise RuntimeError("Invalid private artifact")
    raw=path.read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise RuntimeError("Unapproved private artifact")
    return raw


def verify_profile():
    if os.getenv("SENTRIX_PROFILE")!="onnx" or find_spec("lightgbm") is not None:
        raise RuntimeError("Requires isolated ONNX environment")
    source=Path(find_spec("ai_engine.inference.predict").origin)
    if "PORTABLE_PROFILE = True" not in source.read_text():
        raise RuntimeError("Missing ONNX source overlay")
    folder=directory()
    expected=manifest()
    if folder.is_symlink() or len(expected)!=12 or set(expected)!={p.name for p in folder.iterdir()}:
        raise RuntimeError("ONNX inventory mismatch")
    for name in expected:
        checked(name)


class Model:
    def __init__(self,raw,count):
        import onnxruntime as ort
        options=ort.SessionOptions()
        options.intra_op_num_threads=options.inter_op_num_threads=1
        self.session=ort.InferenceSession(raw,options,providers=["CPUExecutionProvider"])
        self.classes_=np.arange(count)
        self.n_features_in_=78
        if self.session.get_inputs()[0].shape[1]!=78 or self.session.get_outputs()[0].shape[1]!=count:
            raise RuntimeError("ONNX schema mismatch")

    def predict_proba(self,frame):
        a=np.asarray(frame,dtype=np.float64)
        if a.ndim!=2 or a.shape[1]!=78 or not np.isfinite(a).all():
            raise ValueError("Expected finite aligned flow features")
        p=self.session.run(None,{"X":a})[0]
        if not np.isfinite(p).all() or (p<0).any() or not np.allclose(p.sum(axis=1),1):
            raise RuntimeError("Invalid scores")
        return p


def load_verified(path):
    if os.getenv("SENTRIX_PROFILE")!="onnx":
        raise RuntimeError("ONNX profile must be explicitly selected")
    name=NAMES.get(path.name,path.name)
    raw=checked(name)
    if name in NAMES.values():
        return Model(raw,6 if name=="stage1.onnx" else 4)
    return joblib.load(io.BytesIO(raw))
