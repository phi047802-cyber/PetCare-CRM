frappe.listview_settings['Care Recommendation'] = {
    filters: [["status", "=", "NEW"]],

    get_indicator: function(doc) {
        const colors = {
            'DUE_SOON': 'blue',
            'AT_RISK': 'red',
            'RENEWAL': 'orange'
        };
        const labels = {
            'DUE_SOON': 'Sắp Đến Hạn',
            'AT_RISK': 'Nguy Cơ Rời Bỏ',
            'RENEWAL': 'Cần Gia Hạn'
        };
        const color = colors[doc.recommendation_type] || 'grey';
        const label = labels[doc.recommendation_type] || doc.recommendation_type;
        return [__(label), color, 'recommendation_type,=,' + doc.recommendation_type];
    },

    onload: function(listview) {
        if (frappe.session.user === 'Administrator' ||
            frappe.model.can_create('Care Recommendation') ||
            frappe.user.has_role(['System Manager', 'PetCare Manager'])) {
            let scanning = false;
            listview.page.add_inner_button(__('Chạy phân tích chăm sóc'), async function() {
                if (scanning) return;
                scanning = true;
                try {
                    const response = await frappe.call({
                        method: 'petcare_crm.api.run_care_intelligence_scan',
                        freeze: true,
                        freeze_message: __('Đang phân tích lịch sử chăm sóc...')
                    });
                    if (response.message) {
                        frappe.msgprint({
                            title: __('Kết quả phân tích'),
                            indicator: response.message.success ? 'green' : 'orange',
                            message: frappe.utils.escape_html(response.message.message)
                        });
                    }
                } catch (error) {
                    frappe.msgprint({
                        title: __('Không thể chạy phân tích'),
                        indicator: 'red',
                        message: __('Vui lòng kiểm tra kết nối và quyền quản lý rồi thử lại.')
                    });
                } finally {
                    scanning = false;
                    listview.refresh();
                }
            });
        }
        listview.page.add_inner_button(__('Sắp Đến Hạn'), function() {
            listview.filter_area.add([
                ['Care Recommendation', 'recommendation_type', '=', 'DUE_SOON']
            ]);
        });
        listview.page.add_inner_button(__('Nguy Cơ Rời Bỏ'), function() {
            listview.filter_area.add([
                ['Care Recommendation', 'recommendation_type', '=', 'AT_RISK']
            ]);
        });
        listview.page.add_inner_button(__('Cần Gia Hạn'), function() {
            listview.filter_area.add([
                ['Care Recommendation', 'recommendation_type', '=', 'RENEWAL']
            ]);
        });
    }
};
