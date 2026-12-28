"""Offline checks for local dependency pins, runtime inputs and release exclusions."""
from importlib.metadata import version
from pathlib import Path
import re

from ops.runtime_source import provision


def check(root):
    provision(root,root)
    pins = (root/"requirements.txt").read_text().splitlines()
    pins.extend((root/"ops/report-requirements.txt").read_text().splitlines())
    seen=set()
    for line in pins:
        if not line.strip():
            continue
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+==[a-zA-Z0-9_.+-]+",line):
            raise ValueError("Unexpected or unpinned dependency")
        package,expected=line.split("==")
        if package.lower() in seen or version(package)!=expected:
            raise ValueError("Local package drift: "+package)
        seen.add(package.lower())
    ignore=(root/".dockerignore").read_text().splitlines()
    if ignore[0]!="**" or any(line.startswith(("!datasets","!results","!backend/data","!.env","!ai_engine/saved_models")) for line in ignore):
        raise ValueError("Docker context policy")
    for folder in ("ops","backend","scripts"):
        for path in (root/folder).rglob("*"):
            if path.suffix in (".py",".js",".html",".sh",".yaml"):
                if re.search(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|(?:AKIA|ASIA)[0-9A-Z]{16}",path.read_text()):
                    raise ValueError("Review credential-like material in "+str(path))
    return len(seen)


if __name__=="__main__":
    print(check(Path.cwd()),"pinned local dependencies verified")
