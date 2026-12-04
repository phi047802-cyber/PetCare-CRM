frappe.query_reports["PetCare Retention & Risk Radar"] = {
    filters: [
        {
            fieldname: "recommendation_type",
            label: __("Loại Cảnh Báo"),
            fieldtype: "Select",
            options: "\nAT_RISK\nDUE_SOON\nRENEWAL",
            default: "",
            reqd: 0
        },
        {
            fieldname: "status",
            label: __("Trạng Thái"),
            fieldtype: "Select",
            options: "\nNEW\nASSIGNED\nCONTACTED\nCONVERTED\nDISMISSED",
            default: "",
            reqd: 0
        }
    ]
};
