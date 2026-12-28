"""Run with the isolated ONNX interpreter. Check installed distributions, including bootstrap tools."""
from importlib.metadata import distributions
import datetime,json,sys,sysconfig,subprocess,tempfile,re
from pathlib import Path

def canonical(key):
    return re.sub("[-_.]+","-",key).lower()

def run():
    pins={canonical(k):v for k,v in (s.split("==") for s in Path("ops/onnx-requirements.txt").read_text().splitlines())}
    actual={canonical(d.name):d.version for d in distributions()}
    if {k:v for k,v in actual.items() if k not in {"pip","setuptools","wheel"}}!=pins:
        raise ValueError("Unapproved installed versions")
    subprocess.run([sys.executable,"-m","pip","check"],check=True)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable,"-m","venv",tmp],check=True)
        python=tmp+"/bin/python"
        subprocess.run([python,"-m","pip","install","--disable-pip-version-check","--only-binary=:all:","-q","pip-audit==2.10.1"],check=True)
        report=tmp+"/receipt.json"
        audit=subprocess.run([python,"-m","pip_audit","--path",sysconfig.get_path("purelib"),
            "--progress-spinner","off","--cache-dir",tmp+"/cache","-f","json","-o",report],timeout=240)
        response=json.loads(Path(report).read_text())
        entries=response["dependencies"]
        if {canonical(d["name"]):d.get("version") for d in entries}!=actual or len(entries)!=len(actual):
            raise ValueError("Incomplete scan")
        clean=audit.returncode==0 and all(d.get("vulns")==[] and not d.get("skip_reason") for d in entries)
        response.update(tool="pip-audit 2.10.1",scope="installed local ONNX environment",clean=clean,
                        utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
        with Path(sys.argv[1]).open("x") as target:
            json.dump(response,target,indent=2)
        print(len(entries),"installed packages, clean:",clean)
        if not clean:
            raise SystemExit(1)

if __name__=="__main__":
    run()
