# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt
"""
Báo cáo Pivot 2 chiều: Sales Team × Tháng (đáp ứng A5 & B4).
Hàng: Sales Team (PetCare Sales Team)
Cột: Các tháng YYYY-MM có cơ hội + Tổng Cộng + Chỉ Tiêu (Target) + Win Rate (%)
"""

import frappe
from frappe import _


def _month_key(val) -> str:
    if not val:
        return "Chưa hẹn chốt"
    s = str(val)
    return s[:7] if len(s) >= 7 else s


def execute(filters=None):
    filters = frappe._dict(filters or {})
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")
    if from_date and to_date and str(from_date) > str(to_date):
        frappe.throw(_("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc."))

    metric = filters.get("metric") or "Doanh số dự kiến (VND)"
    is_count = metric == "Số lượng cơ hội"
    won_only = metric == "Doanh số đã chốt (Closed Won)"

    conditions = ["1=1"]
    params = {}
    if from_date:
        conditions.append("expected_closing >= %(from_date)s")
        params["from_date"] = from_date
    if to_date:
        conditions.append("expected_closing <= %(to_date)s")
        params["to_date"] = to_date

    where_clause = " AND ".join(conditions)
    opps = frappe.db.sql(
        f"""
        SELECT
            COALESCE(NULLIF(sales_team, ''), 'Chưa phân Team') AS sales_team,
            expected_closing,
            stage,
            COALESCE(expected_amount, 0) AS expected_amount
        FROM `tabPetCare Opportunity`
        WHERE {where_clause}
        """,
        params,
        as_dict=True,
    )

    team_targets = {}
    try:
        for t in frappe.get_all("PetCare Sales Team", fields=["name", "target_amount"], limit_page_length=0):
            team_targets[t["name"]] = float(t.get("target_amount") or 0)
    except Exception:
        pass

    months_set = set()
    matrix = {}
    win_stats = {}

    for row in opps:
        team = row.sales_team
        m_key = _month_key(row.expected_closing)
        months_set.add(m_key)

        matrix.setdefault(team, {})
        win_stats.setdefault(team, {"won": 0, "closed": 0, "total": 0})
        win_stats[team]["total"] += 1

        stg = (row.stage or "").lower()
        if stg in ("closed won", "won"):
            win_stats[team]["won"] += 1
            win_stats[team]["closed"] += 1
        elif stg in ("closed lost", "lost", "cancelled"):
            win_stats[team]["closed"] += 1

        if is_count:
            val = 1.0
        elif won_only:
            val = float(row.expected_amount or 0) if stg in ("closed won", "won") else 0.0
        else:
            val = float(row.expected_amount or 0) if stg not in ("closed lost", "lost", "cancelled") else 0.0

        matrix[team][m_key] = matrix[team].get(m_key, 0.0) + val

    months = sorted(m for m in months_set if m != "Chưa hẹn chốt")
    if "Chưa hẹn chốt" in months_set:
        months.append("Chưa hẹn chốt")

    col_fieldtype = "Int" if is_count else "Currency"
    columns = [{"label": _("Sales Team"), "fieldname": "sales_team", "fieldtype": "Data", "width": 190}]
    for m in months:
        fieldname = f"m_{m.replace('-', '_')}" if m != "Chưa hẹn chốt" else "m_unscheduled"
        columns.append({"label": m, "fieldname": fieldname, "fieldtype": col_fieldtype, "width": 130})
    columns.extend([
        {"label": _("Tổng Cộng"), "fieldname": "row_total", "fieldtype": col_fieldtype, "width": 140},
        {"label": _("Chỉ Tiêu Team"), "fieldname": "target_amount", "fieldtype": "Currency", "width": 140},
        {"label": _("Win Rate (%)"), "fieldname": "win_rate_pct", "fieldtype": "Percent", "width": 110},
    ])

    data = []
    grand_total = 0.0
    for team in sorted(matrix.keys()):
        row_total = 0.0
        rec = {"sales_team": team}
        for m in months:
            fieldname = f"m_{m.replace('-', '_')}" if m != "Chưa hẹn chốt" else "m_unscheduled"
            v = matrix[team].get(m, 0.0)
            rec[fieldname] = int(v) if is_count else round(v, 2)
            row_total += v
        ws = win_stats[team]
        rec["row_total"] = int(row_total) if is_count else round(row_total, 2)
        rec["target_amount"] = team_targets.get(team, 0.0)
        rec["win_rate_pct"] = round(ws["won"] / ws["closed"] * 100.0, 1) if ws["closed"] else 0.0
        grand_total += row_total
        data.append(rec)

    datasets = []
    palette = ["#0D9488", "#D97706", "#2563EB", "#7C3AED"]
    for idx, rec in enumerate(data[:4]):
        datasets.append({
            "name": rec["sales_team"],
            "values": [rec.get(f"m_{m.replace('-', '_')}" if m != "Chưa hẹn chốt" else "m_unscheduled", 0) for m in months] or [0],
        })

    chart = {
        "data": {
            "labels": months or [_("Chưa có dữ liệu")],
            "datasets": datasets or [{"name": metric, "values": [0]}],
        },
        "type": "line",
        "height": 260,
        "colors": palette[: max(1, len(datasets))],
    }

    report_summary = [
        {"value": len(data), "indicator": "Blue", "label": _("Số Sales Team"), "datatype": "Int"},
        {"value": len(months), "indicator": "Purple", "label": _("Số Tháng Dữ Liệu"), "datatype": "Int"},
        {
            "value": int(grand_total) if is_count else round(grand_total, 2),
            "indicator": "Green",
            "label": _("Tổng " + metric),
            "datatype": col_fieldtype,
        },
    ]
    message = _("Bảng Pivot 2 chiều Sales Team × Tháng ({0}). Biểu đồ đường thể hiện xu hướng biến động theo tháng.").format(metric)
    return columns, data, message, chart, report_summary
