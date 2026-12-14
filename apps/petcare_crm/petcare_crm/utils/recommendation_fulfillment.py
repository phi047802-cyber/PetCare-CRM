"""
Tự đóng đề xuất chăm sóc khi khách đã quay lại dùng đúng nhóm dịch vụ được đề xuất.

Lỗi trước đây (phát hiện khi test 14/12/2026): bé Bơ vừa grooming xong (SV-2026-00037) nhưng
đề xuất "Bơ sắp đến chu kỳ Grooming" vẫn ở trạng thái NEW. Bộ quét chỉ tạo hoặc cập nhật đề
xuất, không bao giờ đóng đề xuất đã hết hiệu lực, nên nhân viên sẽ gọi mời khách vừa đến.

Hai đường đóng:
1. Ngay khi phiếu dịch vụ chuyển sang Completed (ServiceVisit.on_change).
2. Quét dọn trong mỗi lượt quét chăm sóc, cho phiếu tạo trước khi có bản vá này.

Đề xuất được đóng sang CONVERTED và ghi bình luận "tự đóng" để phân biệt với chuyển đổi do
nhân viên chăm sóc; báo cáo tỷ lệ chuyển đổi của đề xuất cần loại các dòng tự đóng này.
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

try:
    import frappe
except ImportError:  # pragma: no cover
    frappe = None

CLOSABLE_TYPES = ("DUE_SOON", "AT_RISK")
ACTIVE_STATUSES = ["NEW", "ASSIGNED", "CONTACTED"]
FULFILLED_STATUS = "CONVERTED"
AUTO_CLOSE_MARK = "[Tự đóng]"

# Trùng với frappe_adapters.SERVICE_TYPE_KEYWORDS; chép lại để module này không cần import frappe.
_KEYWORDS = {
    "grooming": ("grooming", "groom"),
    "spa": ("spa",),
    "nail care": ("nail", "móng"),
    "vaccination": ("vaccin", "tiêm"),
}


def _to_date(value) -> Optional[date]:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def _get(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def same_service_group(visit_service_type, rec_service_type) -> bool:
    if not visit_service_type or not rec_service_type:
        return False
    visit = str(visit_service_type).strip().lower()
    target = str(rec_service_type).strip().lower()
    if visit == target:
        return True
    return any(k in visit for k in _KEYWORDS.get(target, (target,)))


def is_fulfilled_by_visit(rec, visit_service_type, visit_date) -> bool:
    """Đề xuất DUE_SOON/AT_RISK coi như đã đáp ứng khi có phiếu cùng nhóm dịch vụ,
    ngày phiếu không sớm hơn ngày lập đề xuất."""
    if _get(rec, "recommendation_type") not in CLOSABLE_TYPES:
        return False
    if _get(rec, "status") and _get(rec, "status") not in ACTIVE_STATUSES:
        return False
    if not same_service_group(visit_service_type, _get(rec, "service_type")):
        return False
    vd = _to_date(visit_date)
    if vd is None:
        return False
    rd = _to_date(_get(rec, "recommendation_date")) or _to_date(_get(rec, "creation"))
    return rd is None or vd >= rd


def fulfillment_note(visit_service_type, visit_date, visit_name) -> str:
    d = _to_date(visit_date)
    d_txt = d.strftime("%d-%m-%Y") if d else "?"
    return (
        f"{AUTO_CLOSE_MARK} Khách đã quay lại dùng {visit_service_type or 'dịch vụ'} "
        f"ngày {d_txt} (phiếu {visit_name}). Đề xuất hết hiệu lực, không cần liên hệ nữa."
    )


def _close_one(rec_name: str, note: str) -> None:
    frappe.db.set_value("Care Recommendation", rec_name, "status", FULFILLED_STATUS)
    try:
        frappe.get_doc("Care Recommendation", rec_name).add_comment("Comment", note)
    except Exception:
        pass
    for todo in frappe.get_all(
        "ToDo",
        filters={"reference_type": "Care Recommendation", "reference_name": rec_name, "status": "Open"},
        pluck="name",
    ):
        frappe.db.set_value("ToDo", todo, "status", "Closed")


def _active_recs(pet: Optional[str] = None) -> List[Dict[str, Any]]:
    filters = {"status": ["in", ACTIVE_STATUSES], "recommendation_type": ["in", list(CLOSABLE_TYPES)]}
    if pet:
        filters["pet"] = pet
    return frappe.get_all(
        "Care Recommendation",
        filters=filters,
        fields=["name", "pet", "service_type", "recommendation_type", "recommendation_date", "status", "creation"],
        limit_page_length=0,
    )


def close_fulfilled_for_visit(pet, visit_service_type, visit_date, visit_name) -> List[str]:
    """Gọi khi một phiếu dịch vụ hoàn tất. Trả về danh sách đề xuất đã đóng."""
    if not frappe or not pet:
        return []
    closed = []
    note = fulfillment_note(visit_service_type, visit_date, visit_name)
    for rec in _active_recs(pet):
        if is_fulfilled_by_visit(rec, visit_service_type, visit_date):
            _close_one(rec["name"], note)
            closed.append(rec["name"])
    return closed


def sweep_fulfilled_recommendations() -> List[str]:
    """Quét dọn: đóng mọi đề xuất đang mở đã có phiếu hoàn tất cùng nhóm dịch vụ sau ngày lập."""
    if not frappe or not hasattr(frappe, "db"):
        return []
    closed = []
    for rec in _active_recs():
        visits = frappe.get_all(
            "Service Visit",
            filters={"pet": rec["pet"], "status": "Completed", "docstatus": ["!=", 2]},
            fields=["name", "service_type", "visit_date"],
            order_by="visit_date desc",
            limit_page_length=0,
        )
        for v in visits:
            if is_fulfilled_by_visit(rec, v.get("service_type"), v.get("visit_date")):
                _close_one(rec["name"], fulfillment_note(v.get("service_type"), v.get("visit_date"), v.get("name")))
                closed.append(rec["name"])
                break
    return closed
