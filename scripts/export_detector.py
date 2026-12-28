"""Owner-only migration of the pinned legacy files. Never accepts arbitrary pickle hashes."""
from pathlib import Path
import json, os, sys
from hashlib import sha256
from backend.portable import checked, load_verified, manifest


def export(source, dest):
    os.environ.update(SENTRIX_PROFILE="onnx", SENTRIX_ONNX_MODELS=str(source))
    dest.mkdir(exist_ok=False)
    for name in manifest():
        raw = checked(name)
        if name.endswith(".pkl"):
            obj = load_verified(Path(name))
            if "bruteforce_specialist" in name:
                raw = bytes(obj.get_booster().save_raw(raw_format="ubj"))
                name = name[:-4]+".ubj"
            else:
                if "ddos_specialist" in name:
                    obj = [{"left":t.children_left.tolist(), "right":t.children_right.tolist(),
                            "feature":t.feature.tolist(), "threshold":t.threshold.tolist(),
                            "votes":t.value[:,0,:].tolist()} for t in (e.tree_ for e in obj.estimators_)]
                elif "encoder" in name:
                    obj = obj.classes_.tolist()
                raw = json.dumps(obj, allow_nan=False, separators=(",",":")).encode()
                name = name[:-4]+".json"
        (dest/name).write_bytes(raw)
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in sorted(dest.iterdir())}


if __name__ == "__main__":
    print(json.dumps(export(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
