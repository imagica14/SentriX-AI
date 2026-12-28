"""Open a desktop browser only after this process serves its loopback UI."""
import http.client
import os
import subprocess
import sys
import threading
import time
import webbrowser

import uvicorn


def open_dashboard(url):
    if sys.platform == "darwin":
        if subprocess.run(["/usr/bin/open", url], check=False).returncode == 0:
            return True
    return webbrowser.open_new_tab(url)


def when_ready(port, url):
    for _ in range(30):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
        try:
            connection.request("GET", "/console")
            if connection.getresponse().status == 200:
                break
        except OSError:
            pass
        finally:
            connection.close()
        time.sleep(0.2)
    else:
        print("Dashboard did not respond yet. Check the startup log.", flush=True)
        return
    try:
        if open_dashboard(url):
            return
    except (OSError, webbrowser.Error):
        pass
    print(f"Open this address manually in your browser: {url}", flush=True)


class DemoServer(uvicorn.Server):
    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if self.started:
            port = self.config.port
            url = f"http://127.0.0.1:{port}/console#welcome"
            print(f"Open {url} · Stop with Ctrl+C", flush=True)
            if self.auto_open and os.getenv("SENTRIX_NO_BROWSER") != "1":
                threading.Thread(target=when_ready, args=(port, url), daemon=True).start()


def start(app, port, *, browser=False):
    server = DemoServer(uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False))
    server.auto_open = browser or sys.stdout.isatty()
    server.run()
