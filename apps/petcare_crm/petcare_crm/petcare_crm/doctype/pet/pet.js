// Copyright (c) 2026, PetCare Team and contributors
// For license information, please see license.txt

frappe.ui.form.on("Pet", {
    refresh(frm) {
        if (!frm.is_new()) {
            frm.add_custom_button(__("Tạo Phiếu Dịch Vụ"), function() {
                frappe.new_doc("Service Visit", {
                    customer: frm.doc.customer || "",
                    pet: frm.doc.name
                });
            }, __("Hành Động"));

            frm.add_custom_button(__("Phân Tích Chu Kỳ Chăm Sóc"), function() {
                frappe.prompt([
                    {
                        fieldname: "service_type",
                        fieldtype: "Select",
                        label: __("Loại Dịch Vụ"),
                        options: "Grooming\nSpa\nNail Care\nVaccination",
                        default: "Grooming",
                        reqd: 1
                    }
                ], function(values) {
                    frappe.call({
                        method: "petcare_crm.api.analyze_pet_care_pattern",
                        args: {
                            pet_name: frm.doc.name,
                            service_type: values.service_type
                        },
                        callback: function(r) {
                            if (!r.exc && r.message) {
                                let m = r.message;
                                let msg = `
                                    <div style="font-size: 13px; line-height: 1.6;">
                                        <b>Thú cưng:</b> ${frappe.utils.escape_html(m.pet)}<br>
                                        <b>Dịch vụ:</b> ${frappe.utils.escape_html(m.service_type)}<br>
                                        <b>Số lượt sử dụng:</b> ${m.number_of_visits} lượt<br>
                                        <b>Ngày sử dụng gần nhất:</b> ${m.last_visit_date || "Chưa có"}<br>
                                        <hr style="margin: 8px 0;">
                                        <b>Chu kỳ điển hình (EWMA):</b> <span style="color: #0d9488; font-weight: bold;">${m.typical_interval ? m.typical_interval + " ngày" : "Chưa đủ dữ liệu"}</span><br>
                                        <b>Độ tin cậy:</b> <span class="badge ${m.confidence === 'HIGH' ? 'badge-success' : (m.confidence === 'MEDIUM' ? 'badge-primary' : 'badge-warning')}">${m.confidence}</span><br>
                                        <b>Ngoại lai IQR đã lọc:</b> ${m.outliers_detected && m.outliers_detected.length ? m.outliers_detected.join(", ") + " ngày" : "Không có"}<br>
                                        <div style="margin-top: 8px; padding: 8px; background: #f8fafc; border-radius: 6px; font-style: italic; color: #64748b;">
                                            ${frappe.utils.escape_html(m.reason || "")}
                                        </div>
                                    </div>
                                `;
                                frappe.msgprint({
                                    title: __("Phân Tích Chu Kỳ Chăm Sóc"),
                                    indicator: m.insufficient_data ? "orange" : "teal",
                                    message: msg
                                });
                            }
                        }
                    });
                }, __("Chọn Dịch Vụ Phân Tích"), __("Phân Tích"));
            }, __("Hành Động"));

            frm.add_custom_button(__("Sổ Y Tế QR (Passport)"), function() {
                if (!frm.doc.customer) {
                    frappe.msgprint(__("Thú cưng chưa liên kết với Chủ nuôi (Contact)."));
                    return;
                }
                frappe.call({
                    method: "petcare_crm.api.generate_portal_token",
                    args: { customer_id: frm.doc.customer },
                    callback: function(r) {
                        const token = (r && r.message && r.message.portal_token) ? r.message.portal_token : "N/A";
                        const portalUrl = `${window.location.origin}/?pet=${encodeURIComponent(frm.doc.name)}&token=${encodeURIComponent(token.slice(0, 16))}`;
                        const html = `
                            <div style="font-size: 13px; line-height: 1.6;">
                                <div style="padding: 10px 12px; background: #FAF8F5; border: 1px solid #EAE6DF; border-radius: 8px; margin-bottom: 10px;">
                                    <b>Thú cưng:</b> ${frappe.utils.escape_html(frm.doc.pet_name || frm.doc.name)} (${frappe.utils.escape_html(frm.doc.species || "")} ${frm.doc.breed ? "· " + frappe.utils.escape_html(frm.doc.breed) : ""})<br>
                                    <b>Chủ nuôi:</b> ${frappe.utils.escape_html(frm.doc.customer)}<br>
                                    <b>Cân nặng:</b> ${frm.doc.weight_kg ? frm.doc.weight_kg + " kg" : "Chưa cập nhật"}
                                </div>
                                <b>Token xác thực HMAC-SHA256:</b><br>
                                <code style="display:block; padding:6px 8px; background:#f1f5f9; border-radius:6px; word-break:break-all; margin:4px 0 10px;">${frappe.utils.escape_html(token)}</code>
                                <a href="${portalUrl}" target="_blank" class="btn btn-primary btn-sm">Mở Cổng Sổ Y Tế (/)</a>
                            </div>
                        `;
                        frappe.msgprint({
                            title: __("Sổ Y Tế Thú Cưng QR (Pet Passport)"),
                            indicator: "teal",
                            message: html
                        });
                    }
                });
            }, __("Hành Động"));
        }
    }
});
