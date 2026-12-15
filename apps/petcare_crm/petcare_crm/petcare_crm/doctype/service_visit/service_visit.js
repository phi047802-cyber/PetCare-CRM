// Copyright (c) 2026, PetCare CRM Team and contributors
// For license information, please see license.txt

frappe.ui.form.on("Service Visit", {
    refresh(frm) {
        // Lọc Thú Cưng theo Khách Hàng
        if (frm.doc.customer) {
            frm.set_query("pet", function() {
                return {
                    filters: {
                        customer: frm.doc.customer
                    }
                };
            });

            // Lọc Thẻ Hội Viên theo Khách Hàng
            frm.set_query("membership", function() {
                return {
                    filters: {
                        customer: frm.doc.customer,
                        status: "Active"
                    }
                };
            });
        }

        // Nút mở Case khiếu nại nếu khách hàng có phản hồi sau dịch vụ
        if (!frm.is_new() && frm.doc.status === "Completed") {
            frm.add_custom_button(__("⚠️ Ghi Nhận Khiếu Nại / Case"), function() {
                frappe.new_doc("PetCare Case", {
                    customer: frm.doc.customer,
                    pet: frm.doc.pet || "",
                    service_visit: frm.doc.name,
                    subject: __("Phản ánh sau dịch vụ {0} ngày {1}", [frm.doc.service || "", frm.doc.visit_date || ""])
                });
            }, __("Hành Động"));
            if (frm.doc.docstatus === 0 && frm.doc.payment_status === 'Unpaid') {
                frm.add_custom_button(__('Áp dụng voucher bồi thường'), function() {
                    frappe.prompt([
                        {fieldname: 'voucher_code', fieldtype: 'Data', label: __('Mã voucher'), reqd: 1}
                    ], async function(values) {
                        await frappe.call({
                            method: 'petcare_crm.utils.compensation_service.redeem_case_voucher',
                            args: {voucher_code: values.voucher_code.trim(), service_visit: frm.doc.name}
                        });
                        await frm.reload_doc();
                    }, __('Áp dụng voucher'));
                }, __('Hành Động'));
            }
        }

        // Hủy phiếu ghi nhận nhầm và hoàn lượt quyền lợi đã cấn trừ (chỉ quản lý)
        const is_manager = frappe.user.has_role("PetCare Manager") || frappe.user.has_role("System Manager");
        if (!frm.is_new() && frm.doc.docstatus !== 2 && frm.doc.status === "Completed" && is_manager) {
            frm.add_custom_button(__("Hủy phiếu & hoàn quyền lợi"), function() {
                frappe.prompt(
                    [{ fieldname: "reason", fieldtype: "Small Text", label: __("Lý do hủy"), reqd: 1 }],
                    function(values) {
                        frappe.call({
                            method: "petcare_crm.api.void_service_visit",
                            args: { visit_name: frm.doc.name, reason: values.reason },
                            freeze: true,
                            callback(r) {
                                if (r.message && r.message.success) {
                                    frappe.show_alert({
                                        message: __("Đã hủy phiếu, hoàn {0} lượt quyền lợi", [r.message.reverted_ledgers.length]),
                                        indicator: "green"
                                    });
                                    frm.reload_doc();
                                }
                            }
                        });
                    },
                    __("Hủy phiếu dịch vụ {0}", [frm.doc.name]),
                    __("Xác nhận hủy")
                );
            }, __("Hành Động"));
        }
    },

    customer(frm) {
        // Reset pet nếu không còn thuộc customer này
        if (frm.doc.pet) {
            frappe.db.get_value("Pet", frm.doc.pet, "customer", function(r) {
                if (r && r.customer !== frm.doc.customer) {
                    frm.set_value("pet", "");
                }
            });
        }
        if (frm.doc.membership) {
            frappe.db.get_value("Customer Membership", frm.doc.membership, "customer", function(r) {
                if (r && r.customer !== frm.doc.customer) {
                    frm.set_value("membership", "");
                }
            });
        }
    },

    service(frm) {
        // Tự động điền đơn giá tiêu chuẩn từ danh mục
        if (frm.doc.service) {
            frappe.db.get_value("PetCare Service", frm.doc.service, ["standard_price", "service_name"], function(r) {
                if (r) {
                    if (!frm.doc.original_price || frm.doc.original_price === 0) {
                        frm.set_value("original_price", r.standard_price || 0);
                    }
                    if (!frm.doc.service_type) {
                        frm.set_value("service_type", r.service_name || "");
                    }
                }
            });
        }
    }
});

// Nhãn trạng thái của danh sách và đầu form nằm ở service_visit_list.js (Frappe tự nạp theo tên file).
