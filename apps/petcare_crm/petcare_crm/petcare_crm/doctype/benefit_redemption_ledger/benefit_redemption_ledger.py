# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime
from frappe import _


class BenefitRedemptionLedger(Document):
    def validate(self):
        if not getattr(self, "redemption_time", None):
            self.redemption_time = now_datetime()

        if self.quantity_redeemed is None or int(self.quantity_redeemed) <= 0:
            frappe.throw(_("Số lượng cấn trừ (quantity_redeemed) phải lớn hơn 0."))

        if self.discount_applied is None or float(self.discount_applied) < 0:
            frappe.throw(_("Số tiền chiết khấu (discount_applied) không được âm."))

    def revert(self, reason: str = "Service Visit cancelled"):
        """Hoàn tác cấn trừ quyền lợi vào lại Thẻ hội viên (Audit trail an toàn)."""
        rows = frappe.db.sql(
            "SELECT status FROM `tabBenefit Redemption Ledger` WHERE name = %s FOR UPDATE",
            (self.name,), as_dict=True,
        )
        if not rows:
            frappe.throw(_("Không tìm thấy bản ghi cấn trừ để hoàn lượt."))
        if rows[0].get("status") != "Applied":
            frappe.throw(_("Bản ghi cấn trừ này đã được hoàn tác trước đó."))

        if not self.membership or not frappe.db.exists("Customer Membership", self.membership):
            frappe.throw(_("Không tìm thấy thẻ hội viên để hoàn lượt."))
        if self.membership:
            # Khóa pessimistic row để tránh race condition
            ms_doc = frappe.get_doc("Customer Membership", self.membership, for_update=True)
            matched = False
            for b in ms_doc.benefits:
                if b.benefit_type and b.benefit_type.lower() == self.benefit_type.lower():
                    quantity = int(self.quantity_redeemed or 1)
                    if (b.used_quantity or 0) < quantity:
                        frappe.throw(_("Số lượt đã dùng không đủ để hoàn; cần kiểm tra dữ liệu."))
                    b.used_quantity = (b.used_quantity or 0) - quantity
                    b.remaining_quantity = (b.total_quantity or 0) - b.used_quantity
                    matched = True
                    break

            if not matched:
                frappe.throw(_("Không tìm thấy quyền lợi tương ứng để hoàn lượt."))
            ms_doc.save(ignore_permissions=True)

        self.status = "Reverted"
        self.reverted_time = now_datetime()
        self.reverted_reason = reason
        self.save(ignore_permissions=True)
