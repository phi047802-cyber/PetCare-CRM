# Copyright (c) 2026, PetCare Team and contributors
# For license information, please see license.txt

import frappe

PETCARE_ROLES = [
    {"role_name": "PetCare Front Desk", "desk_access": 1},
    {"role_name": "PetCare Technician", "desk_access": 1},
    {"role_name": "PetCare Manager", "desk_access": 1},
    {"role_name": "PetCare Sales", "desk_access": 1},
    {"role_name": "PetCare Analyst", "desk_access": 1},
    {"role_name": "PetCare Customer Portal", "desk_access": 0},
]


def has_app_permission():
    """Allow System Users (Desk users) to see PetCare CRM in App Switcher / Desk."""
    user = getattr(getattr(frappe, "session", None), "user", None)
    if not user or user == "Guest":
        return False
    if user == "Administrator":
        return True
    try:
        return frappe.db.get_value("User", user, "user_type") == "System User"
    except Exception:
        return False


def _is_real_frappe() -> bool:
    return bool(
        isinstance(getattr(frappe, "__version__", None), str)
        and "Mock" not in type(frappe).__name__
        and hasattr(frappe, "db")
        and frappe.db
        and "Mock" not in type(frappe.db).__name__
    )


def _ensure_petcare_desktop_icon():
    """Create or update the Frappe 16 Desktop Icon so PetCare CRM appears on /desk."""
    if not _is_real_frappe() or not frappe.db.exists("DocType", "Desktop Icon"):
        return
    # Frappe v15 cũng có DocType "Desktop Icon" nhưng chưa có cột icon_type/link_type của v16:
    # truy vấn theo icon_type làm `bench migrate` dừng ở after_migrate (lỗi 1054 Unknown column).
    if not frappe.db.has_column("Desktop Icon", "icon_type"):
        return

    target_props = {
        "label": "PetCare CRM",
        "icon_type": "App",
        "link_type": "External",
        "app": "petcare_crm",
        "link": "/desk/petcare-crm",
        "logo_url": "/assets/petcare_crm/images/petcare-logo.svg",
        "bg_color": "gray",
        "hidden": 0,
    }
    icon_name = (
        frappe.db.get_value("Desktop Icon", {"app": "petcare_crm", "icon_type": "App"}, "name")
        or ("PetCare CRM" if frappe.db.exists("Desktop Icon", "PetCare CRM") else None)
    )
    if icon_name:
        icon = frappe.get_doc("Desktop Icon", icon_name)
        changed = False
        for key, value in target_props.items():
            if getattr(icon, key, None) != value:
                setattr(icon, key, value)
                changed = True
        if changed:
            icon.save(ignore_permissions=True)
    else:
        icon = frappe.new_doc("Desktop Icon")
        icon.idx = 0
        for key, value in target_props.items():
            setattr(icon, key, value)
        icon.insert(ignore_permissions=True)

    try:
        from frappe.desk.doctype.desktop_icon.desktop_icon import clear_desktop_icons_cache

        clear_desktop_icons_cache()
    except Exception:
        pass


def _upsert_doc_by_name(doctype: str, name: str, props: dict):
    if frappe.db.exists(doctype, name):
        doc = frappe.get_doc(doctype, name)
        changed = False
        for key, value in props.items():
            if getattr(doc, key, None) != value:
                setattr(doc, key, value)
                changed = True
        if changed:
            doc.save(ignore_permissions=True)
        return doc

    doc = frappe.new_doc(doctype)
    doc.name = name
    for key, value in props.items():
        setattr(doc, key, value)
    doc.insert(ignore_permissions=True)
    return doc


def _ensure_petcare_dashboard_assets():
    """Create or update standard PetCare Number Cards and Dashboard Charts."""
    if not _is_real_frappe():
        return

    if frappe.db.exists("DocType", "Number Card"):
        for dup_name in (
            "Thẻ Hội Viên Active-1",
            "Tổng Lượt Dịch Vụ-1",
            "Cảnh Báo Chăm Sóc Mở-1",
            "Cơ Hội Đang Theo Dõi-1",
        ):
            if frappe.db.exists("Number Card", dup_name):
                frappe.delete_doc("Number Card", dup_name, ignore_permissions=True, force=True)

        number_cards = [
            (
                "Thẻ Hội Viên Active",
                {
                    "label": "Thẻ Hội Viên Active",
                    "module": "PetCare CRM",
                    "type": "Document Type",
                    "document_type": "Customer Membership",
                    "function": "Count",
                    "filters_json": '[["Customer Membership","status","=","Active",false]]',
                    "is_standard": 0,
                    "is_public": 1,
                    "show_percentage_stats": 1,
                    "stats_time_interval": "Monthly",
                    "color": "#0D9488",
                },
            ),
            (
                "Tổng Lượt Dịch Vụ",
                {
                    "label": "Tổng Lượt Dịch Vụ",
                    "module": "PetCare CRM",
                    "type": "Document Type",
                    "document_type": "Service Visit",
                    "function": "Count",
                    "filters_json": '[["Service Visit","status","=","Completed",false]]',
                    "is_standard": 0,
                    "is_public": 1,
                    "show_percentage_stats": 1,
                    "stats_time_interval": "Monthly",
                    "color": "#0F766E",
                },
            ),
            (
                "Cảnh Báo Chăm Sóc Mở",
                {
                    "label": "Cảnh Báo Chăm Sóc Mở",
                    "module": "PetCare CRM",
                    "type": "Document Type",
                    "document_type": "Care Recommendation",
                    "function": "Count",
                    "filters_json": '[["Care Recommendation","status","in",["NEW","ASSIGNED","CONTACTED"],false]]',
                    "is_standard": 0,
                    "is_public": 1,
                    "show_percentage_stats": 0,
                    "color": "#D97706",
                },
            ),
            (
                "Cơ Hội Đang Theo Dõi",
                {
                    "label": "Cơ Hội Đang Theo Dõi",
                    "module": "PetCare CRM",
                    "type": "Document Type",
                    "document_type": "PetCare Opportunity",
                    "function": "Count",
                    "filters_json": '[["PetCare Opportunity","stage","not in",["Closed Won","Closed Lost"],false]]',
                    "is_standard": 0,
                    "is_public": 1,
                    "show_percentage_stats": 0,
                    "color": "#2563EB",
                },
            ),
        ]
        for card_name, props in number_cards:
            _upsert_doc_by_name("Number Card", card_name, props)

    if frappe.db.exists("DocType", "Dashboard Chart"):
        charts = [
            (
                "PetCare Service Visits Trend",
                {
                    "chart_name": "PetCare Service Visits Trend",
                    "module": "PetCare CRM",
                    "chart_type": "Count",
                    "document_type": "Service Visit",
                    "based_on": "visit_date",
                    "timespan": "Last Quarter",
                    "time_interval": "Monthly",
                    "timeseries": 1,
                    "type": "Bar",
                    "currency": "",
                    "custom_options": '{"axisOptions": {"xAxisMode": "tick", "xIsSeries": 1}}',
                    "filters_json": '[["Service Visit","status","=","Completed",false]]',
                    "is_standard": 0,
                    "is_public": 1,
                    "color": "#0D9488",
                },
            ),
            (
                "PetCare Opportunity Pipeline",
                {
                    "chart_name": "PetCare Opportunity Pipeline",
                    "module": "PetCare CRM",
                    "chart_type": "Group By",
                    "document_type": "PetCare Opportunity",
                    "group_by_type": "Count",
                    "group_by_based_on": "stage",
                    "timeseries": 0,
                    "type": "Bar",
                    "currency": "",
                    "custom_options": '{"barOptions": {"spaceRatio": 0.45}}',
                    "filters_json": "[]",
                    "is_standard": 0,
                    "is_public": 1,
                    "color": "#0D9488",
                },
            ),
        ]
        for chart_name, props in charts:
            _upsert_doc_by_name("Dashboard Chart", chart_name, props)


def _ensure_petcare_workspace_sidebar():
    """Create or update the Frappe 16 Workspace Sidebar for PetCare CRM."""
    if not _is_real_frappe() or not frappe.db.exists("DocType", "Workspace Sidebar"):
        return

    sidebar_items = [
        {"label": "Tổng Quan PetCare", "type": "Link", "link_type": "Workspace", "link_to": "PetCare CRM", "icon": "home"},
        {"label": "Cổng Lễ Tân & POS", "type": "Link", "link_type": "URL", "url": "/", "icon": "store"},
        {"label": "Workspace Quản Trị", "type": "Link", "link_type": "URL", "url": "/workspace", "icon": "layout-dashboard"},
        {"label": "CRM & Bán Hàng", "type": "Section Break", "collapsible": 1},
        {"label": "Khách Hàng (Contact)", "type": "Link", "link_type": "DocType", "link_to": "Contact", "icon": "users"},
        {"label": "Khách Tiềm Năng (Lead)", "type": "Link", "link_type": "DocType", "link_to": "PetCare Lead", "icon": "user-plus"},
        {"label": "Cơ Hội Bán Hàng", "type": "Link", "link_type": "DocType", "link_to": "PetCare Opportunity", "icon": "trending-up"},
        {"label": "Thú Cưng & Vận Hành", "type": "Section Break", "collapsible": 1},
        {"label": "Hồ Sơ Thú Cưng", "type": "Link", "link_type": "DocType", "link_to": "Pet", "icon": "heart"},
        {"label": "Lịch Hẹn Dịch Vụ", "type": "Link", "link_type": "DocType", "link_to": "PetCare Appointment", "icon": "calendar"},
        {"label": "Phiếu Dịch Vụ", "type": "Link", "link_type": "DocType", "link_to": "Service Visit", "icon": "clipboard-check"},
        {"label": "Danh Mục Dịch Vụ", "type": "Link", "link_type": "DocType", "link_to": "PetCare Service", "icon": "tag"},
        {"label": "Hội Viên & Quyền Lợi", "type": "Section Break", "collapsible": 1},
        {"label": "Thẻ Hội Viên", "type": "Link", "link_type": "DocType", "link_to": "Customer Membership", "icon": "award"},
        {"label": "Gói Hội Viên", "type": "Link", "link_type": "DocType", "link_to": "Membership Plan", "icon": "layers"},
        {"label": "Giao Dịch Ví", "type": "Link", "link_type": "DocType", "link_to": "Membership Transaction", "icon": "credit-card"},
        {"label": "Lịch Sử Khấu Trừ", "type": "Link", "link_type": "DocType", "link_to": "Benefit Redemption Ledger", "icon": "list"},
        {"label": "Chăm Sóc & Tích Hợp", "type": "Section Break", "collapsible": 1},
        {"label": "Đề Xuất Chăm Sóc", "type": "Link", "link_type": "DocType", "link_to": "Care Recommendation", "icon": "bell"},
        {"label": "Phản Hồi & Khiếu Nại", "type": "Link", "link_type": "DocType", "link_to": "PetCare Case", "icon": "message-square"},
        {"label": "Đơn Hàng WooCommerce", "type": "Link", "link_type": "DocType", "link_to": "WooCommerce Order Sync", "icon": "shopping-bag"},
        {"label": "Cài Đặt Tích Hợp", "type": "Link", "link_type": "DocType", "link_to": "PetCare Integration Settings", "icon": "settings"},
        {"label": "Trung Tâm API & Rules", "type": "Link", "link_type": "Page", "link_to": "petcare-api-hub", "icon": "code"},
        {"label": "Quản Trị & Phân Quyền", "type": "Section Break", "collapsible": 1},
        {"label": "Đội Ngũ Bán Hàng (Sales Team)", "type": "Link", "link_type": "DocType", "link_to": "PetCare Sales Team", "icon": "users"},
        {"label": "Phân Bổ Lead (No-Code)", "type": "Link", "link_type": "DocType", "link_to": "Assignment Rule", "icon": "git-branch"},
        {"label": "Tài Khoản (Users)", "type": "Link", "link_type": "DocType", "link_to": "User", "icon": "user"},
        {"label": "Vai Trò (Roles)", "type": "Link", "link_type": "DocType", "link_to": "Role", "icon": "shield"},
        {"label": "Phân Quyền (RBAC)", "type": "Link", "link_type": "URL", "url": "/desk/permission-manager", "icon": "lock"},
        {"label": "Webhook (Frappe)", "type": "Link", "link_type": "DocType", "link_to": "Webhook", "icon": "share-2"},
        {"label": "Báo Cáo & Phân Tích", "type": "Section Break", "collapsible": 1},
        {"label": "PetCare KPI Overview", "type": "Link", "link_type": "Report", "link_to": "PetCare KPI Overview", "icon": "bar-chart-2"},
        {"label": "Phân Tích Doanh Thu DV", "type": "Link", "link_type": "Report", "link_to": "PetCare Service Revenue Analysis", "icon": "pie-chart"},
        {"label": "Radar Giữ Chân & Rủi Ro", "type": "Link", "link_type": "Report", "link_to": "PetCare Retention Risk Radar", "icon": "activity"},
        {"label": "Giá Trị Vòng Đời (CLV)", "type": "Link", "link_type": "Report", "link_to": "PetCare Customer Lifetime Value", "icon": "trending-up"},
        {"label": "Pivot Sales Team × Tháng", "type": "Link", "link_type": "Report", "link_to": "PetCare Sales Team Pivot", "icon": "grid"},
        {"label": "Kiểm Tra Pipeline Sạch", "type": "Link", "link_type": "Report", "link_to": "PetCare Pipeline Hygiene", "icon": "check-circle"},
        {"label": "RFM & Lead Scoring", "type": "Link", "link_type": "Report", "link_to": "PetCare RFM And Lead Scoring", "icon": "award"},
    ]

    if frappe.db.exists("Workspace Sidebar", "PetCare CRM"):
        doc = frappe.get_doc("Workspace Sidebar", "PetCare CRM")
    else:
        doc = frappe.new_doc("Workspace Sidebar")
        doc.title = "PetCare CRM"

    doc.module = "PetCare CRM"
    doc.app = "petcare_crm"
    doc.header_icon = "heart"
    doc.standard = 0
    doc.set("items", sidebar_items)
    if doc.is_new():
        doc.insert(ignore_permissions=True)
    else:
        doc.save(ignore_permissions=True)


def _ensure_integration_settings_defaults():
    """Ensure PetCare Integration Settings Single DocType has default toggles on first install or upgrade."""
    if not _is_real_frappe() or not frappe.db.exists("DocType", "PetCare Integration Settings"):
        return

    defaults = {
        "enable_woocommerce_sync": 1,
        "woocommerce_sales_owner": "Administrator",
        "wordpress_site_url": "http://localhost:8090",
        "enable_n8n_won_webhook": 1,
        "enable_n8n_lead_webhook": 1,
        "n8n_dashboard_url": "http://localhost:5678",
        "enable_rule_a7_1_lead": 1,
        "lead_followup_days": 1,
        "enable_rule_a7_2_proposal": 1,
        "proposal_followup_days": 3,
        "enable_rule_a7_3_won": 1,
        "enable_rule_a7_4_lost": 1,
        "lost_reengage_days": 30,
        "enable_rule_a7_5_vip": 1,
        "vip_amount_threshold": 5000000.0,
        "enable_rule_a7_6_reply": 1,
        "enable_rule_a7_7_stale": 1,
        "stale_opportunity_days": 14,
    }
    changed = False
    for fieldname, default_val in defaults.items():
        existing = frappe.db.sql(
            "SELECT value FROM `tabSingles` WHERE doctype=%s AND field=%s",
            ("PetCare Integration Settings", fieldname),
        )
        if not existing:
            frappe.db.set_single_value("PetCare Integration Settings", fieldname, default_val)
            changed = True

    # Ngưỡng chăm sóc, SLA, No-Show, chấm điểm: điền giá trị mặc định khi ô còn trống hoặc bằng 0,
    # để trang cấu hình hiển thị đúng con số hệ thống đang dùng thay vì 0.
    from petcare_crm.utils.integration_settings import BUSINESS_RULE_DEFAULTS

    numeric_defaults = dict(BUSINESS_RULE_DEFAULTS)
    numeric_defaults.update({
        "lead_followup_days": 1,
        "proposal_followup_days": 3,
        "lost_reengage_days": 30,
        "vip_amount_threshold": 5000000.0,
        "stale_opportunity_days": 14,
    })
    for fieldname, default_val in numeric_defaults.items():
        if not frappe.get_meta("PetCare Integration Settings").has_field(fieldname):
            continue
        existing = frappe.db.sql(
            "SELECT value FROM `tabSingles` WHERE doctype=%s AND field=%s",
            ("PetCare Integration Settings", fieldname),
        )
        current = existing[0][0] if existing else None
        try:
            is_empty = current in (None, "") or float(current) == 0
        except (TypeError, ValueError):
            is_empty = True
        if is_empty:
            frappe.db.set_single_value("PetCare Integration Settings", fieldname, default_val)
            changed = True
    if changed:
        from petcare_crm.utils.integration_settings import IntegrationConfigService

        IntegrationConfigService.clear_cache()


def _ensure_student_manager_roles():
    """Nếu tồn tại tài khoản sinh viên trưởng nhóm (24521323@gm.uit.edu.vn), đảm bảo đủ quyền cấu hình toàn hệ thống mà không cần Administrator."""
    if not _is_real_frappe() or not frappe.db.exists("User", "24521323@gm.uit.edu.vn"):
        return
    try:
        user_doc = frappe.get_doc("User", "24521323@gm.uit.edu.vn")
        existing = {r.role for r in (user_doc.roles or [])}
        required = {
            "PetCare Manager",
            "System Manager",
            "Dashboard Manager",
            "Report Manager",
            "Workspace Manager",
            "Sales Manager",
            "Sales User",
        }
        missing = sorted(r for r in required if r not in existing and frappe.db.exists("Role", r))
        if missing:
            for r in missing:
                user_doc.append("roles", {"role": r})
            user_doc.save(ignore_permissions=True)
    except Exception:
        pass


def setup_petcare_crm():
    """
    Tự động khởi tạo Roles và phân quyền mặc định khi cài đặt hoặc migrate app (Finding-08 Fix).
    Đảm bảo site mới cài đặt có đầy đủ Role cần thiết để vận hành.
    """
    if not hasattr(frappe, "db") or not frappe.db:
        return

    # 1. Khởi tạo các Role nếu chưa tồn tại
    for r_info in PETCARE_ROLES:
        role_name = r_info["role_name"]
        if hasattr(frappe.db, "exists") and not frappe.db.exists("Role", role_name):
            try:
                role_doc = frappe.get_doc({
                    "doctype": "Role",
                    "role_name": role_name,
                    "desk_access": r_info.get("desk_access", 1),
                })
                role_doc.insert(ignore_permissions=True)
            except Exception:
                frappe.log_error(
                    frappe.get_traceback(),
                    f"PetCare role setup failed: {role_name}",
                )
                raise

    # 2. Đồng bộ Desktop Icon, Dashboard Assets, Sidebar & Integration Defaults
    _ensure_petcare_desktop_icon()
    _ensure_petcare_dashboard_assets()
    _ensure_petcare_workspace_sidebar()
    _ensure_integration_settings_defaults()
    _ensure_student_manager_roles()

    if hasattr(frappe.db, "commit"):
        try:
            frappe.db.commit()
        except Exception:
            frappe.log_error(frappe.get_traceback(), "PetCare setup commit failed")
            raise
