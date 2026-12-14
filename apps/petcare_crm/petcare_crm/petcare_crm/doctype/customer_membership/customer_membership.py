import frappe
from frappe.model.document import Document
from datetime import date, datetime

from petcare_crm.utils.plan_benefits import benefits_from_plan, end_date_from_plan


class CustomerMembership(Document):
    def validate(self):
        self._apply_plan_defaults()

        # Validate ngày hiệu lực
        if self.start_date and self.end_date:
            s_date = self.start_date if isinstance(self.start_date, date) else datetime.strptime(str(self.start_date)[:10], "%Y-%m-%d").date()
            e_date = self.end_date if isinstance(self.end_date, date) else datetime.strptime(str(self.end_date)[:10], "%Y-%m-%d").date()
            if e_date < s_date:
                frappe.throw("Ngày kết thúc (End Date) không được nhỏ hơn ngày bắt đầu (Start Date).")

        # Tính lại remaining_quantity cho tất cả benefits
        for b in self.benefits:
            b.remaining_quantity = (b.total_quantity or 0) - (b.used_quantity or 0)
            if b.remaining_quantity < 0:
                frappe.throw(
                    f"Benefit '{b.benefit_type}': used ({b.used_quantity}) "
                    f"vượt total ({b.total_quantity}). Vui lòng kiểm tra lại."
                )

        # Auto-expire nếu quá end_date
        if self.status == "Active" and self.end_date:
            if isinstance(self.end_date, str):
                end = datetime.strptime(str(self.end_date)[:10], "%Y-%m-%d").date()
            else:
                end = self.end_date
            if end < date.today():
                self.status = "Expired"
        # Validate balance không âm
        if hasattr(self, 'balance') and self.balance and float(self.balance) < 0:
            frappe.throw('Số dư tài khoản không được âm.')

    def _apply_plan_defaults(self):
        """Thẻ mới chọn gói mà chưa có quyền lợi -> chép quyền lợi của gói; thiếu ngày hết hạn -> tính theo thời hạn gói.

        Không ghi đè: thẻ đã có dòng quyền lợi (gia hạn có rollover, nhập tay có chủ đích) giữ nguyên.
        """
        plan_name = getattr(self, "membership_plan", None)
        if not plan_name:
            return
        is_new = getattr(self, "is_new", None)
        needs_benefits = bool(callable(is_new) and is_new()) and not getattr(self, "benefits", None)
        needs_end_date = bool(getattr(self, "start_date", None)) and not getattr(self, "end_date", None)
        if not (needs_benefits or needs_end_date):
            return
        plan = frappe.get_cached_doc("Membership Plan", plan_name)
        if needs_benefits:
            for row in benefits_from_plan(plan.get("benefits") or []):
                self.append("benefits", row)
        if needs_end_date:
            end = end_date_from_plan(self.start_date, plan.get("duration_months"))
            if end:
                self.end_date = end
