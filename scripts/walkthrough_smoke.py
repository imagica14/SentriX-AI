"""Test the packaged exercise using isolated Chrome profiles, offline."""
import base64
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path
from scripts.build_walkthrough import ROOT, render

chrome = shutil.which("google-chrome") or shutil.which("chromium") or "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
page = (ROOT / "docs/SentriX-Walkthrough.html").read_text()
assert page == render()
probe = """
const Q=id=>document.getElementById(id);
function check(ok,step){if(!ok){document.title=step;throw Error(step)}}
function fits(){check(document.documentElement.scrollWidth<=innerWidth+1,"overflow")}
check(Q("track").children.length===5 && Q("review").hidden,"start");
fits();
Q("play").click();
setTimeout(()=>{
 check(!Q("review").hidden && Q("count").textContent==="5 / 5","play");
 const options=document.querySelectorAll(".choices button");
 ["hypothesis","Good call","fifth"].forEach((word,i)=>{
  options[i].click();check(!Q("result").hidden && Q("verdict").textContent.includes(word),"choice");fits();
 });
 let saved=false;
 HTMLAnchorElement.prototype.click=function(){saved=this.href.startsWith("blob:") && this.download==="sentrix-exercise.txt"};
 Q("save").click();check(saved,"brief");
 Q("scrub").value=2;Q("scrub").dispatchEvent(new Event("input"));
 check(Q("review").hidden && Q("event").textContent.includes("E2"),"scrub");
 Q("skip").click();check(document.activeElement===Q("heading"),"focus");
 Q("reset").click();check(Q("review").hidden && Q("scrub").value==="1","reset");
 check(!performance.getEntriesByType("resource").length,"network");
 document.title="PASSED";
},4200);
"""
digest = base64.b64encode(hashlib.sha256(probe.encode()).digest()).decode()
instrumented = page.replace("script-src ", f"script-src 'sha256-{digest}' ").replace("</body>", f"<script>{probe}</script></body>")
for width in (390, 1366):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "exercise.html"
        path.write_text(instrumented)
        dom = subprocess.check_output([chrome, "--headless", "--disable-gpu", "--disable-background-networking",
            "--no-first-run", f"--user-data-dir={tmp}/profile", f"--window-size={width},920",
            "--virtual-time-budget=6000", "--dump-dom", path.as_uri()], stderr=subprocess.DEVNULL, timeout=25, text=True)
        assert "<title>PASSED</title>" in dom, dom.partition("<title>")[2][:64]
        print(width, "passed")
