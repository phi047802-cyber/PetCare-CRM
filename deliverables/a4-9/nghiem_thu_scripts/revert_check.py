import os
os.chdir("/opt/frappe/fb/sites")
import frappe
frappe.init(site="petcare.localhost", sites_path="."); frappe.connect(); frappe.set_user("Administrator")
from petcare_crm import api
mem = "MEM-2026-00006"; pet = frappe.db.get_value("Customer Membership", mem, "pet")
rem = lambda: frappe.get_doc("Customer Membership", mem).benefits[0].remaining_quantity
b = rem()
r = api.record_pet_service_visit(pet=pet, service_identifier="DEMO-A49-GROOM", membership_id=mem); frappe.db.commit()
sv = r["visit_id"]; a = rem()
doc = frappe.get_doc("Service Visit", sv); print("visit docstatus", doc.docstatus, doc.status)
res = api.void_service_visit(sv, "Ghi nhầm thẻ"); frappe.db.commit()
print("void:", res, frappe.db.get_value("Service Visit", sv, ["status","docstatus"]))
c = rem(); led = frappe.get_all("Benefit Redemption Ledger", filters={"service_visit": sv}, fields=["status"])
print(("PASS" if (a == b-1 and c == b) else "FAIL"), f"hoàn lượt khi hủy/xóa phiếu: {b} -> {a} -> {c}; ledger={led}")
rec = frappe.db.get_value("Care Recommendation", {"status": ["in", ["NEW","ASSIGNED","CONTACTED"]]}, "name", order_by="creation desc")
todo = frappe.get_all("ToDo", filters={"reference_type":"Care Recommendation","reference_name":rec,"status":"Open"}, pluck="name")
api.update_recommendation_status(rec, "CONVERTED", "Khách đã đặt lịch"); frappe.db.commit()
after = frappe.get_all("ToDo", filters={"name":["in",todo or ["-"]]}, fields=["name","status"])
print(("PASS" if todo and all(t.status != "Open" for t in after) else "FAIL"), f"ToDo tự đóng khi CONVERTED: {rec} {after}")
