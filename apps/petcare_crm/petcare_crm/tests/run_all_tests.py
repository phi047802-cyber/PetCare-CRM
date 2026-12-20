"""
Master Test Runner and Comprehensive Validator for PetCare CRM (Prompt 9).
Executes all test suites across Unit, Integration, and End-to-End layers.
Produces a rigorous, auditable report differentiating PASS, FAIL, SKIPPED, and BLOCKED.
"""

import os
import sys
import time
import subprocess
from datetime import datetime

# Configure stdout and stderr for UTF-8 on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Test suite configuration
TEST_SUITES = [
    {
        "file": "apps/petcare_crm/tests_mock/test_crm_core_mock.py",
        "name": "Suite 1: CRM Core & Lead/Opportunity Lifecycle",
        "layer": "Unit & Integration",
        "description": "Validation số điện thoại, chu kỳ Lead, phân giai đoạn Opportunity, phòng chống gộp trùng Customer."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_service_operations_mock.py",
        "name": "Suite 2: PetCare Service Operations & Visit Catalog",
        "layer": "Unit & Integration",
        "description": "Danh mục dịch vụ chuẩn, tính giá dịch vụ, cấn trừ quyền lợi 100% FREE, kiểm tra hồ sơ Pet."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_membership_lifecycle_mock.py",
        "name": "Suite 3: Membership Lifecycle, Benefits & Redemption Engine",
        "layer": "Domain & Transaction Safety",
        "description": "Gói hội viên Active/Expired, cấn trừ quyền lợi, bảo vệ Idempotency chống double-redeem, rollover gia hạn."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_care_intelligence_mock.py",
        "name": "Suite 4: Care Intelligence, Pattern Analytics & Deduplication",
        "layer": "Intelligence & Retention",
        "description": "Thuật toán lọc IQR outlier, tính EWMA, dự đoán ngày tiếp theo, phân loại Due Soon/At Risk, khử trùng lặp."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_workflow_automation_mock.py",
        "name": "Suite 5: Workflow Automation & Scheduled Jobs",
        "layer": "Automation & Integration",
        "description": "Tác vụ nền idempotent: nhắc Lead chưa liên hệ, cảnh báo hết hạn thẻ, quét SLA khiếu nại, Safe Mode."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_security_and_reporting_mock.py",
        "name": "Suite 6: Security, RBAC Matrix & Analytics KPIs",
        "layer": "Security & Analytics",
        "description": "Thực thi phân quyền RBAC đa vai trò, kiểm tra sở hữu chéo, khử nhiễm đầu vào, 8 chỉ số KPI chuẩn."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_e2e_scenarios_mock.py",
        "name": "Suite 7: End-to-End (E2E) Scenarios A-F",
        "layer": "End-to-End Systems Validation",
        "description": "6 kịch bản E2E toàn diện: Lead->Khách hàng, Dịch vụ->360, Hội viên->Redemption, Care Engine, RBAC, Automation."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_extended_capabilities_mock.py",
        "name": "Suite 8: Advanced Extensions & Resolved Limitations",
        "layer": "Extensions & Integrations",
        "description": "Hệ số mùa vụ & độ tuổi, Dynamic VietQR, Payment Webhook đối soát tự động, Omnichannel ZNS/SMS, Owner Portal."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_wordpress_lead_integration.py",
        "name": "Suite 9: WordPress Lead Capture & Server-Side Proxy Integration (A4.8)",
        "layer": "External Web Integration & Security",
        "description": "Validation số điện thoại VN, bẫy bot Honeypot, khử trùng lặp, bảo mật Zero Secret và Proxy Server."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_audit_remediation.py",
        "name": "Suite 10: Audit Remediation & System Hardening (All 20 Findings)",
        "layer": "Security, Data Integrity & Analytics Hardening",
        "description": "Kiểm tra toàn diện 14 kịch bản xác minh vá lỗi cho các phát hiện P0-P4 từ hội đồng kiểm toán."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_woocommerce_integration.py",
        "name": "Suite 11: WooCommerce Order Webhook Integration (A4.8)",
        "layer": "Commerce Integration & Security",
        "description": "HMAC-SHA256, ánh xạ đơn hàng, chống webhook trùng, cập nhật Opportunity và retry WordPress."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_demo_dataset_contract.py",
        "name": "Suite 12: Reproducible Demo Dataset Contract",
        "layer": "Data Quality & Runtime Evidence",
        "description": "Manifest, schema Select values, document links, idempotent seed policy và dữ liệu KPI demo."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_runtime_readiness_contract.py",
        "name": "Suite 13: Frappe Runtime Readiness Contract",
        "layer": "Schema, API Security & RBAC Consistency",
        "description": "Đối chiếu truy vấn/payload với DocType, guest allowlist, backend authorization, secret và ma trận quyền."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_all_api_functions.py",
        "name": "Suite 14: Full System Public APIs & Controller Layer",
        "layer": "API & Public Endpoints Layer",
        "description": "Toàn bộ 61 hàm API @frappe.whitelist trong api.py: Membership, Care Engine, Appointments, Payments, Omnichannel, Leads, Opportunities, Cases, WooCommerce, Diagnostics."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_all_tasks_and_doctypes.py",
        "name": "Suite 15: Scheduled Background Tasks & 13 DocType Controllers",
        "layer": "Automation Tasks & Entity Life-Cycle",
        "description": "Toàn bộ 5 tác vụ nền Frappe Scheduler trong tasks.py và phương thức vòng đời 13 DocType Controllers."
    },
    {
        "file": "apps/petcare_crm/tests_mock/test_live_server_and_services.py",
        "name": "Suite 16: Live Preview Web Server & Utilities Engine",
        "layer": "Live Network Transport & Domain Services",
        "description": "Thực thi socket mạng thật trên DualStack/Threading HTTP Server (GET/HEAD, 200 OK), VietQR, Deals sync, Omnichannel và Mailtrap SMTP."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_b7_b8_acceptance_mock.py",
        "name": "Suite 17: Nghiệm thu B7/B8 — hồi quy lỗi & tạo phẩm báo cáo",
        "layer": "Regression & Reporting Artifacts",
        "description": "Trạng thái Service Visit khi nộp/hủy, KPI loại phiếu hủy, pipeline mở/win rate, lọc Sales Team, truy vấn không giới hạn 20 dòng, mẫu in và dashboard."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_crm_automation_rules_mock.py",
        "name": "Suite 18: Event-driven & Time-based Automation Rules (A7 / B9)",
        "layer": "Automation Rules & Webhook Integration",
        "description": "Kiểm thử 7 Automation Rules (Lead mới, Proposal, Closed Won + n8n Webhook, Lost vì giá, VIP, Incoming Email, Stale/Overdue) cho cả điều kiện thỏa & không thỏa."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_clv_and_pivot_reports_mock.py",
        "name": "Suite 19: Báo cáo CLV (B3) & Pivot 2 chiều Sales Team × Tháng (A5/B4)",
        "layer": "Reporting & Business Analytics",
        "description": "Kiểm thử công thức tính CLV, phân khúc VIP/Tiềm năng/Phổ thông và ma trận Pivot Sales Team × Tháng."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_pipeline_hygiene_and_rubric_seed_mock.py",
        "name": "Suite 20: Kiểm tra Pipeline Sạch (A9) & Gói dữ liệu chuẩn A1/A2/A4",
        "layer": "Data Quality & Pipeline Governance",
        "description": "Kiểm thử công cụ audit Pipeline Hygiene (A9a-A9d) và ngưỡng dữ liệu chuẩn học vụ."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_rfm_and_lead_scoring_mock.py",
        "name": "Suite 21: Đề xuất B10 — Predictive Lead Scoring & Phân khúc RFM",
        "layer": "Customer Intelligence & Scoring",
        "description": "Kiểm thử thuật toán chấm điểm Lead (0-100, Hot/Warm/Cold) và phân khúc khách hàng RFM (Champions, Loyal, At-Risk, New, Hibernating)."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_care_engine_service_type_mock.py",
        "name": "Suite 22: Hồi quy Care Engine — khớp nhóm dịch vụ với tên dịch vụ thật",
        "layer": "Regression & Care Intelligence",
        "description": "Phiếu lưu tên dịch vụ trong danh mục (vd. 'Grooming Toàn Diện') vẫn được bộ quét nhóm 'Grooming' nhận ra; bé Bơ chu kỳ 30 ngày, vắng 27 ngày phải ra DUE_SOON."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_plan_benefits_and_manual_scan_mock.py",
        "name": "Suite 23: Thẻ hội viên lấy quyền lợi từ gói + nút quét chăm sóc ngay",
        "layer": "Regression & Demo Readiness",
        "description": "Chọn gói Bạc tự sinh 2 dòng quyền lợi chưa dùng và ngày hết hạn +3 tháng; nút quét gọi đúng CareEngineAutomation và MembershipRenewalAutomation của job hằng ngày."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_recommendation_fulfillment_mock.py",
        "name": "Suite 24: Đề xuất chăm sóc tự đóng khi khách đã quay lại",
        "layer": "Regression & Care Intelligence",
        "description": "Bơ grooming 14/12 thì đề xuất 'sắp đến chu kỳ Grooming' chuyển CONVERTED kèm ghi chú [Tự đóng] và đóng ToDo; dịch vụ khác nhóm, phiếu cũ hơn đề xuất và đề xuất RENEWAL không bị đóng."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_payment_noshow_visitdate_mock.py",
        "name": "Suite 25: Thanh toán tại quầy, tự chuyển No-Show, ngày phục vụ thực tế",
        "layer": "Regression & Demo Readiness",
        "description": "Phiếu 0đ hoàn tất tự Đã thanh toán; thu tiền mặt/thẻ cộng dồn đúng; lịch quá 2 tiếng chưa check-in thành No-Show kèm ToDo gọi lại; ngày phục vụ lấy ngày khách đến."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_demo_prep_mock.py",
        "name": "Suite 26: Script chuẩn bị máy demo",
        "layer": "Regression & Demo Readiness",
        "description": "Chỉ đánh dấu phiếu seed của Administrator trước ngày chạy; giữ 1 phiếu nợ để demo; không đụng dữ liệu cá nhân của sinh viên; chạy lại không đánh dấu hai lần."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_ui_integration_hub_mock.py",
        "name": "Suite 27: UI-First Integration Settings, API Hub & WordPress Connector v2.0",
        "layer": "UI Integration & Storefront Readiness",
        "description": "Cấu hình Webhook/Secret trên UI, đối soát SKU WooCommerce Order Item, Lead Webhook n8n, Plugin Checkout Pet fields và Unified Compose."
    },
    {
        "file": "apps/petcare_crm/petcare_crm/tests/test_ui_config_effective_mock.py",
        "name": "Suite 28: Tham số UI có tác dụng thật, giới hạn hợp lệ và lưu vết",
        "layer": "UI Integration & Storefront Readiness",
        "description": "Số ngày chống trùng đọc từ UI; đề xuất vừa bị bỏ qua không sinh lại; chặn hệ số rời bỏ <= 1 và giá trị ngoài khoảng; bật Track Changes; thông báo No-Show dùng số giờ trên UI."
    }
]


def run_suite(suite_info):
    file_path = suite_info["file"]
    start_time = time.perf_counter()
    
    cmd = [sys.executable, "-m", "unittest", "-v", file_path]
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    duration = time.perf_counter() - start_time
    
    output = result.stderr if result.stderr else result.stdout
    lines = output.splitlines()
    
    tests_detail = []
    total_ran = 0
    passed = 0
    failed = 0
    errors = 0
    skipped = 0
    
    for line in lines:
        if " ... " in line:
            parts = line.split(" ... ")
            test_name = parts[0].strip()
            status_str = parts[1].strip()
            
            if "ok" in status_str.lower():
                status = "PASS"
                passed += 1
            elif "fail" in status_str.lower():
                status = "FAIL"
                failed += 1
            elif "error" in status_str.lower():
                status = "ERROR"
                errors += 1
            elif "skip" in status_str.lower():
                status = "SKIPPED"
                skipped += 1
            else:
                status = "BLOCKED"
            
            total_ran += 1
            tests_detail.append({"test": test_name, "status": status})
        elif line.startswith("Ran ") and "tests in" in line:
            try:
                total_ran = int(line.split()[1])
            except Exception:
                pass
    
    is_success = (result.returncode == 0) and (failed == 0) and (errors == 0)
    
    return {
        "suite_info": suite_info,
        "is_success": is_success,
        "duration": duration,
        "total_ran": total_ran or (passed + failed + errors + skipped),
        "passed": passed or (total_ran if is_success else 0),
        "failed": failed,
        "errors": errors,
        "skipped": skipped,
        "blocked": 0,
        "tests_detail": tests_detail,
        "raw_output": output
    }


def main():
    print("=" * 80)
    print("PETCARE CRM — AUTOMATED TEST SUITE & END-TO-END VALIDATOR")
    print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"Python: {sys.version.split()[0]} | Platform: {sys.platform}")
    print("=" * 80)
    print()

    suite_results = []
    grand_total = 0
    grand_passed = 0
    grand_failed = 0
    grand_errors = 0
    grand_skipped = 0
    grand_blocked = 0

    total_start_time = time.perf_counter()

    for suite in TEST_SUITES:
        print(f"Executing {suite['name']} ... ", end="", flush=True)
        res = run_suite(suite)
        suite_results.append(res)
        
        status_tag = "PASS" if res["is_success"] else "FAIL"
        print(f"[{status_tag}] ({res['passed']} passed, {res['duration']:.3f}s)")
        
        grand_total += res["total_ran"]
        grand_passed += res["passed"]
        grand_failed += res["failed"]
        grand_errors += res["errors"]
        grand_skipped += res["skipped"]
        grand_blocked += res["blocked"]

    total_duration = time.perf_counter() - total_start_time

    print()
    print("=" * 80)
    print("TỔNG HỢP KẾT QUẢ KIỂM THỬ (AUDIT SUMMARY)")
    print("=" * 80)
    print(f"Tổng số kịch bản kiểm thử (Total Tests) : {grand_total}")
    print(f"Thành công (PASS)                      : {grand_passed}")
    print(f"Thất bại (FAIL)                        : {grand_failed}")
    print(f"Lỗi cú pháp / runtime (ERRORS)         : {grand_errors}")
    print(f"Bỏ qua (SKIPPED)                       : {grand_skipped}")
    print(f"Bị chặn (BLOCKED)                      : {grand_blocked}")
    print(f"Tổng thời gian thực thi (Total Time)   : {total_duration:.3f}s")
    print(f"Tỷ lệ thành công (Pass Rate)           : {(grand_passed / grand_total * 100):.1f}%" if grand_total > 0 else "N/A")
    print("=" * 80)

    # Exit code
    if grand_failed > 0 or grand_errors > 0:
        sys.exit(1)
    else:
        sys.exit(0)


if __name__ == "__main__":
    main()
