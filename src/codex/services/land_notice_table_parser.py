"""Structured, review-only mapping of archived land-notice HTML tables.

Only explicit known headers are mapped. Source metadata is caller-supplied and
must be independently verified; successful parsing never authorizes publication.
"""
from __future__ import annotations
from typing import Optional

from codex.services.land_notice_html import extract_archived_html_tables
from codex.services.land_notice_parser import parse_land_notice

HEADER_LABELS = {
    "地块编号": "地块编号", "宗地编号": "宗地编号", "地籍编号": "地籍编号",
    "公告日期": "公告日期", "发布日期": "发布日期", "公告类型": "公告类型",
    "城市": "城市", "起始价": "起始价", "起始总价": "起始总价",
    "挂牌起始价（万元）": "挂牌起始价（万元）", "成交价": "成交价",
    "成交总价": "成交总价", "土地面积": "土地面积", "宗地面积": "宗地面积",
    "出让面积": "出让面积", "计容建筑面积": "计容建筑面积",
    "容积率": "容积率", "公建配套": "公建配套",
    "配建设施": "公建配套", "配套设施": "公建配套", "配套建设": "公建配套",
    "公建配套要求": "公建配套", "公建配套建设要求": "公建配套",
    "配套公建": "公建配套", "公共服务设施": "公建配套",
    "商品住房销售条件": "商品住房销售条件", "销售条件": "销售条件",
    "住房销售条件": "销售条件", "商品住房销售方式": "销售条件",
    "住宅销售方式": "销售条件",
    "竞得人": "竞得人", "成交日期": "成交日期",
}


def parse_archived_land_notice_tables(
    body: bytes,
    *,
    expected_sha256: str,
    source_url: str,
    city: Optional[str] = None,
    notice_date: Optional[str] = None,
    event_type: Optional[str] = None,
    content_type: str = "text/html",
) -> dict:
    """Map explicit table columns to parcel candidates; every result needs review."""
    tables = extract_archived_html_tables(
        body, expected_sha256=expected_sha256, source_url=source_url,
        content_type=content_type,
    )
    parcels = []
    for table in tables:
        headers = list(table["rows"][0].keys()) if table["rows"] else []
        mapped = [(header, HEADER_LABELS[header]) for header in headers
                  if header in HEADER_LABELS]
        target_counts = {}
        for _, target in mapped:
            target_counts[target] = target_counts.get(target, 0) + 1
        ambiguous = sorted(key for key, count in target_counts.items() if count > 1)

        for row_index, row in enumerate(table["rows"]):
            lines = []
            for label, value in (("城市", city), ("公告日期", notice_date),
                                 ("公告类型", event_type)):
                if isinstance(value, str) and value.strip():
                    lines.append(f"{label}：{value.strip()}")
            for header, target in mapped:
                value = row.get(header, "")
                if value.strip():
                    lines.append(f"{target}：{value.strip()}")
            parsed = parse_land_notice("\n".join(lines), expected_sha256)
            issues = list(parsed["issues"])
            if ambiguous:
                canonical_issue_names = {"公建配套": "public_facilities", "销售条件": "sales_conditions"}
                issues.extend(
                    "ambiguous_header:" + canonical_issue_names.get(key, key)
                    for key in ambiguous
                )
            parsed["status"] = "review_required"
            parsed["verification_status"] = "needs_check"
            parcels.append({
                "table_index": table["table_index"], "row_index": row_index,
                "notice": parsed["notice"], "quotes": parsed["quotes"],
                "row_evidence": dict(row), "issues": issues,
                "source_url": source_url, "raw_sha256": expected_sha256,
                "status": "review_required", "verification_status": "needs_check",
                "publication_authorized": False,
            })
    return {
        "parcels": parcels, "status": "review_required", "source_url": source_url,
        "raw_sha256": expected_sha256, "verification_status": "needs_check",
        "publication_authorized": False, "table_count": len(tables),
    }
