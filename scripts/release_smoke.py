"""Local staging check with a minimal runtime tree and read-only access to the existing model set."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from ops.runtime_source import provision


def run():
    with TemporaryDirectory() as directory:
        root = Path(directory)
        provision(Path.cwd(),root)
        paths = subprocess.check_output(["git","ls-files","-z","backend","ai_engine/explainability",
                                         "ops","scripts/staging_smoke.py"]).decode().split("\0")
        for name in paths:
            path = Path(name)
            if path.suffix not in (".py",".js",".html",".json") or path.name=="test_incident.py":
                continue
            (root/path).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,root/path)
        folder=Path("ai_engine/saved_models/models")
        (root/folder).parent.mkdir(parents=True)
        (root/folder).symlink_to(folder.resolve(),target_is_directory=True)
        env={"PATH":os.environ["PATH"],"OMP_NUM_THREADS":"1","PYTHONNOUSERSITE":"1"}
        subprocess.run([sys.executable,"-B","-m","scripts.staging_smoke"],cwd=root,env=env,check=True)


if __name__=="__main__":
    run()
