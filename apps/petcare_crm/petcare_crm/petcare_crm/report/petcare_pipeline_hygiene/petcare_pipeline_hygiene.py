# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from petcare_crm.utils.pipeline_hygiene import audit_pipeline_hygiene


def execute(filters=None):
    res = audit_pipeline_hygiene()
    columns = [
        {"label": _("Đối Tượng"), "fieldname": "doctype", "fieldtype": "Data", "width": 170},
        {"label": _("Mã Bản Ghi"), "fieldname": "record", "fieldtype": "Data", "width": 170},
        {"label": _("Tiêu Đề / Giai Đoạn"), "fieldname": "title", "fieldtype": "Data", "width": 220},
        {"label": _("Vấn Đề Cần Xử Lý (A9)"), "fieldname": "issue", "fieldtype": "Data", "width": 360},
    ]
    data = [
        {
            "doctype": row.get("doctype", ""),
            "record": row.get("record", ""),
            "title": row.get("title") or row.get("stage") or "",
            "issue": row.get("issue", ""),
        }
        for row in res.get("issues", [])
    ]

    report_summary = [
        {
            "value": res["a9a_next_activity_pct"],
            "indicator": "Green" if res["a9a_passed"] else "Red",
            "label": _("A9a · Có Activity Kế Tiếp (%)"),
            "datatype": "Percent",
        },
        {
            "value": res["a9b_overdue_gt_7d_count"],
            "indicator": "Green" if res["a9b_passed"] else "Red",
            "label": _("A9b · Quá Hạn > 7 Ngày"),
            "datatype": "Int",
        },
        {
            "value": res["a9c_missing_fields_count"],
            "indicator": "Green" if res["a9c_passed"] else "Red",
            "label": _("A9c · Thiếu Trường Dự Báo"),
            "datatype": "Int",
        },
        {
            "value": res["a9d_closed_issues_count"],
            "indicator": "Green" if res["a9d_passed"] else "Red",
            "label": _("A9d · Lỗi Cơ Hội Đã Đóng"),
            "datatype": "Int",
        },
    ]

    status_txt = _("ĐẠT CHUẨN PIPELINE SẠCH (A9)") if res["overall_passed"] else _("CẦN RÀ SOÁT CÁC MỤC DƯỚI ĐÂY")
    return columns, data, status_txt, None, report_summary
