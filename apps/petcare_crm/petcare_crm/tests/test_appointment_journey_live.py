"""Live Frappe/MariaDB test; run with bench, not the standalone mock runner."""
import frappe
from uuid import uuid4
from frappe.tests.utils import FrappeTestCase

from petcare_crm.api import create_appointment, check_in_appointment, check_in_walk_in, complete_appointment_service


class TestAppointmentJourney(FrappeTestCase):
    def test_check_in_redeems_once_and_reuses_visit(self):
        frappe.set_user("Administrator")
        customer = frappe.get_doc({"doctype": "Contact", "first_name": "Journey Test"}).insert(ignore_permissions=True)
        pet = frappe.get_doc({"doctype": "Pet", "pet_name": "Journey Pet", "customer": customer.name, "species": "Dog"}).insert(ignore_permissions=True)
        plan = frappe.get_doc({"doctype": "Membership Plan", "plan_name": "Journey Test Plan", "price": 100, "duration_months": 12}).insert(ignore_permissions=True)
        service = frappe.get_doc({"doctype": "PetCare Service", "service_code": "JOURNEY-TEST-SERVICE", "service_name": "Grooming Journey Test", "category": "Grooming & Spa", "standard_price": 100, "default_cycle_days": 30, "target_species": "All", "estimated_duration_minutes": 60, "is_active": 1}).insert(ignore_permissions=True)
        membership = frappe.get_doc({"doctype": "Customer Membership", "customer": customer.name, "pet": pet.name, "membership_plan": plan.name, "start_date": "2020-01-01", "end_date": "2099-01-01", "status": "Active", "benefits": [{"benefit_type": "Grooming", "total_quantity": 2, "used_quantity": 0, "discount_type": "FREE"}]}).insert(ignore_permissions=True)
        appointment = create_appointment(customer=customer.name, pet=pet.name, service_type="Grooming", service=service.name, appointment_date="2026-11-30", appointment_time="10:00")
        check_in = check_in_appointment(appointment["appointment_id"])
        result = complete_appointment_service(appointment["appointment_id"])
        replay = complete_appointment_service(appointment["appointment_id"])
        visit = frappe.get_doc("Service Visit", check_in["service_visit"])
        membership.reload()
        self.assertEqual(result["service_visit"], visit.name)
        self.assertEqual(visit.status, "Completed")
        self.assertEqual(float(visit.final_price), 0)
        self.assertEqual(membership.benefits[0].used_quantity, 1)
        self.assertTrue(replay["already_completed"])

    def test_walk_in_request_replay_keeps_one_visit(self):
        frappe.set_user("Administrator")
        customer = frappe.get_doc({"doctype": "Contact", "first_name": "Journey Walk-in " + uuid4().hex}).insert(ignore_permissions=True)
        pet = frappe.get_doc({"doctype": "Pet", "pet_name": "Journey Walk-in Pet", "customer": customer.name, "species": "Dog"}).insert(ignore_permissions=True)
        service = frappe.get_doc({"doctype": "PetCare Service", "service_code": "JW-" + uuid4().hex[:12], "service_name": "Grooming Journey Walk-in", "category": "Grooming & Spa", "standard_price": 100, "default_cycle_days": 30, "target_species": "All", "estimated_duration_minutes": 60, "is_active": 1}).insert(ignore_permissions=True)
        key = str(uuid4())
        first = check_in_walk_in(customer.name, pet.name, service.name, key)
        replay = check_in_walk_in(customer.name, pet.name, service.name, key)
        self.assertEqual(first["appointment_id"], replay["appointment_id"])
        self.assertEqual(first["service_visit"], replay["service_visit"])
        self.assertTrue(replay["already_created"])
        with self.assertRaises(Exception):
            check_in_walk_in(customer.name, pet.name, service.name, "invalid-request-key")

    def test_selects_best_eligible_card_for_the_pet(self):
        frappe.set_user("Administrator")
        customer = frappe.get_doc({"doctype": "Contact", "first_name": "Journey Cards " + uuid4().hex}).insert(ignore_permissions=True)
        pet = frappe.get_doc({"doctype": "Pet", "pet_name": "Pet A", "customer": customer.name, "species": "Dog"}).insert(ignore_permissions=True)
        other_pet = frappe.get_doc({"doctype": "Pet", "pet_name": "Pet B", "customer": customer.name, "species": "Dog"}).insert(ignore_permissions=True)
        plan = frappe.get_doc({"doctype": "Membership Plan", "plan_name": "Plan " + uuid4().hex, "price": 100, "duration_months": 12}).insert(ignore_permissions=True)
        service = frappe.get_doc({"doctype": "PetCare Service", "service_code": "JC-" + uuid4().hex[:12], "service_name": "Grooming Card Test", "category": "Grooming & Spa", "standard_price": 200000, "default_cycle_days": 30, "target_species": "All", "estimated_duration_minutes": 60, "is_active": 1}).insert(ignore_permissions=True)
        def card(target_pet, discount_type, value):
            return frappe.get_doc({"doctype": "Customer Membership", "customer": customer.name, "pet": target_pet, "membership_plan": plan.name, "start_date": "2020-01-01", "end_date": "2099-01-01", "status": "Active", "benefits": [{"benefit_type": "Grooming", "total_quantity": 1, "used_quantity": 0, "discount_type": discount_type, "discount_value": value}]}).insert(ignore_permissions=True)
        low, best, wrong_pet = card(pet.name, "PERCENTAGE", 20), card(pet.name, "FIXED", 100000), card(other_pet.name, "FREE", 0)
        appointment = check_in_walk_in(customer.name, pet.name, service.name, str(uuid4()))
        receipt = complete_appointment_service(appointment["appointment_id"])["receipt"]
        for membership in (low, best, wrong_pet):
            membership.reload()
        self.assertEqual(receipt["membership_used"], best.name)
        self.assertEqual(float(receipt["discount_amount"]), 100000)
        self.assertEqual([x.benefits[0].used_quantity for x in (low, best, wrong_pet)], [0, 1, 0])
