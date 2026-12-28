from io import BytesIO
import subprocess
import sys
import os
from pypdf import PdfReader
from backend.services.executive import document


def test_block_before_inference():
    result=subprocess.run([sys.executable,"-B","-c","import backend.main"],capture_output=True,
        text=True,env=dict(os.environ,SENTRIX_MODE="staging"),timeout=30)
    assert result.returncode and "CVE-2026-92786" in result.stderr
    assert "Loading SentriX" not in result.stdout


def test_multipage_text_only():
    hostile=") Tj ET /JavaScript ( <tag> & £"
    blocks=[("CASE HISTORY","tag"),(hostile,"body"),("A"*8000,"note"),("Final note","body")]
    pdf=document(blocks,31,"2026-01-01",False)
    pages=PdfReader(BytesIO(pdf),strict=True).pages
    assert len(pages)>1 and b"/JavaScript" not in pdf
    texts=[p.extract_text() for p in pages]
    assert hostile in texts[0] and "Final note" in texts[-1]
    for i,text in enumerate(texts,1):
        assert f"Page {i}" in text and "PRIVATE" in text
