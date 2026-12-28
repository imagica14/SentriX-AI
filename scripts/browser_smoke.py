"""Isolated loopback browser test. No prod database, remote service or existing profile."""
from pathlib import Path
import os
import socket
import subprocess
import tempfile
import threading
import time

import uvicorn
from fastapi.responses import Response

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CHECK = r"""
(async()=>{
 const wait=async test=>{for(let i=0;i<300;i++){if(test())return;await new Promise(r=>setTimeout(r,50))}throw Error("timed out "+view+" "+test.toString().slice(0,55))};
 await wait(()=>current?.incident_id===3);
 if(!$("mode").textContent.includes("Synthetic"))throw Error("Expected synthetic database");
 if($("openCount").textContent!=="3"||$("total").textContent!=="3")throw Error("Overview counts");
 const go=id=>document.querySelector('[data-nav="'+id+'"]').click();
 const visible=id=>$(id).getClientRects().length>0;
 const fit=()=>{if(document.documentElement.scrollWidth>window.innerWidth+1)throw Error("Overflow in "+view)};
 fit();if(!visible("welcome")||visible("home"))throw Error("Welcome isolation");
 if(!visible("rail"))$("menu").click();
 go("home");if(!visible("home")||location.hash!=="#home")throw Error("Route");
 history.back();await wait(()=>visible("welcome"));
 go("help");fit();
 $("findHelp").value="firewall";$("findHelp").dispatchEvent(new Event("input"));
 if(!Array.from($("lessons").children).some(el=>!el.hidden&&el.textContent.includes("BLOCKED")))throw Error("Help search");
 for(const [i,format] of [[4,"json"],[5,"linux"],[6,"windows"],[7,"firewall"],[8,"network"],[9,"zeek"]]){
  const file=lessons[i][4],sample=lessons[i][5];
  if(format==="json"){if(!JSON.parse(sample)[0].event_id)throw Error("JSON sample");continue}
  const data=new FormData();data.append("file",new File([sample+"\n"],file));
  const response=await api("/evidence/preview/"+format+"?zone=UTC&year=2026","POST",data);
  if(response.events.length!==1)throw Error("Bad sample "+format);
 }
 const template=await (await fetch("/console/flow-template.csv")).text();
 if(template.trim().split(/\r?\n/)[0].split(",").length!==78)throw Error("Flow template");
 go("copilot");$("prompts").children[1].click();
 await wait(()=>$("dialogue").textContent.includes("Evidence · "));
 if(!$("dialogue").textContent.includes("innocent mistake"))throw Error("Copilot");
 go("welcome");
 $("launch").click();await wait(()=>visible("guide")&&visible("network"));
 $("scrub").value="2";$("scrub").dispatchEvent(new Event("input"));
 if($("timeline").children.length!==2)throw Error("Timeline seek");
 fit();$("nextStep").click();await wait(()=>visible("questions")&&$("answer").textContent.includes("Stale credentials"));
 $("nextStep").click();if(!visible("note"))throw Error("Notebook step");
 $("nextStep").click();if(!visible("brief"))throw Error("Report step");
 $("nextStep").click();if(!visible("home")||visible("guide"))throw Error("Guide end");
 $("filter").value="SSH";$("filter").dispatchEvent(new Event("input"));
 if($("queue").children.length!==1)throw Error("Filter");
 $("filter").value="";$("filter").dispatchEvent(new Event("input"));
 go("models");if(!visible("benchBars"))throw Error("Charts");fit();
 $("experiment").closest("details").open=true;
 if($("experiment").options.length!==3)throw Error("Missing evaluations");
 $("experiment").selectedIndex=1;$("experiment").dispatchEvent(new Event("change"));
 if(!$("scores").textContent.includes("XGB"))throw Error("Comparison selection failed");
 go("evidence");fit();
 const node=$("network").querySelector('[role="button"]');
 if(!node||!$("network").querySelector("path"))throw Error("Missing relationship graph");
 node.dispatchEvent(new KeyboardEvent("keydown",{key:"Enter"}));
 if(!$("ref").textContent.includes("Linked observation"))throw Error("Graph selection failed");
 $("graph").querySelector("button").click();
 if(!$("ref").textContent.includes("linux"))throw Error("No reference");
 $("questions").children[2].click();
 await wait(()=>$("answer").textContent.includes("Stale credentials"));
 $("tier").value="3";$("tier").dispatchEvent(new Event("change"));
 await wait(()=>current.triage.points.asset===16);
 go("ingest");fit();if(!visible("attach"))throw Error("Evidence upload");
 const transfer=new DataTransfer();
 transfer.items.add(new File([JSON.stringify([{event_id:"browser",source_type:"linux",log_source:"synthetic",username:"fixture",timestamp:"2026-01-10T09:07:00Z"}])],"test.json",{type:"application/json"}));
 $("events").files=transfer.files;$("events").dispatchEvent(new Event("change"));
 await wait(()=>!$("preview").hidden);
 $("link").click();await wait(()=>current.linked.length===2);
 go("cases");fit();
 $("snapshot").click();await wait(()=>current.history.some(e=>e.action==="assessment"));
 $("note").value="Synthetic browser verification";$("decision").value="FALSE_POSITIVE";$("review").click();
 await wait(()=>current.status==="FALSE_POSITIVE");
 $("snapshot").click();await wait(()=>current.assessment_changes.length===1);
 if(!$("history").textContent.includes("analyst rejected"))throw Error("Missing assessment change");
 go("evidence");$("replay").click();await wait(()=>$("timeline").children.length===6);
 displayEvidence({model_evidence:{scope:"specialist",method:"FOREST_PATH_DELTA",verified:true,units:"probability",features:[{feature:"Synthetic feature",contribution:-.25}],base:.75,total:.5,remainder:0}});
 if(!$("xai").textContent.includes("-0.2500")||!$("xai").textContent.includes("probability"))throw Error("Specialist attribution");
 go("models");$("metrics").open=true;
 plotHistory([{time:"2026-01-10 09:10:00",rows:100,review:.3,mean:null,abstained:1}]);
 if($("trend").querySelector("progress").value!==.3)throw Error("Trend scale");
 $("measure").value="mean";
 plotHistory([{time:"2026-01-10 09:10:00",rows:100,review:.3,mean:null,abstained:1}]);
 if(!$("trend").textContent.includes("Unavailable")||$("trend").querySelector("progress"))throw Error("Missing confidence");
 if(window.innerWidth!==EXPECTED_WIDTH)throw Error("Unexpected width "+window.innerWidth);
 if(document.documentElement.scrollWidth>window.innerWidth+1)throw Error("Viewport overflow "+window.innerWidth+"/"+document.documentElement.scrollWidth);
 go("reports");fit();
 let exported;
 const original=URL.createObjectURL;
 URL.createObjectURL=blob=>{exported=blob;return original(blob)};
 HTMLAnchorElement.prototype.click=function(){if(!this.download.endsWith(".json"))throw Error("Missing download")};
 $("export").click();
 const report=JSON.parse(await exported.text());
 if(report.status!=="FALSE_POSITIVE"||report.report_version!==2||!report.executive_summary)throw Error("Bad report");
 let printed=false;window.print=()=>{printed=true};$("print").click();if(!printed)throw Error("Print command");
 window.top.document.title="SENTRIX_TEST_PASSED";
})().catch(e=>window.top.document.title="TEST_ERROR "+e.message);
"""


def run(directory,width):
    from backend.services import database
    from scripts.replay_console import seed
    database.DATABASE_PATH = directory / "test.db"
    os.environ.pop("SENTRIX_FEED", None)
    app = seed()

    async def instrumented(scope, receive, send):
        if scope.get("path") == "/narrow-test":
            await Response(f'<html><head><title>Testing</title></head><body><iframe width="{width}" height="900" src="/test-content"></iframe></body></html>',media_type="text/html")(scope,receive,send)
        elif scope.get("path") == "/test-content":
            await Response(Path("backend/console/index.html").read_text(), media_type="text/html")(scope,receive,send)
        elif scope.get("path") == "/console.js":
            source = Path("backend/console/console.js").read_text()
            await Response(source + CHECK.replace("EXPECTED_WIDTH",str(width)), media_type="text/javascript")(scope, receive, send)
        else:
            await app(scope, receive, send)

    with socket.socket() as listener:
        listener.bind(("127.0.0.1",0))
        port = listener.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(instrumented, log_level="error", access_log=False))
        thread = threading.Thread(target=server.run, kwargs=dict(sockets=[listener]), daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.05)
            result=subprocess.run([os.getenv("CHROME_BIN",CHROME),"--headless",f"--window-size={width},900","--disable-background-networking",
                "--no-first-run","--user-data-dir="+str(directory/"profile"),"--virtual-time-budget=30000",
                "--dump-dom",f"http://127.0.0.1:{port}/"+("narrow-test" if width<500 else "console")], capture_output=True, text=True, timeout=50)
            if "<title>SENTRIX_TEST_PASSED</title>" not in result.stdout:
                raise RuntimeError(result.stdout.partition("<title>")[2].partition("</title>")[0][:120])
            print("Browser workflow passed",width)
        finally:
            server.should_exit=True
            thread.join(timeout=5)


if __name__=="__main__":
    for width in (1366,390):
        with tempfile.TemporaryDirectory() as tmp:
            run(Path(tmp),width)
