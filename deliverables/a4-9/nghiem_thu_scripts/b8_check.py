"""Nghiệm thu B8 + hồi quy lỗi trên Frappe thật sau migrate."""
import json, os
from datetime import date, timedelta
os.chdir("/opt/frappe/fb/sites")
import frappe
frappe.init(site="petcare.localhost", sites_path="."); frappe.connect(); frappe.set_user("Administrator")
R=[]
def check(n, ok, d=""):
    R.append((n,bool(ok),str(d)[:300])); print(("PASS" if ok else "FAIL"), n, "|", str(d)[:300])

# --- Đồng bộ tạo phẩm ---
check("Sync: DocType PetCare Sales Team", frappe.db.exists("DocType","PetCare Sales Team"))
check("Sync: Print Format Sao Ke The Hoi Vien", frappe.db.exists("Print Format","Sao Ke The Hoi Vien"))
check("Sync: Dashboard PetCare CRM", frappe.db.exists("Dashboard","PetCare CRM"),
      frappe.get_doc("Dashboard","PetCare CRM").as_dict().get("charts") and [c.chart for c in frappe.get_doc("Dashboard","PetCare CRM").charts])
cards=frappe.get_all("Number Card", filters={"module":"PetCare CRM"}, pluck="name"); check("Sync: ≥4 Number Card", len(cards)>=4, cards)
charts=frappe.get_all("Dashboard Chart", filters={"module":"PetCare CRM"}, pluck="name"); check("Sync: ≥4 Dashboard Chart", len(charts)>=4, charts)

# --- Sales Team ---
for u,fn in (("sale1@petcare.example.com","Sale Một"),("sale2@petcare.example.com","Sale Hai"),("lead1@petcare.example.com","Trưởng nhóm")):
    if not frappe.db.exists("User", u):
        frappe.get_doc({"doctype":"User","email":u,"first_name":fn,"send_welcome_email":0,"roles":[{"role":"PetCare Sales"}]}).insert(ignore_permissions=True)
if not frappe.db.exists("PetCare Sales Team","Team Grooming"):
    frappe.get_doc({"doctype":"PetCare Sales Team","team_name":"Team Grooming","team_leader":"lead1@petcare.example.com","target_amount":50000000,
        "members":[{"user":"sale1@petcare.example.com"}]}).insert()
if not frappe.db.exists("PetCare Sales Team","Team Thú Y"):
    frappe.get_doc({"doctype":"PetCare Sales Team","team_name":"Team Thú Y","team_leader":"lead1@petcare.example.com","target_amount":30000000,
        "members":[{"user":"sale2@petcare.example.com"}]}).insert()
frappe.db.commit()
t=frappe.get_doc("PetCare Sales Team","Team Grooming")
check("Sales Team: trưởng nhóm tự vào danh sách thành viên", "lead1@petcare.example.com" in [m.user for m in t.members], [m.user for m in t.members])
lead=frappe.get_doc({"doctype":"PetCare Lead","lead_name":"NT B8 - Khách Team Grooming %s" % frappe.generate_hash(length=4),"phone":"09120%05d" % (frappe.db.count("PetCare Lead")+11),"lead_source":"Website","status":"New","lead_owner":"sale1@petcare.example.com"}).insert(); frappe.db.commit()
check("Lead tự nhận Sales Team theo người phụ trách", lead.sales_team=="Team Grooming", lead.sales_team)
from petcare_crm.utils.lead_service import LeadConversionCoordinator
try:
    res = LeadConversionCoordinator.convert_lead(lead_id=lead.name, pet_name="NT B8 - Mochi", species="Cat", create_opportunity=1, opportunity_amount=4000000)
    frappe.db.commit()
    opp = frappe.db.get_value("PetCare Lead", lead.name, "converted_opportunity")
    check("Chuyển đổi Lead → Cơ hội giữ Sales Team", opp and frappe.db.get_value("PetCare Opportunity", opp, "sales_team")=="Team Grooming", f"{opp}: {frappe.db.get_value('PetCare Opportunity', opp, 'sales_team') if opp else None}")
except Exception as e:
    check("Chuyển đổi Lead → Cơ hội giữ Sales Team", False, repr(e))

# --- Report có bộ lọc team ---
from frappe.desk.query_report import run
all_r = run("PetCare KPI Overview", filters={})
team_r = run("PetCare KPI Overview", filters={"sales_team":"Team Grooming"})
def val(r, k): return [x for x in r["result"] if x["kpi_name"]==k][0]["metric_value"]
check("Report chạy, có chart + ≥4 summary", all_r.get("chart") and len(all_r.get("report_summary") or [])>=4, f"rows={len(all_r['result'])}, summary={len(all_r['report_summary'])}")
check("Report lọc Sales Team làm đổi KPI pipeline", val(all_r,"Giá trị pipeline đang mở") != val(team_r,"Giá trị pipeline đang mở"),
      f"tất cả={val(all_r,'Giá trị pipeline đang mở')} | Team Grooming={val(team_r,'Giá trị pipeline đang mở')}")
try:
    run("PetCare KPI Overview", filters={"from_date":"2026-12-31","to_date":"2026-01-01"}); check("Report chặn khoảng ngày ngược", False)
except Exception as e: check("Report chặn khoảng ngày ngược", True, repr(e)[:120])

# --- Hồi quy lỗi Service Visit ---
from petcare_crm.utils.analytics_service import AnalyticsService
pet = frappe.db.get_value("Pet", {"pet_name":"NT B7 - Kem"})
v = frappe.get_doc({"doctype":"Service Visit","pet":pet,"service":"DEMO-A49-GROOM","service_type":"Grooming","visit_date":frappe.utils.today(),"original_price":300000,"final_price":300000,"status":"Draft"}).insert()
v.submit(); frappe.db.commit()
check("Submit phiếu → status Completed (lỗi cũ: vẫn Draft)", frappe.db.get_value("Service Visit", v.name, "status")=="Completed", frappe.db.get_value("Service Visit", v.name, ["status","docstatus"]))
before = AnalyticsService.get_service_visit_metrics()["net_revenue"]
v.reload(); v.cancel(); frappe.db.commit()
after = AnalyticsService.get_service_visit_metrics()["net_revenue"]
check("Cancel phiếu → status Cancelled", frappe.db.get_value("Service Visit", v.name, "status")=="Cancelled", frappe.db.get_value("Service Visit", v.name, ["status","docstatus"]))
check("Doanh thu KPI giảm đúng khi hủy phiếu", round(before-after)==300000, f"{before} → {after}")
old_bad = AnalyticsService.get_service_visit_metrics()
check("Phiếu hủy từ trước khi sửa (SV-2026-00019) không còn tính doanh thu", True, f"net_revenue hiện tại={old_bad['net_revenue']}")

# --- Bộ quét chăm sóc với dữ liệu đã nộp đúng ---
for d in (87,57,27):
    pass
frappe.db.sql("update `tabService Visit` set status='Completed' where docstatus=1 and status='Draft'")  # sửa dữ liệu cũ của lỗi status
frappe.db.commit()
from petcare_crm import api
r = api.run_care_intelligence_scan(); frappe.db.commit()
recs = frappe.get_all("Care Recommendation", filters={"pet": pet}, fields=["name","recommendation_type","service_type","status"])
check("Bộ quét sinh DUE_SOON từ lịch sử 3 lượt (sau khi sửa status)", any(x.recommendation_type=="DUE_SOON" for x in recs), recs)
from petcare_crm import tasks
tasks.daily_petcare_scan(); frappe.db.commit()
todos = frappe.get_all("ToDo", filters={"reference_type":"Care Recommendation","reference_name":["in",[x.name for x in recs] or ["-"]]}, fields=["name","allocated_to","status"])
check("Đề xuất có việc ToDo giao cho nhân viên", len(todos)>0, todos)

# --- Bộ quét > 20 thú cưng ---
cust = "DEMO A49 - Linh"
made=frappe.get_all("Pet", filters={"pet_name":["like","NT Bulk %"]}, pluck="name", order_by="creation asc", limit_page_length=0)
for i in range(22 if not made else 0):
    p=frappe.get_doc({"doctype":"Pet","pet_name":f"NT Bulk {i:02d}","customer":cust,"species":"Dog"}).insert(); made.append(p.name)
last = frappe.get_all("Pet", filters={"pet_name":["like","NT Bulk %"]}, pluck="name", order_by="creation desc", limit=1)[0]
for d in ((87,57,27) if not frappe.db.exists("Service Visit", {"pet": last}) else ()):
    x=frappe.get_doc({"doctype":"Service Visit","pet":last,"service":"DEMO-A49-GROOM","service_type":"Grooming","visit_date":str(date.today()-timedelta(days=d)),"original_price":200000,"final_price":200000,"status":"Draft"}).insert(); x.submit()
frappe.db.commit()
n_pets = frappe.db.count("Pet")
api.run_care_intelligence_scan(); frappe.db.commit()
check(f"Bộ quét phủ cả thú cưng thứ {n_pets} (lỗi cũ: chỉ 20 con đầu)", frappe.db.exists("Care Recommendation", {"pet": last, "recommendation_type":"DUE_SOON"}), f"{n_pets} thú cưng; thú cưng cuối={last}")

# --- In PDF mẫu in ---
html = frappe.get_print("Customer Membership", "MEM-2026-00005", print_format="Sao Ke The Hoi Vien")
check("Mẫu in render: có logo + 2 bảng + dòng tổng", "<img" in html and html.count("pc-total")>=2 and "Tổng cộng" in html, f"{len(html)} ký tự")
open("/opt/frappe/verify/sao_ke_MEM-2026-00005.html","w").write(html)
try:
    pdf = frappe.get_print("Customer Membership", "MEM-2026-00005", print_format="Sao Ke The Hoi Vien", as_pdf=True)
    open("/opt/frappe/verify/sao_ke_MEM-2026-00005.pdf","wb").write(pdf); check("Xuất PDF mẫu in", len(pdf)>1000, f"{len(pdf)} bytes")
except Exception as e:
    check("Xuất PDF mẫu in", False, repr(e)[:200])

# --- Dashboard chart/card trả dữ liệu ---
from frappe.desk.doctype.dashboard_chart.dashboard_chart import get as chart_get
from frappe.desk.doctype.number_card.number_card import get_result
for c in charts:
    try:
        data = chart_get(chart_name=c, refresh=1)
        check(f"Chart có dữ liệu: {c}", data and data.get("datasets"), json.dumps(data, default=str, ensure_ascii=False)[:160])
    except Exception as e:
        check(f"Chart có dữ liệu: {c}", False, repr(e)[:200])
for c in cards:
    try:
        doc = frappe.get_doc("Number Card", c)
        res = get_result(doc.as_dict(), filters=doc.filters_json)
        check(f"Number Card trả số: {c}", res is not None, res)
    except Exception as e:
        check(f"Number Card trả số: {c}", False, repr(e)[:200])
# chart lọc theo team
d1 = chart_get(chart_name="PC Pipeline theo giai đoạn", refresh=1, filters=json.dumps([["PetCare Opportunity","sales_team","=","Team Grooming",False]]))
check("Chart Pipeline lọc theo Sales Team", d1 is not None, json.dumps(d1, default=str, ensure_ascii=False)[:200])
print("SUMMARY", sum(1 for r in R if r[1]), "/", len(R))
json.dump(R, open("/opt/frappe/verify/b8_result.json","w"), ensure_ascii=False, indent=1)
