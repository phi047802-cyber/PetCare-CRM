app_name = "petcare_crm"
app_title = "PetCare CRM"
app_publisher = "PetCare Team"
app_description = "PetCare CRM - Complete Pet Care Customer Lifecycle & Automation"
app_email = "team@petcare.com"
app_license = "MIT"
app_version = "1.0.0"

# Default home page
home_page = "index"

add_to_apps_screen = [
    {
        "name": "petcare_crm",
        "logo": "/assets/petcare_crm/images/petcare-logo.svg",
        "title": "PetCare CRM",
        "route": "/desk/petcare-crm",
        "has_permission": "petcare_crm.setup.install.has_app_permission",
    }
]

# Chỉ áp dụng giao diện cho Workspace PetCare trong Frappe Desk.
app_include_css = "/assets/petcare_crm/css/petcare_desk.css"

# ─────────────────────────────────────────────────────────────────────
# FIXTURES (Finding-08 Fix: Role & Permissions Export)
# ─────────────────────────────────────────────────────────────────────
fixtures = [
    {
        "doctype": "Role",
        "filters": [
            [
                "name",
                "in",
                [
                    "PetCare Front Desk",
                    "PetCare Technician",
                    "PetCare Manager",
                    "PetCare Sales",
                    "PetCare Analyst",
                    "PetCare Customer Portal",
                ],
            ]
        ],
    },
    {
        "doctype": "Print Format",
        "filters": [
            [
                "name",
                "in",
                [
                    "PetCare - Phiếu đăng ký hội viên",
                    "PetCare - Phiếu dịch vụ & thanh toán",
                    "PetCare - Phiếu hẹn chăm sóc",
                ],
            ]
        ],
    }
]

# Migration & Install Hooks
after_migrate = "petcare_crm.setup.install.setup_petcare_crm"

# ─────────────────────────────────────────────────────────────────────
# SCHEDULER EVENTS (Prompt 7)
# ─────────────────────────────────────────────────────────────────────
scheduler_events = {
    "daily": [
        "petcare_crm.tasks.daily_petcare_scan"
    ],
    "hourly": [
        "petcare_crm.tasks.hourly_workflow_check"
    ],
}

# List View customization
doctype_list_js = {
    "Customer Membership": "petcare_crm/doctype/customer_membership/customer_membership.js",
}

# Event-driven CRM Automation Rules (A7 / B9)
doc_events = {
    "PetCare Lead": {
        "after_insert": "petcare_crm.utils.crm_automation_rules.on_lead_after_insert",
    },
    "PetCare Opportunity": {
        "after_insert": "petcare_crm.utils.crm_automation_rules.on_opportunity_change",
        "on_update": "petcare_crm.utils.crm_automation_rules.on_opportunity_change",
    },
    "PetCare Case": {
        "after_insert": "petcare_crm.utils.crm_automation_rules.on_case_after_insert",
    },
    "Communication": {
        "after_insert": "petcare_crm.utils.crm_automation_rules.on_incoming_communication",
    },
}
