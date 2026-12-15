frappe.listview_settings['PetCare Case'] = {
    onload(listview) {
        frappe.realtime.on('petcare_case_changed', () => {
            listview.refresh();
            frappe.show_alert({message: __('Danh sách Case vừa được cập nhật.'), indicator: 'blue'});
        });
    }
};
