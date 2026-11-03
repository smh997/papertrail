import ssl, certifi
from urllib import request
from pathlib import Path

PAPERS_DIR = Path(__file__).resolve().parent.parent / "papers"
_SSL_CTX = ssl.create_default_context(cafile=certifi.where())

def download_pdf(pdf_url: str, arxiv_id: str, dirpath: Path = PAPERS_DIR) -> str:
    dirpath.mkdir(parents=True, exist_ok=True)
    arxiv_id = arxiv_id.replace("/", "_")
    dest = dirpath / f"{arxiv_id}.pdf"
    req = request.Request(pdf_url, headers={"User-Agent": "PaperTrail/0.1"})
    with request.urlopen(req, context=_SSL_CTX) as resp, open(dest, "wb") as f:
        f.write(resp.read())
    return str(dest)