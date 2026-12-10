# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt

from collections import Counter
import frappe
from frappe import _
from petcare_crm.utils.rfm_and_lead_scoring import compute_all_lead_scores, compute_rfm_segments


def execute(filters=None):
    filters = frappe._dict(filters or {})
    mode = filters.get("mode") or "Phân khúc khách hàng (RFM)"

    if mode == "Chấm điểm Lead (Lead Scoring)":
        rows = compute_all_lead_scores()
        columns = [
            {"label": _("Mã Lead"), "fieldname": "lead_id", "fieldtype": "Link", "options": "PetCare Lead", "width": 150},
            {"label": _("Tên Khách Tiềm Năng"), "fieldname": "lead_name", "fieldtype": "Data", "width": 180},
            {"label": _("Nguồn"), "fieldname": "lead_source", "fieldtype": "Data", "width": 140},
            {"label": _("Trạng Thái"), "fieldname": "status", "fieldtype": "Data", "width": 110},
            {"label": _("Điểm (0-100)"), "fieldname": "score", "fieldtype": "Int", "width": 110},
            {"label": _("Xếp Hạng"), "fieldname": "tier", "fieldtype": "Data", "width": 120},
            {"label": _("Yếu Tố Cộng Điểm"), "fieldname": "reasons", "fieldtype": "Data", "width": 260},
            {"label": _("Hành Động Gợi Ý"), "fieldname": "recommended_action", "fieldtype": "Data", "width": 260},
        ]
        tier_counts = Counter(r["tier"] for r in rows)
        labels = ["Hot (>=70)", "Warm (45-69)", "Cold (<45)"]
        chart = {
            "data": {
                "labels": labels,
                "datasets": [{"name": _("Số lượng Lead"), "values": [tier_counts.get(l, 0) for l in labels]}],
            },
            "type": "bar",
            "height": 250,
            "colors": ["#0D9488"],
        }
        report_summary = [
            {"value": len(rows), "indicator": "Blue", "label": _("Tổng Lead Đang Mở"), "datatype": "Int"},
            {"value": tier_counts.get("Hot (>=70)", 0), "indicator": "Red", "label": _("Lead Hot (>=70)"), "datatype": "Int"},
            {"value": tier_counts.get("Warm (45-69)", 0), "indicator": "Orange", "label": _("Lead Warm (45-69)"), "datatype": "Int"},
            {"value": tier_counts.get("Cold (<45)", 0), "indicator": "Grey", "label": _("Lead Cold (<45)"), "datatype": "Int"},
        ]
        msg = _("Chấm điểm ưu tiên Lead tự động dựa trên Nguồn, Độ đầy đủ thông tin, Trạng thái và Tương tác.")
        return columns, rows, msg, chart, report_summary

    rows = compute_rfm_segments()
    columns = [
        {"label": _("Mã Khách Hàng"), "fieldname": "customer", "fieldtype": "Link", "options": "Contact", "width": 150},
        {"label": _("Tên Khách Hàng"), "fieldname": "customer_name", "fieldtype": "Data", "width": 180},
        {"label": _("Recency (Ngày)"), "fieldname": "recency_days", "fieldtype": "Int", "width": 120},
        {"label": _("Frequency (Lượt)"), "fieldname": "frequency", "fieldtype": "Int", "width": 120},
        {"label": _("Monetary (VND)"), "fieldname": "monetary", "fieldtype": "Currency", "width": 150},
        {"label": _("Mã RFM"), "fieldname": "rfm_code", "fieldtype": "Data", "width": 90},
        {"label": _("Phân Khúc"), "fieldname": "segment", "fieldtype": "Data", "width": 180},
        {"label": _("Chiến Lược Chăm Sóc"), "fieldname": "recommended_action", "fieldtype": "Data", "width": 300},
    ]
    seg_counts = Counter(r["segment"] for r in rows)
    seg_labels = list(seg_counts.keys()) or [_("Chưa có dữ liệu")]
    chart = {
        "data": {
            "labels": seg_labels,
            "datasets": [{"name": _("Số khách hàng"), "values": [seg_counts[s] for s in seg_labels] if rows else [0]}],
        },
        "type": "bar",
        "height": 250,
        "colors": ["#0D9488"],
    }
    report_summary = [
        {"value": len(rows), "indicator": "Blue", "label": _("Tổng Khách RFM"), "datatype": "Int"},
        {"value": seg_counts.get("Champions", 0), "indicator": "Green", "label": _("Champions (VIP)"), "datatype": "Int"},
        {"value": seg_counts.get("Loyal Customers", 0), "indicator": "Purple", "label": _("Loyal Customers"), "datatype": "Int"},
        {"value": seg_counts.get("At-Risk (Cần giữ chân)", 0), "indicator": "Red", "label": _("At-Risk RFM"), "datatype": "Int"},
    ]
    msg = _("Phân khúc RFM tính trực tiếp từ lịch sử Service Visit hoàn tất (Recency, Frequency, Monetary).")
    return columns, rows, msg, chart, report_summary
