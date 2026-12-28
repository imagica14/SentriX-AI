"""Local service readiness check. Print only aggregate response status."""
import json
import sys
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import URLError


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def probe():
    direct=build_opener(ProxyHandler({}),NoRedirect())
    for route,key,expected in [("health","status","healthy"),("ready","ready",True)]:
        try:
            with direct.open("http://127.0.0.1:8800/"+route,timeout=4) as response:
                data=json.loads(response.read(2048))
                if not isinstance(data,dict) or data.get(key)!=expected:
                    return False
        except (OSError,ValueError,URLError):
            return False
    return True


if __name__=="__main__":
    ok=probe()
    print(json.dumps(dict(service="sentrix",ready=ok)))
    sys.exit(0 if ok else 1)
