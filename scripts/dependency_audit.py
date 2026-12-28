"""Audit pinned public packages in a temporary environment without installing project packages."""
import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]


def inventory():
    pins={}
    import re
    for name in ("requirements.txt","ops/report-requirements.txt","ops/test-requirements.txt"):
        for line in (ROOT/name).read_text().splitlines():
            if not line.strip():
                continue
            if not re.fullmatch(r"[a-zA-Z0-9_.-]+==[0-9a-zA-Z_.+-]+",line):
                raise ValueError("Expected public package pins only")
            package,version=line.split("==")
            if package in pins and pins[package]!=version:
                raise ValueError("Conflicting package versions")
            pins[package]=version
    return pins


def check(data,pins,now):
    import re
    def canonical(name):
        return re.sub(r"[-_.]+","-",name.lower())
    expected={(canonical(k),v) for k,v in pins.items()}
    manifest="".join(f"{k}=={v}\n" for k,v in pins.items()).encode()
    deps=data["dependencies"]
    if (not pins or len(deps)!=len(pins) or data["requested"]!=len(pins)
        or data["tool"]!="pip-audit 2.10.1" or data["source"]!="PyPI"
        or data["pin_sha256"]!=hashlib.sha256(manifest).hexdigest()
        or {(canonical(d["name"]),d["version"]) for d in deps}!=expected):
        raise ValueError("Unverified dependency inventory")
    if any(d["skip_reason"] is not None or d["advisories"]!=[] for d in deps):
        raise ValueError("Skipped or vulnerable dependencies")
    age=now-datetime.datetime.fromisoformat(data["utc"])
    if not datetime.timedelta(0)<=age<=datetime.timedelta(hours=24):
        raise ValueError("Audit outside 24 hour release window")


def run():
    pins=inventory()
    with TemporaryDirectory(prefix="sentrix-audit-") as tmp:
        venv=Path(tmp)/"tools"
        subprocess.run([sys.executable,"-m","venv",str(venv)],check=True)
        python=str(venv/"bin/python")
        subprocess.run([python,"-m","pip","install","-q","--disable-pip-version-check","--only-binary=:all:","pip-audit==2.10.1"],check=True)
        version=subprocess.check_output([python,"-m","pip_audit","--version"],text=True).strip()
        manifest=Path(tmp)/"pins.txt"
        manifest.write_text("".join(f"{k}=={v}\n" for k,v in pins.items()))
        output=Path(tmp)/"out.json"
        audit=subprocess.run([python,"-m","pip_audit","--no-deps","--disable-pip","--progress-spinner","off",
            "--timeout","10","--cache-dir",str(Path(tmp)/"cache"),"-r",str(manifest),"-f","json","-o",str(output)],timeout=180)
        if audit.returncode not in (0,1) or not output.is_file():
            raise RuntimeError("No complete advisory response")
        data=json.loads(output.read_text())
        result={"tool":version,"utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "source":"PyPI","pin_sha256":hashlib.sha256(manifest.read_bytes()).hexdigest(),
                "requested":len(pins),"dependencies":[]}
        for dep in data["dependencies"]:
            item={k:dep.get(k) for k in ("name","version","skip_reason")}
            item["advisories"]=[{"id":v["id"],"fix_versions":v["fix_versions"]} for v in dep.get("vulns",[])]
            result["dependencies"].append(item)
        if len(result["dependencies"])!=len(pins):
            raise RuntimeError("Incomplete package inventory")
        print(version,len(pins),[d for d in result["dependencies"] if d["advisories"] or d["skip_reason"]])
        with (ROOT/f"results/dependency-audit-{datetime.datetime.now().strftime('%Y%m%d-%H%M%S')}.json").open("x") as target:
            json.dump(result,target,indent=2)
        check(result,pins,datetime.datetime.now(datetime.timezone.utc))


if __name__=="__main__":
    if len(sys.argv)==1:
        run()
    else:
        check(json.loads(Path(sys.argv[1]).read_text()),inventory(),datetime.datetime.now(datetime.timezone.utc))
