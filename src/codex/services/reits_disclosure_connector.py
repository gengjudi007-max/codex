"""Conservative parser for archived public REIT disclosure text.

This module never fetches URLs. Callers must obtain bytes through the approved
source gateway and supply the exact URL and independently computed SHA-256.
Every extracted value remains review-only and retains its source quotation.
"""
from __future__ import annotations

import hashlib
import re
from typing import Dict, List, Optional
from urllib.parse import urlsplit

OFFICIAL_HOSTS = {
    "sse.com.cn", "sseinfo.com", "szse.cn", "cninfo.com.cn", "bse.cn",
}
METRICS = {
    "occupancy_rate": ("出租率", "租赁率", "物业出租率"),
    "rental_income": ("租金收入", "租赁收入", "物业租金收入"),
    "distributable_amount": ("可供分配金额", "可供分配收益"),
    "distribution_per_10_units": ("每10份基金份额分配金额", "每10份分配金额"),
    "gross_floor_area": ("可供出租面积", "可出租面积", "总建筑面积"),
    "average_rent": ("平均租金", "单位租金"),
}
_LABELS = sorted(
    ((label, key) for key, labels in METRICS.items() for label in labels),
    key=lambda item: len(item[0]), reverse=True,
)
_NUMBER = r"([+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)"
_UNIT = r"(亿元|万元|元/平方米/月|元/平方米|元/㎡/月|元/㎡|平方米|万平方米|%|％|元)?"
_VALUE_RE = re.compile(_NUMBER + r"\s*" + _UNIT)


def validate_official_reits_url(source_url: str) -> str:
    """Return normalized host or reject non-HTTPS/non-official URL."""
    if not isinstance(source_url, str) or len(source_url) > 2048:
        raise ValueError("invalid source URL")
    parsed = urlsplit(source_url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if (parsed.scheme != "https" or not host or parsed.username or parsed.password
            or parsed.port not in (None, 443)
            or not any(host == item or host.endswith("." + item) for item in OFFICIAL_HOSTS)):
        raise ValueError("source URL is not an approved official REIT disclosure host")
    return host


def parse_reits_disclosure(
    body: bytes,
    *,
    fund_code: str,
    reporting_period: str,
    source_url: str,
    expected_sha256: str,
) -> Dict[str, object]:
    """Extract explicit metric/value pairs from archived text; never infer missing data."""
    validate_official_reits_url(source_url)
    if not isinstance(body, bytes) or not body:
        raise ValueError("document body must be non-empty bytes")
    if not re.fullmatch(r"[0-9a-f]{64}", expected_sha256 or ""):
        raise ValueError("expected_sha256 must be a lowercase SHA-256 digest")
    actual = hashlib.sha256(body).hexdigest()
    if actual != expected_sha256:
        raise ValueError("document fingerprint does not match archived bytes")
    if not isinstance(fund_code, str) or not re.fullmatch(r"\d{6}", fund_code):
        raise ValueError("fund_code must be a six-digit code")
    if not isinstance(reporting_period, str) or not reporting_period.strip():
        raise ValueError("reporting_period is required")

    text = body.decode("utf-8-sig", errors="strict")
    metrics: List[Dict[str, object]] = []
    seen = set()
    for line in text.splitlines():
        normalized = re.sub(r"\s+", "", line)
        matches = [(label, key) for label, key in _LABELS if label in normalized]
        keys = {key for _, key in matches}
        if len(keys) > 1:
            metrics.append({
                "metric": None, "status": "review_required",
                "issue": "ambiguous_metric_labels", "quotation": line.strip(),
                "source_url": source_url, "raw_sha256": actual,
            })
            continue
        if not matches:
            continue
        label, key = matches[0]
        tail = normalized.split(label, 1)[1].lstrip(":：=为")
        value_match = _VALUE_RE.search(tail)
        if not value_match:
            continue
        value, unit = value_match.groups()
        if key in seen:
            metrics.append({
                "metric": key, "status": "review_required",
                "issue": "duplicate_metric", "quotation": line.strip(),
                "source_url": source_url, "raw_sha256": actual,
            })
            continue
        seen.add(key)
        metrics.append({
            "fund_code": fund_code,
            "reporting_period": reporting_period.strip(),
            "metric": key,
            "reported_value": value.replace(",", ""),
            "unit": unit or None,
            "value_type": "reported",
            "quotation": line.strip(),
            "source_url": source_url,
            "raw_sha256": actual,
            "status": "review_required",
            "verification_status": "needs_check",
            "publication_authorized": False,
        })

    return {
        "fund_code": fund_code,
        "reporting_period": reporting_period.strip(),
        "source_url": source_url,
        "raw_sha256": actual,
        "metrics": metrics,
        "status": "review_required",
        "verification_status": "needs_check",
        "publication_authorized": False,
        "live_retrieval_performed": False,
    }


def compare_reits_document_versions(
    previous_sha256: Optional[str], current_sha256: str
) -> str:
    """Classify an archived document fingerprint without treating edits as facts."""
    if not re.fullmatch(r"[0-9a-f]{64}", current_sha256 or ""):
        raise ValueError("current_sha256 must be a lowercase SHA-256 digest")
    if previous_sha256 is None:
        return "new"
    if not re.fullmatch(r"[0-9a-f]{64}", previous_sha256 or ""):
        raise ValueError("previous_sha256 must be a lowercase SHA-256 digest")
    return "unchanged" if previous_sha256 == current_sha256 else "changed"
