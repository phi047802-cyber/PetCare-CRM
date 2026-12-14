// Copyright (c) 2026, PetCare Team and contributors
// For license information, please see license.txt

frappe.ui.form.on("Care Recommendation", {
    refresh(frm) {
        if (["NEW", "ASSIGNED", "CONTACTED"].includes(frm.doc.status)) {
            if (frm.doc.status !== "CONTACTED") {
                frm.add_custom_button(__("Đã Liên Hệ"), function () {
                    frm.set_value("status", "CONTACTED");
                    frm.save();
                }, __("Trạng Thái"));
            }
            frm.add_custom_button(__("Đã Đặt Lịch / Chuyển Đổi"), function () {
                frm.set_value("status", "CONVERTED");
                frm.save();
            }, __("Trạng Thái"));
            frm.add_custom_button(__("Bỏ Qua Đề Xuất"), function () {
                frm.set_value("status", "DISMISSED");
                frm.save();
            }, __("Trạng Thái"));
        }
    },
});

// Cài đặt trang danh sách nằm ở care_recommendation_list.js (Frappe tự nạp theo quy ước tên file).
