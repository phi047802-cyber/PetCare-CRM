frappe.query_reports["PetCare Sales Team Pivot"] = {
    filters: [
        {
            fieldname: "from_date",
            label: __("Từ ngày (Expected Closing)"),
            fieldtype: "Date",
            default: frappe.datetime.add_months(frappe.datetime.get_today(), -3),
            reqd: 0
        },
        {
            fieldname: "to_date",
            label: __("Đến ngày (Expected Closing)"),
            fieldtype: "Date",
            default: frappe.datetime.add_months(frappe.datetime.get_today(), 3),
            reqd: 0
        },
        {
            fieldname: "metric",
            label: __("Chỉ tiêu hiển thị"),
            fieldtype: "Select",
            options: "Doanh số dự kiến (VND)\nDoanh số đã chốt (Closed Won)\nSố lượng cơ hội",
            default: "Doanh số dự kiến (VND)",
            reqd: 0
        }
    ]
};
