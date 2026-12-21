"""Bounded, review-only extraction of explicit HTML table headers and cells."""
from html.parser import HTMLParser
from codex.services.land_notice_parser import parse_grouped_table_rows


class _Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.table = self.row = self.cell = None

    def handle_starttag(self, tag, attrs):
        # Fail closed for explicit visibility markers anywhere in the document.
        # HTMLParser does not implement browser ancestor or CSS semantics.
        if tag in ("template", "noscript") and self.table is None:
            raise ValueError("Inert document content requires review")
        if any(sum(name == key for name, _ in attrs) > 1
               for key in ("hidden", "aria-hidden", "style")):
            raise ValueError("Duplicate visibility attribute")
        if any(name == "hidden" or (name == "aria-hidden" and
               (value or "").strip().lower() == "true")
               for name, value in attrs):
            raise ValueError("Hidden table content")
        # Do not interpret CSS without a browser; inline styles require review.
        if any(name == "style" and (value or "").strip() for name, value in attrs):
            raise ValueError("Inline style in table requires review")
        if tag == "table":
            if self.table is not None or len(self.tables) >= 20:
                raise ValueError("Nested table or table budget exceeded")
            self.table = []
        elif self.table is not None:
            if tag == "tr":
                if self.row is not None or len(self.table) >= 108:
                    raise ValueError("Invalid row or row budget")
                self.row = []
            elif tag in ("th", "td"):
                if self.row is None or self.cell is not None or len(self.row) >= 64:
                    raise ValueError("Invalid cell")
                values = dict(attrs)
                if any(sum(name == key for name, _ in attrs) > 1
                       for key in ("rowspan", "colspan")):
                    raise ValueError("Duplicate span attribute")
                spans = []
                for key in ("rowspan", "colspan"):
                    value = values.get(key, "1")
                    if not value or not value.isascii() or not value.isdecimal() or len(value) > 2:
                        raise ValueError("Invalid span")
                    spans.append(int(value))
                self.cell = [tag, spans[0], spans[1], []]
            elif tag in ("script", "style", "template", "noscript"):
                raise ValueError("Active content in table")
            elif tag == "br" and self.cell is not None:
                self.cell[3].append(" ")

    def handle_startendtag(self, tag, attrs):
        # HTML void syntax cannot close structural table elements.
        if tag in ("table", "tr", "th", "td", "thead", "tbody", "tfoot"):
            raise ValueError("Self-closing table structure")
        super().handle_startendtag(tag, attrs)

    def handle_data(self, data):
        if self.cell is not None:
            self.cell[3].append(data)

    def handle_endtag(self, tag):
        if self.table is None:
            return
        if tag in ("th", "td"):
            if self.cell is None or self.cell[0] != tag:
                raise ValueError("Unmatched cell")
            kind, rs, cs, parts = self.cell
            self.row.append((kind, rs, cs, "".join(parts)))
            self.cell = None
        elif tag == "tr":
            if self.row is None or self.cell is not None or not self.row:
                raise ValueError("Unclosed or empty row")
            self.table.append(self.row)
            self.row = None
        elif tag == "table":
            if self.row is not None or self.cell is not None:
                raise ValueError("Unclosed table row")
            self.tables.append(self.table)
            self.table = None


def extract_html_tables(html: str) -> list:
    """Return review-only table records, retaining decoded cell text and spans.

    Explicit th headers only; ambiguous td headers and merged body cells fail
    closed. No network access, parcel attribution or publication authorization.
    """
    if not isinstance(html, str) or len(html) > 1000000:
        raise ValueError("HTML budget exceeded")
    parser = _Tables()
    parser.feed(html)
    parser.close()
    if parser.table is not None:
        raise ValueError("Unclosed table")
    results = []
    for index, table in enumerate(parser.tables):
        headers, rows = [], []
        for row in table:
            if all(c[0] == "th" for c in row) and not rows:
                headers.append([(c[3], c[1], c[2]) for c in row])
            elif all(c[0] == "td" and c[1:3] == (1, 1) for c in row):
                rows.append([c[3] for c in row])
            else:
                raise ValueError("Ambiguous table row")
        if not headers or not rows:
            raise ValueError("Missing explicit headers or data")
        results.append({"table_index": index, "headers": headers,
                        "rows": parse_grouped_table_rows(headers, rows),
                        "status": "review_required", "publication_authorized": False})
    return results


def extract_archived_html_tables(body: bytes, *, expected_sha256: str,
                                 source_url: str, content_type: str = "text/html") -> list:
    """Bind review records to verified raw bytes, not a re-encoded text digest."""
    import hashlib
    from codex.services.official_document_connector import (
        MAX_BYTES, decode_official_text, validate_url,
    )

    validate_url(source_url)
    if not isinstance(body, bytes) or not body or len(body) > MAX_BYTES:
        raise ValueError("Invalid archived HTML body")
    if content_type.split(";")[0].strip().lower() != "text/html":
        raise ValueError("Expected archived HTML")
    digest = hashlib.sha256(body).hexdigest()
    if digest != expected_sha256:
        raise ValueError("Archived source fingerprint mismatch")
    records = extract_html_tables(decode_official_text(body, content_type))
    for record in records:
        record["source_url"] = source_url
        record["raw_sha256"] = digest
        record["evidence_kind"] = "decoded_html_table"
    return records
