"""Disposable synthetic desktops only. Start two clean instances before testing."""
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import json
import sys
from uuid import uuid4


def check(a, b):
    assert a != b and 8765 not in (a,b)
    def call(port, path, payload=None):
        c = HTTPConnection("127.0.0.1", port, timeout=25)
        try:
            c.request("POST" if payload else "GET", path,
                      json.dumps(payload) if payload else None, {"Content-Type":"application/json"})
            r = c.getresponse()
            return r.status, json.loads(r.read())
        finally:
            c.close()

    key = uuid4().hex
    note = dict(text="Synthetic "+key, kind="observation", request_id=key)
    path = "/incidents/1/notes"

    def count(port, case):
        status, data = call(port, f"/incidents/{case}/report")
        assert status == 200 and data["incident_id"] == case
        return sum(h.get("notes") == note["text"] for h in data["history"])

    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda _:call(a,path,note), range(12)))
    assert all(s == 200 for s,_ in answers) and len({r["entry"] for _,r in answers}) == 1
    assert call(a,path,dict(note,text="changed"))[0] == 409
    assert call(a,"/incidents/2/notes",note)[0] == 409
    assert count(a,1)==1 and count(a,2)==count(b,1)==0
    assert call(b,path,note)[0]==200 and count(b,1)==1
    assert call(b,path,dict(kind="observation",text="Legacy"))[0]==200
    print("PASS retries, conflicts, case separation, workspace separation, legacy note", flush=True)

    # Incomplete bodies model abandoned local uploads. Wait for admission via Expect.
    held = []
    try:
        for _ in range(4):
            c = HTTPConnection("127.0.0.1", a, timeout=25)
            held.append(c)
            c.putrequest("POST", path)
            c.putheader("Content-Length","32")
            c.putheader("Content-Type","application/json")
            c.putheader("Expect","100-continue")
            c.endheaders()
            assert c.sock.makefile("rb").readline().startswith(b"HTTP/1.1 100")
        assert call(a,path,note)[0]==429
        assert call(a,"/ready")[0]==call(b,path,note)[0]==200
        held.pop().close()
        import time
        for _ in range(30):
            if call(a,path,note)[0]==200:
                break
            time.sleep(.05)
        else:
            raise AssertionError("Disconnected slot not released")
        for c in held:
            assert c.getresponse().status==408
    finally:
        for c in held:
            c.close()
    assert call(a,path,note)[0]==200 and count(a,1)==1
    print("PASS admission, read availability, disconnect, timeout and recovery")


if __name__=="__main__":
    check(int(sys.argv[1]),int(sys.argv[2]))
