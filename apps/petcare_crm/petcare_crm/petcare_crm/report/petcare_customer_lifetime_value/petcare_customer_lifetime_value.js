frappe.query_reports["PetCare Customer Lifetime Value"] = {
    filters: [
        {
            fieldname: "from_date",
            label: __("Từ ngày"),
            fieldtype: "Date",
            default: frappe.datetime.add_months(frappe.datetime.get_today(), -6),
            reqd: 0
        },
        {
            fieldname: "to_date",
            label: __("Đến ngày"),
            fieldtype: "Date",
            default: frappe.datetime.get_today(),
            reqd: 0
        },
        {
            fieldname: "margin_pct",
            label: __("Biên lợi nhuận (%)"),
            fieldtype: "Float",
            default: 60.0,
            reqd: 0
        },
        {
            fieldname: "retention_months",
            label: __("Thời gian gắn bó (tháng)"),
            fieldtype: "Int",
            default: 12,
            reqd: 0
        }
    ]
};
