# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _


def execute(filters=None):
    filters = filters or {}
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")
    if from_date and to_date and str(from_date) > str(to_date):
        frappe.throw(_("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc."))

    columns = [
        {"label": _("Loại Dịch Vụ"), "fieldname": "service_type", "fieldtype": "Data", "width": 200},
        {"label": _("Số Lượt"), "fieldname": "visit_count", "fieldtype": "Int", "width": 100},
        {"label": _("Doanh Số Niêm Yết"), "fieldname": "gross_revenue", "fieldtype": "Currency", "width": 160},
        {"label": _("Khấu Trừ Hội Viên"), "fieldname": "total_discount", "fieldtype": "Currency", "width": 160},
        {"label": _("Thực Thu Sau Giảm"), "fieldname": "net_revenue", "fieldtype": "Currency", "width": 160},
        {"label": _("TB / Lượt"), "fieldname": "avg_ticket", "fieldtype": "Currency", "width": 140},
        {"label": _("Tỷ Lệ Dùng Thẻ (%)"), "fieldname": "member_usage_pct", "fieldtype": "Percent", "width": 150},
    ]

    conditions = ["status = 'Completed'", "docstatus != 2"]
    params = {}
    if from_date:
        conditions.append("visit_date >= %(from_date)s")
        params["from_date"] = from_date
    if to_date:
        conditions.append("visit_date <= %(to_date)s")
        params["to_date"] = to_date

    where_clause = " AND ".join(conditions)
    rows = frappe.db.sql(
        f"""
        SELECT
            COALESCE(NULLIF(service_type, ''), 'Khác') AS service_type,
            COUNT(*) AS visit_count,
            COALESCE(SUM(original_price), 0) AS gross_revenue,
            COALESCE(SUM(discount_amount), 0) AS total_discount,
            COALESCE(SUM(final_price), 0) AS net_revenue,
            SUM(CASE WHEN membership IS NOT NULL AND membership != '' THEN 1 ELSE 0 END) AS member_visits
        FROM `tabService Visit`
        WHERE {where_clause}
        GROUP BY COALESCE(NULLIF(service_type, ''), 'Khác')
        ORDER BY gross_revenue DESC
        """,
        params,
        as_dict=True,
    )

    data = []
    total_visits = 0
    total_gross = 0.0
    total_discount = 0.0
    total_net = 0.0

    for r in rows:
        cnt = int(r.visit_count or 0)
        gross = float(r.gross_revenue or 0)
        disc = float(r.total_discount or 0)
        net = float(r.net_revenue or 0)
        mem_cnt = int(r.member_visits or 0)
        avg_ticket = round(net / cnt, 2) if cnt else 0.0
        mem_pct = round((mem_cnt / cnt) * 100.0, 1) if cnt else 0.0

        total_visits += cnt
        total_gross += gross
        total_discount += disc
        total_net += net

        data.append({
            "service_type": r.service_type,
            "visit_count": cnt,
            "gross_revenue": gross,
            "total_discount": disc,
            "net_revenue": net,
            "avg_ticket": avg_ticket,
            "member_usage_pct": mem_pct,
        })

    chart = {
        "data": {
            "labels": [d["service_type"] for d in data] or [_("Chưa có dữ liệu")],
            "datasets": [
                {"name": _("Doanh số niêm yết"), "values": [d["gross_revenue"] for d in data] or [0]},
                {"name": _("Thực thu sau giảm"), "values": [d["net_revenue"] for d in data] or [0]},
            ],
        },
        "type": "bar",
        "height": 280,
        "colors": ["#94A3B8", "#0D9488"],
    }

    report_summary = [
        {"value": total_visits, "indicator": "blue", "label": _("Tổng Lượt Dịch Vụ"), "datatype": "Int"},
        {"value": total_gross, "indicator": "grey", "label": _("Doanh Số Niêm Yết"), "datatype": "Currency"},
        {"value": total_discount, "indicator": "orange", "label": _("Tổng Ưu Đãi Hội Viên"), "datatype": "Currency"},
        {"value": total_net, "indicator": "green", "label": _("Thực Thu Sau Giảm"), "datatype": "Currency"},
    ]

    return columns, data, None, chart, report_summary
