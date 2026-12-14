"""Sửa dữ liệu cũ: phiếu hoàn tất 0đ đang "Chưa thanh toán" và phiếu "Đã thanh toán" có số đã trả = 0."""

import frappe

from petcare_crm.utils.visit_payment import normalize_payment


def execute():
    rows = frappe.get_all(
        "Service Visit",
        filters={"docstatus": ["!=", 2]},
        fields=["name", "status", "final_price", "payment_status", "paid_amount", "paid_at", "modified"],
        limit_page_length=0,
    )
    for r in rows:
        updates = normalize_payment(r.status, r.final_price, r.payment_status, r.paid_amount)
        if not updates:
            continue
        if updates.get("payment_status") == "Paid" and not r.paid_at:
            updates["paid_at"] = r.modified
        frappe.db.set_value("Service Visit", r.name, updates, update_modified=False)
