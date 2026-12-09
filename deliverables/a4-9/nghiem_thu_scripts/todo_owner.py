import os
from datetime import date, timedelta
os.chdir("/opt/frappe/fb/sites")
import frappe
frappe.init(site="petcare.localhost", sites_path="."); frappe.connect(); frappe.set_user("Administrator")
opp = frappe.get_all("PetCare Opportunity", filters={"sales_team":"Team Grooming"}, fields=["name","customer","sales_person","pet"], order_by="creation desc", limit=1)[0]
print("opp", opp)
pet = frappe.get_doc({"doctype":"Pet","pet_name":"NT ToDo Owner","customer":opp.customer,"species":"Cat"}).insert()
for d in (87,57,27):
    v=frappe.get_doc({"doctype":"Service Visit","pet":pet.name,"service":"DEMO-A49-GROOM","service_type":"Grooming","visit_date":str(date.today()-timedelta(days=d)),"original_price":200000,"final_price":200000,"status":"Draft"}).insert(); v.submit()
frappe.db.commit()
from petcare_crm import tasks
tasks.daily_petcare_scan(); frappe.db.commit()
rec = frappe.db.get_value("Care Recommendation", {"pet": pet.name}, "name")
todo = frappe.get_all("ToDo", filters={"reference_type":"Care Recommendation","reference_name":rec}, fields=["allocated_to","date","status"])
ok = todo and todo[0].allocated_to == opp.sales_person
print(("PASS" if ok else "FAIL"), "ToDo chăm sóc giao cho nhân viên phụ trách khách:", rec, todo, "expected", opp.sales_person)
