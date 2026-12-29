"""Conservative extraction from labelled land notice text.

Only explicit labelled fields are captured. Conflicting labels require review;
no inferred prices, units, dates or parcel identifiers are emitted.
"""
from __future__ import annotations

import re
from datetime import date

LABELS = {
    "地块编号": "parcel_id", "宗地编号": "parcel_id", "地籍编号": "parcel_id",
    "公告日期": "notice_date", "发布日期": "notice_date",
    "公告类型": "event_type", "城市": "city",
    "起始价": "starting_price", "起始总价": "starting_price",
    "挂牌起始价（万元）": "starting_price", "起始价（万元）": "starting_price",
    "成交价": "transaction_price", "成交总价": "transaction_price",
    "成交价（万元）": "transaction_price", "成交总价（万元）": "transaction_price",
    "土地面积": "land_area", "宗地面积": "land_area", "出让面积": "land_area", "计容建筑面积": "floor_area",
    "容积率": "far", "公建配套": "public_facilities",
    "销售条件": "sales_conditions", "商品住房销售条件": "sales_conditions", "竞得人": "buyer",
    "成交日期": "transaction_date",
}
PRICE_LABELS_IN_WAN = {
    "挂牌起始价（万元）", "起始价（万元）", "成交价（万元）", "成交总价（万元）",
}
# Commas are accepted only in correctly grouped thousands; the original
# presentation is retained because this parser does not normalize amounts.
PRICE_VALUE_IN_WAN = re.compile(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?")
EVENTS = {"挂牌", "条件变更", "成交", "流拍", "中止", "撤回", "终止", "恢复出让"}
REQUIRED = ("city", "parcel_id", "notice_date", "event_type")


def parse_land_notice(text: str, evidence_digest: str) -> dict:
    if not isinstance(text, str) or not text.strip() or len(text) > 100000:
        raise ValueError("Invalid notice text")
    if not isinstance(evidence_digest, str) or not re.fullmatch(r"[a-f0-9]{64}", evidence_digest):
        raise ValueError("Invalid evidence digest")
    pattern = re.compile(r"^\s*(" + "|".join(map(re.escape, LABELS)) + r")\s*[:：]\s*(.+?)\s*$")
    found, quotes, conflicts = {}, {}, set()
    for line in text.splitlines():
        match = pattern.fullmatch(line)
        if not match:
            continue
        label, value = match.groups()
        key = LABELS[label]
        if label in PRICE_LABELS_IN_WAN and PRICE_VALUE_IN_WAN.fullmatch(value):
            value += "万元"
        if key in found and found[key] != value:
            conflicts.add(key)
        else:
            found[key] = value
            quotes[key] = line
    for key in conflicts:
        found.pop(key, None)
        quotes.pop(key, None)
    issues = ["conflicting:" + k for k in sorted(conflicts)]
    if "notice_date" in found:
        try:
            raw_date = found["notice_date"]
            chinese = re.fullmatch(r"(\d{4})年(\d{1,2})月(\d{1,2})日", raw_date)
            if chinese:
                found["notice_date"] = date(*map(int, chinese.groups())).isoformat()
            else:
                found["notice_date"] = date.fromisoformat(raw_date).isoformat()
        except ValueError:
            issues.append("invalid:notice_date")
            found.pop("notice_date")
    if "event_type" in found and found["event_type"] not in EVENTS:
        issues.append("invalid:event_type")
        found.pop("event_type")
    issues.extend("missing:" + key for key in REQUIRED if key not in found)
    notice = {key: found[key] for key in REQUIRED if key in found}
    notice["fields"] = {key: value for key, value in found.items() if key not in REQUIRED}
    notice["evidence_digest"] = evidence_digest
    return {"notice": notice, "quotes": quotes, "issues": issues,
            "status": "review_required" if issues else "candidate",
            "verification_status": "needs_check"}


def parse_labelled_parcel_blocks(text: str, evidence_digest: str) -> dict:
    """Parse explicit independent parcel blocks separated by blank lines.

    No shared metadata inheritance: incomplete blocks stay under review.
    This is not an HTML table parser.
    """
    if not isinstance(text, str) or not text.strip() or len(text) > 100000:
        raise ValueError("Invalid notice text")
    blocks = re.split(r"\n[ \t\r]*\n", text.strip())
    if len(blocks) > 100:
        raise ValueError("Parcel block budget exceeded")
    results = [parse_land_notice(block, evidence_digest) for block in blocks]
    ids = [item["notice"].get("parcel_id") for item in results]
    duplicates = {pid for pid in ids if pid and ids.count(pid) > 1}
    for item in results:
        if item["notice"].get("parcel_id") in duplicates:
            item["issues"].append("duplicate:parcel_id")
            item["status"] = "review_required"
    return {"parcels": results,
            "status": "review_required" if any(item["issues"] for item in results) else "candidate",
            "verification_status": "needs_check", "publication_authorized": False}


def parse_grouped_table_rows(headers: list[list[tuple[str, int, int]]],
                             rows: list[list[str]]) -> list[dict[str, str]]:
    """Flatten explicit header spans (text, rowspan, colspan).

    Structural helper only; callers must establish table provenance and
    parcel identity. Reject ambiguous layouts rather than shift columns.
    """
    if not 1 <= len(headers) <= 8 or len(rows) > 100:
        raise ValueError("Table budget exceeded")
    grid = [{} for _ in headers]
    for i, cells in enumerate(headers):
        col = 0
        for label, rowspan, colspan in cells:
            while col in grid[i]:
                col += 1
            if (not label.strip() or not 1 <= rowspan <= len(headers) - i
                    or not 1 <= colspan <= 64 or col + colspan > 64):
                raise ValueError("Invalid header span")
            for j in range(i, i + rowspan):
                for k in range(col, col + colspan):
                    if k in grid[j]:
                        raise ValueError("Overlapping header spans")
                    grid[j][k] = label.strip()
            col += colspan
    width = len(grid[0])
    if not width or any(set(row) != set(range(width)) for row in grid):
        raise ValueError("Incomplete header grid")
    labels = [grid[-1][i] for i in range(width)]
    if len(set(labels)) != width:
        raise ValueError("Ambiguous leaf headers")
    if any(len(row) != width for row in rows):
        raise ValueError("Unexpected data row width")
    return [dict(zip(labels, row)) for row in rows]
