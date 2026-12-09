import os
os.chdir("/opt/frappe/fb/sites")
import frappe
frappe.init(site="petcare.localhost", sites_path="."); frappe.connect()
sv = frappe.db.get_value("Service Visit", {"status":"Completed","docstatus":0}, "name")
frappe.set_user("sale1@petcare.example.com")
from petcare_crm import api
try:
    api.void_service_visit(sv, "thử"); print("FAIL nhân viên Sales hủy được phiếu")
except Exception as e:
    frappe.db.rollback(); print("PASS nhân viên Sales bị chặn hủy phiếu:", type(e).__name__, str(e)[:90])
frappe.set_user("Administrator")
try:
    api.void_service_visit(sv, "   "); print("FAIL không lý do vẫn hủy")
except Exception as e:
    frappe.db.rollback(); print("PASS bắt buộc lý do:", str(e)[:60])
