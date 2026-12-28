"""Exercise only the public synthetic walkthrough with disposable Chrome contexts."""
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://imagica14.github.io/SentriX-AI/"
expected = Path("docs/SentriX-Walkthrough.html").read_bytes()
with sync_playwright() as runner:
    browser = runner.chromium.launch(channel="chrome", headless=True)
    for width in (390, 1366):
        page = browser.new_page(viewport={"width": width, "height": 900}, accept_downloads=True)
        requests, errors = [], []
        page.on("request", lambda req: requests.append(req.url))
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        response = page.goto(URL)
        assert response.status == 200 and response.body() == expected
        page.locator("#play").click()
        page.locator("#review").wait_for(state="visible", timeout=8000)
        page.get_by_text("Verify with the owner", exact=True).click()
        assert "Good call" in page.locator("#verdict").inner_text()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        with page.expect_download() as event:
            page.locator("#save").click()
        brief = event.value
        assert brief.suggested_filename == "sentrix-exercise.txt"
        body = brief.path().read_text()
        assert all(word in body for word in ("E1–E4", "E5", "Verify with the owner", "unknown"))
        page.locator("#reset").click()
        assert page.locator("#review").is_hidden()
        assert requests == [URL] and not errors, (requests, errors)
        page.context.close()
        print(width, "passed, verified case brief and single document request")
    browser.close()
