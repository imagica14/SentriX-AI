"""Task regression for a disposable desktop session. No real inputs or users."""
from playwright.sync_api import sync_playwright, expect
import sys


def check(port):
    base=f"http://127.0.0.1:{port}"
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="chrome")
        for width in (1366,390):
            page=browser.new_page(viewport=dict(width=width,height=844),reduced_motion="reduce")
            page.set_default_timeout(12000)
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            def nav(name):
                btn=page.locator(f'[data-nav="{name}"]').first
                if width<600 and page.locator("#menu").get_attribute("aria-expanded")=="false":
                    page.click("#menu")
                btn.click()
            def fits():
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
            page.goto(base+"/console#welcome")
            expect(page.locator("#tryFlow")).to_be_visible()
            fits()
            expect(page.locator("#launch")).to_be_enabled()
            page.focus("#launch")
            page.keyboard.press("Tab")
            expect(page.locator("#tryFlow")).to_be_focused()
            expect(page.locator("#tryFlow")).to_have_css("outline-style", "solid")
            assert page.locator("#welcome").evaluate("e=>e.getAnimations({subtree:true}).length===0")
            page.locator("#tryFlow").press("Enter")
            with page.expect_download() as dl:
                page.locator("#ingest a[download]").click()
            sample=dl.value.path().read_bytes()
            def submit(data):
                with page.expect_response(base+"/predict") as r:
                    page.set_input_files("#csv",dict(name="fixture.csv",mimeType="text/csv",buffer=data))
                return r.value
            row=submit(sample).json()["results"][0]
            assert row["predicted_family"]=="Benign"
            expect(page.locator("#flowLink")).to_contain_text("No incident is linked")
            expect(page.locator("#flowScore")).to_contain_text("Family confidence")
            assert row["review_required"]
            expect(page.locator("#flowWarning")).to_contain_text("uncertainty")
            expect(page.locator("#flowResult")).to_be_focused()
            fits()
            page.click("#flowAction")
            expect(page.locator("#guide")).to_be_visible()
            page.locator("#graph button").last.click()
            expect(page.locator("#ref")).not_to_be_empty()
            nav("copilot")
            page.fill("#query","What should I check next?")
            with page.expect_response(lambda r:r.url.endswith("/copilot"),timeout=75000) as answer:
                page.click("#ask")
            assert answer.value.json()["followup"]
            expect(page.locator("#dialogue")).to_contain_text("Evidence ·")
            expect(page.locator("#dialogue")).to_contain_text("Qwen")
            nav("reports")
            with page.expect_download() as pdf:
                page.click("#brief")
            assert pdf.value.path().read_bytes().startswith(b"%PDF")
            nav("ingest")
            assert submit(b"Dst Port,Protocol\n80,6\n443,17").ok
            page.select_option("#flowChoice","1")
            expect(page.locator("#flowHeading")).to_contain_text("Record 2")
            expect(page.locator("#flowWarning")).to_contain_text("2 of 78")
            fits()
            assert submit(b"Protocol\n256").status==422
            expect(page.locator("#flowResult")).to_be_hidden()
            assert not errors,errors
            print("PASS",width,"score, separate guided evidence, Qwen, PDF, batch, rejection")
            page.close()
        browser.close()


if __name__=="__main__":
    check(int(sys.argv[1]))
