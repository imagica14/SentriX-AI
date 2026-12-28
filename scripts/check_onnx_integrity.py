"""Negative startup checks use only disposable directories and candidate copies."""
from pathlib import Path
from tempfile import TemporaryDirectory
from backend.portable import verify_profile,directory
import os,shutil

def check():
    verify_profile()
    source=directory()
    for scenario in ("missing","changed","extra","symlink"):
        with TemporaryDirectory() as d:
            target=Path(d)
            for path in source.iterdir():
                if path.name=="stage1.onnx":
                    if scenario=="missing":
                        continue
                    if scenario=="changed":
                        (target/path.name).write_bytes(b"invalid")
                        continue
                    if scenario=="symlink":
                        (target/path.name).symlink_to(path.resolve())
                        continue
                shutil.copyfile(path,target/path.name)
            if scenario=="extra":
                (target/"unapproved").touch()
            os.environ["SENTRIX_ONNX_MODELS"]=d
            try:
                verify_profile()
            except RuntimeError:
                print("Correctly refused",scenario)
            else:
                raise AssertionError(scenario)
            finally:
                os.environ["SENTRIX_ONNX_MODELS"]=str(source)

if __name__=="__main__":
    check()
