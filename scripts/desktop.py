"""Run the full synthetic session with a hash-locked prediction overlay."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def overlay(dest):
    for name, digest in json.loads((ROOT/"ops/public-source-lock.json").read_text()).items():
        raw = (ROOT/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=digest:
            raise RuntimeError("Changed inference source "+name)
        code = raw.decode().replace("import joblib","from backend.desktop import load_verified")
        code = code.replace("joblib.load(", "load_verified(")
        if name.endswith("/predict.py"):
            code += "\nPORTABLE_PROFILE = True\n"
        path = dest/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(code)
    audit = Path("ai_engine/explainability/family_audit.py")
    (dest/audit).write_bytes((ROOT/audit).read_bytes())
    (dest/"ai_engine/__init__.py").touch()
    sys.path.insert(0,str(dest))


def run():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=int(os.getenv("SENTRIX_DESKTOP_PORT","8765")))
    parser.add_argument("--no-ai",action="store_true")
    args = parser.parse_args()
    if os.getenv("SENTRIX_MODE","local")!="local":
        raise SystemExit("Desktop only")
    os.environ.update(SENTRIX_MODE="local",SENTRIX_DESKTOP="1",SENTRIX_PROFILE="onnx",
                      SENTRIX_ONNX_MODELS=str(ROOT/".sentrix-onnx/detector"))
    os.environ.pop("SENTRIX_FEED",None)
    with tempfile.TemporaryDirectory(prefix="sentrix-") as tmp:
        overlay(Path(tmp))
        os.environ["SENTRIX_DB"]=str(Path(tmp)/"demo.db")
        from backend.main import app
        from backend.local_copilot import managed
        from scripts.demo_start import start
        from scripts.replay_console import seed
        from contextlib import nullcontext
        with nullcontext(False) if args.no_ai else managed() as ready:
            if not ready and not args.no_ai:
                raise SystemExit("Qwen did not start. Check the platform and download or use --no-ai for evidence summaries only.")
            start(seed(app),args.port,browser=True)


if __name__=="__main__":
    try:
        run()
    except KeyboardInterrupt:
        print("SentriX stopped.")
