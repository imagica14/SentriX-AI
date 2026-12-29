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
    os.environ.pop("PYTHONPATH",None)
    os.environ.update(PYTHONNOUSERSITE="1",PYTHONUTF8="1")
    root=Path(".sentrix-onnx/desktop-env")
    python=root/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    if not python.exists():
        venv.create(root,with_pip=True)
    os.environ.update(OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",VECLIB_MAXIMUM_THREADS="1")
    requirements="ops/onnx-linux.lock" if sys.platform=="linux" else "ops/onnx-requirements.txt"
    if os.name=="nt":
        requirements="ops/onnx-windows.txt"
    subprocess.run([python,"-m","pip","install","--only-binary=:all:","--disable-pip-version-check",
                    "-r",requirements],check=True)
    subprocess.run([python,"-m","scripts.install_desktop",*sys.argv[1:]],check=True)
    args=[str(python),"-m","scripts.desktop"]
    if "--no-ai" in sys.argv:
        args.append("--no-ai")
    if os.name=="nt":
        sys.exit(subprocess.call(args))
    os.execv(str(python),args)
