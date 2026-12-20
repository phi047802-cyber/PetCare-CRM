"""
Chuẩn bị máy demo nhóm bằng một lệnh, chạy lại nhiều lần vẫn an toàn.

    bench --site petcare.localhost execute petcare_crm.demo_prep.prepare_demo
    bench --site petcare.localhost execute petcare_crm.demo_prep.prepare_demo --kwargs "{'dry_run': 0}"

Lần đầu (mặc định dry_run=1) chỉ IN RA những gì sẽ đổi. Thêm dry_run=0 để ghi thật.

Script chỉ động vào dữ liệu SEED do Administrator tạo, trước ngày chạy:
- Phiếu dịch vụ seed đã hoàn tất mà "Chưa thanh toán" -> "Đã thanh toán" (tiền mặt, giờ thu = ngày khách
  đến 18:00), ghi chú [Dữ liệu mẫu] để minh bạch. GIỮ LẠI 1 phiếu nợ của bé Bơ để demo nút "Thu tiền".
- Lịch hẹn quá 2 tiếng chưa check-in -> No-Show + ToDo gọi lại (cùng hàm với job hằng giờ).
- Quét chăm sóc (đóng đề xuất đã hết hiệu lực, tạo đề xuất mới) để Care Telemetry đúng với dữ liệu.
Dữ liệu cá nhân C1-C8 (tạo bằng tài khoản sinh viên) không bị động tới vì lọc theo người tạo.

Tuỳ chọn set_timezone=1: đổi System Settings sang Asia/Ho_Chi_Minh. Chỉ nên làm trên máy demo TRƯỚC khi
tạo dữ liệu demo: các bản ghi cũ đã lưu theo giờ UTC sẽ hiển thị lệch 7 tiếng sau khi đổi.
"""

from typing import Any, Dict, Iterable, List, Optional

import frappe

SAMPLE_NOTE = "[Dữ liệu mẫu] Đánh dấu đã thu tiền mặt khi chuẩn bị máy demo."
KEEP_UNPAID_PET = "PET-2026-00011"  # bé Bơ (Nguyễn Văn An): giữ 1 phiếu nợ để demo thu tiền
SEED_OWNER = "Administrator"
DEMO_TIMEZONE = "Asia/Ho_Chi_Minh"


def select_seed_visits_to_mark(rows: Iterable[Dict[str, Any]], keep: Iterable[str], cutoff: str) -> List[Dict[str, Any]]:
    """Lọc phiếu seed cần đánh dấu đã thanh toán (hàm thuần để kiểm thử)."""
    keep = set(keep or [])
    out = []
    for r in rows:
        if r.get("name") in keep:
            continue
        if r.get("owner") != SEED_OWNER or r.get("status") != "Completed" or int(r.get("docstatus") or 0) == 2:
            continue
        if (r.get("payment_status") or "Unpaid") != "Unpaid" or float(r.get("final_price") or 0) <= 0:
            continue
        if not r.get("visit_date") or str(r.get("visit_date"))[:10] >= str(cutoff)[:10]:
            continue
        if SAMPLE_NOTE in (r.get("notes") or ""):
            continue
        out.append(r)
    return out


def prepare_demo(dry_run: int = 1, set_timezone: int = 0, cutoff: Optional[str] = None,
                 keep_unpaid_pet: str = KEEP_UNPAID_PET) -> Dict[str, Any]:
    dry = bool(int(dry_run))
    cutoff = cutoff or frappe.utils.nowdate()
    report: Dict[str, Any] = {"dry_run": dry, "cutoff": cutoff}

    # 0. Múi giờ
    tz = frappe.db.get_single_value("System Settings", "time_zone")
    report["time_zone"] = tz
    if int(set_timezone) and tz != DEMO_TIMEZONE:
        report["time_zone_change"] = f"{tz} -> {DEMO_TIMEZONE}"
        if not dry:
            frappe.db.set_single_value("System Settings", "time_zone", DEMO_TIMEZONE)

    # 1. Phiếu seed chưa thanh toán
    keep = frappe.get_all(
        "Service Visit",
        filters={"pet": keep_unpaid_pet, "status": "Completed", "payment_status": "Unpaid",
                 "owner": SEED_OWNER, "docstatus": ["!=", 2]},
        order_by="visit_date desc", pluck="name", limit=1,
    )
    rows = frappe.get_all(
        "Service Visit",
        filters={"payment_status": "Unpaid", "owner": SEED_OWNER},
        fields=["name", "owner", "status", "docstatus", "payment_status", "final_price", "visit_date", "notes"],
        limit_page_length=0,
    )
    to_mark = select_seed_visits_to_mark(rows, keep, cutoff)
    report["keep_unpaid"] = keep
    report["visits_marked_paid"] = [r["name"] for r in to_mark]
    if not dry:
        for r in to_mark:
            frappe.db.set_value("Service Visit", r["name"], {
                "payment_status": "Paid",
                "paid_amount": float(r["final_price"]),
                "paid_at": f"{str(r['visit_date'])[:10]} 18:00:00",
                "notes": f"{r.get('notes') or ''}\n{SAMPLE_NOTE}".strip(),
            }, update_modified=False)

    # 2. Lịch hẹn vắng
    from petcare_crm.utils.appointment_no_show import is_overdue, mark_overdue_no_shows
    from petcare_crm.utils.config import NO_SHOW_GRACE_HOURS, get_dynamic_rule_params
    grace = float(get_dynamic_rule_params().get("no_show_grace_hours", NO_SHOW_GRACE_HOURS) or NO_SHOW_GRACE_HOURS)
    if dry:
        now = frappe.utils.now_datetime()
        open_appts = frappe.get_all(
            "PetCare Appointment", filters={"status": ["in", ["Scheduled", "Confirmed"]]},
            fields=["name", "appointment_date", "appointment_time"], limit_page_length=0,
        )
        report["appointments_no_show"] = [
            a["name"] for a in open_appts
            if is_overdue(a["appointment_date"], a["appointment_time"], now, grace)
        ]
    else:
        report["appointments_no_show"] = mark_overdue_no_shows().get("appointments", [])

    # 3. Quét chăm sóc
    if not dry:
        from petcare_crm.utils.manual_care_scan import run_care_scan_now
        report["care_scan"] = run_care_scan_now(frappe.utils.getdate(cutoff)).get("message")

    if not dry:
        frappe.db.commit()
        frappe.clear_cache()

    mode = "CHAY THU (chua ghi gi)" if dry else "DA GHI"
    print(f"=== Chuan bi may demo: {mode} ===")
    print(f"Mui gio hien tai: {tz}" + (f" | doi: {report['time_zone_change']}" if report.get("time_zone_change") else ""))
    print(f"Giu lai phieu no de demo: {keep}")
    print(f"Phieu seed danh dau da thanh toan ({len(to_mark)}): {report['visits_marked_paid']}")
    print(f"Lich hen chuyen No-Show ({len(report['appointments_no_show'])}): {report['appointments_no_show']}")
    if report.get("care_scan"):
        print(f"Quet cham soc: {report['care_scan']}")
    if dry:
        print("Kiem tra danh sach tren. Neu dung, chay lai voi --kwargs \"{'dry_run': 0}\"")
    return report
