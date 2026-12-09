"""Nghiệm thu B7 trên Frappe thật: hội viên -> lượt dịch vụ cấn trừ -> quét chăm sóc -> xử lý đề xuất."""
import json, os, sys, traceback
os.chdir("/opt/frappe/fb/sites")
import frappe
frappe.init(site="petcare.localhost", sites_path=".")
frappe.connect()
frappe.set_user("Administrator")
from petcare_crm import api
R = []
def check(name, ok, detail=""):
    R.append((name, bool(ok), detail)); print(("PASS" if ok else "FAIL"), name, "|", detail)

def remaining(mem, btype="Grooming"):
    d = frappe.get_doc("Customer Membership", mem)
    for b in d.benefits:
        if b.benefit_type == btype: return b.remaining_quantity, b.used_quantity
    return None, None

cust = frappe.db.get_value("Contact", {"first_name": ["like", "%DEMO A49%"]}, "name") or "DEMO A49 - Linh"
mem = frappe.db.get_value("Customer Membership", {"customer": cust}, "name")
pet = frappe.db.get_value("Customer Membership", mem, "pet")
svc = frappe.db.get_value("PetCare Service", {"service_name": ["like", "%DEMO A49%"]}, "name")
print("data:", cust, mem, pet, svc)

# 1. Đăng ký hội viên mới từ gói
plan = frappe.db.get_value("Membership Plan", {}, "name")
try:
    r = api.register_membership(cust, pet, plan); frappe.db.commit()
    check("B7.1 register_membership tạo thẻ + copy quyền lợi", r, json.dumps(r, default=str)[:200])
except Exception as e:
    check("B7.1 register_membership", False, repr(e)[:300])

# 2. Lượt dịch vụ có cấn trừ quyền lợi
before = remaining(mem)
try:
    r = api.record_pet_service_visit(pet=pet, service_identifier=svc, membership_id=mem); frappe.db.commit()
    after = remaining(mem)
    check("B7.2 record_pet_service_visit trừ 1 lượt Grooming", after[0] == before[0]-1, f"before={before} after={after} resp={json.dumps(r, default=str)[:250]}")
    led = frappe.get_all("Benefit Redemption Ledger", filters={"membership": mem, "status": "Applied"}, fields=["name","service_visit","discount_applied"])
    check("B7.3 có Benefit Redemption Ledger Applied", len(led) >= 1, str(led)[:200])
except Exception as e:
    check("B7.2 record_pet_service_visit", False, repr(e)[:400]); traceback.print_exc()

# 3. Hết lượt: dùng tiếp đến khi hết, lần sau phải bị chặn hoặc tính giá đầy đủ
try:
    for i in range(5):
        rem = remaining(mem)[0]
        if not rem: break
        api.record_pet_service_visit(pet=pet, service_identifier=svc, membership_id=mem); frappe.db.commit()
    rem = remaining(mem)[0]
    neg_ok = rem is not None and rem >= 0
    try:
        r = api.record_pet_service_visit(pet=pet, service_identifier=svc, membership_id=mem); frappe.db.commit()
        rem2 = remaining(mem)[0]
        check("B7.4 hết lượt: không trừ âm", rem2 == 0 and neg_ok, f"remaining={rem2} resp={json.dumps(r, default=str)[:200]}")
    except Exception as e:
        frappe.db.rollback()
        check("B7.4 hết lượt: hệ thống chặn", neg_ok, repr(e)[:200])
except Exception as e:
    check("B7.4", False, repr(e)[:300])

# 4. Thẻ sai khách: dùng thẻ của khách khác cho thú cưng này
other_mem = frappe.db.get_value("Customer Membership", {"customer": ["!=", cust], "status": "Active"}, "name")
try:
    r = api.record_pet_service_visit(pet=pet, service_identifier=svc, membership_id=other_mem); frappe.db.commit()
    check("B7.5 chặn thẻ của khách khác", False, f"KHÔNG bị chặn: {json.dumps(r, default=str)[:200]}")
except Exception as e:
    frappe.db.rollback(); check("B7.5 chặn thẻ của khách khác", True, repr(e)[:200])

# 5. Thẻ hết hạn
exp_mem = frappe.db.get_value("Customer Membership", {"status": "Expired"}, ["name","pet"], as_dict=True)
if exp_mem:
    try:
        r = api.record_pet_service_visit(pet=exp_mem.pet, service_identifier=svc, membership_id=exp_mem.name); frappe.db.commit()
        check("B7.6 chặn thẻ hết hạn", False, f"KHÔNG bị chặn: {json.dumps(r, default=str)[:200]}")
    except Exception as e:
        frappe.db.rollback(); check("B7.6 chặn thẻ hết hạn", True, repr(e)[:200])

# 6. Quét chăm sóc (tác vụ nền theo lịch)
try:
    n0 = frappe.db.count("Care Recommendation")
    r = api.run_care_intelligence_scan(); frappe.db.commit()
    n1 = frappe.db.count("Care Recommendation")
    check("B7.7 run_care_intelligence_scan chạy được", True, f"recs {n0}->{n1}; resp={json.dumps(r, default=str)[:300]}")
    r2 = api.run_care_intelligence_scan(); frappe.db.commit()
    n2 = frappe.db.count("Care Recommendation")
    check("B7.8 quét lại không tạo trùng", n2 == n1, f"{n1}->{n2}")
except Exception as e:
    check("B7.7 scan", False, repr(e)[:400]); traceback.print_exc()

# 7. Scheduler hook thật
try:
    from petcare_crm import tasks
    tasks.daily_petcare_scan(); frappe.db.commit()
    check("B7.9 tasks.daily_petcare_scan (scheduler) chạy", True)
except Exception as e:
    check("B7.9 daily_petcare_scan", False, repr(e)[:300])

# 8. Xử lý đề xuất
rec = frappe.db.get_value("Care Recommendation", {"status": "NEW"}, "name")
try:
    r = api.update_recommendation_status(rec, "CONTACTED", "Đã gọi, khách hẹn tuần sau"); frappe.db.commit()
    st = frappe.db.get_value("Care Recommendation", rec, "status")
    check("B7.10 cập nhật đề xuất -> CONTACTED", st == "CONTACTED", f"{rec}: {st}")
except Exception as e:
    check("B7.10 update_recommendation_status", False, repr(e)[:300])

print("SUMMARY", sum(1 for r in R if r[1]), "/", len(R))
json.dump(R, open("/opt/frappe/verify/b7_result.json","w"), ensure_ascii=False, indent=1)
frappe.destroy()
