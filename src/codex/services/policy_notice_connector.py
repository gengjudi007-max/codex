"""Conservative parser for archived official policy notices.

The parser consumes text already retrieved and archived by the approved document
connector. It does not fetch URLs, infer effective dates, or authorize publication.
"""
from __future__ import annotations

import re
from datetime import date

from codex.services.official_document_connector import validate_url

LABELS = {
    "标题": "title",
    "文件名称": "title",
    "发布机构": "issuing_body",
    "发文机关": "issuing_body",
    "发布日期": "publication_date",
    "发布时间": "publication_date",
    "施行日期": "effective_date",
    "生效日期": "effective_date",
    "实施日期": "effective_date",
    "文号": "document_number",
    "政策状态": "policy_status",
}
REQUIRED = ("title", "issuing_body", "publication_date")
DATE_FIELDS = {"publication_date", "effective_date"}
STATUS_TERMS = {
    "废止": "withdrawn",
    "失效": "withdrawn",
    "撤销": "withdrawn",
    "更正": "corrected",
    "修订": "revised",
    "现行有效": "active",
}


def _iso_date(value: str) -> str:
    value = value.strip()
    chinese = re.fullmatch(r"(\d{4})年(\d{1,2})月(\d{1,2})日", value)
    if chinese:
        return date(*map(int, chinese.groups())).isoformat()
    return date.fromisoformat(value).isoformat()


def parse_policy_notice(text: str, source_url: str, evidence_digest: str) -> dict:
    """Extract explicit metadata and all exact labelled quotations."""
    validate_url(source_url)
    if not isinstance(text, str) or not text.strip() or len(text) > 100_000:
        raise ValueError("Invalid policy notice text")
    if not isinstance(evidence_digest, str) or not re.fullmatch(r"[a-f0-9]{64}", evidence_digest):
        raise ValueError("Invalid evidence digest")

    pattern = re.compile(
        r"^\s*(" + "|".join(map(re.escape, LABELS)) + r")\s*[:：]\s*(.*?)\s*$"
    )
    fields: dict[str, str] = {}
    quote_lines: dict[str, list[str]] = {}
    conflicts: set[str] = set()
    invalid_fields: set[str] = set()
    issues: list[str] = []
    for line in text.splitlines():
        match = pattern.fullmatch(line)
        if not match:
            continue
        label, value = match.groups()
        key = LABELS[label]
        if not value:
            issues.append("empty:" + key)
            continue
        if key in DATE_FIELDS:
            try:
                value = _iso_date(value)
            except ValueError:
                invalid_fields.add(key)
                issues.append("invalid:" + key)
                continue
        if key in fields and fields[key] != value:
            conflicts.add(key)
        else:
            fields[key] = value
            quote_lines.setdefault(key, []).append(line)

    for key in conflicts:
        fields.pop(key, None)
        quote_lines.pop(key, None)
        issues.append("conflicting:" + key)

    for key in invalid_fields:
        fields.pop(key, None)
        quote_lines.pop(key, None)

    status = fields.get("policy_status")
    if status:
        normalized = STATUS_TERMS.get(status)
        if normalized is None:
            fields.pop("policy_status")
            quote_lines.pop("policy_status", None)
            issues.append("invalid:policy_status")
        else:
            fields["policy_status"] = normalized
    else:
        # Only explicit correction/withdrawal wording in labelled metadata is
        # recognized. Body-text keyword matches are intentionally not inferred.
        fields["policy_status"] = "unconfirmed"

    issues.extend("missing:" + key for key in REQUIRED if key not in fields)
    quotes = {
        key: lines[0] if len(lines) == 1 else list(lines)
        for key, lines in quote_lines.items()
    }
    return {
        "notice": {
            "title": fields.get("title"),
            "issuing_body": fields.get("issuing_body"),
            "publication_date": fields.get("publication_date"),
            "effective_date": fields.get("effective_date"),
            "document_number": fields.get("document_number"),
            "policy_status": fields.get("policy_status", "unconfirmed"),
        },
        "source_url": source_url,
        "evidence_digest": evidence_digest,
        "quotes": quotes,
        "issues": issues,
        "status": "review_required" if issues else "candidate",
        "verification_status": "needs_check",
        "publication_authorized": False,
    }
