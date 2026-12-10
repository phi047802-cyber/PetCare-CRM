# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt
"""
Báo cáo Giá Trị Vòng Đời Khách Hàng (CLV - mục B3).
Công thức:
  AOV = Tổng chi tiêu thực thu / Số lượt dịch vụ
  Tần suất/tháng = Số lượt dịch vụ / Số tháng quan sát (tối thiểu 1 tháng)
  CLV = AOV * Tần suất/tháng * (Biên lợi nhuận % / 100) * Thời gian gắn bó dự kiến (tháng)
"""

from datetime import datetime
import frappe
from frappe import _


def _calc_months_span(from_date, to_date) -> float:
    if from_date and to_date:
        d1 = datetime.strptime(str(from_date)[:10], "%Y-%m-%d").date()
        d2 = datetime.strptime(str(to_date)[:10], "%Y-%m-%d").date()
        days = max(1, (d2 - d1).days + 1)
        return max(1.0, round(days / 30.0, 2))
    return 6.0


def classify_clv_segment(clv_value: float):
    if clv_value >= 5_000_000:
        return "VIP (CLV Cao)", "Ưu tiên tặng gói Spa định kỳ, chăm sóc 1-1 & gia hạn sớm"
    if clv_value >= 2_000_000:
        return "Tiềm năng (Trung bình)", "Đề xuất nâng hạng gói Vàng / bán chéo dịch vụ Grooming"
    return "Phổ thông (Cần nuôi dưỡng)", "Gửi voucher kích hoạt quay lại & nhắc lịch theo chu kỳ"


def execute(filters=None):
    filters = frappe._dict(filters or {})
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")
    if from_date and to_date and str(from_date) > str(to_date):
        frappe.throw(_("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc."))

    margin_pct = float(filters.get("margin_pct") or 60.0)
    retention_months = int(filters.get("retention_months") or 12)
    margin_ratio = max(0.01, min(1.0, margin_pct / 100.0))
    months_span = _calc_months_span(from_date, to_date)

    columns = [
        {"label": _("Mã Khách Hàng"), "fieldname": "customer", "fieldtype": "Link", "options": "Contact", "width": 160},
        {"label": _("Tên Khách Hàng"), "fieldname": "customer_name", "fieldtype": "Data", "width": 180},
        {"label": _("Số Lượt DV"), "fieldname": "visit_count", "fieldtype": "Int", "width": 100},
        {"label": _("Tổng Chi Tiêu"), "fieldname": "total_spent", "fieldtype": "Currency", "width": 140},
        {"label": _("TB / Lượt (AOV)"), "fieldname": "avg_order_value", "fieldtype": "Currency", "width": 140},
        {"label": _("Tần Suất / Tháng"), "fieldname": "monthly_frequency", "fieldtype": "Float", "width": 130, "precision": 2},
        {"label": _("CLV Dự Kiến"), "fieldname": "clv_value", "fieldtype": "Currency", "width": 150},
        {"label": _("Phân Nhóm CLV"), "fieldname": "clv_tier", "fieldtype": "Data", "width": 170},
        {"label": _("Hành Động Đề Xuất"), "fieldname": "recommended_action", "fieldtype": "Data", "width": 280},
    ]

    conditions = ["sv.status = 'Completed'", "sv.docstatus != 2", "sv.customer IS NOT NULL", "sv.customer != ''"]
    params = {}
    if from_date:
        conditions.append("sv.visit_date >= %(from_date)s")
        params["from_date"] = from_date
    if to_date:
        conditions.append("sv.visit_date <= %(to_date)s")
        params["to_date"] = to_date

    where_clause = " AND ".join(conditions)
    rows = frappe.db.sql(
        f"""
        SELECT
            sv.customer,
            COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), sv.customer) AS customer_name,
            COUNT(*) AS visit_count,
            COALESCE(SUM(sv.final_price), 0) AS total_spent
        FROM `tabService Visit` sv
        LEFT JOIN `tabContact` c ON c.name = sv.customer
        WHERE {where_clause}
        GROUP BY sv.customer
        ORDER BY total_spent DESC, visit_count DESC
        """,
        params,
        as_dict=True,
    )

    data = []
    total_clv = 0.0
    vip_count = 0
    for r in rows:
        cnt = int(r.visit_count or 0)
        spent = float(r.total_spent or 0)
        aov = round(spent / cnt, 2) if cnt else 0.0
        freq = round(cnt / months_span, 2)
        clv = round(aov * freq * margin_ratio * retention_months, 2)
        tier, action = classify_clv_segment(clv)
        if tier.startswith("VIP"):
            vip_count += 1
        total_clv += clv

        data.append({
            "customer": r.customer,
            "customer_name": r.customer_name,
            "visit_count": cnt,
            "total_spent": spent,
            "avg_order_value": aov,
            "monthly_frequency": freq,
            "clv_value": clv,
            "clv_tier": tier,
            "recommended_action": action,
        })

    data.sort(key=lambda d: d["clv_value"], reverse=True)
    top_10 = data[:10]
    chart = {
        "data": {
            "labels": [d["customer_name"] for d in top_10] or [_("Chưa có dữ liệu")],
            "datasets": [{"name": _("CLV Dự Kiến (VND)"), "values": [d["clv_value"] for d in top_10] or [0]}],
        },
        "type": "bar",
        "height": 260,
        "colors": ["#0D9488"],
    }

    avg_clv = round(total_clv / len(data), 2) if data else 0.0
    report_summary = [
        {"value": len(data), "indicator": "Blue", "label": _("Khách hàng phân tích"), "datatype": "Int"},
        {"value": total_clv, "indicator": "Green", "label": _("Tổng CLV Dự Kiến"), "datatype": "Currency"},
        {"value": avg_clv, "indicator": "Purple", "label": _("CLV Trung Bình / Khách"), "datatype": "Currency"},
        {"value": vip_count, "indicator": "Orange", "label": _("Khách Hàng VIP"), "datatype": "Int"},
    ]

    message = _(
        "Công thức CLV = (TB/lượt) × (Lượt/tháng trong {0} tháng) × ({1}% biên lợi nhuận) × ({2} tháng gắn bó)."
    ).format(months_span, margin_pct, retention_months)

    return columns, data, message, chart, report_summary
