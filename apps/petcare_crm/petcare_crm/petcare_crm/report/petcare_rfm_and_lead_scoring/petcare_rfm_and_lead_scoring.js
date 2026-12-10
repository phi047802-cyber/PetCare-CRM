frappe.query_reports["PetCare RFM And Lead Scoring"] = {
    filters: [
        {
            fieldname: "mode",
            label: __("Chế độ phân tích"),
            fieldtype: "Select",
            options: "Phân khúc khách hàng (RFM)\nChấm điểm Lead (Lead Scoring)",
            default: "Phân khúc khách hàng (RFM)",
            reqd: 1
        }
    ]
};
