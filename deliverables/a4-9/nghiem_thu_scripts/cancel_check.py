import os; os.chdir("/opt/frappe/fb/sites")
import frappe
frappe.init(site="petcare.localhost", sites_path="."); frappe.connect(); frappe.set_user("Administrator")
from petcare_crm.utils.analytics_service import AnalyticsService
# tạo phiếu theo luồng API (status Completed, docstatus 0) rồi submit + cancel như người dùng Desk
v = frappe.get_doc({"doctype":"Service Visit","pet":frappe.db.get_value("Pet",{"pet_name":"NT B7 - Kem"}),"service":"DEMO-A49-GROOM","service_type":"Grooming","original_price":500000,"final_price":500000,"status":"Completed","visit_date":frappe.utils.today()}).insert()
v.submit(); frappe.db.commit()
before = AnalyticsService.get_service_visit_metrics()["net_revenue"]
v.reload(); v.cancel(); frappe.db.commit()
st = frappe.db.get_value("Service Visit", v.name, ["status","docstatus"])
after = AnalyticsService.get_service_visit_metrics()["net_revenue"]
print("cancelled visit", v.name, "status/docstatus =", st, "| net_revenue before cancel", before, "after cancel", after)
