"""Manager-approved Case compensation with an auditable voucher redemption."""

import math

import frappe
from frappe import _
from frappe.utils import flt, getdate, now_datetime, nowdate

from petcare_crm.utils.security import (
    ROLE_CRM_MANAGER,
    ROLE_FRONT_DESK,
    check_role_permission,
    require_any_role,
)


@frappe.whitelist(methods=["POST"])
def apply_case_compensation(case_name: str):
    require_any_role(ROLE_CRM_MANAGER)
    for doctype, action in (
        ("PetCare Case", "write"),
        ("Customer Membership", "write"),
        ("Membership Transaction", "create"),
    ):
        check_role_permission(doctype, action, raise_exception=True)
    case = frappe.get_doc("PetCare Case", case_name, for_update=True)
    if case.compensation_status == "Applied":
        return {"case": case.name, "already_applied": True, "voucher_code": case.compensation_voucher_code}
    if case.status not in ("Resolved", "Closed") or case.case_type != "Complaint":
        frappe.throw(_("Chỉ bồi thường khi khiếu nại đã được giải quyết và có phương án xử lý."))

    quantity = int(case.compensation_benefit_quantity or 0)
    wallet_amount = flt(case.compensation_wallet_amount)
    voucher_amount = flt(case.compensation_voucher_amount)
    if (quantity < 0 or not math.isfinite(wallet_amount) or not math.isfinite(voucher_amount)
            or wallet_amount < 0 or voucher_amount < 0 or not (quantity or wallet_amount or voucher_amount)):
        frappe.throw(_("Cần nhập ít nhất một hình thức bồi thường với giá trị dương."))
    membership = None
    if quantity or wallet_amount:
        if not case.compensation_membership:
            frappe.throw(_("Cần chọn thẻ hội viên nhận lượt hoặc tiền bồi thường."))
        membership = frappe.get_doc("Customer Membership", case.compensation_membership, for_update=True)
        if membership.customer != case.customer or (membership.pet and membership.pet != case.pet):
            frappe.throw(_("Thẻ hội viên không thuộc khách hàng hoặc thú cưng của Case."))
        if membership.status != "Active" or (membership.end_date and getdate(membership.end_date) < getdate(nowdate())):
            frappe.throw(_("Chỉ cộng quyền lợi hoặc ví vào thẻ đang còn hiệu lực."))

    if quantity:
        benefit = next(
            (row for row in membership.benefits if row.benefit_type == case.compensation_benefit_type), None
        )
        if not benefit:
            frappe.throw(_("Loại quyền lợi bồi thường không có trong thẻ đã chọn."))
        benefit.total_quantity = int(benefit.total_quantity or 0) + quantity
        benefit.remaining_quantity = benefit.total_quantity - int(benefit.used_quantity or 0)

    if wallet_amount:
        balance_before = flt(membership.balance)
        membership.balance = balance_before + wallet_amount
    if membership and (quantity or wallet_amount):
        membership.save(ignore_permissions=True)
        membership.add_comment(
            "Info",
            _("Bồi thường từ Case {0}: cộng {1} lượt {2} và {3} VND vào ví.").format(
                case.name, quantity, case.compensation_benefit_type or "—", wallet_amount
            ),
        )

    if wallet_amount:
        transaction = frappe.get_doc({
            "doctype": "Membership Transaction", "membership": membership.name,
            "customer": case.customer, "transaction_type": "Refund",
            "amount": wallet_amount, "balance_before": balance_before,
            "balance_after": membership.balance, "payment_method": "Bồi thường",
            "reference_no": case.name, "processed_by": frappe.session.user,
            "transaction_date": now_datetime(),
            "notes": f"Bồi thường khiếu nại {case.name}: {case.resolution}",
        })
        transaction.insert(ignore_permissions=True)
        case.compensation_wallet_transaction = transaction.name

    if voucher_amount:
        expiry = case.compensation_voucher_expires_on
        if not expiry or getdate(expiry) < getdate(nowdate()):
            frappe.throw(_("Voucher cần có ngày hết hạn từ hôm nay trở đi."))
        case.compensation_voucher_code = f"PCV-{case.name}"
        case.compensation_voucher_status = "Issued"

    case.compensation_status = "Applied"
    case.compensation_applied_by = frappe.session.user
    case.compensation_applied_at = now_datetime()
    case.flags.applying_compensation = True
    case.save(ignore_permissions=True)
    case.add_comment("Info", _("Đã duyệt bồi thường: {0} lượt, {1} VND vào ví, voucher {2} VND.").format(quantity, wallet_amount, voucher_amount))
    return {
        "case": case.name, "already_applied": False,
        "wallet_transaction": case.compensation_wallet_transaction,
        "voucher_code": case.compensation_voucher_code,
    }


@frappe.whitelist(methods=["POST"])
def redeem_case_voucher(voucher_code: str, service_visit: str):
    require_any_role(ROLE_FRONT_DESK, ROLE_CRM_MANAGER)
    check_role_permission("PetCare Case", "write", raise_exception=True)
    check_role_permission("Service Visit", "write", raise_exception=True)
    case_name = str(voucher_code or "").removeprefix("PCV-")
    case = frappe.get_doc("PetCare Case", case_name, for_update=True)
    if case.compensation_voucher_code != voucher_code or case.compensation_status != "Applied":
        frappe.throw(_("Mã voucher không hợp lệ."))
    if case.compensation_voucher_status == "Used":
        frappe.throw(_("Voucher đã được sử dụng."))
    if getdate(case.compensation_voucher_expires_on) < getdate(nowdate()):
        frappe.throw(_("Voucher đã hết hạn."))

    visit = frappe.get_doc("Service Visit", service_visit, for_update=True)
    if visit.customer != case.customer or (case.pet and visit.pet != case.pet):
        frappe.throw(_("Voucher không thuộc khách hàng hoặc thú cưng của phiếu dịch vụ."))
    if visit.docstatus != 0 or visit.status != "Completed" or visit.payment_status != "Unpaid":
        frappe.throw(_("Chỉ áp dụng voucher cho phiếu hoàn tất, chưa thanh toán và chưa nộp."))
    if case.service_visit == visit.name:
        frappe.throw(_("Voucher bồi thường chỉ dùng cho lần dịch vụ sau."))
    amount = min(flt(case.compensation_voucher_amount), flt(visit.final_price))
    if amount <= 0:
        frappe.throw(_("Phiếu không còn số tiền để áp dụng voucher."))
    visit.final_price = flt(visit.final_price) - amount
    visit.notes = ((visit.notes or "") + f"\nVoucher {voucher_code}: -{amount:,.0f} VND").strip()
    visit.save(ignore_permissions=True)
    case.compensation_voucher_status = "Used"
    case.compensation_voucher_visit = visit.name
    case.flags.redeeming_compensation = True
    case.save(ignore_permissions=True)
    case.add_comment("Info", _("Voucher {0} đã sử dụng ở phiếu {1}: giảm {2} VND.").format(voucher_code, visit.name, amount))
    return {"case": case.name, "service_visit": visit.name, "discount": amount, "final_price": visit.final_price}
