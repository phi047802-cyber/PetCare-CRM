import json, os
from datetime import date, timedelta
os.chdir("/opt/frappe/fb/sites")
import frappe
frappe.init(site="petcare.localhost", sites_path="."); frappe.connect(); frappe.set_user("Administrator")
from petcare_crm import api
R=[]
def check(n, ok, d=""):
    R.append((n,bool(ok),d)); print(("PASS" if ok else "FAIL"), n, "|", d)
cust = "DEMO A49 - Linh"
# thú cưng mới, chưa có thẻ
p = frappe.get_doc({"doctype":"Pet","pet_name":"NT B7 - Kem","customer":cust,"species":"Dog"}).insert(); frappe.db.commit()
plan = frappe.db.get_value("Membership Plan", {}, "name")
r = api.register_membership(cust, p.name, plan); frappe.db.commit()
mem = frappe.db.get_value("Customer Membership", {"pet": p.name}, "name")
nb = len(frappe.get_doc("Customer Membership", mem).benefits)
check("B7.1 register_membership tạo thẻ + copy quyền lợi từ gói", mem and nb>0, f"{mem}, {nb} quyền lợi, plan={plan}")
# lịch sử 3 lượt Grooming cách 30 ngày, lần cuối 27 ngày trước -> sắp đến hạn
svc = frappe.get_all("PetCare Service", filters={"name":["like","%Groom%"]}, fields=["name"], limit=1); svc = svc[0] if svc else None
print("svc", svc)
for d in (87, 57, 27):
    v = frappe.get_doc({"doctype":"Service Visit","pet":p.name,"customer":cust,"service":svc.name if svc else None,
        "service_type":"Grooming","visit_date":str(date.today()-timedelta(days=d)),"original_price":200000,"discount_amount":0,"final_price":200000,"status":"Draft"})
    v.insert(); v.submit()
frappe.db.commit()
n0 = frappe.db.count("Care Recommendation", {"pet": p.name})
r = api.run_care_intelligence_scan(); frappe.db.commit()
recs = frappe.get_all("Care Recommendation", filters={"pet": p.name}, fields=["name","recommendation_type","service_type","status","reason"])
check("B7.11 quét sinh đề xuất từ lịch sử thật", len(recs) > n0, json.dumps(recs, ensure_ascii=False, default=str)[:400])
todo = frappe.get_all("ToDo", filters={"reference_type":"Care Recommendation","reference_name":["in",[x.name for x in recs] or ["x"]]}, fields=["name","allocated_to","status"])
check("B7.12 đề xuất được giao việc (ToDo)", len(todo)>0, str(todo)[:200])
json.dump(R, open("/opt/frappe/verify/b7_result2.json","w"), ensure_ascii=False, indent=1)
