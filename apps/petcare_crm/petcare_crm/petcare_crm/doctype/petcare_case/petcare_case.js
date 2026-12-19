// Copyright (c) 2026, PetCare CRM Team and contributors
// For license information, please see license.txt

frappe.ui.form.on('PetCare Case', {
    refresh: function(frm) {
        const can_approve_comp = (
            frappe.session.user === 'Administrator' ||
            frappe.user.has_role('System Manager') ||
            (frappe.model.can_write('PetCare Case') && frappe.model.can_write('PetCare Integration Settings')) ||
            frappe.user.has_role('PetCare Manager')
        );
        if (!frm.is_new() && frm.doc.case_type === 'Complaint' &&
            ['Resolved', 'Closed'].includes(frm.doc.status) &&
            frm.doc.compensation_status !== 'Applied' &&
            can_approve_comp) {
            frm.add_custom_button(__('Duyệt & áp dụng bồi thường'), async function() {
                if (frm.is_dirty()) await frm.save();
                frappe.confirm(__('Áp dụng số lượt, tiền ví và voucher đã nhập cho Case này?'), async function() {
                    await frappe.call({
                        method: 'petcare_crm.utils.compensation_service.apply_case_compensation',
                        args: {case_name: frm.doc.name}
                    });
                    await frm.reload_doc();
                });
            }).addClass('btn-primary');
        }
        if (frm.doc.compensation_voucher_code) {
            frm.set_intro(
                __('Voucher {0}: {1}', [frm.doc.compensation_voucher_code,
                    frm.doc.compensation_voucher_status === 'Used' ? __('Đã dùng') : __('Chưa dùng')]),
                'blue'
            );
        }
        if (frm.doc.customer) {
            frm.set_query('pet', function() {
                return {
                    filters: {
                        customer: frm.doc.customer
                    }
                };
            });
            frm.set_query('service_visit', function() {
                return {
                    filters: {
                        customer: frm.doc.customer
                    }
                };
            });
        }

        if (!frm.is_new() && frm.doc.status === 'In Progress') {
            frm.add_custom_button(__('Hoàn Tất Xử Lý (Resolve)'), function() {
                frappe.prompt([
                    {
                        fieldname: 'resolution',
                        fieldtype: 'Text',
                        label: __('Nội dung giải quyết / Phản hồi khách'),
                        reqd: 1
                    }
                ], function(values) {
                    frm.set_value('resolution', values.resolution);
                    frm.set_value('status', 'Resolved');
                    frm.save();
                }, __('Xác Nhận Giải Quyết Case'), __('Lưu & Giải Quyết'));
            }).addClass('btn-primary');
        }
    }
});
