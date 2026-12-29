"""Optional Chrome regression against a disposable local session only."""
import sys
from playwright.sync_api import sync_playwright


def check(port):
    url=f"http://127.0.0.1:{port}"
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel="chrome")
        for width in (1366,390):
            p=b.new_page(viewport={"width":width,"height":844})
            p.set_default_timeout(12000)
            p.goto(url+"/console#ingest")
            box=p.locator("#requireComplete")
            box.wait_for()
            assert not box.is_checked()
            box.check()
            with p.expect_response(url+"/predict?require_complete=true") as response:
                p.set_input_files("#csv",{"name":"partial.csv","mimeType":"text/csv","buffer":b"Dst Port\n80"})
            assert response.value.status==422
            p.locator("#notice").filter(has_text="77 required columns missing").wait_for()
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            with p.expect_download() as sample:
                p.locator('#ingest a[href="/console/flow-template.csv"]').first.click()
            with p.expect_response(url+"/predict?require_complete=true") as response:
                p.set_input_files("#csv",{"name":"complete.csv","mimeType":"text/csv","buffer":sample.value.path().read_bytes()})
            assert response.value.ok and response.value.json()["input_quality"]["incomplete_rows"]==0
            box.uncheck()
            with p.expect_response(url+"/predict") as response:
                p.set_input_files("#csv",{"name":"impossible.csv","mimeType":"text/csv","buffer":b"Protocol\n256"})
            assert response.value.status==422
            p.locator("#notice").filter(has_text="0 to 255").wait_for()
            print("PASS",width,"strict rejection, corrected upload, impossible protocol")
            p.close()
        b.close()


if __name__=="__main__":
    check(int(sys.argv[1]))
