// Copyright (c) 2026, PetCare CRM Team and contributors
// For license information, please see license.txt

frappe.ui.form.on('PetCare Opportunity', {
    refresh: function(frm) {
        // Lọc danh sách thú cưng theo khách hàng đã chọn
        if (frm.doc.customer) {
            frm.set_query('pet', function() {
                return {
                    filters: {
                        customer: frm.doc.customer
                    }
                };
            });
        }

        // Tác vụ khi cơ hội chốt thành công (Closed Won)
        if (!frm.is_new() && frm.doc.stage === 'Closed Won') {
            if (frappe.model.can_create('Customer Membership')) {
                frm.add_custom_button(__('Tạo Thẻ Hội Viên'), function() {
                    if (frm.is_dirty()) {
                        frappe.msgprint(__('Vui lòng lưu cơ hội trước khi đăng ký hội viên.'));
                        return;
                    }
                    if (!frm.doc.pet) {
                        frappe.msgprint(__('Vui lòng chọn thú cưng trên cơ hội và lưu trước khi đăng ký hội viên.'));
                        return;
                    }
                    const dialog = new frappe.ui.Dialog({
                        title: __('Đăng ký hội viên'),
                        fields: [
                            {fieldname: 'customer', fieldtype: 'Link', options: 'Contact', label: __('Khách hàng'), default: frm.doc.customer, read_only: 1},
                            {fieldname: 'pet', fieldtype: 'Link', options: 'Pet', label: __('Thú cưng'), default: frm.doc.pet, read_only: 1},
                            {fieldname: 'plan_name', fieldtype: 'Link', options: 'Membership Plan', label: __('Gói hội viên'), reqd: 1,
                                description: __('Quyền lợi và thời hạn được lấy từ gói. Thao tác này ghi nhận hội viên, chưa thu tiền.')}
                        ],
                        primary_action_label: __('Đăng ký'),
                        primary_action(values) {
                            frappe.call({
                                method: 'petcare_crm.api.register_opportunity_membership',
                                args: {opportunity_name: frm.doc.name, plan_name: values.plan_name},
                                btn: dialog.get_primary_btn(),
                                freeze: true,
                                freeze_message: __('Đang đăng ký hội viên...'),
                                callback(r) {
                                    if (r.message && r.message.success) {
                                        dialog.hide();
                                        frappe.set_route('Form', 'Customer Membership', r.message.membership_name);
                                    }
                                }
                            });
                        }
                    });
                    dialog.show();
                }, __('Hành Động'));
            }

            frm.add_custom_button(__('Mở Phiếu Dịch Vụ'), function() {
                frappe.new_doc('Service Visit', {
                    customer: frm.doc.customer,
                    pet: frm.doc.pet || ''
                });
            }, __('Hành Động'));
        }
    },

    customer: function(frm) {
        // Khi đổi khách hàng, reset trường pet nếu không còn khớp
        if (frm.doc.pet) {
            frappe.db.get_value('Pet', frm.doc.pet, 'customer', function(r) {
                if (r && r.customer !== frm.doc.customer) {
                    frm.set_value('pet', '');
                }
            });
        }
    },

    stage: function(frm) {
        if (frm.doc.stage === 'Closed Won') {
            frm.set_value('probability', 100);
        } else if (frm.doc.stage === 'Closed Lost') {
            frm.set_value('probability', 0);
        } else if (frm.doc.stage === 'Prospecting') {
            frm.set_value('probability', 20);
        } else if (frm.doc.stage === 'Qualification') {
            frm.set_value('probability', 40);
        } else if (frm.doc.stage === 'Proposal') {
            frm.set_value('probability', 60);
        } else if (frm.doc.stage === 'Negotiation') {
            frm.set_value('probability', 80);
        }
    }
});
