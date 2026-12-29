"""Verify launch and manual fallback against the running loopback desktop."""
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch
import sys
from scripts import demo_start

if __name__=="__main__":
    port=int(sys.argv[1])
    url=f"http://127.0.0.1:{port}/console#welcome"
    for ok in (True,False):
        out=StringIO()
        with patch.object(demo_start,"open_dashboard",return_value=ok) as launch, redirect_stdout(out):
            demo_start.when_ready(port,url)
        launch.assert_called_once_with(url)
        assert (url in out.getvalue())== (not ok)
    print("PASS readiness, browser dispatch and manual fallback URL")
