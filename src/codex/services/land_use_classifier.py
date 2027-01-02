"""Conservative land-use classification from explicit source-labelled text.

This helper never infers residential use from a project name or surrounding prose.
Every classification carries the exact source line and remains review-only.
"""
from __future__ import annotations

import re

_LABEL = re.compile(r"^\s*(?:土地用途|用地性质|规划用途)\s*[:：|]\s*(?P<value>.+?)\s*$")
_PATTERNS = {
    "residential": re.compile(r"普通商品房|住宅用地|居住用地|(?<![A-Z0-9])R[12](?![A-Z0-9])", re.I),
    "industrial": re.compile(r"工业用地|(?<![A-Z0-9])M[123](?![A-Z0-9])", re.I),
    "commercial": re.compile(r"商业用地|商务用地|商业服务业设施用地|娱乐康体用地|(?<![A-Z0-9])B[123](?![A-Z0-9])", re.I),
}


def classify_explicit_land_use(source_text: str) -> dict:
    """Classify only explicit labelled land-use lines; otherwise require review."""
    if not isinstance(source_text, str):
        raise TypeError("source_text must be text")

    evidence = []
    categories = set()
    for line in source_text.splitlines():
        match = _LABEL.match(line)
        if not match:
            continue
        quote = line.strip()
        value = match.group("value")
        found = {name for name, pattern in _PATTERNS.items() if pattern.search(value)}
        if found:
            categories.update(found)
            evidence.append({"quote": quote, "categories": sorted(found)})

    if len(categories) == 1:
        category = next(iter(categories))
        status = "review_required"
        issue = None
    elif len(categories) > 1:
        category = "mixed_or_conflicting"
        status = "review_required"
        issue = "conflicting_land_use_labels"
    else:
        category = "unknown"
        status = "review_required"
        issue = "explicit_land_use_not_found"

    return {
        "category": category,
        "evidence": evidence,
        "issue": issue,
        "status": status,
        "verification_status": "needs_check",
        "publication_authorized": False,
    }
