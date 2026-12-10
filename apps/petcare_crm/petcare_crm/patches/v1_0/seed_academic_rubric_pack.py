# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt
"""
Gói nạp dữ liệu chuẩn học vụ bổ sung (idempotent) đáp ứng đủ mốc số lượng & quy tắc A1, A2, A4, A9
trong De_Bai_Nhom.pdf mà không làm thay đổi bộ seed_demo_data.py gốc.

Chạy thủ công:
  bench --site <site> execute petcare_crm.patches.v1_0.seed_academic_rubric_pack.execute
"""

from datetime import date, timedelta
from typing import Dict, List

import frappe


RUBRIC_DEPARTMENTS = ["Marketing PetCare", "Kinh doanh & Tư vấn", "Chăm sóc khách hàng"]

RUBRIC_SALES_TEAMS = [
    {"team_name": "Team Tại Quầy & Spa", "target_amount": 35_000_000, "description": "Đội ngũ tiếp nhận quầy và tư vấn gói tại chi nhánh"},
    {"team_name": "Team Tư Vấn Online", "target_amount": 25_000_000, "description": "Đội ngũ xử lý Lead từ Website WordPress, Facebook Ads, Zalo"},
]

RUBRIC_TAGS = ["VIP", "Re-engage 30d", "Nguội", "Khách đã phản hồi", "Khách mới Website"]

EXTRA_SERVICES = [
    ("SVC-HYGIENE-01", "Vệ sinh tai & cắt móng cơ bản", "Grooming & Spa", 120_000, 14, "All", 25),
    ("SVC-TEETH-01", "Vệ sinh răng miệng thảo dược", "Grooming & Spa", 180_000, 30, "All", 30),
    ("SVC-SHEDDING-01", "Ủ dưỡng giảm rụng lông chuyên sâu", "Grooming & Spa", 320_000, 21, "Dog", 45),
    ("SVC-CAT-GROOM-01", "Cạo tạo kiểu lông mèo an toàn", "Grooming & Spa", 420_000, 45, "Cat", 60),
    ("SVC-CHECKUP-01", "Khám sức khỏe tổng quát định kỳ", "Healthcare & Clinic", 250_000, 90, "All", 30),
    ("SVC-VACCINE-01", "Tư vấn & nhắc tiêm phòng 5-7 bệnh", "Healthcare & Clinic", 380_000, 180, "All", 30),
    ("SVC-DEWORM-01", "Tẩy ký sinh trùng nội ngoại", "Healthcare & Clinic", 160_000, 90, "All", 20),
    ("SVC-HOTEL-STD", "Lưu trú tiêu chuẩn (1 ngày đêm)", "Hotel & Boarding", 220_000, 30, "All", 1440),
    ("SVC-HOTEL-VIP", "Lưu trú phòng riêng có camera", "Hotel & Boarding", 390_000, 30, "All", 1440),
    ("SVC-TRAIN-01", "Huấn luyện kỹ năng cơ bản cho cún", "Training", 550_000, 30, "Dog", 90),
]

TARGET_MIN_CONTACTS = 30
TARGET_MIN_LEADS = 30
TARGET_MIN_OPPS = 25
TARGET_MIN_WON_OPPS = 10
TARGET_MIN_LOST_OPPS = 5


def _ensure_departments_and_tags():
    if frappe.db.exists("DocType", "Department"):
        for dept in RUBRIC_DEPARTMENTS:
            if not frappe.db.exists("Department", {"department_name": dept}):
                try:
                    frappe.get_doc({"doctype": "Department", "department_name": dept}).insert(ignore_permissions=True)
                except Exception:
                    pass

    if frappe.db.exists("DocType", "Tag"):
        for tag in RUBRIC_TAGS:
            if not frappe.db.exists("Tag", tag):
                try:
                    frappe.get_doc({"doctype": "Tag", "__newname": tag, "name": tag}).insert(ignore_permissions=True)
                except Exception:
                    pass


def _ensure_sales_teams() -> List[str]:
    team_names: List[str] = []
    for t in RUBRIC_SALES_TEAMS:
        if frappe.db.exists("PetCare Sales Team", t["team_name"]):
            doc = frappe.get_doc("PetCare Sales Team", t["team_name"])
            if float(doc.target_amount or 0) <= 0:
                doc.target_amount = t["target_amount"]
                doc.save(ignore_permissions=True)
            team_names.append(doc.name)
        else:
            doc = frappe.get_doc({
                "doctype": "PetCare Sales Team",
                "team_name": t["team_name"],
                "team_leader": "Administrator",
                "target_amount": t["target_amount"],
                "is_active": 1,
                "description": t["description"],
                "members": [{"user": "Administrator", "role_in_team": "Trưởng nhóm"}],
            })
            doc.insert(ignore_permissions=True)
            team_names.append(doc.name)
    return team_names


def _ensure_services():
    for code, name, cat, price, cycle, species, dur in EXTRA_SERVICES:
        if not frappe.db.exists("PetCare Service", {"service_code": code}) and not frappe.db.exists("PetCare Service", {"service_name": name}):
            frappe.get_doc({
                "doctype": "PetCare Service",
                "service_code": code,
                "service_name": name,
                "category": cat,
                "standard_price": price,
                "is_active": 1,
                "default_cycle_days": cycle,
                "target_species": species,
                "estimated_duration_minutes": dur,
            }).insert(ignore_permissions=True)


def _ensure_contacts_to_quota() -> List[str]:
    existing = frappe.get_all("Contact", fields=["name"], limit_page_length=0)
    names = [c["name"] for c in existing]
    idx = 1
    while len(names) < TARGET_MIN_CONTACTS:
        email = f"khach.mau.{idx:02d}@petcare.example.com"
        phone_num = f"0988{idx:06d}"
        exists = frappe.db.exists("Contact", {"email_id": email}) or (
            frappe.db.exists("DocType", "Contact Email")
            and frappe.db.exists("Contact Email", {"email_id": email})
        )
        if not exists:
            c = frappe.get_doc({
                "doctype": "Contact",
                "first_name": f"Khách Mẫu {idx:02d}",
                "last_name": "PetCare",
                "email_ids": [{"email_id": email, "is_primary": 1}],
                "phone_nos": [{"phone": phone_num, "is_primary_phone": 1, "is_primary_mobile_no": 1}],
            })
            c.insert(ignore_permissions=True)
            names.append(c.name)
        idx += 1
    return names


def _ensure_leads_and_opps_to_quota(contacts: List[str], teams: List[str]):
    today = date.today()
    prev_flags = getattr(frappe.flags, "in_import", False)
    frappe.flags.in_import = True
    try:
        leads_cnt = frappe.db.count("PetCare Lead")
        sources = ["Website WordPress", "Facebook Ads", "Zalo", "Hotline", "Walk-in"]
        idx = 1
        while leads_cnt < TARGET_MIN_LEADS:
            phone = f"0977{idx:06d}"
            if not frappe.db.exists("PetCare Lead", {"phone": phone}):
                status = "Converted" if idx <= 6 else ("Contacted" if idx <= 15 else "New")
                frappe.get_doc({
                    "doctype": "PetCare Lead",
                    "lead_name": f"Khách Tiềm Năng {idx:02d}",
                    "phone": phone,
                    "email": f"lead.{idx:02d}@petcare.example.com",
                    "lead_source": sources[idx % len(sources)],
                    "status": status,
                    "sales_team": teams[idx % len(teams)],
                    "lead_owner": "Administrator",
                    "priority": "High" if idx % 3 == 0 else "Medium",
                    "initial_pet_info": "Poodle / Mèo Anh lông ngắn cần tư vấn gói chăm sóc",
                }).insert(ignore_permissions=True)
                leads_cnt += 1
            idx += 1

        won_cnt = frappe.db.count("PetCare Opportunity", {"stage": "Closed Won"})
        lost_cnt = frappe.db.count("PetCare Opportunity", {"stage": "Closed Lost"})
        total_opps = frappe.db.count("PetCare Opportunity")

        # Tạo đủ >= 10 Won (kèm Service Visit) và >= 5 Lost (có lost_reason) trải trên >= 3 tháng
        month_offsets = [0, 32, 65, 95]
        lost_reasons = ["Price Too High", "Competitor", "No Longer Has Pet", "Relocated", "Other"]

        o_idx = 1
        while won_cnt < TARGET_MIN_WON_OPPS:
            cust = contacts[(o_idx - 1) % len(contacts)]
            title = f"[Rubric A4] Chốt Gói Chăm Sóc #{o_idx:02d}"
            if not frappe.db.exists("PetCare Opportunity", {"opportunity_title": title}):
                closing = today - timedelta(days=month_offsets[o_idx % len(month_offsets)])
                opp = frappe.get_doc({
                    "doctype": "PetCare Opportunity",
                    "opportunity_title": title,
                    "customer": cust,
                    "stage": "Closed Won",
                    "expected_amount": 1_800_000 + (o_idx * 250_000),
                    "probability": 100,
                    "sales_person": "Administrator",
                    "sales_team": teams[o_idx % len(teams)],
                    "expected_closing": str(closing),
                })
                opp.insert(ignore_permissions=True)
                won_cnt += 1
                total_opps += 1
                if not frappe.db.exists("Service Visit", {"customer": cust, "status": "Completed"}):
                    pet_id = frappe.db.get_value("Pet", {"customer": cust}, "name")
                    if not pet_id:
                        pet_doc = frappe.get_doc({
                            "doctype": "Pet",
                            "pet_name": f"Bé {o_idx:02d}",
                            "customer": cust,
                            "species": "Dog",
                            "breed": "Poodle",
                        }).insert(ignore_permissions=True)
                        pet_id = pet_doc.name
                    frappe.get_doc({
                        "doctype": "Service Visit",
                        "customer": cust,
                        "pet": pet_id,
                        "service_type": "Grooming",
                        "visit_date": str(closing),
                        "original_price": 450_000,
                        "final_price": 450_000,
                        "payment_status": "Paid",
                        "paid_amount": 450_000,
                        "status": "Completed",
                    }).insert(ignore_permissions=True)
            o_idx += 1

        l_idx = 1
        while lost_cnt < TARGET_MIN_LOST_OPPS:
            cust = contacts[(l_idx + 10) % len(contacts)]
            title = f"[Rubric A4] Cơ Hội Chưa Chốt #{l_idx:02d}"
            if not frappe.db.exists("PetCare Opportunity", {"opportunity_title": title}):
                opp = frappe.get_doc({
                    "doctype": "PetCare Opportunity",
                    "opportunity_title": title,
                    "customer": cust,
                    "stage": "Closed Lost",
                    "lost_reason": lost_reasons[(l_idx - 1) % len(lost_reasons)],
                    "expected_amount": 1_200_000,
                    "probability": 0,
                    "sales_person": "Administrator",
                    "sales_team": teams[l_idx % len(teams)],
                    "expected_closing": str(today - timedelta(days=15 * l_idx)),
                })
                opp.insert(ignore_permissions=True)
                lost_cnt += 1
                total_opps += 1
            l_idx += 1

        # Bổ sung cơ hội đang mở đạt chuẩn A9 (Expected Closing >= today, có ToDo Open)
        open_idx = 1
        open_stages = ["Prospecting", "Qualification", "Proposal", "Negotiation"]
        while total_opps < TARGET_MIN_OPPS:
            cust = contacts[(open_idx + 15) % len(contacts)]
            title = f"[Rubric A9] Cơ Hội Đang Theo Dõi #{open_idx:02d}"
            if not frappe.db.exists("PetCare Opportunity", {"opportunity_title": title}):
                closing = today + timedelta(days=10 + (open_idx % 3) * 30)
                opp = frappe.get_doc({
                    "doctype": "PetCare Opportunity",
                    "opportunity_title": title,
                    "customer": cust,
                    "stage": open_stages[open_idx % len(open_stages)],
                    "expected_amount": 2_500_000 + open_idx * 300_000,
                    "probability": 40,
                    "sales_person": "Administrator",
                    "sales_team": teams[open_idx % len(teams)],
                    "expected_closing": str(closing),
                })
                opp.insert(ignore_permissions=True)
                frappe.get_doc({
                    "doctype": "ToDo",
                    "allocated_to": "Administrator",
                    "reference_type": "PetCare Opportunity",
                    "reference_name": opp.name,
                    "description": f"Theo dõi bước tiếp theo cho {title}",
                    "date": str(today + timedelta(days=3)),
                    "status": "Open",
                    "priority": "Medium",
                }).insert(ignore_permissions=True)
                total_opps += 1
            open_idx += 1
    finally:
        frappe.flags.in_import = prev_flags


def _normalize_open_opportunities_for_a9(teams: List[str]):
    today = date.today()
    open_opps = frappe.get_all(
        "PetCare Opportunity",
        filters={"stage": ["not in", ["Closed Won", "Closed Lost"]]},
        fields=["name", "opportunity_title", "expected_amount", "expected_closing", "sales_person", "sales_team"],
        limit_page_length=0,
    )
    for idx, opp in enumerate(open_opps):
        updates = {}
        if float(opp.get("expected_amount") or 0) <= 0:
            updates["expected_amount"] = 2_000_000
        exp = opp.get("expected_closing")
        if not exp or str(exp)[:10] < str(today):
            updates["expected_closing"] = str(today + timedelta(days=14 + (idx % 3) * 15))
        if not opp.get("sales_person"):
            updates["sales_person"] = "Administrator"
        if not opp.get("sales_team") and teams:
            updates["sales_team"] = teams[idx % len(teams)]
        if updates:
            frappe.db.set_value("PetCare Opportunity", opp["name"], updates)

        has_open_todo = frappe.db.exists(
            "ToDo",
            {"reference_type": "PetCare Opportunity", "reference_name": opp["name"], "status": "Open"},
        )
        if not has_open_todo:
            frappe.get_doc({
                "doctype": "ToDo",
                "allocated_to": updates.get("sales_person") or opp.get("sales_person") or "Administrator",
                "reference_type": "PetCare Opportunity",
                "reference_name": opp["name"],
                "description": f"Theo dõi bước tiếp theo cho {opp.get('opportunity_title') or opp['name']}",
                "date": str(today + timedelta(days=3)),
                "status": "Open",
                "priority": "Medium",
            }).insert(ignore_permissions=True)


def execute() -> Dict[str, int]:
    _ensure_departments_and_tags()
    teams = _ensure_sales_teams()
    _ensure_services()
    contacts = _ensure_contacts_to_quota()
    _ensure_leads_and_opps_to_quota(contacts, teams)
    _normalize_open_opportunities_for_a9(teams)
    frappe.db.commit()
    return {
        "contacts": frappe.db.count("Contact"),
        "services": frappe.db.count("PetCare Service"),
        "sales_teams": frappe.db.count("PetCare Sales Team"),
        "leads": frappe.db.count("PetCare Lead"),
        "opportunities": frappe.db.count("PetCare Opportunity"),
        "won_opportunities": frappe.db.count("PetCare Opportunity", {"stage": "Closed Won"}),
        "lost_opportunities": frappe.db.count("PetCare Opportunity", {"stage": "Closed Lost"}),
    }
