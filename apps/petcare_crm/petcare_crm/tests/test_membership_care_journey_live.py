"""Regression checks for the opportunity/membership and manual/scheduled care bridge.

Run in an initialized Frappe site with unittest. All business records are rolled
back after each check; welcome email and the external CRM sync are mocked.
"""
import unittest
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

import frappe

from petcare_crm import api, tasks
from petcare_crm.utils.workflow_automation import CareEngineAutomation


class TestMembershipCareJourney(unittest.TestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.addCleanup(frappe.set_user, "Administrator")
        self.addCleanup(frappe.db.rollback)
        self.today = frappe.utils.getdate(frappe.utils.nowdate())
        self.key = uuid4().hex[:12]
        self.enterContext(patch.object(api, "_check_rate_limit"))
        self.enterContext(patch.object(api, "sync_transaction_to_crm_deal"))
        self.enterContext(patch("petcare_crm.utils.email_service.send_membership_welcome_email"))
        self.customer = frappe.get_doc({
            "doctype": "Contact", "first_name": "Care Journey " + self.key,
        }).insert(ignore_permissions=True)
        self.pet = frappe.get_doc({
            "doctype": "Pet", "pet_name": "Journey " + self.key,
            "customer": self.customer.name, "species": "Dog",
        }).insert(ignore_permissions=True)
        self.plan = frappe.get_doc({
            "doctype": "Membership Plan", "plan_name": "Journey " + self.key,
            "duration_months": 6, "price": 500000,
            "benefits": [{"benefit_type": "Grooming", "total_quantity": 4,
                          "discount_type": "FREE", "discount_value": 100}],
        }).insert(ignore_permissions=True)

    def opportunity(self, stage="Closed Won", pet=True):
        return frappe.get_doc({
            "doctype": "PetCare Opportunity", "opportunity_title": "Journey " + self.key,
            "customer": self.customer.name, "pet": self.pet.name if pet else None,
            "stage": stage, "expected_amount": 500000,
            "lost_reason": "Price Too High" if stage == "Closed Lost" else None,
        }).insert(ignore_permissions=True)

    def scope_scan_to_customer(self):
        original_get_list = frappe.db.get_list

        def scoped(doctype, *args, **kwargs):
            if doctype == "Pet":
                kwargs["filters"] = {"customer": self.customer.name}
            return original_get_list(doctype, *args, **kwargs)

        return patch.object(frappe.db, "get_list", side_effect=scoped)

    def test_won_copies_benefits_and_links_timeline_without_duplicate_card(self):
        opportunity = self.opportunity()
        result = api.register_opportunity_membership(opportunity.name, self.plan.name)
        membership = frappe.get_doc("Customer Membership", result["membership_name"])
        self.assertEqual((membership.customer, membership.pet), (self.customer.name, self.pet.name))
        self.assertEqual(membership.end_date, frappe.utils.add_months(self.today, 6))
        self.assertEqual(len(membership.benefits), 1)
        benefit = membership.benefits[0]
        self.assertEqual((benefit.benefit_type, benefit.total_quantity, benefit.used_quantity,
                          benefit.remaining_quantity), ("Grooming", 4, 0, 4))
        for doctype, name, target in [
            ("PetCare Opportunity", opportunity.name, membership.name),
            ("Customer Membership", membership.name, opportunity.name),
        ]:
            comments = frappe.get_all("Comment", filters={
                "reference_doctype": doctype, "reference_name": name, "comment_type": "Comment",
            }, pluck="content")
            self.assertTrue(any(target in content for content in comments))
        with self.assertRaises(frappe.ValidationError):
            api.register_opportunity_membership(opportunity.name, self.plan.name)
        self.assertEqual(frappe.db.count("Customer Membership", {"customer": self.customer.name}), 1)

    def test_lost_and_missing_pet_do_not_create_membership(self):
        for opportunity in [self.opportunity("Closed Lost"), self.opportunity(pet=False)]:
            with self.assertRaises(frappe.ValidationError):
                api.register_opportunity_membership(opportunity.name, self.plan.name)
        self.assertEqual(frappe.db.count("Customer Membership", {"customer": self.customer.name}), 0)

    def test_changed_pet_owner_is_rejected_by_shared_registration(self):
        opportunity = self.opportunity()
        other = frappe.get_doc({"doctype": "Contact", "first_name": "Other " + self.key}).insert()
        frappe.db.set_value("Pet", self.pet.name, "customer", other.name)
        with self.assertRaises(frappe.ValidationError):
            api.register_opportunity_membership(opportunity.name, self.plan.name)
        self.assertEqual(frappe.db.count("Customer Membership", {"customer": self.customer.name}), 0)

    def test_unprivileged_user_cannot_scan_or_register(self):
        opportunity = self.opportunity()
        user = frappe.get_doc({
            "doctype": "User", "email": self.key + "@example.invalid", "first_name": "Journey",
            "send_welcome_email": 0, "user_type": "System User",
            "roles": [{"role": "PetCare Front Desk"}],
        }).insert(ignore_permissions=True)
        frappe.set_user(user.name)
        with self.assertRaises(frappe.PermissionError):
            api.run_care_intelligence_scan()
        frappe.set_user("Guest")
        with self.assertRaises(frappe.PermissionError):
            api.register_opportunity_membership(opportunity.name, self.plan.name)

    def test_manual_and_scheduler_share_recommendations_and_tasks(self):
        for offset in [82, 54, 26]:
            frappe.get_doc({
                "doctype": "Service Visit", "pet": self.pet.name, "customer": self.customer.name,
                "service_type": "Grooming", "visit_date": self.today - timedelta(days=offset),
                "original_price": 100000, "final_price": 100000, "status": "Completed",
            }).insert(ignore_permissions=True)
        with self.scope_scan_to_customer():
            first = api.run_care_intelligence_scan(str(self.today))
            second = api.run_care_intelligence_scan(str(self.today))
            scheduled_created = tasks.check_due_and_at_risk_pets(self.today)
        self.assertTrue(first["success"], first)
        self.assertEqual((first["created"], first["tasks_created"]), (1, 1))
        self.assertEqual((second["created"], second["updated"], second["tasks_created"]), (0, 1, 0))
        self.assertEqual(scheduled_created, 0)
        recs = frappe.get_all("Care Recommendation", filters={"pet": self.pet.name}, pluck="name")
        self.assertEqual(len(recs), 1)
        self.assertEqual(frappe.db.count("ToDo", {
            "reference_type": "Care Recommendation", "reference_name": recs[0], "status": "Open",
        }), 1)

    def test_scan_includes_more_than_twenty_pets(self):
        for index in range(20):
            frappe.get_doc({
                "doctype": "Pet", "pet_name": f"{self.key}-{index}",
                "customer": self.customer.name, "species": "Dog",
            }).insert(ignore_permissions=True)
        with self.scope_scan_to_customer():
            result = api.run_care_intelligence_scan()
        self.assertEqual(result["pets_scanned"], 21)
        self.assertEqual(result["created"], 0)

    def test_partial_failure_is_reported_as_failure(self):
        with patch.object(CareEngineAutomation, "run_care_scan", return_value={
            "pets_scanned": 1, "recs_created": 1, "recs_updated": 0,
            "tasks_created": 0, "errors": ["Test failure"],
        }):
            result = api.run_care_intelligence_scan()
        self.assertFalse(result["success"])
        self.assertEqual(result["created"], 1)
        self.assertIn("1", result["message"])

    def test_daily_manual_trigger_passes_the_requested_date(self):
        expected = self.today - timedelta(days=3)
        with patch.object(tasks.AutomationCoordinator, "run_all_automations", return_value={
            "status": "success", "total_tasks_created": 0,
            "total_tasks_existing": 0, "errors": [],
        }) as coordinator:
            api.run_daily_automation(str(expected))
        coordinator.assert_called_once_with(current_date=expected)
