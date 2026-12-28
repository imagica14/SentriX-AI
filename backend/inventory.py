"""Verify the locally approved model inventory before importing inference."""
from pathlib import Path
from hashlib import sha256
import json
import os

ROOT = Path(__file__).resolve().parents[1]


def verify(folder=ROOT/"ai_engine/saved_models/models"):
    if os.getenv("SENTRIX_PROFILE")=="onnx":
        from backend.portable import verify_profile
        return verify_profile()
    if os.getenv("SENTRIX_PROFILE","native")!="native":
        raise RuntimeError("Unknown inference profile")
    expected = json.loads((ROOT/"ops/models.json").read_text())
    if len(expected) != 12 or set(expected) != {p.name for p in folder.glob("*.pkl")}:
        raise RuntimeError("Model inventory mismatch")
    for name, digest in expected.items():
        path = folder / name
        if path.is_symlink() or sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError("Unexpected model bytes")


# Populate only after upstream remediation, a clean scan and model parity tests.
REVIEWED_STAGING_LIGHTGBM = frozenset()


def require_reviewed_runtime():
    if os.getenv("SENTRIX_PROFILE")=="onnx":
        from backend.portable import verify_profile
        return verify_profile()
    from importlib.metadata import version
    if version("lightgbm") not in REVIEWED_STAGING_LIGHTGBM:
        raise RuntimeError("Staging disabled pending LightGBM review for CVE-2026-92786")
