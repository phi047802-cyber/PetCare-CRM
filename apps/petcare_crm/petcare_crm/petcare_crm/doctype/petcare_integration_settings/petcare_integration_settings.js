// Copyright (c) 2026, PetCare Team and contributors
// For license information, please see license.txt

function showOneTimeSecretDialog(title, label, secretValue) {
    const dialog = new frappe.ui.Dialog({
        title: title,
        fields: [
            {
                fieldtype: "HTML",
                fieldname: "info_html",
                options: `
                    <div class="alert alert-warning" style="margin-bottom: 12px;">
                        <strong>Lưu ý bảo mật:</strong> Sao chép khóa này ngay để dán vào cài đặt Plugin WordPress.
                        Trên màn hình chính, khóa sẽ luôn được che để tránh lộ khi quay/chụp báo cáo.
                    </div>
                    <div style="display:flex; gap:8px; align-items:center;">
                        <input id="petcare-generated-secret-input" type="text" class="form-control" readonly
                               value="${frappe.utils.escape_html(secretValue)}" style="font-family:monospace;">
                        <button type="button" class="btn btn-primary btn-sm" id="petcare-copy-secret-btn">Sao chép</button>
                    </div>
                `,
            },
        ],
        primary_action_label: __("Đã lưu & Đóng"),
        primary_action() {
            dialog.hide();
        },
    });
    dialog.show();
    dialog.$wrapper.find("#petcare-copy-secret-btn").on("click", function () {
        const val = secretValue;
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(val).then(() => {
                frappe.show_alert({ message: __("Đã sao chép khóa bí mật!"), indicator: "green" });
            });
        } else {
            const el = document.getElementById("petcare-generated-secret-input");
            if (el) {
                el.select();
                document.execCommand("copy");
                frappe.show_alert({ message: __("Đã sao chép khóa bí mật!"), indicator: "green" });
            }
        }
    });
}

frappe.ui.form.on("PetCare Integration Settings", {
    refresh(frm) {
        frm.add_custom_button(__("Sinh Woo Secret mới"), function () {
            frappe.confirm(
                __("Tạo WooCommerce Webhook Secret mới? Secret cũ (nếu có) sẽ bị thay thế và cần cập nhật sang WordPress Plugin."),
                function () {
                    frappe.call({
                        method: "petcare_crm.api.generate_integration_secret",
                        args: { target: "woocommerce_webhook_secret" },
                        freeze: true,
                        callback(r) {
                            if (r.message && r.message.secret) {
                                frm.reload_doc();
                                showOneTimeSecretDialog(
                                    __("WooCommerce Webhook Secret Mới"),
                                    __("Secret"),
                                    r.message.secret
                                );
                            }
                        },
                    });
                }
            );
        }, __("Bảo mật & Khóa"));

        frm.add_custom_button(__("Sinh VietQR Secret mới"), function () {
            frappe.confirm(
                __("Tạo VietQR Webhook Secret mới?"),
                function () {
                    frappe.call({
                        method: "petcare_crm.api.generate_integration_secret",
                        args: { target: "vietqr_webhook_secret" },
                        freeze: true,
                        callback(r) {
                            if (r.message && r.message.secret) {
                                frm.reload_doc();
                                showOneTimeSecretDialog(
                                    __("VietQR Webhook Secret Mới"),
                                    __("Secret"),
                                    r.message.secret
                                );
                            }
                        },
                    });
                }
            );
        }, __("Bảo mật & Khóa"));

        frm.add_custom_button(__("Test Webhook Won (n8n)"), function () {
            frappe.call({
                method: "petcare_crm.api.test_n8n_webhook_connection",
                args: { event_type: "won", webhook_url: frm.doc.n8n_won_webhook_url },
                freeze: true,
                callback(r) {
                    const res = r.message || {};
                    frm.reload_doc();
                    frappe.msgprint({
                        title: res.success ? __("Kết nối n8n Thành công") : __("Kết nối n8n Thất bại"),
                        indicator: res.success ? "green" : "red",
                        message: frappe.utils.escape_html(res.message || JSON.stringify(res)),
                    });
                },
            });
        }, __("Kiểm tra Webhook"));

        frm.add_custom_button(__("Test Webhook Lead (n8n)"), function () {
            frappe.call({
                method: "petcare_crm.api.test_n8n_webhook_connection",
                args: { event_type: "lead", webhook_url: frm.doc.n8n_lead_webhook_url },
                freeze: true,
                callback(r) {
                    const res = r.message || {};
                    frm.reload_doc();
                    frappe.msgprint({
                        title: res.success ? __("Kết nối n8n Thành công") : __("Kết nối n8n Thất bại"),
                        indicator: res.success ? "green" : "red",
                        message: frappe.utils.escape_html(res.message || JSON.stringify(res)),
                    });
                },
            });
        }, __("Kiểm tra Webhook"));

        frm.add_custom_button(__("Điền nhanh URL n8n (Docker)"), function () {
            frm.set_value("enable_n8n_won_webhook", 1);
            frm.set_value("enable_n8n_lead_webhook", 1);
            if (!frm.doc.n8n_won_webhook_url) {
                frm.set_value("n8n_won_webhook_url", "http://n8n:5678/webhook/petcare-won");
            }
            if (!frm.doc.n8n_lead_webhook_url) {
                frm.set_value("n8n_lead_webhook_url", "http://n8n:5678/webhook/petcare-lead");
            }
            if (!frm.doc.n8n_dashboard_url) {
                frm.set_value("n8n_dashboard_url", "http://localhost:5678");
            }
            frm.save();
        }, __("n8n & Telegram"));

        frm.add_custom_button(__("Test gửi Telegram trực tiếp"), function () {
            frappe.call({
                method: "petcare_crm.api.test_telegram_direct",
                args: { chat_id: frm.doc.telegram_chat_id || "" },
                freeze: true,
                callback(r) {
                    const res = r.message || {};
                    frm.reload_doc();
                    frappe.msgprint({
                        title: res.success ? __("Gửi Telegram Thành công") : __("Gửi Telegram Thất bại"),
                        indicator: res.success ? "green" : "red",
                        message: frappe.utils.escape_html(res.message || JSON.stringify(res)),
                    });
                },
            });
        }, __("n8n & Telegram"));

        frm.add_custom_button(__("Tải Workflow n8n (Đã điền sẵn)"), function () {
            frappe.call({
                method: "petcare_crm.api.export_ready_n8n_workflows",
                args: { generate_api_key: 1 },
                freeze: true,
                callback(r) {
                    const res = r.message || {};
                    const files = res.files || [];
                    if (!files.length) {
                        frappe.msgprint(__("Không thể tạo file workflow n8n."));
                        return;
                    }
                    const btns = files.map((f, idx) => `
                        <button type="button" class="btn btn-primary btn-sm mr-2 mb-2 pc-dl-n8n" data-idx="${idx}">
                            ⬇ Tải ${frappe.utils.escape_html(f.filename)}
                        </button>
                    `).join("");
                    const d = new frappe.ui.Dialog({
                        title: __("Tải Workflow n8n đã điền sẵn Chat ID & API Token"),
                        fields: [{
                            fieldtype: "HTML",
                            fieldname: "dl_html",
                            options: `
                                <div class="alert alert-info">
                                    <strong>Hướng dẫn 3 bước (không cần sửa code):</strong><br>
                                    1. Bấm tải 2 file JSON bên dưới.<br>
                                    2. Mở <strong>n8n (${frappe.utils.escape_html(frm.doc.n8n_dashboard_url || "http://localhost:5678")})</strong> → Menu <strong>Workflows → Import from File</strong>.<br>
                                    3. Chọn Credential <strong>Telegram account</strong> của bạn và bật công tắc <strong>Active</strong> (xanh).
                                </div>
                                <div class="mb-2 small text-muted">
                                    Chat ID đã điền: <code>${frappe.utils.escape_html(res.chat_id || "YOUR_TELEGRAM_CHAT_ID")}</code> |
                                    URL CRM nội bộ: <code>${frappe.utils.escape_html(res.crm_internal_url || "")}</code>
                                </div>
                                <div>${btns}</div>
                            `,
                        }],
                        primary_action_label: __("Đóng"),
                        primary_action: () => d.hide(),
                    });
                    d.show();
                    d.$wrapper.find(".pc-dl-n8n").on("click", function () {
                        const f = files[Number($(this).data("idx"))];
                        const blob = new Blob([JSON.stringify(f.content, null, 2)], { type: "application/json" });
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement("a");
                        a.href = url;
                        a.download = f.filename;
                        document.body.appendChild(a);
                        a.click();
                        a.remove();
                        URL.revokeObjectURL(url);
                    });
                },
            });
        }, __("n8n & Telegram"));

        frm.add_custom_button(__("Trung tâm API & Fields"), function () {
            frappe.set_route("petcare-api-hub");
        }, __("Điều hướng nhanh"));

        if (frm.doc.wordpress_site_url) {
            frm.add_custom_button(__("Mở Web WordPress & Shop"), function () {
                window.open(frm.doc.wordpress_site_url, "_blank", "noopener");
            }, __("Điều hướng nhanh"));
        }

        if (frm.doc.n8n_dashboard_url) {
            frm.add_custom_button(__("Mở Giao diện n8n"), function () {
                window.open(frm.doc.n8n_dashboard_url, "_blank", "noopener");
            }, __("Điều hướng nhanh"));
        }
    },
});
