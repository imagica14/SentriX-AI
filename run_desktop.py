"""Python 3.11 bootstrap. Only changes a checkout-local environment."""
import os
from pathlib import Path
import subprocess
import sys
import venv

if __name__=="__main__":
    if sys.version_info[:2]!=(3,11):
        raise SystemExit("Use Python 3.11")
    os.chdir(Path(__file__).resolve().parent)
    if not Path(".sentrix-onnx/detector").exists() and "--models" not in sys.argv:
        raise SystemExit("An authorized detector pack is required first. See docs/desktop.md")
    os.environ.pop("PYTHONPATH",None)
    os.environ.update(PYTHONNOUSERSITE="1")
    root=Path(".sentrix-onnx/desktop-env")
    python=root/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    if not python.exists():
        venv.create(root,with_pip=True)
    os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1")
    subprocess.run([python,"-m","pip","install","--only-binary=:all:","--disable-pip-version-check",
                    "-r","ops/onnx-requirements.txt"],check=True)
    subprocess.run([python,"-m","scripts.install_desktop",*sys.argv[1:]],check=True)
    args=[str(python),"-m","scripts.desktop"]
    if "--no-ai" in sys.argv:
        args.append("--no-ai")
    os.execv(str(python),args)
