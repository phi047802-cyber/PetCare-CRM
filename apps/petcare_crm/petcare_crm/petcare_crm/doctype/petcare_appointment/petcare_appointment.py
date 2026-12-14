# Copyright (c) 2026, PetCare Team and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document
from frappe import _


class PetCareAppointment(Document):
    def validate(self):
        # 1. Kiem tra khach hang
        if not self.customer:
            frappe.throw(_("Khách hàng (customer) là bắt buộc."))
        if hasattr(frappe, "db") and frappe.db and hasattr(frappe.db, "exists"):
            if not frappe.db.exists("Contact", self.customer):
                frappe.throw(_(f"Khách hàng '{self.customer}' không tồn tại."))

        # 2. Kiem tra thu cung va quyen so huu
        if not self.pet:
            frappe.throw(_("Thú cưng (pet) là bắt buộc."))
        if hasattr(frappe, "db") and frappe.db and hasattr(frappe.db, "get_value"):
            pet_cust = frappe.db.get_value("Pet", self.pet, "customer")
            if pet_cust and pet_cust != self.customer:
                frappe.throw(_(f"Thú cưng '{self.pet}' thuộc sở hữu của '{pet_cust}', không khớp với '{self.customer}'."))

        # 3. Kiem tra ngay gio
        if not self.appointment_date:
            frappe.throw(_("Ngày hẹn (appointment_date) là bắt buộc."))

        # 4. Chi nhanh mac dinh
        if not self.branch:
            self.branch = "CN-TRUNGTAM"

        # 5. Trang thai mac dinh
        if not self.status:
            self.status = "Scheduled"

    def check_in(self, technician: str = None) -> str:
        """
        Nghiep vu Check-in tai quay Le Tan:
        - Chuyen trang thai sang Checked-In.
        - Tu dong khoi tao phieu Service Visit de bac si/ky thuat vien thuc hien.
        """
        if self.status in ["Completed", "Cancelled"]:
            frappe.throw(_(f"Không thể check-in lịch hẹn đã ở trạng thái {self.status}."))

        self.status = "Checked-In"
        valid_tech = technician or getattr(self, "assigned_staff", None)
        if valid_tech and frappe and hasattr(frappe, "db") and hasattr(frappe.db, "exists"):
            if not frappe.db.exists("User", valid_tech):
                session_u = getattr(frappe.session, "user", None) if hasattr(frappe, "session") else None
                if session_u and frappe.db.exists("User", session_u):
                    valid_tech = session_u
                elif frappe.db.exists("User", "Administrator"):
                    valid_tech = "Administrator"
                else:
                    valid_tech = None
        if valid_tech:
            self.assigned_staff = valid_tech

        # Tu dong tao phieu Service Visit neu chua co
        visit_name = getattr(self, "linked_service_visit", None)
        if not visit_name and hasattr(frappe, "get_doc"):
            service_id = getattr(self, "service", None)
            original_price = 0.0
            if service_id:
                service_price = frappe.db.get_value(
                    "PetCare Service", service_id, "standard_price"
                )
                original_price = float(service_price or 0.0)

            visit_doc = frappe.get_doc({
                "doctype": "Service Visit",
                "customer": self.customer,
                "pet": self.pet,
                "service_type": getattr(self, "service_type", None) or "Other",
                "service": service_id,
                # Ngày phục vụ là ngày khách thực sự đến, không phải ngày hẹn (khách có thể đến trễ hẹn)
                "visit_date": frappe.utils.nowdate(),
                "branch": getattr(self, "branch", None) or "CN-TRUNGTAM",
                "original_price": original_price,
                "technician": valid_tech,
                "status": "In Progress",
                "notes": f"Khởi tạo từ lịch hẹn {self.name}. {getattr(self, 'notes', '') or ''}",
            })
            visit_doc.insert(ignore_permissions=True)
            self.linked_service_visit = visit_doc.name
            visit_name = visit_doc.name

        self.save(ignore_permissions=True)
        return visit_name

    def cancel_appointment(self, reason: str = None):
        """Huy lich hen co luu ly do."""
        if self.status == "Completed":
            frappe.throw(_("Không thể hủy lịch hẹn đã hoàn thành dịch vụ."))
        if self.status == "Checked-In":
            frappe.throw(_("Lịch đã check-in có phiếu dịch vụ; cần xử lý phiếu trước khi hủy lịch."))
        self.status = "Cancelled"
        if reason:
            self.cancellation_reason = reason
        self.save(ignore_permissions=True)
