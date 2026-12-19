"""Operator-approved public document retrieval; no arbitrary agent URLs."""
from __future__ import annotations

import hashlib
import io
import re
import time
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.parse import urlsplit


OFFICIAL_DOMAINS = (
    "gov.cn", "sse.com.cn", "szse.cn", "hkexnews.hk", "cninfo.com.cn",
)
MAX_BYTES = 2_000_000
MAX_TEXT = 100_000


def validate_url(url: str) -> str:
    if not isinstance(url, str) or len(url) > 2048 or any(c.isspace() for c in url):
        raise ValueError("Invalid document URL")
    parsed = urlsplit(url)
    host = parsed.hostname or ""
    if (parsed.scheme != "https" or parsed.username or parsed.password
            or parsed.port not in (None, 443) or parsed.fragment
            or not any(host == domain or host.endswith("." + domain) for domain in OFFICIAL_DOMAINS)):
        raise PermissionError("Document URL is outside the approved public domains")
    return url


def decode_official_text(body: bytes, content_type: str = "") -> str:
    """Decode explicit Chinese encodings without requests' ISO-8859-1 default."""
    charset = re.search(r"charset\s*=\s*[\x22\x27]?([a-zA-Z0-9_-]+)", content_type, re.I)
    if charset is None:
        head = body[:4096].decode("ascii", errors="ignore")
        charset = re.search(r"charset\s*=\s*[\x22\x27]?([a-zA-Z0-9_-]+)", head, re.I)
    if body.startswith(b"\xef\xbb\xbf"):
        return body.decode("utf-8-sig")
    if charset:
        encoding = charset.group(1).lower()
        if encoding in {"utf-8", "utf8", "gbk", "gb2312", "gb18030", "big5", "ascii"}:
            return body.decode(encoding)
        raise ValueError("Unsupported explicit document charset")
    for encoding in ("utf-8", "gb18030"):
        try:
            return body.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Document encoding could not be decoded")


class _HTMLText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript"}:
            self.hidden += 1
        elif not self.hidden and tag in {"p", "div", "br", "tr", "li", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"}:
            self.hidden = max(0, self.hidden - 1)
        elif not self.hidden and tag in {"p", "div", "tr", "li", "h1", "h2", "h3"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


class OfficialDocumentConnector:
    def __init__(self, session=None):
        if session is None:
            import requests
            session = requests.Session()
        self.session = session
        self.session.trust_env = False

    def fetch(self, url: str, *, authorized: bool = False):
        if authorized is not True:
            raise PermissionError("Explicit public document authorization required")
        validate_url(url)
        started = time.monotonic()
        with self.session.get(url, timeout=(5, 10), stream=True,
                              allow_redirects=False,
                              headers={"User-Agent": "CodexNewsroom/3.0",
                                       "Accept": "text/html,text/plain,application/pdf"}) as response:
            if response.status_code != 200:
                raise RuntimeError("Document retrieval failed: HTTP " + str(response.status_code))
            content_type = response.headers.get("Content-Type", "")
            mime = content_type.split(";")[0].strip().lower()
            if mime not in {"text/html", "text/plain", "application/pdf"}:
                raise ValueError("Unsupported document format")
            chunks = bytearray()
            for chunk in response.iter_content(chunk_size=16384):
                if time.monotonic() - started > 30 or len(chunks) + len(chunk) > MAX_BYTES:
                    raise ValueError("Document retrieval budget exceeded")
                chunks.extend(chunk)
            body = bytes(chunks)
        if mime == "application/pdf":
            from pypdf import PdfReader
            reader = PdfReader(io.BytesIO(body))
            if len(reader.pages) > 50:
                raise ValueError("PDF page budget exceeded")
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            decoded = decode_official_text(body, content_type)
            if mime == "text/html":
                parser = _HTMLText()
                parser.feed(decoded)
                text = " ".join(parser.parts)
            else:
                text = decoded
        text = text.strip()
        if not text or len(text) > MAX_TEXT:
            raise ValueError("Empty or oversized extracted document")
        return {"source": url, "url": url, "date": "", "text": text,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "raw_sha256": hashlib.sha256(body).hexdigest(), "raw_body": body,
                "verification_status": "needs_check", "mime_type": mime}


