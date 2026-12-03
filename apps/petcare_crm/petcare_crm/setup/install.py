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


def _ensure_petcare_desktop_icon():
    """Create or update the Frappe 16 Desktop Icon so PetCare CRM appears on /desk."""
    is_real_frappe = (
        isinstance(getattr(frappe, "__version__", None), str)
        and "Mock" not in type(frappe).__name__
        and hasattr(frappe, "db")
        and frappe.db
        and "Mock" not in type(frappe.db).__name__
    )
    if not is_real_frappe or not frappe.db.exists("DocType", "Desktop Icon"):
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

    # 2. Đồng bộ Desktop Icon trên Frappe 16 /desk
    _ensure_petcare_desktop_icon()

    if hasattr(frappe.db, "commit"):
        try:
            frappe.db.commit()
        except Exception:
            frappe.log_error(frappe.get_traceback(), "PetCare setup commit failed")
            raise
