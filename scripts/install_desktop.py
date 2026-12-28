"""Provision only authenticated data formats. Never fetch or open a pickle."""
import argparse
import zipfile

PACK="21c56935945c8df32281b852a4c328a6ba3982ba87236d639f29682c17e04b89"
URL="https://github.com/imagica14/SentriX-AI/releases/download/desktop-2026.12.28/SentriX-detector.zip"
import json
from pathlib import Path
import shutil
import tempfile
import urllib.request
from backend.local_copilot import MODEL, ROOT, verified, runtime_asset

BLOBS="https://registry.ollama.ai/v2/library/qwen2.5/blobs/sha256:"
LICENSE="832dd9e00a68dd83b3c3fb9f5588dad7dcf337a0db50f7d9483f310cd292e92e"


def download(name, digest, url, limit):
    target = ROOT/name
    if verified(target,digest):
        return
    if target.exists() or target.is_symlink():
        raise SystemExit("Move the unverified file aside before retrying: "+str(target))
    print("Downloading and checking", name, flush=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        path = Path(tmp)/name
        with urllib.request.urlopen(url,timeout=90) as response, path.open("xb") as out:
            if not response.url.startswith("https://"):
                raise RuntimeError("Expected HTTPS")
            while chunk := response.read(1024*1024):
                if out.tell()+len(chunk)>limit:
                    raise RuntimeError("Oversize download")
                out.write(chunk)
        if not verified(path,digest):
            raise RuntimeError("Download digest mismatch")
        path.rename(target)


def install(source, ai):
    target = ROOT.parent/"detector"
    hashes = json.loads(Path("ops/desktop-hashes.json").read_text())
    ROOT.mkdir(parents=True,exist_ok=True)
    if not target.exists():
        if source is None:
            download("detector.zip",PACK,URL,2836933)
            with tempfile.TemporaryDirectory(dir=ROOT.parent) as tmp:
                folder=Path(tmp)
                with zipfile.ZipFile(ROOT/"detector.zip") as archive:
                    if sorted(archive.namelist()) != sorted(hashes):
                        raise SystemExit("Detector archive inventory mismatch")
                    for name in hashes:
                        if archive.getinfo(name).file_size > 10_000_000:
                            raise SystemExit("Unexpected detector size")
                        (folder/name).write_bytes(archive.read(name))
                return install(folder,ai)
        with tempfile.TemporaryDirectory(dir=ROOT.parent) as tmp:
            folder=Path(tmp)/"detector"
            folder.mkdir()
            for name, digest in hashes.items():
                src=source/name
                if not verified(src,digest):
                    raise SystemExit("Missing or altered detector file: "+name)
                shutil.copyfile(src,folder/name)
                if not verified(folder/name,digest):
                    raise SystemExit("Detector changed during copy")
            folder.rename(target)
    if target.is_symlink() or set(p.name for p in target.iterdir())!=set(hashes) or not all(verified(target/n,h) for n,h in hashes.items()):
        raise SystemExit("Installed detector does not match the release.")
    print("Detector verified")
    if ai:
        asset,digest=runtime_asset()
        download("runtime.tgz",digest,"https://github.com/ggml-org/llama.cpp/releases/download/b13743/"+asset,300_000_000)
        download("ollama-license",LICENSE,BLOBS+LICENSE,12000)
        download("ollama.gguf",MODEL,BLOBS+MODEL,986048512)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--models",type=Path)
    parser.add_argument("--no-ai",action="store_true")
    args=parser.parse_args()
    install(args.models,not args.no_ai)
