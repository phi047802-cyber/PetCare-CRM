# Copyright (c) 2026, PetCare Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class PetCareSalesTeam(Document):
    def validate(self):
        users = [m.user for m in (self.members or [])]
        if len(users) != len(set(users)):
            frappe.throw(_("Một người chỉ được thêm vào Sales Team một lần."))
        # Trưởng nhóm luôn là thành viên của nhóm
        if self.team_leader and self.team_leader not in users:
            self.append("members", {"user": self.team_leader, "role_in_team": "Trưởng nhóm"})
        if self.target_amount is not None and float(self.target_amount) < 0:
            frappe.throw(_("Chỉ tiêu doanh số không được âm."))


def get_team_for_user(user):
    """Trả về Sales Team (đang hoạt động) mà user là thành viên, hoặc None."""
    if not user:
        return None
    rows = frappe.get_all(
        "PetCare Sales Team Member",
        filters={"user": user, "parenttype": "PetCare Sales Team"},
        fields=["parent"],
        limit_page_length=0,
    )
    for r in rows:
        if frappe.db.get_value("PetCare Sales Team", r.parent, "is_active"):
            return r.parent
    return None
