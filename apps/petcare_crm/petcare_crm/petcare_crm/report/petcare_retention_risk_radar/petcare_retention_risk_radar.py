# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _


def execute(filters=None):
    filters = filters or {}
    rec_type = filters.get("recommendation_type")
    status_filter = filters.get("status")

    columns = [
        {"label": _("Mã Đề Xuất"), "fieldname": "name", "fieldtype": "Link", "options": "Care Recommendation", "width": 160},
        {"label": _("Khách Hàng"), "fieldname": "customer", "fieldtype": "Link", "options": "Contact", "width": 160},
        {"label": _("Thú Cưng"), "fieldname": "pet", "fieldtype": "Link", "options": "Pet", "width": 140},
        {"label": _("Dịch Vụ"), "fieldname": "service_type", "fieldtype": "Data", "width": 120},
        {"label": _("Loại Cảnh Báo"), "fieldname": "recommendation_type", "fieldtype": "Data", "width": 120},
        {"label": _("Trạng Thái"), "fieldname": "status", "fieldtype": "Data", "width": 110},
        {"label": _("Ngày Đề Xuất"), "fieldname": "recommendation_date", "fieldtype": "Date", "width": 110},
        {"label": _("Ưu Tiên"), "fieldname": "priority", "fieldtype": "Data", "width": 95},
        {"label": _("Lý Do / Gợi Ý CSKH"), "fieldname": "reason", "fieldtype": "Data", "width": 280},
    ]

    conditions = ["1=1"]
    params = {}
    if rec_type:
        conditions.append("recommendation_type = %(recommendation_type)s")
        params["recommendation_type"] = rec_type
    if status_filter:
        conditions.append("status = %(status)s")
        params["status"] = status_filter

    where_clause = " AND ".join(conditions)
    rows = frappe.db.sql(
        f"""
        SELECT
            name, customer, pet, service_type, recommendation_type,
            status, recommendation_date, priority, reason
        FROM `tabCare Recommendation`
        WHERE {where_clause}
        ORDER BY recommendation_date DESC, modified DESC
        """,
        params,
        as_dict=True,
    )

    status_order = ["NEW", "ASSIGNED", "CONTACTED", "CONVERTED", "DISMISSED"]
    status_counts = {s: 0 for s in status_order}
    at_risk_count = 0
    due_or_renewal_count = 0

    for r in rows:
        st = (r.status or "NEW").upper()
        status_counts[st] = status_counts.get(st, 0) + 1
        rt = (r.recommendation_type or "").upper()
        if rt == "AT_RISK":
            at_risk_count += 1
        elif rt in ("DUE_SOON", "RENEWAL"):
            due_or_renewal_count += 1

    chart = {
        "data": {
            "labels": status_order,
            "datasets": [
                {
                    "name": _("Số lượng đề xuất"),
                    "values": [status_counts[s] for s in status_order],
                }
            ],
        },
        "type": "donut",
        "height": 260,
        "colors": ["#F59E0B", "#3B82F6", "#8B5CF6", "#0D9488", "#94A3B8"],
    }

    report_summary = [
        {"value": len(rows), "indicator": "blue", "label": _("Tổng đề xuất"), "datatype": "Int"},
        {"value": at_risk_count, "indicator": "red", "label": _("Nguy cơ rời bỏ"), "datatype": "Int"},
        {"value": due_or_renewal_count, "indicator": "orange", "label": _("Sắp đến hạn / Gia hạn"), "datatype": "Int"},
        {"value": status_counts["CONVERTED"], "indicator": "green", "label": _("Đã chuyển đổi"), "datatype": "Int"},
    ]

    return columns, rows, None, chart, report_summary
