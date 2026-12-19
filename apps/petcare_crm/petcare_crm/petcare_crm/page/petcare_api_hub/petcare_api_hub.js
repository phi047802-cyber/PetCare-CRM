// Copyright (c) 2026, PetCare Team and contributors
// For license information, please see license.txt

frappe.pages["petcare-api-hub"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("Trung tâm API, Webhook & Tích hợp"),
        single_column: true,
    });

    page.set_primary_action(__("Mở Cài đặt Tích hợp"), () => {
        frappe.set_route("Form", "PetCare Integration Settings");
    });
    page.add_inner_button(__("Làm mới trạng thái"), () => loadOverview());
    page.add_inner_button(__("Nhật ký Webhook"), () => frappe.set_route("List", "Webhook Request Log"));

    const $container = $(`
        <div class="petcare-api-hub p-4" style="max-width:1200px;margin:0 auto;">
            <ul class="nav nav-tabs mb-4" id="pc-hub-tabs" role="tablist">
                <li class="nav-item"><a class="nav-link active" data-tab="overview" href="#">1. Tổng quan & Webhook</a></li>
                <li class="nav-item"><a class="nav-link" data-tab="apikeys" href="#">2. API Keys & Tài khoản</a></li>
                <li class="nav-item"><a class="nav-link" data-tab="schema" href="#">3. Tra cứu Model & Fields</a></li>
                <li class="nav-item"><a class="nav-link" data-tab="explorer" href="#">4. Trình thử API (Postman UI)</a></li>
                <li class="nav-item"><a class="nav-link" data-tab="automation" href="#">5. Automation Rules (A7/B9)</a></li>
            </ul>
            <div id="pc-hub-tab-overview" class="pc-hub-pane"></div>
            <div id="pc-hub-tab-apikeys" class="pc-hub-pane" style="display:none;"></div>
            <div id="pc-hub-tab-schema" class="pc-hub-pane" style="display:none;"></div>
            <div id="pc-hub-tab-explorer" class="pc-hub-pane" style="display:none;"></div>
            <div id="pc-hub-tab-automation" class="pc-hub-pane" style="display:none;"></div>
        </div>
    `).appendTo(page.body);

    $container.find("#pc-hub-tabs a").on("click", function (e) {
        e.preventDefault();
        const tab = $(this).data("tab");
        $container.find("#pc-hub-tabs a").removeClass("active");
        $(this).addClass("active");
        $container.find(".pc-hub-pane").hide();
        $(`#pc-hub-tab-${tab}`).show();
        if (tab === "schema" && !$container.data("schemaLoaded")) {
            $container.data("schemaLoaded", true);
            loadSchema("PetCare Lead");
        }
        if (tab === "explorer" && !$container.data("explorerLoaded")) {
            $container.data("explorerLoaded", true);
            loadExplorer();
        }
        if (tab === "automation" && !$container.data("autoLoaded")) {
            $container.data("autoLoaded", true);
            loadAutomationRules();
        }
    });

    function badge(ok, okText, failText) {
        return ok
            ? `<span class="indicator-pill green">${frappe.utils.escape_html(okText)}</span>`
            : `<span class="indicator-pill orange">${frappe.utils.escape_html(failText)}</span>`;
    }

    function showCopyModal(title, fieldsHtml, copyText) {
        const d = new frappe.ui.Dialog({
            title,
            fields: [{ fieldtype: "HTML", fieldname: "body", options: fieldsHtml }],
            primary_action_label: __("Đóng"),
            primary_action: () => d.hide(),
        });
        d.show();
        d.$wrapper.find("[data-copy-btn]").on("click", () => {
            navigator.clipboard?.writeText(copyText);
            frappe.show_alert({ message: __("Đã sao chép vào clipboard!"), indicator: "green" });
        });
    }

    function loadOverview() {
        frappe.call({
            method: "petcare_crm.api.get_integration_overview",
            callback(r) {
                const data = r.message || {};
                const s = data.settings || {};
                const st = data.stats || {};
                const $ov = $("#pc-hub-tab-overview").empty();
                $ov.html(`
                    <div class="row mb-4">
                        <div class="col-md-3"><div class="card p-3"><div class="text-muted small">Lead từ WordPress</div><div class="h3 mb-0">${st.wordpress_leads || 0}</div></div></div>
                        <div class="col-md-3"><div class="card p-3"><div class="text-muted small">Đơn WooCommerce</div><div class="h3 mb-0">${st.woocommerce_orders || 0}</div></div></div>
                        <div class="col-md-3"><div class="card p-3"><div class="text-muted small">WooCommerce HMAC</div><div class="mt-1">${badge(s.has_woocommerce_secret, "Đã cấu hình Secret", "Chưa đặt Secret")}</div></div></div>
                        <div class="col-md-3"><div class="card p-3"><div class="text-muted small">n8n & Telegram</div><div class="mt-1">${badge(s.has_n8n_won_webhook, "Won Webhook Bật", "Chưa có URL")} ${badge(Boolean(s.telegram_chat_id), "Có Chat ID", "Chưa có Chat ID")}</div></div></div>
                    </div>
                    <div class="card p-4 mb-4">
                        <h5 class="mb-3">Thao tác nhanh trên Giao diện (Không cần sửa code)</h5>
                        <div class="d-flex flex-wrap" style="gap:10px;">
                            <button class="btn btn-primary btn-sm" id="btn-open-settings">Cấu hình Secret, n8n & Telegram</button>
                            <button class="btn btn-default btn-sm" id="btn-test-won">Test Webhook Won → n8n</button>
                            <button class="btn btn-default btn-sm" id="btn-test-lead">Test Webhook Lead → n8n</button>
                            <button class="btn btn-default btn-sm" id="btn-test-telegram">Test gửi Telegram trực tiếp</button>
                            <button class="btn btn-success btn-sm" id="btn-export-n8n">Tải Workflow n8n (Đã điền sẵn)</button>
                            <button class="btn btn-default btn-sm" id="btn-open-wp">Mở WordPress & Shop (${frappe.utils.escape_html(s.wordpress_site_url || "")})</button>
                            <button class="btn btn-default btn-sm" id="btn-open-n8n">Mở n8n (${frappe.utils.escape_html(s.n8n_dashboard_url || "")})</button>
                            <button class="btn btn-default btn-sm" id="btn-open-wc-list">Xem Đơn hàng WooCommerce</button>
                        </div>
                        <div class="mt-3 text-muted small">
                            <strong>Lần kiểm tra gần nhất:</strong> ${frappe.utils.escape_html(s.last_tested_at || "Chưa kiểm tra")} — ${frappe.utils.escape_html(s.last_test_status || "—")}
                        </div>
                    </div>
                    <div class="card p-4">
                        <h5 class="mb-3">Địa chỉ Endpoint & Bảng đối soát kết nối</h5>
                        <table class="table table-bordered table-sm mb-0">
                            <thead><tr><th>Kênh tích hợp</th><th>Endpoint trên PetCare CRM</th><th>Cơ chế xác thực</th></tr></thead>
                            <tbody>
                                <tr><td>WordPress Form → Lead</td><td><code>/api/method/petcare_crm.api.create_lead</code></td><td><code>Authorization: token &lt;api_key&gt;:&lt;api_secret&gt;</code></td></tr>
                                <tr><td>WooCommerce Store → Đơn CRM</td><td><code>/api/method/petcare_crm.api.woocommerce_order_webhook</code></td><td>Header <code>X-WC-Webhook-Signature</code> (HMAC-SHA256)</td></tr>
                                <tr><td>Đồng bộ Dịch vụ CRM → Woo</td><td><code>/api/method/petcare_crm.api.get_service_catalog</code></td><td><code>Authorization: token &lt;api_key&gt;:&lt;api_secret&gt;</code></td></tr>
                                <tr><td>n8n → Ghi Log Note Chatter</td><td><code>/api/method/petcare_crm.api.add_opportunity_log_note</code></td><td><code>Authorization: token &lt;api_key&gt;:&lt;api_secret&gt;</code></td></tr>
                            </tbody>
                        </table>
                    </div>
                `);

                $("#btn-open-settings").on("click", () => frappe.set_route("Form", "PetCare Integration Settings"));
                $("#btn-open-wp").on("click", () => window.open(s.wordpress_site_url || "http://localhost:8090", "_blank", "noopener"));
                $("#btn-open-n8n").on("click", () => window.open(s.n8n_dashboard_url || "http://localhost:5678", "_blank", "noopener"));
                $("#btn-open-wc-list").on("click", () => frappe.set_route("List", "WooCommerce Order Sync"));
                $("#btn-test-telegram").on("click", () => {
                    frappe.call({
                        method: "petcare_crm.api.test_telegram_direct",
                        freeze: true,
                        callback(res) {
                            const m = res.message || {};
                            frappe.msgprint({
                                title: m.success ? __("Gửi Telegram Thành Công") : __("Gửi Telegram Thất Bại"),
                                indicator: m.success ? "green" : "red",
                                message: frappe.utils.escape_html(m.message || ""),
                            });
                            loadOverview();
                        },
                    });
                });
                $("#btn-export-n8n").on("click", () => {
                    frappe.call({
                        method: "petcare_crm.api.export_ready_n8n_workflows",
                        args: { generate_api_key: 1 },
                        freeze: true,
                        callback(res) {
                            const m = res.message || {};
                            const files = m.files || [];
                            const btns = files.map((f, idx) => `<button type="button" class="btn btn-primary btn-sm mr-2 mb-2 pc-hub-dl-n8n" data-idx="${idx}">⬇ Tải ${frappe.utils.escape_html(f.filename)}</button>`).join("");
                            const d = new frappe.ui.Dialog({
                                title: __("Tải Workflow n8n đã điền sẵn"),
                                fields: [{
                                    fieldtype: "HTML",
                                    fieldname: "body",
                                    options: `<div class="alert alert-info">Đã điền sẵn Chat ID (<code>${frappe.utils.escape_html(m.chat_id || "")}</code>), URL CRM nội bộ (<code>${frappe.utils.escape_html(m.crm_internal_url || "")}</code>) và API Token. Bạn chỉ cần Import vào n8n, chọn Credential Telegram và bật Active!</div><div>${btns}</div>`,
                                }],
                                primary_action_label: __("Đóng"),
                                primary_action: () => d.hide(),
                            });
                            d.show();
                            d.$wrapper.find(".pc-hub-dl-n8n").on("click", function () {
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
                });
                $("#btn-test-won, #btn-test-lead").on("click", function () {
                    const ev = this.id === "btn-test-lead" ? "lead" : "won";
                    frappe.call({
                        method: "petcare_crm.api.test_n8n_webhook_connection",
                        args: { event_type: ev },
                        freeze: true,
                        callback(res) {
                            const m = res.message || {};
                            frappe.msgprint({
                                title: m.success ? __("Gửi Test Thành Công") : __("Gửi Test Thất Bại"),
                                indicator: m.success ? "green" : "red",
                                message: frappe.utils.escape_html(m.message || ""),
                            });
                            loadOverview();
                        },
                    });
                });

                renderUsersTab(data.users || []);
            },
        });
    }

    function renderUsersTab(users) {
        const rows = users.map((u) => `
            <tr>
                <td><strong>${frappe.utils.escape_html(u.full_name)}</strong><div class="text-muted small">${frappe.utils.escape_html(u.name)}</div></td>
                <td>${badge(u.has_api_key, "Đã có API Key", "Chưa tạo Key")}</td>
                <td>
                    <button class="btn btn-default btn-xs mr-2 pc-open-user" data-user="${frappe.utils.escape_html(u.name)}">Mở hồ sơ User</button>
                    <button class="btn btn-primary btn-xs pc-gen-key" data-user="${frappe.utils.escape_html(u.name)}">Sinh API Key/Secret mới</button>
                </td>
            </tr>
        `).join("");

        const $tab = $("#pc-hub-tab-apikeys").html(`
            <div class="card p-4">
                <h5 class="mb-2">Quản lý API Key cho WordPress Plugin, n8n & Postman</h5>
                <p class="text-muted small mb-3">Mỗi System User kế thừa đúng phân quyền RBAC của tài khoản đó. Khi sinh mới Secret, hệ thống chỉ hiển thị 1 lần để sao chép.</p>
                <table class="table table-bordered table-sm">
                    <thead><tr><th>Tài khoản</th><th>Trạng thái API Key</th><th>Thao tác UI</th></tr></thead>
                    <tbody>${rows}</tbody>
                </table>
            </div>
        `);

        $tab.find(".pc-open-user").on("click", function () {
            frappe.set_route("Form", "User", $(this).data("user"));
        });
        $tab.find(".pc-gen-key").on("click", function () {
            const userId = $(this).data("user");
            frappe.confirm(__("Sinh mới API Key/Secret cho tài khoản {0}? Secret cũ sẽ không còn hiệu lực.", [userId]), () => {
                frappe.call({
                    method: "petcare_crm.api.generate_user_api_keys",
                    args: { user_id: userId },
                    freeze: true,
                    callback(r) {
                        const m = r.message || {};
                        const tokenPair = `${m.api_key}:${m.api_secret}`;
                        showCopyModal(
                            __("API Key & Secret cho {0}", [userId]),
                            `
                                <div class="alert alert-warning">Sao chép ngay bây giờ. Không chia sẻ lên báo cáo/video!</div>
                                <p><strong>API Key:</strong> <code>${frappe.utils.escape_html(m.api_key || "")}</code></p>
                                <p><strong>API Secret:</strong> <code>${frappe.utils.escape_html(m.api_secret || "")}</code></p>
                                <p><strong>Header Authorization (Postman / n8n):</strong><br>
                                <code>token ${frappe.utils.escape_html(tokenPair)}</code></p>
                                <button class="btn btn-primary btn-sm" data-copy-btn="1">Sao chép Header Token</button>
                            `,
                            `token ${tokenPair}`
                        );
                        loadOverview();
                    },
                });
            });
        });
    }

    function loadSchema(doctypeName) {
        const doctypes = [
            "PetCare Lead", "PetCare Opportunity", "Contact", "Pet", "PetCare Service",
            "Service Visit", "PetCare Appointment", "Customer Membership", "Membership Plan",
            "PetCare Case", "Care Recommendation", "WooCommerce Order Sync", "WooCommerce Order Item",
            "PetCare Sales Team", "PetCare Integration Settings"
        ];
        frappe.call({
            method: "petcare_crm.api.inspect_doctype_schema",
            args: { doctype_name: doctypeName },
            callback(r) {
                const res = r.message || {};
                const opts = doctypes.map((d) => `<option value="${d}" ${d === doctypeName ? "selected" : ""}>${d}</option>`).join("");
                const rows = (res.fields || []).map((f) => `
                    <tr>
                        <td><code>${frappe.utils.escape_html(f.fieldname)}</code></td>
                        <td>${frappe.utils.escape_html(f.label)}</td>
                        <td><span class="badge badge-light">${frappe.utils.escape_html(f.fieldtype)}</span></td>
                        <td>${f.reqd ? "Bắt buộc" : "Tùy chọn"}</td>
                        <td class="small text-muted">${frappe.utils.escape_html((f.options || "").replace(/\n/g, ", "))}</td>
                    </tr>
                `).join("");
                const $sc = $("#pc-hub-tab-schema").html(`
                    <div class="card p-4">
                        <div class="row align-items-end mb-3">
                            <div class="col-md-5">
                                <label class="small font-weight-bold">Chọn DocType (Model)</label>
                                <select id="pc-schema-select" class="form-control">${opts}</select>
                            </div>
                            <div class="col-md-7">
                                <div class="small text-muted">REST Endpoint</div>
                                <code>${frappe.utils.escape_html(res.rest_endpoint || "")}</code>
                            </div>
                        </div>
                        <table class="table table-bordered table-sm">
                            <thead><tr><th>Fieldname (API)</th><th>Nhãn hiển thị</th><th>Kiểu dữ liệu</th><th>Bắt buộc</th><th>Options / Liên kết</th></tr></thead>
                            <tbody>${rows}</tbody>
                        </table>
                    </div>
                `);
                $sc.find("#pc-schema-select").on("change", function () {
                    loadSchema($(this).val());
                });
            },
        });
    }

    function loadExplorer() {
        frappe.call({
            method: "petcare_crm.api.get_api_explorer_catalog",
            callback(r) {
                const endpoints = (r.message && r.message.endpoints) || [];
                const opts = endpoints.map((e, i) => `<option value="${i}">${frappe.utils.escape_html(e.name)} — ${frappe.utils.escape_html(e.title)}</option>`).join("");
                const $ex = $("#pc-hub-tab-explorer").html(`
                    <div class="card p-4">
                        <div class="form-group">
                            <label class="small font-weight-bold">Chọn API Endpoint</label>
                            <select id="pc-api-select" class="form-control">${opts}</select>
                        </div>
                        <div id="pc-api-meta" class="mb-3 small"></div>
                        <div class="form-group">
                            <label class="small font-weight-bold">Payload JSON</label>
                            <textarea id="pc-api-body" class="form-control" rows="8" style="font-family:monospace;"></textarea>
                        </div>
                        <button class="btn btn-primary btn-sm mb-3" id="pc-api-run-btn">Gửi Request thử trên UI</button>
                        <pre id="pc-api-response" class="p-3 bg-light border rounded" style="max-height:320px;overflow:auto;">Chọn API và bấm "Gửi Request thử trên UI" để xem kết quả JSON.</pre>
                    </div>
                `);

                function syncSelected() {
                    const ep = endpoints[Number($ex.find("#pc-api-select").val() || 0)];
                    if (!ep) return;
                    $ex.find("#pc-api-meta").html(`
                        <strong>Method:</strong> <code>${ep.method}</code> &nbsp;|&nbsp;
                        <strong>URL:</strong> <code>${frappe.utils.escape_html(ep.url)}</code> &nbsp;|&nbsp;
                        <strong>Xác thực:</strong> ${frappe.utils.escape_html(ep.auth)}
                    `);
                    $ex.find("#pc-api-body").val(JSON.stringify(ep.sample_body || {}, null, 2));
                }
                syncSelected();
                $ex.find("#pc-api-select").on("change", syncSelected);
                $ex.find("#pc-api-run-btn").on("click", () => {
                    const ep = endpoints[Number($ex.find("#pc-api-select").val() || 0)];
                    if (!ep) return;
                    let args = {};
                    try {
                        args = JSON.parse($ex.find("#pc-api-body").val() || "{}");
                    } catch (err) {
                        frappe.msgprint(__("JSON Body không hợp lệ: {0}", [err.message]));
                        return;
                    }
                    if (ep.name === "woocommerce_order_webhook") {
                        $ex.find("#pc-api-response").text("Endpoint này yêu cầu chữ ký HMAC-SHA256 từ WooCommerce/Postman (X-WC-Webhook-Signature). Hãy đặt đơn trên Cửa hàng WordPress hoặc dùng Postman để kiểm chứng từ chối 401/403 khi sai chữ ký.");
                        return;
                    }
                    frappe.call({
                        method: `petcare_crm.api.${ep.name}`,
                        args,
                        freeze: true,
                        callback(resp) {
                            $ex.find("#pc-api-response").text(JSON.stringify(resp.message || resp, null, 2));
                        },
                    });
                });
            },
        });
    }

    function loadAutomationRules() {
        frappe.call({
            method: "petcare_crm.api.get_automation_rules_status",
            callback(r) {
                const res = r.message || {};
                const rules = res.rules || [];
                const bizRules = res.business_rules || [];
                const wcMap = res.wc_stage_mapping || {};
                const tpls = res.output_templates || {};
                const customRules = res.custom_rules || [];
                const stageOpts = (selected) => ["Prospecting", "Qualification", "Proposal", "Negotiation", "Closed Won", "Closed Lost"]
                    .map((st) => `<option value="${st}" ${st === selected ? "selected" : ""}>${st}</option>`).join("");
                const rows = rules.map((rl, idx) => `
                    <tr>
                        <td><code>${frappe.utils.escape_html(rl.code)}</code></td>
                        <td><strong>${frappe.utils.escape_html(rl.name)}</strong><div class="text-muted small">${frappe.utils.escape_html(rl.runtime_detail || "")}</div></td>
                        <td class="small">${frappe.utils.escape_html(rl.trigger)}</td>
                        <td class="small">${frappe.utils.escape_html(rl.condition)}</td>
                        <td class="small">${frappe.utils.escape_html(rl.actions)}</td>
                        <td>${badge(rl.enabled, "Đang bật", "Đang tắt")}</td>
                        <td class="text-center"><strong>${rl.hits || 0}</strong></td>
                        <td style="white-space:nowrap;">
                            <button class="btn btn-xs ${rl.enabled ? "btn-warning" : "btn-success"} pc-toggle-rule" data-idx="${idx}">${rl.enabled ? "Tắt" : "Bật"}</button>
                            ${rl.param_field ? `<button class="btn btn-xs btn-default ml-1 pc-edit-rule" data-idx="${idx}">Sửa ngưỡng</button>` : ""}
                        </td>
                    </tr>
                `).join("");
                const bizRows = bizRules.map((br, idx) => `
                    <tr>
                        <td><code>${frappe.utils.escape_html(br.code)}</code></td>
                        <td><span class="indicator-pill blue">${frappe.utils.escape_html(br.group)}</span></td>
                        <td><strong>${frappe.utils.escape_html(br.name)}</strong></td>
                        <td><strong>${frappe.utils.escape_html(String(br.param_value))}</strong> ${frappe.utils.escape_html(br.unit || "")}</td>
                        <td><button class="btn btn-xs btn-default pc-edit-biz-rule" data-idx="${idx}">Sửa giá trị</button></td>
                    </tr>
                `).join("");
                const customRows = customRules.length
                    ? customRules.map((cr, idx) => `
                        <tr>
                            <td><code>${frappe.utils.escape_html(cr.id || "")}</code></td>
                            <td><strong>${frappe.utils.escape_html(cr.name || "")}</strong></td>
                            <td class="small"><code>${frappe.utils.escape_html(cr.input_doctype || "")}</code></td>
                            <td class="small"><code>${frappe.utils.escape_html(cr.cond_field || "")} ${frappe.utils.escape_html(cr.cond_op || "")} "${frappe.utils.escape_html(cr.cond_value || "")}"</code></td>
                            <td class="small">${frappe.utils.escape_html(cr.output_action || "")}${cr.output_tag ? ` · Tag: <b>${frappe.utils.escape_html(cr.output_tag)}</b>` : ""}</td>
                            <td>${badge(cr.enabled !== false, "Bật", "Tắt")}</td>
                            <td style="white-space:nowrap;">
                                <button class="btn btn-xs btn-default pc-toggle-custom-rule" data-idx="${idx}">${cr.enabled !== false ? "Tắt" : "Bật"}</button>
                                <button class="btn btn-xs btn-danger ml-1 pc-del-custom-rule" data-id="${frappe.utils.escape_html(cr.id || "")}">Xóa</button>
                            </td>
                        </tr>
                    `).join("")
                    : `<tr><td colspan="7" class="text-muted text-center">Chưa có quy tắc tùy biến nào. Bấm "+ Thêm Quy tắc (Input → Điều kiện → Output)" để tự tạo.</td></tr>`;
                const $au = $("#pc-hub-tab-automation").html(`
                    <div class="card p-4 mb-4">
                        <div class="d-flex justify-content-between align-items-center flex-wrap mb-3" style="gap:8px;">
                            <div>
                                <h5 class="mb-1">Danh sách Automation Rules (A7 / B9) & Cấu hình UI</h5>
                                <div class="text-muted small">Xem trực tiếp điều kiện, hành động, số lượt kích hoạt thực tế trên DB và bật/tắt hoặc sửa ngưỡng ngay tại đây.</div>
                            </div>
                            <div class="d-flex flex-wrap" style="gap:8px;">
                                <button class="btn btn-success btn-sm" id="btn-quick-assign-rule">✨ Tạo Rule Phân Bổ Lead (Không viết code)</button>
                                <button class="btn btn-primary btn-sm" id="btn-edit-auto-params">Mở Form Cài Đặt Tích Hợp</button>
                                <button class="btn btn-default btn-sm" id="btn-open-assign-rule">Assignment Rule</button>
                                <button class="btn btn-default btn-sm" id="btn-open-webhook-dt">Webhook (Frappe)</button>
                            </div>
                        </div>
                        <table class="table table-bordered table-sm mb-0">
                            <thead><tr><th>Mã</th><th>Tên Rule</th><th>Trigger</th><th>Điều kiện (Domain)</th><th>Hành động</th><th>Trạng thái</th><th>Lượt ToDo</th><th>Chỉnh UI</th></tr></thead>
                            <tbody>${rows}</tbody>
                        </table>
                    </div>
                    <div class="card p-4 mb-4">
                        <div class="d-flex justify-content-between align-items-center flex-wrap mb-3" style="gap:8px;">
                            <div>
                                <h5 class="mb-1">Quy tắc Nghiệp vụ Tùy biến (Input → Điều kiện → Output)</h5>
                                <div class="text-muted small">Người quản trị tự thêm/xóa quy tắc mới theo nhu cầu doanh nghiệp không cần sửa code.</div>
                            </div>
                            <button class="btn btn-primary btn-sm" id="btn-add-custom-rule">+ Thêm Quy tắc (Input → Điều kiện → Output)</button>
                        </div>
                        <table class="table table-bordered table-sm mb-0">
                            <thead><tr><th>Mã</th><th>Tên Quy tắc</th><th>Input (DocType)</th><th>Điều kiện</th><th>Output (Hành động)</th><th>Trạng thái</th><th>Thao tác</th></tr></thead>
                            <tbody>${customRows}</tbody>
                        </table>
                    </div>
                    <div class="card p-4 mb-4">
                        <h5 class="mb-1">Ánh xạ Trạng thái WooCommerce → Stage CRM & Mẫu Output (ToDo / Telegram)</h5>
                        <div class="text-muted small mb-3">Tùy biến trực tiếp bảng ánh xạ trạng thái đơn hàng từ WordPress và mẫu tin đầu ra.</div>
                        <div class="row">
                            <div class="col-md-5">
                                <table class="table table-bordered table-sm">
                                    <thead><tr><th>Trạng thái WooCommerce (Input)</th><th>Stage trên PetCare CRM (Output)</th></tr></thead>
                                    <tbody>
                                        <tr><td><code>processing</code></td><td><select id="wc-map-processing" class="form-control input-sm">${stageOpts(wcMap.processing || "Closed Won")}</select></td></tr>
                                        <tr><td><code>completed</code></td><td><select id="wc-map-completed" class="form-control input-sm">${stageOpts(wcMap.completed || "Closed Won")}</select></td></tr>
                                        <tr><td><code>on-hold</code></td><td><select id="wc-map-on_hold" class="form-control input-sm">${stageOpts(wcMap["on-hold"] || "Negotiation")}</select></td></tr>
                                        <tr><td><code>pending</code></td><td><select id="wc-map-pending" class="form-control input-sm">${stageOpts(wcMap.pending || "Proposal")}</select></td></tr>
                                        <tr><td><code>cancelled / failed</code></td><td><select id="wc-map-cancelled" class="form-control input-sm">${stageOpts(wcMap.cancelled || "Closed Lost")}</select></td></tr>
                                    </tbody>
                                </table>
                            </div>
                            <div class="col-md-7">
                                <div class="form-group mb-2">
                                    <label class="small font-weight-bold">Mẫu Output ToDo Rule A7-1</label>
                                    <input type="text" id="tpl-a7-1" class="form-control input-sm" value="${frappe.utils.escape_html(tpls.tpl_a7_1_lead_todo || "")}">
                                </div>
                                <div class="form-group mb-2">
                                    <label class="small font-weight-bold">Mẫu Output ToDo Rule A7-3 (CSKH)</label>
                                    <input type="text" id="tpl-a7-3" class="form-control input-sm" value="${frappe.utils.escape_html(tpls.tpl_a7_3_won_todo || "")}">
                                </div>
                                <div class="form-group mb-2">
                                    <label class="small font-weight-bold">Mẫu Output Telegram Chốt Đơn</label>
                                    <textarea id="tpl-tg-won" class="form-control input-sm" rows="2">${frappe.utils.escape_html(tpls.tpl_telegram_won || "")}</textarea>
                                </div>
                                <div class="form-group mb-2">
                                    <label class="small font-weight-bold">Mẫu Output Telegram Lead Mới</label>
                                    <textarea id="tpl-tg-lead" class="form-control input-sm" rows="2">${frappe.utils.escape_html(tpls.tpl_telegram_lead || "")}</textarea>
                                </div>
                            </div>
                        </div>
                        <button class="btn btn-primary btn-sm" id="btn-save-map-outputs">Lưu Ánh xạ & Mẫu Output</button>
                    </div>
                    <div class="card p-4">
                        <h5 class="mb-1">Quy tắc Chăm sóc, SLA, Lịch hẹn & Chấm điểm (100% UI)</h5>
                        <div class="text-muted small mb-3">Mọi ngưỡng cảnh báo Care Engine, gia hạn Hội viên, SLA Khiếu nại, No-Show và Lead Scoring/RFM đều đổi trực tiếp tại đây.</div>
                        <table class="table table-bordered table-sm mb-0">
                            <thead><tr><th>Mã</th><th>Phân hệ</th><th>Quy tắc</th><th>Giá trị hiện tại</th><th>Thao tác</th></tr></thead>
                            <tbody>${bizRows}</tbody>
                        </table>
                    </div>
                `);
                $au.find("#btn-save-map-outputs").on("click", () => {
                    frappe.call({
                        method: "petcare_crm.api.save_integration_mappings_and_outputs",
                        args: {
                            wc_stage_mapping: {
                                processing: $au.find("#wc-map-processing").val(),
                                completed: $au.find("#wc-map-completed").val(),
                                "on-hold": $au.find("#wc-map-on_hold").val(),
                                pending: $au.find("#wc-map-pending").val(),
                                cancelled: $au.find("#wc-map-cancelled").val(),
                            },
                            output_templates: {
                                tpl_a7_1_lead_todo: $au.find("#tpl-a7-1").val(),
                                tpl_a7_3_won_todo: $au.find("#tpl-a7-3").val(),
                                tpl_telegram_won: $au.find("#tpl-tg-won").val(),
                                tpl_telegram_lead: $au.find("#tpl-tg-lead").val(),
                            },
                        },
                        freeze: true,
                        callback(res) {
                            frappe.show_alert({ message: __((res.message && res.message.message) || "Đã lưu thành công!"), indicator: "green" });
                            loadAutomationRules();
                        },
                    });
                });
                $au.find("#btn-add-custom-rule").on("click", () => {
                    const d = new frappe.ui.Dialog({
                        title: __("Tạo Quy tắc Nghiệp vụ Tùy biến (Input → Điều kiện → Output)"),
                        fields: [
                            { fieldname: "name", fieldtype: "Data", label: __("Tên Quy tắc"), default: "Ưu tiên Lead từ Contact Form 7", reqd: 1 },
                            { fieldname: "input_doctype", fieldtype: "Select", label: __("Input (Đối tượng sự kiện)"), options: "PetCare Lead\nPetCare Opportunity\nPetCare Case", default: "PetCare Lead", reqd: 1 },
                            { fieldname: "cond_field", fieldtype: "Select", label: __("Trường kiểm tra"), options: "lead_source\npriority\nstage\nexpected_amount\nlost_reason\ncase_type", default: "lead_source", reqd: 1 },
                            { fieldname: "cond_op", fieldtype: "Select", label: __("Toán tử điều kiện"), options: "==\ncontains\n>=\n<", default: "contains", reqd: 1 },
                            { fieldname: "cond_value", fieldtype: "Data", label: __("Giá trị điều kiện"), default: "Contact Form 7", reqd: 1 },
                            { fieldname: "output_action", fieldtype: "Select", label: __("Output (Hành động)"), options: "tag_and_todo\ntag_only\ntelegram_alert", default: "tag_and_todo", reqd: 1 },
                            { fieldname: "output_tag", fieldtype: "Data", label: __("Tên Tag gắn thêm (nếu có)"), default: "CF7-Ưu-Tiên" },
                            { fieldname: "output_message", fieldtype: "Small Text", label: __("Nội dung Output (ToDo / Telegram)"), default: "Khách gửi từ Contact Form 7: {lead_name} — gọi tư vấn ngay!" },
                        ],
                        primary_action_label: __("Lưu Quy tắc"),
                        primary_action(values) {
                            frappe.call({
                                method: "petcare_crm.api.save_custom_business_rule",
                                args: { rule: values },
                                freeze: true,
                                callback() {
                                    d.hide();
                                    frappe.show_alert({ message: __("Đã thêm quy tắc tùy biến!"), indicator: "green" });
                                    loadAutomationRules();
                                },
                            });
                        },
                    });
                    d.show();
                });
                $au.find(".pc-toggle-custom-rule").on("click", function () {
                    const cr = Object.assign({}, customRules[Number($(this).data("idx"))]);
                    cr.enabled = !(cr.enabled !== false);
                    frappe.call({
                        method: "petcare_crm.api.save_custom_business_rule",
                        args: { rule: cr },
                        freeze: true,
                        callback: () => loadAutomationRules(),
                    });
                });
                $au.find(".pc-del-custom-rule").on("click", function () {
                    const id = $(this).data("id");
                    frappe.call({
                        method: "petcare_crm.api.delete_custom_business_rule",
                        args: { rule_id: id },
                        freeze: true,
                        callback: () => loadAutomationRules(),
                    });
                });
                $au.find("#btn-edit-auto-params").on("click", () => frappe.set_route("Form", "PetCare Integration Settings"));
                $au.find("#btn-open-assign-rule").on("click", () => frappe.set_route("List", "Assignment Rule"));
                $au.find("#btn-open-webhook-dt").on("click", () => frappe.set_route("List", "Webhook"));
                $au.find("#btn-quick-assign-rule").on("click", () => {
                    const d = new frappe.ui.Dialog({
                        title: __("Tạo Rule Phân Bổ Lead Theo Nguồn (Không Cần Viết Code)"),
                        fields: [
                            { fieldname: "rule_name", fieldtype: "Data", label: __("Tên Rule"), default: "Phan bo Lead Website", reqd: 1 },
                            { fieldname: "lead_source", fieldtype: "Select", label: __("Khi Lead đến từ nguồn"), options: "Website WordPress\nWebsite\nFacebook Ads\nZalo\nHotline\nReferral\nWalk-in", default: "Website WordPress", reqd: 1 },
                            { fieldname: "assign_user", fieldtype: "Link", options: "User", label: __("Tự động giao cho Nhân viên"), reqd: 1 },
                        ],
                        primary_action_label: __("Tạo Rule Ngay"),
                        primary_action(values) {
                            frappe.call({
                                method: "petcare_crm.api.create_quick_lead_assignment_rule",
                                args: values,
                                freeze: true,
                                callback(res) {
                                    d.hide();
                                    const m = res.message || {};
                                    frappe.msgprint({
                                        title: __("Đã tạo Rule Phân Bổ Lead"),
                                        indicator: "green",
                                        message: frappe.utils.escape_html(m.message || ""),
                                    });
                                },
                            });
                        },
                    });
                    d.show();
                });
                $au.find(".pc-toggle-rule").on("click", function () {
                    const rl = rules[Number($(this).data("idx"))];
                    if (!rl || !rl.flag_field) return;
                    frappe.call({
                        method: "petcare_crm.api.save_automation_rule_settings",
                        args: { updates: { [rl.flag_field]: rl.enabled ? 0 : 1 } },
                        freeze: true,
                        callback() {
                            frappe.show_alert({ message: __("Đã {0} {1}", [rl.enabled ? "tắt" : "bật", rl.code]), indicator: "green" });
                            loadAutomationRules();
                        },
                    });
                });
                $au.find(".pc-edit-rule, .pc-edit-biz-rule").on("click", function () {
                    const isBiz = $(this).hasClass("pc-edit-biz-rule");
                    const rl = (isBiz ? bizRules : rules)[Number($(this).data("idx"))];
                    if (!rl || !rl.param_field) return;
                    const ft = rl.param_type || (rl.param_field === "vip_amount_threshold" ? "Currency" : "Int");
                    const d = new frappe.ui.Dialog({
                        title: __("Chỉnh thông số {0}", [rl.code]),
                        fields: [
                            {
                                fieldname: "val",
                                fieldtype: ft,
                                label: rl.param_label || rl.param_field,
                                default: rl.param_value,
                                reqd: 1,
                            },
                        ],
                        primary_action_label: __("Lưu thay đổi"),
                        primary_action(values) {
                            frappe.call({
                                method: "petcare_crm.api.save_automation_rule_settings",
                                args: { updates: { [rl.param_field]: values.val } },
                                freeze: true,
                                callback() {
                                    d.hide();
                                    frappe.show_alert({ message: __("Đã cập nhật {0}", [rl.code]), indicator: "green" });
                                    loadAutomationRules();
                                },
                            });
                        },
                    });
                    d.show();
                });
            },
        });
    }

    loadOverview();
};
