# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt

"""Suite 27: UI-First Integration Settings, API Hub, SKU Mapping & WordPress Connector v2.0."""

import json
import os
import sys
import types
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

APP_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)

if "frappe" not in sys.modules:
    mock_frappe = MagicMock()
    mock_frappe.__path__ = []
    mock_frappe._ = lambda x: x
    mock_frappe.session = SimpleNamespace(user="Administrator")
    mock_frappe.conf = {}
    mock_frappe.PermissionError = type("PermissionError", (Exception,), {})
    mock_frappe.ValidationError = type("ValidationError", (Exception,), {})
    mock_frappe.throw = lambda msg, exc=Exception: (_ for _ in ()).throw(exc(msg))
    def _whitelist(*a, **kw):
        return a[0] if len(a) == 1 and callable(a[0]) else (lambda fn: fn)
    mock_frappe.whitelist = _whitelist
    sys.modules["frappe"] = mock_frappe
    utils_mod = types.ModuleType("frappe.utils")
    utils_mod.now_datetime = lambda: "2026-12-18 10:00:00"
    utils_mod.nowdate = lambda: "2026-12-18"
    utils_mod.getdate = lambda d: d
    sys.modules["frappe.utils"] = utils_mod
    mock_frappe.utils = utils_mod

import frappe  # noqa: E402
from petcare_crm import api  # noqa: E402
from petcare_crm.utils.integration_settings import IntegrationConfigService  # noqa: E402
from petcare_crm.utils.woocommerce_service import WooCommerceOrderSyncService  # noqa: E402
from petcare_crm.utils.crm_automation_rules import _dispatch_lead_webhook  # noqa: E402


class TestUIIntegrationHub(unittest.TestCase):
    def test_01_integration_config_prefers_doctype_over_conf(self):
        fake_doc = SimpleNamespace(
            enable_woocommerce_sync=1,
            woocommerce_webhook_secret="ui_secret_123456789012345678901234567890",
            woocommerce_sales_owner="24521323@gm.uit.edu.vn",
            enable_n8n_won_webhook=1,
            n8n_won_webhook_url="http://n8n:5678/webhook/petcare-won",
            enable_n8n_lead_webhook=1,
            n8n_lead_webhook_url="http://n8n:5678/webhook/petcare-lead",
        )
        with patch.object(IntegrationConfigService, "get_settings_doc", return_value=fake_doc), patch.object(
            IntegrationConfigService, "_has_settings_doctype", return_value=True
        ):
            self.assertEqual(
                IntegrationConfigService.get_woocommerce_webhook_secret(),
                "ui_secret_123456789012345678901234567890",
            )
            self.assertEqual(
                IntegrationConfigService.get_woocommerce_sales_owner(),
                "24521323@gm.uit.edu.vn",
            )
            self.assertEqual(
                IntegrationConfigService.get_n8n_won_webhook_url(),
                "http://n8n:5678/webhook/petcare-won",
            )
            self.assertEqual(
                IntegrationConfigService.get_n8n_lead_webhook_url(),
                "http://n8n:5678/webhook/petcare-lead",
            )

    def test_02_disabled_webhook_toggle_suppresses_url(self):
        fake_doc = SimpleNamespace(
            enable_woocommerce_sync=0,
            enable_n8n_won_webhook=0,
            n8n_won_webhook_url="http://n8n:5678/webhook/petcare-won",
            enable_n8n_lead_webhook=0,
            n8n_lead_webhook_url="http://n8n:5678/webhook/petcare-lead",
        )
        with patch.object(IntegrationConfigService, "get_settings_doc", return_value=fake_doc):
            self.assertFalse(IntegrationConfigService.is_woocommerce_sync_enabled())
            self.assertEqual(IntegrationConfigService.get_n8n_won_webhook_url(), "")
            self.assertEqual(IntegrationConfigService.get_n8n_lead_webhook_url(), "")

    def test_03_generate_secret_has_secure_length(self):
        with patch.object(IntegrationConfigService, "_has_settings_doctype", return_value=False):
            secret = IntegrationConfigService.generate_secret("woocommerce_webhook_secret")
        self.assertGreaterEqual(len(secret), 32)

    def test_04_woocommerce_sku_matches_petcare_service(self):
        with patch.object(frappe.db, "get_value", return_value="SRV-GROOM"):
            rows = WooCommerceOrderSyncService._build_order_item_rows([
                {"product_id": "10", "sku": "SRV-GROOM", "name": "Grooming Toàn Diện", "quantity": 1, "total": 350000}
            ])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["sku"], "SRV-GROOM")
        self.assertEqual(rows[0]["matched_service"], "SRV-GROOM")

    def test_05_lead_webhook_dispatches_to_n8n_when_configured(self):
        lead_doc = SimpleNamespace(
            name="LEAD-2026-00999",
            lead_name="Lê Thị Thảo Nhi",
            phone="0909111222",
            email="nhi@example.com",
            lead_source="Website WordPress",
            sales_team="Team Tư Vấn Online",
            priority="Medium",
            initial_pet_info="Dịch vụ: Grooming Toàn Diện",
        )
        fake_resp = MagicMock()
        fake_resp.status = 200
        fake_resp.__enter__ = lambda s: fake_resp
        fake_resp.__exit__ = lambda s, *a: False

        with patch.object(
            IntegrationConfigService, "get_n8n_lead_webhook_url", return_value="http://n8n:5678/webhook/petcare-lead"
        ), patch("urllib.request.urlopen", return_value=fake_resp) as mock_open:
            res = _dispatch_lead_webhook(lead_doc)

        self.assertTrue(res["dispatched"])
        self.assertEqual(res["payload"]["lead_id"], "LEAD-2026-00999")
        mock_open.assert_called_once()

    def test_06_api_hub_endpoints_work_and_mask_secrets(self):
        with patch.object(frappe, "get_all", return_value=[{"name": "SRV-GROOM", "service_code": "SRV-GROOM", "service_name": "Grooming", "category": "Grooming & Spa", "standard_price": 350000}]), patch.object(
            IntegrationConfigService, "get_woocommerce_webhook_secret", return_value="super_secret_value_32_characters_long!!"
        ), patch.object(IntegrationConfigService, "get_vietqr_webhook_secret", return_value=""), patch.object(
            IntegrationConfigService, "get_n8n_won_webhook_url", return_value="http://n8n:5678/webhook/petcare-won"
        ), patch.object(
            IntegrationConfigService, "get_n8n_lead_webhook_url", return_value=""
        ), patch.object(frappe.db, "count", return_value=3):
            ping = api.ping_integration()
            ov = api.get_integration_overview()
            cat = api.get_api_explorer_catalog()

        self.assertTrue(ping["connected"])
        self.assertEqual(ping["service_count"], 1)
        self.assertTrue(ov["settings"]["has_woocommerce_secret"])
        self.assertNotIn("super_secret_value", json.dumps(ov))
        self.assertGreaterEqual(len(cat["endpoints"]), 5)

    def test_07_wordpress_plugin_v2_and_unified_compose_exist(self):
        repo = os.path.abspath(os.path.join(APP_ROOT, "..", ".."))
        with open(os.path.join(repo, "deliverables", "wordpress", "petcare-lead-capture", "petcare-lead-capture.php"), encoding="utf-8") as f:
            wp_main = f.read()
        with open(os.path.join(repo, "deliverables", "wordpress", "petcare-lead-capture", "includes", "class-petcare-woocommerce-sync.php"), encoding="utf-8") as f:
            wp_woo = f.read()
        with open(os.path.join(repo, "docker-local", "compose.yaml"), encoding="utf-8") as f:
            compose = f.read()

        self.assertIn("petcare_test_connection", wp_main)
        self.assertIn("petcare_sync_services_to_woo", wp_main)
        self.assertIn("petcare_crm_sync_logs", wp_main)
        self.assertIn("woocommerce_after_order_notes", wp_woo)
        self.assertIn("woocommerce_checkout_create_order", wp_woo)
        self.assertIn("_petcare_pet_name", wp_woo)
        self.assertIn("wordpress:", compose)
        self.assertIn("n8n:", compose)
        self.assertIn("wp-setup:", compose)
        self.assertFalse(os.path.exists(os.path.join(repo, "apps", "petcare_crm", "petcare_crm", "www", "wordpress-lead-demo.html")))

    def test_08_telegram_ui_config_and_direct_fallback(self):
        doc = SimpleNamespace(
            telegram_chat_id="-1000000000001",
            telegram_bot_token="fake_bot_token_for_unit_test",
            enable_direct_telegram_fallback=1,
            enable_n8n_won_webhook=1,
            n8n_won_webhook_url="",
        )
        with (
            patch.object(IntegrationConfigService, "get_settings_doc", return_value=doc),
            patch.object(IntegrationConfigService, "send_telegram_direct", return_value={"success": True, "status_code": 200}) as mock_tg,
        ):
            self.assertEqual(IntegrationConfigService.get_telegram_chat_id(), "-1000000000001")
            self.assertTrue(IntegrationConfigService.is_direct_telegram_fallback_enabled())
            from petcare_crm.utils.crm_automation_rules import _dispatch_won_webhook

            opp_doc = SimpleNamespace(
                name="OPP-TG-01",
                opportunity_title="Chốt gói Spa VIP",
                customer="CUST-01",
                expected_amount=1500000,
                sales_person="Administrator",
                sales_team="Team Tư Vấn Online",
            )
            res = _dispatch_won_webhook(opp_doc)
            self.assertTrue(res["dispatched"])
            self.assertEqual(res["via"], "telegram_direct")
            self.assertEqual(res["payload"]["telegram_chat_id"], "-1000000000001")
            mock_tg.assert_called_once()

    def test_09_business_rules_ui_overrides_and_dynamic_tags(self):
        doc = SimpleNamespace(
            care_due_soon_days=8,
            care_at_risk_ratio=1.9,
            grooming_due_soon_days=9,
            grooming_at_risk_ratio=1.75,
            no_show_grace_hours=4,
            lead_hot_score_threshold=80,
            lead_warm_score_threshold=50,
            rfm_champion_min_monetary=5_000_000,
            rfm_at_risk_days=45,
            online_lead_sources="Zalo,TikTok",
            lost_reengage_reason="All Closed Lost",
        )
        with patch.object(IntegrationConfigService, "get_settings_doc", return_value=doc):
            from petcare_crm.utils.config import get_service_thresholds
            from petcare_crm.utils.rfm_and_lead_scoring import score_lead_record

            groom = get_service_thresholds("Grooming")
            self.assertEqual(groom["due_soon_days"], 9)
            self.assertEqual(groom["at_risk_ratio"], 1.75)

            auto = IntegrationConfigService.get_automation_rule_params()
            self.assertEqual(auto["online_lead_sources"], "Zalo,TikTok")
            self.assertEqual(auto["lost_reengage_reason"], "All Closed Lost")

            scored = score_lead_record({"name": "L-1", "lead_source": "Referral", "phone": "0901234567", "status": "Qualified"})
            self.assertIn("Warm", scored["tier"])  # 30+15+20 = 65 -> Warm when hot_min=80

    def test_10_n8n_templates_packaged_inside_app(self):
        repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
        pkg_tpl_dir = os.path.join(repo, "apps", "petcare_crm", "petcare_crm", "n8n_templates")
        for fname in ("n8n_petcare_closed_won.json", "n8n_petcare_wordpress_lead.json"):
            self.assertTrue(os.path.exists(os.path.join(pkg_tpl_dir, fname)), fname)

    def test_11_live_rbac_respects_frappe_has_permission(self):
        from petcare_crm.utils import security

        fake_frappe = types.SimpleNamespace(
            _=lambda v: v,
            session=types.SimpleNamespace(user="custom_lead@example.com"),
            get_roles=lambda u: ["Custom Lead Role"],
            db=types.SimpleNamespace(exists=lambda dt, name: True, get_value=lambda *a, **kw: "System User"),
            has_permission=lambda dt, ptype="read", user=None: (dt == "Service Visit" and ptype == "cancel"),
            throw=lambda msg, *a: (_ for _ in ()).throw(PermissionError(msg)),
            PermissionError=PermissionError,
        )
        with patch.object(security, "frappe", fake_frappe):
            self.assertTrue(security.check_role_permission("Service Visit", "cancel", user="custom_lead@example.com"))
            self.assertFalse(security.check_role_permission("Service Visit", "delete", user="custom_lead@example.com"))

    def test_12_cf7_and_field_mapping_in_wordpress_artifacts(self):
        repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
        with open(os.path.join(repo, "deliverables", "wordpress", "petcare-lead-capture", "petcare-lead-capture.php"), encoding="utf-8") as f:
            wp_main = f.read()
        with open(os.path.join(repo, "docker-local", "wp-bootstrap.sh"), encoding="utf-8") as f:
            wp_boot = f.read()
        self.assertIn("wpcf7_mail_sent", wp_main)
        self.assertIn("petcare_cf7_field_mapping", wp_main)
        self.assertIn("Ánh xạ Dữ liệu", wp_main)
        self.assertIn("contact-form-7", wp_boot)

    def test_13_ui_woo_stage_mapping_and_custom_input_output_rules(self):
        custom_rules = [
            {
                "id": "CR-1",
                "name": "Tag CF7 Lead",
                "enabled": True,
                "input_doctype": "PetCare Lead",
                "cond_field": "lead_source",
                "cond_op": "contains",
                "cond_value": "Contact Form 7",
                "output_action": "tag_and_todo",
                "output_tag": "CF7-Lead",
                "output_message": "Call {lead_name} right now",
            }
        ]
        doc = SimpleNamespace(
            wc_map_processing_stage="Negotiation",
            wc_map_completed_stage="Closed Won",
            wc_map_pending_stage="Qualification",
            tpl_a7_1_lead_todo="Custom A7-1 for {lead_name} ({hours}h)",
            tpl_telegram_won="Custom Won {opportunity}: {amount}",
            custom_business_rules_json=json.dumps(custom_rules),
        )
        with patch.object(IntegrationConfigService, "get_settings_doc", return_value=doc):
            from petcare_crm.utils.woocommerce_service import WooCommerceOrderSyncService
            from petcare_crm.utils import crm_automation_rules as rules

            self.assertEqual(WooCommerceOrderSyncService.map_pipeline_stage("processing")[0], "Negotiation")
            self.assertEqual(WooCommerceOrderSyncService.map_pipeline_stage("pending")[0], "Qualification")
            self.assertEqual(WooCommerceOrderSyncService.map_pipeline_stage("completed")[0], "Closed Won")

            lead = SimpleNamespace(name="LEAD-CF7-1", lead_name="Minh", lead_source="Contact Form 7 (Dat lich)", priority="High")
            with (
                patch.object(rules, "_safe_add_tag", return_value=True) as mock_tag,
                patch.object(rules, "_ensure_rule_todo", return_value=True) as mock_todo,
            ):
                executed = rules.evaluate_custom_business_rules("PetCare Lead", lead)
                self.assertEqual(executed, ["custom_rule:CR-1"])
                mock_tag.assert_called_once_with("PetCare Lead", "LEAD-CF7-1", "CF7-Lead")
                self.assertIn("Call Minh right now", mock_todo.call_args[0][4])


if __name__ == "__main__":
    unittest.main()
