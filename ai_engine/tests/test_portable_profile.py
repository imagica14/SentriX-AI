from hashlib import sha256
from pathlib import Path
import numpy as np
import pytest
from backend import portable
from backend.services.group_effects import contributions,MASKS,group


def test_group_game():
    # A main effect and an interaction. Both participants split the synergy.
    y=.1+.2*MASKS[:,0]+.4*MASKS[:,2]*MASKS[:,3]
    np.testing.assert_allclose(contributions(y[None,:]),[[.2,0,.2,.2,0]],atol=1e-12)
    assert group("Dst Port")==0 and group("Flow IAT Min")==1


def test_tamper_refused_before_deserialization(tmp_path,monkeypatch):
    monkeypatch.setenv("SENTRIX_PROFILE","onnx")
    monkeypatch.setenv("SENTRIX_ONNX_MODELS",str(tmp_path))
    monkeypatch.setattr(portable,"manifest",lambda:{"test.pkl":sha256(b"verified").hexdigest()})
    monkeypatch.setattr(portable.joblib,"load",lambda *a:pytest.fail("Deserialized unexpected bytes"))
    path=tmp_path/"test.pkl"
    with pytest.raises(RuntimeError):
        portable.load_verified(path)
    path.write_bytes(b"altered")
    with pytest.raises(RuntimeError):
        portable.load_verified(path)
    real=tmp_path/"actual"
    real.write_bytes(b"verified")
    with pytest.raises(KeyError):
        portable.load_verified(real)


def test_profile_refuses_mixed_environment(monkeypatch):
    monkeypatch.setenv("SENTRIX_PROFILE","onnx")
    monkeypatch.setattr(portable,"find_spec",lambda name:object())
    with pytest.raises(RuntimeError,match="isolated"):
        portable.verify_profile()
