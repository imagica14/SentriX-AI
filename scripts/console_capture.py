"""Capture synthetic console screens only, on an isolated loopback port."""
from pathlib import Path
import os,socket,subprocess,tempfile,threading,time,sys
import uvicorn
from scripts.browser_smoke import CHROME
from scripts.replay_console import seed
from backend.services import database
from fastapi.responses import Response

def capture(out):
    out.mkdir(exist_ok=False,parents=True)
    with tempfile.TemporaryDirectory() as work,socket.socket() as sock:
        database.DATABASE_PATH=Path(work)/"demo.db"
        os.environ.pop("SENTRIX_FEED",None)
        app=seed()
        async def serve(scope,receive,send):
            if scope.get("path")=="/mobile":
                return await Response('<body style="margin:0"><iframe style="border:0" width="390" height="1460" src="/narrow"></iframe>',media_type="text/html")(scope,receive,send)
            if scope.get("path")=="/narrow":
                return await Response(Path("backend/console/index.html").read_text(),media_type="text/html")(scope,receive,send)
            if scope.get("path")=="/console.js":
                js=Path("backend/console/console.js").read_text()+"""
const ready=setInterval(()=>{
 if(!current)return;
 clearInterval(ready);
 if(location.hash==="#evidence"){navigate("evidence");}
 if(location.hash==="#copilot")$("prompts").children[1].click();
 if(location.hash==="#models")navigate("models");
},50);
"""
                return await Response(js,media_type="text/javascript")(scope,receive,send)
            return await app(scope,receive,send)
        sock.bind(("127.0.0.1",0))
        server=uvicorn.Server(uvicorn.Config(serve,log_level="error",access_log=False))
        thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.05)
            for view,w,h in [("welcome",1440,1120),("home",1440,1450),("copilot",1440,1100),("mobile",390,1460),("evidence",1366,2220),("models",1366,1500),("help",1440,2600),("ingest",1366,2500),("reports",1366,2450),("cases",1366,2400)]:
                subprocess.run([CHROME,"--headless","--disable-gpu","--run-all-compositor-stages-before-draw","--disable-background-networking","--no-first-run",
                    "--force-device-scale-factor=1","--force-prefers-reduced-motion","--user-data-dir="+work+"/profile",
                    "--window-size="+str(w)+","+str(h),"--virtual-time-budget=12000",
                    "--screenshot="+str((out/(view+".png")).resolve()),
                    f"http://127.0.0.1:{sock.getsockname()[1]}"+("/mobile" if view=="mobile" else "/console#"+view)],capture_output=True,timeout=45,check=True)
        finally:
            server.should_exit=True
            thread.join(timeout=5)

if __name__=="__main__":
    capture(Path(sys.argv[1]))
