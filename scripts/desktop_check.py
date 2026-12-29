"""Run only against a disposable desktop session. Requires Playwright and Chrome."""
from playwright.sync_api import sync_playwright
import argparse


def check(port, ai):
    url=f"http://127.0.0.1:{port}"
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome")
        for width in (1366,390):
            p=browser.new_page(viewport={"width":width,"height":844})
            p.set_default_timeout(20000)
            external=[]
            def gate(route):
                if route.request.url.startswith(url+"/"):
                    return route.continue_()
                external.append(route.request.method)
                route.abort()
            p.route("**/*",gate)
            def visit(name):
                p.goto(url+"/console#"+name)
                p.locator("[data-section="+name+"]").first.wait_for(state="visible")
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            visit("welcome")
            if ai:
                visit("copilot")
                p.fill("#query","What should I check next?")
                with p.expect_response(lambda r:r.url.endswith("/copilot"),timeout=75000) as answer_response:
                    p.click("#ask")
                response=answer_response.value
                print("Copilot HTTP",response.status,flush=True)
                assert response.ok and response.json().get("followup"), "No generated follow-up"

                p.locator("#dialogue").filter(has_text="Suggested question").wait_for(timeout=75000)
                answer=p.inner_text("#dialogue")
                assert "Qwen" in answer and "Evidence ·" in answer
            visit("ingest")
            with p.expect_download() as flow:
                p.locator('#ingest a[href="/console/flow-template.csv"]').first.click()
            with p.expect_response(url+"/predict") as response:
                p.set_input_files("#csv",{"name":"flow.csv","mimeType":"text/csv","buffer":flow.value.path().read_bytes()})
            assert response.value.ok, response.value.status
            output=response.value.json()
            assert output["total_records"]==1 and output["results"][0]["predicted_family"]
            assert output["input_quality"]["incomplete_rows"]==0
            with p.expect_response(url+"/predict") as sparse:
                p.set_input_files("#csv",{"name":"sparse.csv","mimeType":"text/csv",
                                          "buffer":b"Dst Port,Protocol\n443,6\n80,NaN"})
            assert sparse.value.ok
            rows=sparse.value.json()["results"]
            assert [r["input_quality"]["observed"] for r in rows]==[2,1]
            p.locator("#notice").filter(has_text="2 of 2 flows need an input check").wait_for()
            assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            print("PASS sparse flow warning",width)
            visit("reports")
            with p.expect_download() as pdf:
                p.click("#brief")
            assert pdf.value.path().read_bytes().startswith(b"%PDF")
            visit("help")
            p.fill("#findHelp", "trust a prediction")
            topic = p.locator("#lessons > :visible").filter(has_text="Can I trust a prediction?")
            topic.locator("summary").click()
            topic.get_by_text("For an input warning", exact=False).wait_for()
            topic.locator("button").click()
            for selector, phrase in [("#validation","Still unknown"), ("#verifyCase","separate sign-in")]:
                if selector == "#verifyCase":
                    p.goto(url+"/console#cases")
                p.locator(selector+" summary").focus()
                p.keyboard.press("Enter")
                p.locator(selector).get_by_text(phrase, exact=False).first.wait_for()
                assert p.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            # Commit the first save but simulate a lost response in this browser.
            marker = f"Retry fixture {width}"
            saved = []
            def lose_response(route):
                response = route.fetch()
                assert response.ok
                saved.append(response.json()["entry"])
                route.abort()
            p.route(url+"/incidents/*/notes", lose_response, times=1)
            p.fill("#note",marker)
            with p.expect_event("requestfailed", predicate=lambda r:r.url.endswith("/notes")):
                p.click("#save")
            assert p.input_value("#note")==marker
            with p.expect_response(lambda r:r.url.endswith("/notes")) as retry:
                p.click("#save")
            assert saved == [retry.value.json()["entry"]]
            p.locator("#history p").filter(has_text=marker).wait_for()
            assert p.locator("#history p").filter(has_text=marker).count()==1
            print("PASS single note after lost response",width)
            assert not external
            print("PASS",width,"Qwen",ai,"family",output["results"][0]["predicted_family"],"PDF, help, zero external browser requests")
            p.close()
        browser.close()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,required=True)
    parser.add_argument("--no-ai",action="store_true")
    args=parser.parse_args()
    check(args.port,not args.no_ai)
