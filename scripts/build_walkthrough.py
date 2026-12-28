"""Package the fixed exercise as one offline HTML file with hashed CSP."""
import base64
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render():
    source = ROOT / "walkthrough"
    page = (source / "index.html").read_text()
    for kind, name in [("style", "story.css"), ("script", "story.js")]:
        body = (source / name).read_text()
        digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
        page = page.replace(f"{kind}-src 'self'", f"{kind}-src 'sha256-{digest}'")
        if kind == "style":
            page = page.replace('<link rel="stylesheet" href="story.css">', f"<style>{body}</style>")
        else:
            page = page.replace('<script defer src="story.js"></script>', "")
            page = page.replace("</body>", f"<script>{body}</script></body>")
    return page


if __name__ == "__main__":
    (ROOT / "docs/SentriX-Walkthrough.html").write_text(render())
