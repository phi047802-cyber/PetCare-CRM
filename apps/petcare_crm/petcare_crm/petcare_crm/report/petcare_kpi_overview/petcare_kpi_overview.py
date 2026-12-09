# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from petcare_crm.utils.analytics_service import AnalyticsService

STAGE_ORDER = ["Prospecting", "Qualification", "Proposal", "Negotiation", "Closed Won", "Closed Lost"]


def _money(value):
    return frappe.format_value(value, {"fieldtype": "Currency"})


def execute(filters=None):
    filters = frappe._dict(filters or {})
    from_date = filters.get("from_date")
    to_date = filters.get("to_date")
    sales_team = filters.get("sales_team")
    if from_date and to_date and str(from_date) > str(to_date):
        frappe.throw(_("Ngày bắt đầu phải trước hoặc bằng ngày kết thúc."))
    if sales_team and not frappe.db.exists("PetCare Sales Team", sales_team):
        frappe.throw(_("Không tìm thấy Sales Team {0}.").format(sales_team))

    columns = [
        {"label": _("Chỉ Số (KPI)"), "fieldname": "kpi_name", "fieldtype": "Data", "width": 240},
        {"label": _("Giá Trị Thực Tế"), "fieldname": "metric_value", "fieldtype": "Data", "width": 160},
        {"label": _("Chi Tiết"), "fieldname": "details", "fieldtype": "Data", "width": 280},
        {"label": _("Công Thức"), "fieldname": "formula", "fieldtype": "Data", "width": 300},
        {"label": _("Phạm Vi Lọc"), "fieldname": "scope", "fieldtype": "Data", "width": 200},
    ]

    dash = AnalyticsService.get_full_crm_dashboard(from_date, to_date, sales_team=sales_team)
    lead_m = dash["lead_conversion"]
    pipe_m = dash["sales_pipeline"]
    mem_m = dash["membership_status"]
    srv_m = dash["service_visits"]
    care_m = dash["care_retention"]

    team_scope = _("Team: {0}").format(sales_team) if sales_team else _("Mọi team")
    period = _("Theo khoảng ngày")
    snapshot = _("Hiện tại (không theo ngày, không theo team)")

    data = [
        {
            "kpi_name": "Tỷ lệ chuyển đổi Lead",
            "metric_value": f"{lead_m['conversion_rate_pct']}%",
            "details": f"{lead_m['converted_leads']} / {lead_m['total_leads']} Lead đã chuyển đổi",
            "formula": "Lead Converted / Tổng Lead tạo trong kỳ × 100",
            "scope": f"{period}; {team_scope}",
        },
        {
            "kpi_name": "Giá trị pipeline đang mở",
            "metric_value": _money(pipe_m["total_pipeline_amount"]),
            "details": f"{pipe_m['open_opportunities']} cơ hội chưa đóng",
            "formula": "Σ Expected Amount của cơ hội chưa Won/Lost",
            "scope": f"Hiện tại; {team_scope}",
        },
        {
            "kpi_name": "Doanh thu dự báo có trọng số",
            "metric_value": _money(pipe_m["total_weighted_amount"]),
            "details": "Dự báo theo xác suất từng giai đoạn",
            "formula": "Σ Expected Amount × Probability / 100 (cơ hội đang mở)",
            "scope": f"Hiện tại; {team_scope}",
        },
        {
            "kpi_name": "Tỷ lệ thắng cơ hội (Win rate)",
            "metric_value": f"{pipe_m['win_rate_pct']}%",
            "details": f"Won {pipe_m['won_count']} / Lost {pipe_m['lost_count']}; giá trị Won {_money(pipe_m['won_amount'])}",
            "formula": "Won / (Won + Lost) × 100",
            "scope": f"Hiện tại; {team_scope}",
        },
        {
            "kpi_name": "Thẻ hội viên đang hoạt động",
            "metric_value": f"{mem_m['active_memberships']} thẻ",
            "details": f"Tổng số dư ví: {_money(mem_m['total_member_balance'])}",
            "formula": "Đếm Customer Membership có status = Active",
            "scope": snapshot,
        },
        {
            "kpi_name": "Thẻ sắp hết hạn (≤ 7 ngày)",
            "metric_value": f"{mem_m['expiring_within_7_days_count']} thẻ",
            "details": f"Trong 30 ngày tới: {mem_m['expiring_within_30_days_count']} thẻ",
            "formula": "Thẻ Active có 0 ≤ end_date − hôm nay ≤ 7",
            "scope": snapshot,
        },
        {
            "kpi_name": "Lượt dịch vụ hoàn tất",
            "metric_value": f"{srv_m['total_service_visits']} lượt",
            "details": f"Giá trị sau giảm giá: {_money(srv_m['net_revenue'])} (không phải số tiền đã thu)",
            "formula": "Đếm Service Visit Completed, không tính phiếu đã hủy",
            "scope": period,
        },
        {
            "kpi_name": "Ưu đãi hội viên đã áp dụng",
            "metric_value": _money(srv_m["total_discounts_granted"]),
            "details": f"Giá niêm yết: {_money(srv_m['gross_revenue'])}",
            "formula": "Σ discount_amount của lượt dịch vụ hoàn tất",
            "scope": period,
        },
        {
            "kpi_name": "Đề xuất sắp đến chu kỳ (Due Soon)",
            "metric_value": f"{care_m['due_soon_total']} đề xuất",
            "details": "Tổng bản ghi theo loại, gồm cả đề xuất đã xử lý",
            "formula": "Đếm Care Recommendation loại DUE_SOON",
            "scope": snapshot,
        },
        {
            "kpi_name": "Đề xuất nguy cơ rời bỏ (At Risk)",
            "metric_value": f"{care_m['at_risk_total']} đề xuất",
            "details": "Tổng bản ghi theo loại, gồm cả đề xuất đã xử lý",
            "formula": "Đếm Care Recommendation loại AT_RISK",
            "scope": snapshot,
        },
        {
            "kpi_name": "Tỷ lệ chốt đề xuất chăm sóc",
            "metric_value": f"{care_m['conversion_rate_pct']}%",
            "details": f"Đã liên hệ hoặc chốt: {care_m['contacted_or_converted_count']}; tổng: {care_m['total_recommendations']}",
            "formula": "Đề xuất CONVERTED / Tổng đề xuất × 100",
            "scope": snapshot,
        },
        {
            "kpi_name": "Tỷ lệ khách quay lại",
            "metric_value": f"{care_m['customer_retention_rate_pct']}%",
            "details": f"{care_m['repeat_customers_count']} / {care_m['total_active_customers']} khách có ≥ 2 lượt hoàn tất",
            "formula": "Khách có ≥ 2 lượt hoàn tất / Khách có ≥ 1 lượt × 100",
            "scope": snapshot,
        },
    ]

    by_stage = pipe_m.get("by_stage") or {}
    stages = [s for s in STAGE_ORDER if s in by_stage] + [s for s in by_stage if s not in STAGE_ORDER]
    chart = {
        "data": {
            "labels": stages,
            "datasets": [{"name": _("Giá trị cơ hội (VND)"), "values": [by_stage[s]["amount"] for s in stages]}],
        },
        "type": "bar",
        "height": 280,
        "colors": ["#0D9488"],
        "fieldtype": "Currency",
    }

    report_summary = [
        {"value": lead_m["conversion_rate_pct"], "indicator": "Blue", "label": _("Tỷ lệ chuyển đổi Lead"), "datatype": "Percent"},
        {"value": pipe_m["total_pipeline_amount"], "indicator": "Orange", "label": _("Pipeline đang mở"), "datatype": "Currency"},
        {"value": pipe_m["win_rate_pct"], "indicator": "Green", "label": _("Win rate"), "datatype": "Percent"},
        {"value": srv_m["net_revenue"], "indicator": "Green", "label": _("Giá trị dịch vụ sau giảm giá"), "datatype": "Currency"},
        {"value": mem_m["active_memberships"], "indicator": "Purple", "label": _("Hội viên Active"), "datatype": "Int"},
        {"value": care_m["at_risk_total"], "indicator": "Red", "label": _("Đề xuất At-Risk"), "datatype": "Int"},
    ]

    message = _(
        "Khoảng ngày áp dụng cho Lead và lượt dịch vụ. Sales Team áp dụng cho Lead và Pipeline. "
        "Hội viên và đề xuất chăm sóc là số liệu hiện tại."
    )
    return columns, data, message, chart, report_summary
