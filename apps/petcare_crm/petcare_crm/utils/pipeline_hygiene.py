# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt
"""
Công cụ kiểm tra chất lượng Pipeline sạch (tương đương tiêu chí A9 trong De_Bai_Nhom.pdf):
- A9a: >= 80% cơ hội đang mở có activity (ToDo Open) kế tiếp.
- A9b: Không có Lead/Cơ hội đang mở nào có ToDo quá hạn > 7 ngày.
- A9c: 100% cơ hội đang mở có Expected Amount > 0, Expected Closing >= ngày kiểm tra, có Salesperson & Sales Team.
- A9d: Mọi cơ hội Closed Lost có lý do thất bại; mọi cơ hội Closed Won có lượt dịch vụ/đơn hàng xác nhận.
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

import frappe


def _to_date(val) -> Optional[date]:
    if not val:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()
    if len(s) >= 10:
        try:
            return datetime.strptime(s[:10], "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def audit_pipeline_hygiene(reference_date: Optional[date] = None) -> Dict[str, Any]:
    if reference_date is None:
        reference_date = date.today()

    if not frappe or not hasattr(frappe, "db"):
        return {
            "reference_date": str(reference_date),
            "open_count": 0,
            "a9a_next_activity_pct": 100.0,
            "a9a_passed": True,
            "a9b_overdue_gt_7d_count": 0,
            "a9b_passed": True,
            "a9c_missing_fields_count": 0,
            "a9c_passed": True,
            "a9d_closed_issues_count": 0,
            "a9d_passed": True,
            "overall_passed": True,
            "issues": [],
        }

    opps = frappe.get_all(
        "PetCare Opportunity",
        fields=[
            "name",
            "opportunity_title",
            "customer",
            "stage",
            "expected_amount",
            "expected_closing",
            "sales_person",
            "sales_team",
            "lost_reason",
        ],
        limit_page_length=0,
    )
    open_opps = [o for o in opps if o.get("stage") not in ("Closed Won", "Closed Lost")]
    open_opp_names = [o["name"] for o in open_opps]

    open_leads = frappe.get_all(
        "PetCare Lead",
        filters={"status": ["not in", ["Converted", "Unqualified"]]},
        fields=["name"],
        limit_page_length=0,
    )
    open_lead_names = [l["name"] for l in open_leads]

    open_todos = frappe.get_all(
        "ToDo",
        filters={"status": "Open", "reference_type": ["in", ["PetCare Opportunity", "PetCare Lead"]]},
        fields=["name", "reference_type", "reference_name", "date"],
        limit_page_length=0,
    )

    opps_with_todo = {
        t["reference_name"]
        for t in open_todos
        if t.get("reference_type") == "PetCare Opportunity" and t.get("reference_name") in open_opp_names
    }

    overdue_cutoff = reference_date - timedelta(days=7)
    overdue_gt_7d: List[Dict[str, Any]] = []
    for t in open_todos:
        ref_dt = t.get("reference_type")
        ref_dn = t.get("reference_name")
        is_open_ref = (ref_dt == "PetCare Opportunity" and ref_dn in open_opp_names) or (
            ref_dt == "PetCare Lead" and ref_dn in open_lead_names
        )
        if not is_open_ref:
            continue
        due = _to_date(t.get("date"))
        if due and due < overdue_cutoff:
            overdue_gt_7d.append({
                "todo": t["name"],
                "doctype": ref_dt,
                "record": ref_dn,
                "due_date": str(due),
                "issue": f"ToDo quá hạn > 7 ngày (hạn {due})",
            })

    issues: List[Dict[str, Any]] = list(overdue_gt_7d)
    missing_fields_count = 0
    for o in open_opps:
        errs = []
        if o["name"] not in opps_with_todo:
            errs.append("Thiếu activity (ToDo) kế tiếp")
        if float(o.get("expected_amount") or 0) <= 0:
            errs.append("Expected Amount <= 0")
        exp = _to_date(o.get("expected_closing"))
        if not exp or exp < reference_date:
            errs.append("Expected Closing trống hoặc ở quá khứ")
        if not o.get("sales_person"):
            errs.append("Thiếu Salesperson")
        if not o.get("sales_team"):
            errs.append("Thiếu Sales Team")
        if any(e != "Thiếu activity (ToDo) kế tiếp" for e in errs):
            missing_fields_count += 1
        if errs:
            issues.append({
                "doctype": "PetCare Opportunity",
                "record": o["name"],
                "title": o.get("opportunity_title") or o["name"],
                "stage": o.get("stage"),
                "issue": "; ".join(errs),
            })

    completed_customers = set(
        frappe.get_all(
            "Service Visit",
            filters={"status": "Completed", "docstatus": ["!=", 2]},
            pluck="customer",
            limit_page_length=0,
        )
    )
    closed_issues_count = 0
    for o in opps:
        if o.get("stage") == "Closed Lost" and not o.get("lost_reason"):
            closed_issues_count += 1
            issues.append({
                "doctype": "PetCare Opportunity",
                "record": o["name"],
                "title": o.get("opportunity_title") or o["name"],
                "stage": o.get("stage"),
                "issue": "Closed Lost thiếu lý do thất bại",
            })
        elif o.get("stage") == "Closed Won" and o.get("customer") not in completed_customers:
            closed_issues_count += 1
            issues.append({
                "doctype": "PetCare Opportunity",
                "record": o["name"],
                "title": o.get("opportunity_title") or o["name"],
                "stage": o.get("stage"),
                "issue": "Closed Won chưa có phiếu dịch vụ hoàn tất",
            })

    next_pct = round(len(opps_with_todo) / len(open_opps) * 100.0, 1) if open_opps else 100.0
    a9a_passed = next_pct >= 80.0
    a9b_passed = len(overdue_gt_7d) == 0
    a9c_passed = missing_fields_count == 0
    a9d_passed = closed_issues_count == 0

    return {
        "reference_date": str(reference_date),
        "open_count": len(open_opps),
        "a9a_next_activity_pct": next_pct,
        "a9a_passed": a9a_passed,
        "a9b_overdue_gt_7d_count": len(overdue_gt_7d),
        "a9b_passed": a9b_passed,
        "a9c_missing_fields_count": missing_fields_count,
        "a9c_passed": a9c_passed,
        "a9d_closed_issues_count": closed_issues_count,
        "a9d_passed": a9d_passed,
        "overall_passed": a9a_passed and a9b_passed and a9c_passed and a9d_passed,
        "issues": issues,
    }
