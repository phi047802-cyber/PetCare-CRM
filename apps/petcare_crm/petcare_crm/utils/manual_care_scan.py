"""
Chạy quét chăm sóc ngay trên giao diện (không phải chờ scheduler hằng ngày, không cần terminal).

Dùng đúng hai bộ máy mà job hằng ngày (tasks.daily_petcare_scan) dùng:
- CareEngineAutomation.run_care_scan: DUE_SOON / AT_RISK + ToDo theo dõi
- MembershipRenewalAutomation.process_expiring_memberships: RENEWAL cho thẻ sắp hết hạn
Nhờ vậy kết quả bấm nút trên giao diện trùng với kết quả chạy tự động.
"""

from datetime import date
from typing import Any, Dict, Optional


def summarize_care_scan(care: Dict[str, Any], renewal: Dict[str, Any]) -> Dict[str, Any]:
    care = care or {}
    renewal = renewal or {}
    due = int(care.get("due_soon_created") or 0)
    risk = int(care.get("at_risk_created") or 0)
    updated = int(care.get("recs_updated") or 0)
    closed = int(care.get("recs_closed") or 0)
    renew = int(renewal.get("recs_created") or 0)
    tasks = int(care.get("tasks_created") or 0) + int(renewal.get("tasks_created") or 0)
    errors = list(care.get("errors") or []) + list(renewal.get("errors") or [])
    message = (
        f"Đã quét {int(care.get('pets_scanned') or 0)} thú cưng: "
        f"{due} Sắp đến hạn, {risk} Nguy cơ rời bỏ, {renew} Cần gia hạn mới; "
        f"{updated} đề xuất cập nhật; {closed} đề xuất tự đóng vì khách đã quay lại; "
        f"{tasks} việc theo dõi mới."
    )
    if errors:
        message += f" Có {len(errors)} lỗi, xem Error Log."
    return {
        # success = lượt quét đã chạy xong; lỗi của từng thú cưng được ghi log và báo trong has_errors
        "success": True,
        "has_errors": bool(errors),
        "message": message,
        "due_soon_created": due,
        "at_risk_created": risk,
        "renewal_created": renew,
        "recs_updated": updated,
        "recs_closed": closed,
        "tasks_created": tasks,
        "errors": errors,
        "care_engine": care,
        "membership_renewal": renewal,
    }


def run_care_scan_now(current_date: Optional[date] = None) -> Dict[str, Any]:
    from petcare_crm.utils.workflow_automation import (
        CareEngineAutomation,
        MembershipRenewalAutomation,
    )

    if current_date is None:
        current_date = date.today()
    care = CareEngineAutomation.run_care_scan(current_date)
    renewal = MembershipRenewalAutomation.process_expiring_memberships(current_date)
    return summarize_care_scan(care, renewal)
