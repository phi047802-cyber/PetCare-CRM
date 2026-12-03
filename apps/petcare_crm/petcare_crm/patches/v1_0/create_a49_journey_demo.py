"""Opt-in, additive synthetic demo for A4.9. Never deletes existing data."""
import frappe
from frappe.utils import add_days, nowdate


def execute():
    marker = "DEMO A49 - Linh"
    existing = frappe.db.get_value("Contact", {"first_name": marker}, "name")
    if existing:
        return {"status": "exists", "customer": existing, "message": "Không thay đổi dữ liệu mẫu đã có."}

    try:
        contact = frappe.get_doc({"doctype": "Contact", "first_name": marker}).insert(ignore_permissions=True)
        pet = frappe.get_doc({"doctype": "Pet", "pet_name": "DEMO A49 - Milo", "customer": contact.name, "species": "Dog"}).insert(ignore_permissions=True)
        service = frappe.get_doc({"doctype": "PetCare Service", "service_code": "DEMO-A49-GROOM", "service_name": "Grooming DEMO A49", "category": "Grooming & Spa", "standard_price": 200000, "default_cycle_days": 30, "target_species": "All", "estimated_duration_minutes": 60, "is_active": 1}).insert(ignore_permissions=True)
        plan = frappe.get_doc({"doctype": "Membership Plan", "plan_name": "DEMO A49 - Grooming", "price": 400000, "duration_months": 12, "benefits": [{"benefit_type": "Grooming", "total_quantity": 2, "discount_type": "FREE"}]}).insert(ignore_permissions=True)
        membership = frappe.get_doc({"doctype": "Customer Membership", "customer": contact.name, "pet": pet.name, "membership_plan": plan.name, "start_date": nowdate(), "end_date": add_days(nowdate(), 365), "status": "Active", "benefits": [{"benefit_type": "Grooming", "total_quantity": 2, "used_quantity": 0, "discount_type": "FREE"}]}).insert(ignore_permissions=True)
        visit = frappe.get_doc({"doctype": "Service Visit", "customer": contact.name, "pet": pet.name, "service": service.name, "service_type": service.service_name, "visit_date": add_days(nowdate(), -30), "original_price": 200000, "final_price": 200000, "payment_status": "Unpaid", "status": "Completed", "branch": "CN-TRUNGTAM", "notes": "Du lieu gia lap A4.9; chua ghi nhan thanh toan."}).insert(ignore_permissions=True)
        rec = frappe.get_doc({"doctype": "Care Recommendation", "customer": contact.name, "pet": pet.name, "service_type": "Grooming", "recommendation_type": "DUE_SOON", "recommendation_date": nowdate(), "priority": "Medium", "status": "NEW", "reason": "Du lieu gia lap: da den ky Grooming tiep theo.", "suggested_action": "Lien he khach de hen lich."}).insert(ignore_permissions=True)
        lead = frappe.get_doc({"doctype": "PetCare Lead", "lead_name": marker, "phone": "0900000049", "lead_source": "Walk-in", "status": "Converted", "priority": "Medium", "converted_contact": contact.name, "converted_pet": pet.name, "converted_date": nowdate()}).insert(ignore_permissions=True)
        opportunity = frappe.get_doc({"doctype": "PetCare Opportunity", "opportunity_title": "DEMO A49 - goi Grooming", "customer": contact.name, "pet": pet.name, "stage": "Closed Won", "expected_amount": 400000, "probability": 100, "source_lead": lead.name}).insert(ignore_permissions=True)
        lead.converted_opportunity = opportunity.name
        lead.save(ignore_permissions=True)
        frappe.db.commit()
        return {"status": "created", "customer": contact.name, "pet": pet.name, "membership": membership.name, "visit": visit.name, "recommendation": rec.name, "lead": lead.name, "opportunity": opportunity.name}
    except Exception:
        frappe.db.rollback()
        raise
