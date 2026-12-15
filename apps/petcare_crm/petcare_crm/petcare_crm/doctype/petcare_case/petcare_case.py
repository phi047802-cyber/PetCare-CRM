# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime
from frappe import _


class PetCareCase(Document):
    def validate(self):
        self._validate_customer_pet()
        self._validate_lifecycle()
        self._validate_compensation()
        self._set_defaults()

    def _validate_customer_pet(self):
        if not self.customer:
            frappe.throw(_("Khách hàng (customer) là bắt buộc."))
        if self.pet:
            pet_owner = frappe.db.get_value("Pet", self.pet, "customer")
            if pet_owner and pet_owner != self.customer:
                frappe.throw(_(f"Thú cưng '{self.pet}' không thuộc quyền sở hữu của khách hàng '{self.customer}'."))
        service_visit = getattr(self, "service_visit", None)
        if service_visit:
            visit = frappe.db.get_value("Service Visit", service_visit, ["customer", "pet"], as_dict=True)
            if not visit or visit.customer != self.customer or (getattr(self, "pet", None) and visit.pet != self.pet):
                frappe.throw(_("Phiếu dịch vụ không thuộc khách hàng hoặc thú cưng của Case."))

    def _validate_lifecycle(self):
        if getattr(self, "status", None) in ["Resolved", "Closed"]:
            res = getattr(self, "resolution", None)
            if not res or not str(res).strip():
                frappe.throw(_("Vui lòng nhập phương án xử lý (resolution) trước khi hoàn tất Case."))
            if not getattr(self, "resolved_date", None):
                self.resolved_date = now_datetime()

    def _set_defaults(self):
        if not getattr(self, "assigned_to", None):
            self.assigned_to = frappe.session.user if frappe.session.user else "Administrator"

    def _validate_compensation(self):
        membership_name = self.get("compensation_membership")
        if membership_name:
            membership = frappe.db.get_value(
                "Customer Membership", membership_name, ["customer", "pet"], as_dict=True
            )
            if not membership or membership.customer != self.customer or (
                membership.pet and membership.pet != self.pet
            ):
                frappe.throw(_("Thẻ bồi thường không thuộc khách hàng hoặc thú cưng của Case."))
        for field in ("compensation_benefit_quantity", "compensation_wallet_amount", "compensation_voucher_amount"):
            if float(self.get(field) or 0) < 0:
                frappe.throw(_("Giá trị bồi thường không được âm."))
        if self.get("compensation_benefit_quantity") and not self.get("compensation_benefit_type"):
            frappe.throw(_("Cần chọn loại quyền lợi khi hoàn lượt."))

        previous = self.get_doc_before_save() if hasattr(self, "get_doc_before_save") else None
        flags = getattr(self, "flags", {}) or {}
        if self.get("compensation_status") == "Applied" and (
            not previous or previous.compensation_status != "Applied"
        ) and not flags.get("applying_compensation"):
            frappe.throw(_("Bồi thường chỉ được áp dụng qua bước duyệt của quản lý."))
        if self.get("compensation_voucher_status") == "Used" and (
            not previous or previous.compensation_voucher_status != "Used"
        ) and not flags.get("redeeming_compensation"):
            frappe.throw(_("Voucher chỉ được đánh dấu đã dùng khi áp dụng vào phiếu dịch vụ."))
        if previous and previous.compensation_status == "Applied" and not (
            flags.get("applying_compensation") or flags.get("redeeming_compensation")
        ):
            protected = (
                "customer", "pet", "service_visit", "case_type", "resolution",
                "compensation_membership", "compensation_benefit_type", "compensation_benefit_quantity",
                "compensation_wallet_amount", "compensation_voucher_amount",
                "compensation_voucher_expires_on", "compensation_status", "compensation_voucher_status",
                "compensation_voucher_visit", "compensation_applied_by", "compensation_applied_at",
                "compensation_wallet_transaction", "compensation_voucher_code",
            )
            if any(self.get(field) != previous.get(field) for field in protected):
                frappe.throw(_("Bồi thường đã áp dụng; không thể sửa trực tiếp. Hãy tạo Case điều chỉnh mới."))

    def on_update(self):
        # The event carries no customer data; list permissions remain enforced by Frappe.
        frappe.publish_realtime(
            "petcare_case_changed", {"changed": True}, after_commit=True
        )
