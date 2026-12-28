"""Launch a loopback-only UI after the server has bound its own socket."""
import os
import subprocess
import sys
import threading
import uvicorn
import webbrowser


def open_dashboard(url):
    if sys.platform == "darwin":
        if subprocess.run(["/usr/bin/open", url], check=False).returncode == 0:
            return
    webbrowser.open_new_tab(url)


class DemoServer(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            url = f"http://127.0.0.1:{self.config.port}/console#welcome"
            print(f"Open {url} · Stop with Ctrl+C",flush=True)
            if sys.stdout.isatty() and os.getenv("SENTRIX_NO_BROWSER")!="1":
                threading.Thread(target=open_dashboard,args=(url,),daemon=True).start()


def start(app, port):
    DemoServer(uvicorn.Config(app,host="127.0.0.1",port=port,access_log=False)).run()
