"""Prepare an amd64 CPython 3.11 Debian bookworm wheel lock without fetching binaries."""
from pathlib import Path
import json,urllib.request,sys
from packaging.tags import cpython_tags,compatible_tags
from packaging.utils import parse_wheel_filename

platforms=[f"manylinux_2_{n}_x86_64" for n in range(36,16,-1)]+["manylinux2014_x86_64","manylinux2010_x86_64"]
tags=list(cpython_tags((3,11),abis=["cp311"],platforms=platforms))+list(compatible_tags((3,11),interpreter="cp311",platforms=platforms))
rank={t:i for i,t in enumerate(tags)}
lines=Path("ops/onnx-requirements.txt").read_text().splitlines()+["pip==26.2.1","setuptools==84.1.0"]
locked=[]
for pin in lines:
    name,version=pin.replace("xgboost==","xgboost-cpu==").split("==")
    with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/{version}/json",timeout=20) as response:
        data=json.load(response)
    if data["vulnerabilities"]:
        raise ValueError("Advisory for "+name)
    candidates=[]
    for f in data["urls"]:
        if f["yanked"] or not f["filename"].endswith(".whl"):
            continue
        applicable=parse_wheel_filename(f["filename"])[3]&rank.keys()
        if applicable:
            candidates.append((min(rank[t] for t in applicable),f["digests"]["sha256"]))
    if not candidates:
        raise ValueError("Missing Linux wheel for "+name)
    locked.append(f"{name}=={version} --hash=sha256:{min(candidates)[1]}")
with Path(sys.argv[1]).open("x") as out:
    out.write("\n".join(locked)+"\n")
print("Locked Linux wheels",len(locked))
