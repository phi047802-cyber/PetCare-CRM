import frappe

def get_context(context):
    from petcare_crm.utils.security import ROLE_CRM_MANAGER, ROLE_SYSTEM_MANAGER, get_current_user_roles

    context.can_run_care_scan = bool(
        frappe.session.user != "Guest"
        and ({ROLE_CRM_MANAGER, ROLE_SYSTEM_MANAGER} & set(get_current_user_roles()))
    )
    context.no_cache = 1
    context.show_sidebar = False
    context.full_width = True
    context.title = "PetCare CRM — Cổng Dịch Vụ Khách Hàng & Quầy Lễ Tân"
    context.no_breadcrumbs = True
    context.no_header = True
    context.no_footer = True
