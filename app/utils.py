import ssl, certifi
from urllib.request import HTTPRedirectHandler, build_opener, HTTPSHandler, Request
from pathlib import Path
from urllib.parse import urlsplit
from urllib.error import HTTPError
import re

PAPERS_DIR = Path(__file__).resolve().parent.parent / "papers"
MAX_BYTES = 50 * 1024 * 1024
_SSL_CTX = ssl.create_default_context(cafile=certifi.where())

class SafeRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_allowed_url(newurl):
            raise HTTPError(newurl, code, f"Blocked redirect to {newurl}", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

opener = build_opener(
    HTTPSHandler(context=_SSL_CTX),
    SafeRedirectHandler()
)

ALLOWED_HOSTS = {"arxiv.org", "export.arxiv.org"}

def is_allowed_url(url: str) -> bool:
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return False
    return (
        parts.scheme == "https"
        and parts.hostname in ALLOWED_HOSTS
        and port is None
        and parts.username is None
    )

def download_pdf(pdf_url: str, arxiv_id: str, dirpath: Path = PAPERS_DIR) -> str:
    if not is_allowed_url(pdf_url):
        raise ValueError(f"Blocked URL: {pdf_url}")
    arxiv_id = arxiv_id.replace("/", "_")
    if not bool(re.fullmatch(r"[a-zA-Z0-9._-]+", arxiv_id)):
        raise ValueError(f"Invalid arxiv id: {arxiv_id}")
    dirpath.mkdir(parents=True, exist_ok=True)
    dest = dirpath / f"{arxiv_id}.pdf"
    with opener.open(pdf_url, timeout=30) as resp:
        data = resp.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("File too large")
        with open(dest, "wb") as f:
            f.write(data)
    return str(dest)