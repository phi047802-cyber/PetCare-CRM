# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from petcare_crm.utils.integration_settings import RULE_LIMITS, IntegrationConfigService, validate_rule_limits


class PetCareIntegrationSettings(Document):
    def validate(self):
        for field in ("wordpress_site_url", "n8n_won_webhook_url", "n8n_lead_webhook_url", "n8n_dashboard_url"):
            val = (getattr(self, field, None) or "").strip()
            if val and not (val.startswith("http://") or val.startswith("https://")):
                frappe.throw(_("URL '{0}' phải bắt đầu bằng http:// hoặc https://").format(val))
            setattr(self, field, val.rstrip("/"))

        for sec_field in ("woocommerce_webhook_secret", "vietqr_webhook_secret"):
            sec_val = IntegrationConfigService.get_field_secret(self, sec_field)
            if sec_val and len(sec_val) < 32:
                frappe.throw(
                    _("Secret '{0}' cần tối thiểu 32 ký tự để đảm bảo an toàn HMAC-SHA256.").format(sec_field)
                )

        errors = validate_rule_limits({field: getattr(self, field, None) for field in RULE_LIMITS})
        if errors:
            frappe.throw("<br>".join(errors), title=_("Tham số quy tắc không hợp lệ"))

    def on_update(self):
        IntegrationConfigService.clear_cache()
