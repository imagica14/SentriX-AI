import pytest
from backend.ingestion.parsers.zeek_parser import parse_zeek_file


@pytest.mark.parametrize("method,status", [("GET","200"),("HEAD","404"),("get!","200"),("GET","999")])
def test_http_privacy(tmp_path, method, status):
    path = tmp_path / "http.log"
    path.write_text("#fields\tts\tuid\tid.orig_h\tid.orig_p\tid.resp_h\tid.resp_p\tmethod\thost\turi\tstatus_code\tcookie\tpassword\n"
                    f"1734000000\tC1\t192.0.2.1\t12345\t192.0.2.2\t80\t{method}\tLAB.Example.\t/?q=CANARY\t{status}\tCANARY\tCANARY\n")
    if method == "get!" or status == "999":
        with pytest.raises(ValueError, match="Invalid HTTP"):
            parse_zeek_file(path)
        return
    event, = parse_zeek_file(path)
    assert (event.category, event.domain, event.status) == (method, "lab.example", status)
    assert "CANARY" not in repr(event)
