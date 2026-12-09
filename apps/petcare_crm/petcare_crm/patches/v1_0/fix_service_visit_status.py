"""Sửa dữ liệu do lỗi trạng thái Service Visit trước 09/12/2026.

Bản cũ gán status trong on_submit/on_cancel nên giá trị không được lưu:
- phiếu đã nộp (docstatus=1) vẫn ở 'Draft' -> bị loại khỏi KPI và bộ quét chăm sóc;
- phiếu đã hủy (docstatus=2) vẫn 'Completed' -> vẫn bị tính doanh thu.
"""
import frappe


def execute():
    if not frappe.db.table_exists("Service Visit"):
        return
    frappe.db.sql(
        """UPDATE `tabService Visit` SET status = 'Completed'
           WHERE docstatus = 1 AND status = 'Draft'"""
    )
    frappe.db.sql(
        """UPDATE `tabService Visit` SET status = 'Cancelled'
           WHERE docstatus = 2 AND status != 'Cancelled'"""
    )
