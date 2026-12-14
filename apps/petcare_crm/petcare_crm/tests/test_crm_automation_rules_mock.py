"""
Suite 18: Kiểm thử Event-driven & Time-based CRM Automation Rules (tương đương A7 / B9).
Kiểm tra cả trường hợp THỎA điều kiện (Rule chạy) và KHÔNG THỎA điều kiện (Rule không chạy).
"""

import os
import sys
import unittest
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

APP_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)

if "frappe" in sys.modules:
    mock_frappe = sys.modules["frappe"]
else:
    mock_frappe = MagicMock()
    sys.modules["frappe"] = mock_frappe

mock_frappe._ = lambda x: x
mock_frappe.flags = SimpleNamespace(in_import=False, in_migrate=False)
mock_frappe.conf = {}

from petcare_crm import hooks
from petcare_crm.utils import crm_automation_rules as rules


class TestCrmAutomationRules(unittest.TestCase):
    def setUp(self):
        mock_frappe.flags = SimpleNamespace(in_import=False, in_migrate=False)
        mock_frappe.conf = {}
        mock_frappe.db = MagicMock()
        mock_frappe.db.exists.return_value = False
        mock_frappe.db.get_value.return_value = 1

    def test_hooks_registers_doc_events(self):
        self.assertIn("PetCare Lead", hooks.doc_events)
        self.assertIn("PetCare Opportunity", hooks.doc_events)
        self.assertIn("Communication", hooks.doc_events)

    def test_rule_a7_1_lead_after_insert_assigns_team_and_todo(self):
        lead = SimpleNamespace(
            name="LEAD-001",
            lead_name="Chị Lan",
            lead_source="Website WordPress",
            lead_owner="sales1@example.com",
            sales_team=None,
            priority="High",
        )
        with patch.object(rules, "_resolve_team_by_source", return_value="Team Online"), \
             patch.object(rules, "_ensure_rule_todo", return_value=True) as mock_todo:
            res = rules.on_lead_after_insert(lead)
            self.assertEqual(lead.sales_team, "Team Online")
            self.assertIn("created_24h_todo", res["actions"])
            mock_todo.assert_called_once()

    def test_rule_a7_1_defers_to_matching_ui_assignment_rule(self):
        lead = SimpleNamespace(name="LEAD-010", lead_name="Hồ Mỹ Duyên - 24520198",
                               lead_source="Walk-in", lead_owner="sv@example.com",
                               sales_team="Team Quầy", priority="Medium")
        mock_frappe.get_all = MagicMock(return_value=[
            {"name": "Nhắc gọi lead mới - 24520198", "assign_condition": '"24520198" in (lead_name or "")'}])
        mock_frappe.safe_eval = lambda code, g, l: eval(code, {}, dict(l))
        with patch.object(rules, "_ensure_rule_todo", return_value=True) as mock_todo:
            res = rules.on_lead_after_insert(lead)
        mock_todo.assert_not_called()
        self.assertIn("deferred_to_assignment_rule:Nhắc gọi lead mới - 24520198", res["actions"])

    def test_rule_a7_1_still_runs_when_ui_rule_does_not_match(self):
        lead = SimpleNamespace(name="LEAD-011", lead_name="Chị Lan", lead_source="Walk-in",
                               lead_owner="sv@example.com", sales_team="Team Quầy", priority="Medium")
        mock_frappe.get_all = MagicMock(return_value=[
            {"name": "Nhắc gọi lead mới - 24520198", "assign_condition": '"24520198" in (lead_name or "")'}])
        mock_frappe.safe_eval = lambda code, g, l: eval(code, {}, dict(l))
        with patch.object(rules, "_ensure_rule_todo", return_value=True) as mock_todo:
            res = rules.on_lead_after_insert(lead)
        mock_todo.assert_called_once()
        self.assertIn("created_24h_todo", res["actions"])

    def test_rule_a7_1_skipped_during_import(self):
        mock_frappe.flags.in_import = True
        lead = SimpleNamespace(name="LEAD-002", sales_team=None)
        res = rules.on_lead_after_insert(lead)
        self.assertTrue(res.get("skipped"))

    def test_rule_a7_2_proposal_stage_positive_and_negative(self):
        opp_new_proposal = SimpleNamespace(
            name="OPP-001",
            opportunity_title="Gói Vàng",
            stage="Proposal",
            sales_person="sales1@example.com",
            expected_amount=2_000_000,
            get_doc_before_save=lambda: SimpleNamespace(stage="Prospecting"),
        )
        with patch.object(rules, "_ensure_rule_todo", return_value=True) as mock_todo:
            res = rules.on_opportunity_change(opp_new_proposal)
            self.assertIn("proposal_followup_todo", res["actions"])
            mock_todo.assert_called_once()

        opp_unchanged = SimpleNamespace(
            name="OPP-001",
            opportunity_title="Gói Vàng",
            stage="Proposal",
            sales_person="sales1@example.com",
            expected_amount=2_000_000,
            get_doc_before_save=lambda: SimpleNamespace(stage="Proposal"),
        )
        with patch.object(rules, "_ensure_rule_todo", return_value=True) as mock_todo:
            res = rules.on_opportunity_change(opp_unchanged)
            self.assertNotIn("proposal_followup_todo", res["actions"])
            mock_todo.assert_not_called()

    def test_rule_a7_3_closed_won_prepares_webhook_and_closes_todos(self):
        mock_frappe.get_all.return_value = ["TODO-1"]
        opp_won = SimpleNamespace(
            name="OPP-002",
            opportunity_title="Gói Kim Cương",
            customer="CUST-1",
            stage="Closed Won",
            sales_person="sales1@example.com",
            sales_team="Team A",
            expected_amount=4_000_000,
            get_doc_before_save=lambda: SimpleNamespace(stage="Negotiation"),
        )
        with patch.object(rules, "_ensure_rule_todo", return_value=True):
            res = rules.on_opportunity_change(opp_won)
            self.assertIn("closed_todos:1", res["actions"])
            self.assertIn("won_cskh_todo", res["actions"])
            self.assertIn("won_webhook_prepared", res["actions"])

    def test_rule_a7_4_lost_price_vs_competitor(self):
        opp_price = SimpleNamespace(
            name="OPP-003",
            opportunity_title="Gói Bạc",
            stage="Closed Lost",
            lost_reason="Price Too High",
            sales_person="sales1@example.com",
            expected_amount=1_500_000,
            get_doc_before_save=lambda: SimpleNamespace(stage="Proposal"),
        )
        with patch.object(rules, "_safe_add_tag", return_value=True), \
             patch.object(rules, "_ensure_rule_todo", return_value=True):
            res = rules.on_opportunity_change(opp_price)
            self.assertIn("tagged_reengage_30d", res["actions"])
            self.assertIn("lost_price_reengage_todo", res["actions"])

        opp_comp = SimpleNamespace(
            name="OPP-004",
            opportunity_title="Gói Bạc",
            stage="Closed Lost",
            lost_reason="Competitor",
            sales_person="sales1@example.com",
            expected_amount=1_500_000,
            get_doc_before_save=lambda: SimpleNamespace(stage="Proposal"),
        )
        with patch.object(rules, "_safe_add_tag", return_value=True), \
             patch.object(rules, "_ensure_rule_todo", return_value=True):
            res = rules.on_opportunity_change(opp_comp)
            self.assertNotIn("lost_price_reengage_todo", res["actions"])

    def test_rule_a7_5_high_value_vip_threshold(self):
        mock_frappe.db.get_value.return_value = "leader@example.com"
        opp_vip = SimpleNamespace(
            name="OPP-005",
            opportunity_title="Gói VIP Năm",
            stage="Prospecting",
            sales_person="sales1@example.com",
            sales_team="Team A",
            expected_amount=6_000_000,
            get_doc_before_save=lambda: None,
        )
        with patch.object(rules, "_safe_add_tag", return_value=True), \
             patch.object(rules, "_ensure_rule_todo", return_value=True):
            res = rules.on_opportunity_change(opp_vip)
            self.assertIn("tagged_vip", res["actions"])
            self.assertIn("notified_leader:leader@example.com", res["actions"])

        opp_small = SimpleNamespace(
            name="OPP-006",
            opportunity_title="Gói Nhỏ",
            stage="Prospecting",
            sales_person="sales1@example.com",
            sales_team="Team A",
            expected_amount=1_000_000,
            get_doc_before_save=lambda: None,
        )
        with patch.object(rules, "_safe_add_tag", return_value=True), \
             patch.object(rules, "_ensure_rule_todo", return_value=True):
            res = rules.on_opportunity_change(opp_small)
            self.assertNotIn("tagged_vip", res["actions"])

    def test_rule_a7_6_incoming_communication(self):
        mock_frappe.db.get_value.return_value = "New"
        comm_in = SimpleNamespace(
            sent_or_received="Received",
            reference_doctype="PetCare Lead",
            reference_name="LEAD-009",
        )
        with patch.object(rules, "_safe_add_tag", return_value=True):
            res = rules.on_incoming_communication(comm_in)
            self.assertIn("tagged_customer_replied", res["actions"])
            self.assertIn("lead_marked_contacted", res["actions"])

        comm_out = SimpleNamespace(
            sent_or_received="Sent",
            reference_doctype="PetCare Lead",
            reference_name="LEAD-009",
        )
        res_out = rules.on_incoming_communication(comm_out)
        self.assertTrue(res_out.get("skipped"))

    def test_rule_a7_7_stale_and_overdue_opportunities(self):
        today = date(2026, 12, 9)
        mock_frappe.get_all.return_value = [
            {
                "name": "OPP-STALE",
                "opportunity_title": "Cơ hội nguội",
                "sales_person": "sales1@example.com",
                "modified": str(today - timedelta(days=20)),
                "expected_closing": str(today - timedelta(days=2)),
            },
            {
                "name": "OPP-FRESH",
                "opportunity_title": "Cơ hội mới",
                "sales_person": "sales1@example.com",
                "modified": str(today),
                "expected_closing": str(today + timedelta(days=10)),
            },
        ]
        with patch.object(rules, "_safe_add_tag", return_value=True), \
             patch.object(rules, "_ensure_rule_todo", return_value=True):
            summary = rules.process_stale_and_overdue_opportunities(today)
            self.assertEqual(summary["stale_tagged"], 1)
            self.assertEqual(summary["overdue_todos"], 1)
            self.assertEqual(summary["tasks_created"], 2)

    def test_n8n_workflow_file_valid_json(self):
        import json
        wf_path = os.path.join(APP_ROOT, "..", "..", "deliverables", "a4-9", "n8n_won_telegram_workflow.json")
        self.assertTrue(os.path.exists(wf_path))
        with open(wf_path, encoding="utf-8") as f:
            wf = json.load(f)
        self.assertEqual(len(wf["nodes"]), 3)

    def test_won_thank_you_template_renders_cleanly(self):
        from petcare_crm.utils.omnichannel_service import ZaloZNSAdapter
        rendered = ZaloZNSAdapter.render_preview(
            "OPPORTUNITY_WON_THANKS",
            {"customer_name": "Chị Lan", "opportunity_title": "Gói Kim Cương", "amount": "4,000,000"},
        )
        self.assertIn("Chị Lan", rendered)
        self.assertNotIn("{customer_name}", rendered)


if __name__ == "__main__":
    unittest.main()
