"""
Tự chuyển lịch hẹn quá giờ sang No-Show và tạo việc gọi khách hẹn lại (đợt 1, 14/12/2026).

Lỗi trước đây: 7 lịch hẹn ngày 13/12 vẫn "Scheduled" sang ngày hôm sau vì không có quy tắc
nào xử lý khách vắng hẹn. Ngưỡng quá giờ: config.NO_SHOW_GRACE_HOURS (2 tiếng).
Lưu ý: so sánh theo giờ hệ thống của Frappe (System Settings > Time Zone).
"""

from datetime import date, datetime, time, timedelta
from typing import Any, Dict, Optional

try:
    import frappe
except ImportError:  # pragma: no cover
    frappe = None

OPEN_STATUSES = ["Scheduled", "Confirmed"]


def _to_date(v) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return datetime.strptime(str(v)[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _to_time(v) -> Optional[time]:
    if v is None or v == "":
        return None
    if isinstance(v, time):
        return v
    if isinstance(v, timedelta):  # Frappe trả trường Time dưới dạng timedelta
        secs = int(v.total_seconds()) % 86400
        return time(secs // 3600, (secs % 3600) // 60, secs % 60)
    try:
        parts = [int(float(p)) for p in str(v).split(":")]
        while len(parts) < 3:
            parts.append(0)
        return time(parts[0] % 24, parts[1], parts[2])
    except (TypeError, ValueError):
        return None


def appointment_deadline(appointment_date, appointment_time, grace_hours: float) -> Optional[datetime]:
    d = _to_date(appointment_date)
    if d is None:
        return None
    t = _to_time(appointment_time)
    # Lịch hẹn không ghi giờ: coi như hẹn cả ngày, tính từ cuối ngày
    start = datetime.combine(d, t) if t else datetime.combine(d, time(23, 59, 59))
    return start + timedelta(hours=grace_hours)


def is_overdue(appointment_date, appointment_time, now: datetime, grace_hours: float) -> bool:
    deadline = appointment_deadline(appointment_date, appointment_time, grace_hours)
    return deadline is not None and now > deadline


def mark_overdue_no_shows(now: Optional[datetime] = None, grace_hours: Optional[float] = None) -> Dict[str, Any]:
    from petcare_crm.utils.config import NO_SHOW_GRACE_HOURS, get_dynamic_rule_params
    from petcare_crm.utils.workflow_automation import TaskManager

    if grace_hours is None:
        grace_hours = float(get_dynamic_rule_params().get("no_show_grace_hours", NO_SHOW_GRACE_HOURS) or NO_SHOW_GRACE_HOURS)
    result = {"checked": 0, "marked_no_show": 0, "tasks_created": 0, "appointments": [], "errors": [],
              "grace_hours": grace_hours}
    if not frappe or not hasattr(frappe, "db"):
        return result
    if now is None:
        now = frappe.utils.now_datetime()

    appts = frappe.get_all(
        "PetCare Appointment",
        filters={"status": ["in", OPEN_STATUSES], "appointment_date": ["<=", str(now.date())]},
        fields=["name", "customer", "pet", "service_type", "appointment_date", "appointment_time", "assigned_staff"],
        limit_page_length=0,
    )
    result["checked"] = len(appts)
    for a in appts:
        if not is_overdue(a.get("appointment_date"), a.get("appointment_time"), now, grace_hours):
            continue
        try:
            when = f"{a.get('appointment_date')} {str(a.get('appointment_time') or '')[:5]}".strip()
            frappe.db.set_value("PetCare Appointment", a["name"], "status", "No-Show")
            frappe.get_doc("PetCare Appointment", a["name"]).add_comment(
                "Comment",
                f"[Tự động] Chuyển No-Show: quá {grace_hours:g} tiếng sau giờ hẹn ({when}) mà khách chưa check-in.",
            )
            customer_name = frappe.db.get_value("Contact", a.get("customer"), "full_name") or a.get("customer")
            _, action = TaskManager.ensure_todo(
                reference_type="PetCare Appointment",
                reference_name=a["name"],
                description=(
                    f"Khách {customer_name} vắng lịch hẹn {a.get('service_type') or ''} lúc {when}. "
                    f"Gọi lại hỏi lý do và hẹn lịch mới."
                ),
                allocated_to=a.get("assigned_staff"),
                priority="Medium",
                due_date=now.date(),
            )
            result["marked_no_show"] += 1
            result["appointments"].append(a["name"])
            if action == "CREATED":
                result["tasks_created"] += 1
        except Exception as e:
            result["errors"].append(f"{a.get('name')}: {e}")
    return result
