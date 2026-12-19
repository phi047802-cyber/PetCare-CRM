// Nút chạy ngay quy tắc vắng hẹn (cùng hàm với job hằng giờ) và nhãn trạng thái lịch hẹn.
frappe.listview_settings["PetCare Appointment"] = {
    add_fields: ["status"],
    get_indicator: function (doc) {
        const map = {
            "Scheduled": ["Đã đặt", "blue"],
            "Confirmed": ["Đã xác nhận", "cyan"],
            "Checked-In": ["Đang phục vụ", "orange"],
            "Completed": ["Hoàn thành", "green"],
            "Cancelled": ["Đã hủy", "grey"],
            "No-Show": ["Vắng hẹn", "red"],
        };
        const [label, color] = map[doc.status] || [doc.status, "grey"];
        return [__(label), color, "status,=," + doc.status];
    },
    onload: function (listview) {
        if (!frappe.model.can_write("PetCare Appointment") && !frappe.user.has_role(["PetCare Manager", "PetCare Front Desk", "System Manager"])) return;
        listview.page.add_inner_button(__("⏱ Kiểm tra lịch vắng hẹn"), function () {
            frappe.call({
                method: "petcare_crm.api.run_no_show_check",
                freeze: true,
                freeze_message: __("Đang kiểm tra các lịch hẹn quá giờ..."),
                callback: function (r) {
                    if (r.exc || !r.message) return;
                    frappe.msgprint({
                        title: __("Kết quả kiểm tra vắng hẹn"),
                        indicator: (r.message.errors || []).length ? "orange" : "green",
                        message: r.message.message,
                    });
                    listview.refresh();
                },
            });
        });
    },
};
