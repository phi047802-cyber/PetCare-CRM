"""
Sao chép quyền lợi và tính ngày hết hạn từ Membership Plan sang Customer Membership.

Trước đây chọn gói trên thẻ hội viên KHÔNG kéo quyền lợi về: nhân viên phải gõ tay từng dòng
(số lượt, loại giảm, mức giảm), dễ gõ sai và không ai chặn. Module này là logic thuần (không gọi
frappe) để kiểm thử được bằng mock; doctype Customer Membership và form JS dùng lại nó.
"""

import calendar
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, Optional


def _get(row: Any, key: str, default=None):
    if isinstance(row, dict):
        return row.get(key, default)
    return getattr(row, key, default)


def benefits_from_plan(plan_benefits: Iterable[Any]) -> List[Dict[str, Any]]:
    """Plan Benefit -> danh sách dòng Membership Benefit mới (chưa dùng lượt nào)."""
    rows: List[Dict[str, Any]] = []
    for pb in plan_benefits or []:
        benefit_type = _get(pb, "benefit_type")
        if not benefit_type:
            continue
        total = int(_get(pb, "total_quantity") or 0)
        rows.append({
            "benefit_type": benefit_type,
            "total_quantity": total,
            "used_quantity": 0,
            "remaining_quantity": total,
            "discount_type": _get(pb, "discount_type") or "FREE",
            "discount_value": float(_get(pb, "discount_value") or 0),
        })
    return rows


def _to_date(value: Any) -> Optional[date]:
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()


def end_date_from_plan(start_date: Any, duration_months: Any) -> Optional[date]:
    """Ngày bắt đầu + số tháng của gói; ngày cuối tháng được kẹp (31/01 + 1 tháng = 28/02)."""
    start = _to_date(start_date)
    months = int(duration_months or 0)
    if not start or months <= 0:
        return None
    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)
