# PetCare CRM — Comprehensive CRM Platform for Pet Care Services

> **⚠️ BẮT BUỘC ĐỌC KHI PULL CODE (`main`):** Để giao diện **Frappe Desk, Portal, WordPress & WooCommerce** khớp 100% giữa các thành viên trong nhóm, vui lòng xem yêu cầu phiên bản và chạy script đồng bộ [`sync_team.ps1`](sync_team.ps1) theo hướng dẫn tại [**HUONG_DAN_DONG_BO_VA_PHIEN_BAN.md**](HUONG_DAN_DONG_BO_VA_PHIEN_BAN.md).
>
> **📌 Cập nhật sửa lỗi Output Telegram (n8n):** Node Telegram trong cả 2 workflow (`n8n/n8n_petcare_closed_won.json` & `n8n/n8n_petcare_wordpress_lead.json`) đã được chuyển sang đọc động `{{ $json.body.telegram_message }}` theo đúng mẫu bạn chỉnh trên UI CRM (`PetCare Integration Settings` / `API Hub → Tab 5`). Nếu máy bạn đã import workflow n8n bản cũ, vui lòng **import lại** 2 file mới trong `n8n/` (hoặc bấm nút **`Tải Workflow n8n (Đã điền sẵn)`** trên UI CRM) để áp dụng thay đổi.

> **Hệ Thống Quản Lý Quan Hệ Khách Hàng Chuyên Biệt Cho Ngành Chăm Sóc Thú Cưng**  
> **Nền tảng**: Frappe Framework v15 (Desk Native Architecture)  
> **Phiên bản hoàn thiện**: 2.0 (Prompt 10 Final Handover Release)  
> **Kiểm thử tự động**: **203 / 203 Tests PASS (100.0%)**

---

## 🌟 Giới Thiệu Tổng Quan

**PetCare CRM** là giải pháp CRM toàn diện được thiết kế riêng cho các phòng khám thú y, spa và chuỗi dịch vụ chăm sóc thú cưng. Hệ thống giải quyết trọn vẹn bài toán vận hành xuyên suốt vòng đời khách hàng:

1. **CRM Tiếp Thị & Bán Hàng (CRM Core)**: Thu thập và quản lý Lead từ các kênh tiếp thị, chuẩn hóa số điện thoại Việt Nam, chuyển đổi thành Khách hàng/Thú cưng/Cơ hội mà không làm gộp trùng dữ liệu, quản lý phễu bán hàng (Sales Pipeline).
2. **Quản Lý Thú Cưng & Vận Hành Dịch Vụ (PetCare Domain & Operations)**: Quản lý hồ sơ thú cưng với quan hệ 1:N với chủ nuôi (`Multi-Pet`), danh mục bảng giá niêm yết chuẩn, phiếu dịch vụ (`Service Visit`) và theo dõi phản hồi (`PetCare Case`).
3. **Thẻ Hội Viên & Khấu Trừ Quyền Lợi (Membership & Loyalty)**: Cấu hình các gói hội viên linh hoạt (Bạc, Vàng, VIP), cấn trừ quyền lợi tự động (100% FREE, chiết khấu %), bảo vệ Idempotency chống trừ trùng lặp, bảo toàn số dư không bị âm và hỗ trợ Rollover khi gia hạn thẻ.
4. **Trí Tuệ Chăm Sóc & Dự Đoán Tái Khám (Care Intelligence & Retention)**: Thuật toán Rule-based thống kê minh bạch kết hợp bộ lọc ngoại lai (Tukey IQR) và trung bình động hàm mũ (EWMA) để dự đoán chu kỳ chăm sóc, phát hiện thú cưng sắp đến hạn (`DUE_SOON`), khách hàng có nguy cơ rời bỏ (`AT_RISK`) và tự động giao nhiệm vụ cho nhân viên CSKH.
5. **Giao Diện Frappe Desk Hoàn Chỉnh (Desk Native UI)**: Workspace nghiệp vụ PetCare CRM, List View, Form View, các nút hành động (Action Buttons), bộ lọc query filter và Báo cáo quản trị 8 chỉ số KPI chuẩn.
6. **Tích Hợp WordPress & WooCommerce**: Thu Lead từ website và đồng bộ đơn WooCommerce bằng webhook HMAC-SHA256, chống xử lý trùng, tự động tạo Contact/Pet/Opportunity và cập nhật phễu theo trạng thái đơn.

---

## 🏗️ Kiến Trúc Hệ Thống (Clean Architecture)

Hệ thống được thiết kế theo mô hình Clean Architecture 8 tầng, đảm bảo tính phân tách trách nhiệm (Separation of Concerns) và khả năng kiểm thử độc lập:

* **Tầng 6 (Presentation Layer)**: Workspace `PetCare CRM`, Form scripts (`pet.js`, `service_visit.js`, `customer_membership.js`), Script Report `petcare_kpi_overview`.
* **Tầng 5 (API / Controller Layer)**: Các endpoint `@frappe.whitelist()` trong [`petcare_crm/api.py`](apps/petcare_crm/petcare_crm/api.py).
* **Tầng 4 (Application Layer)**: Các Coordinator điều phối nghiệp vụ (`LeadConversionCoordinator`, `CareRecommendationCoordinator`, `AutomationCoordinator`, `AnalyticsService`).
* **Tầng 3 (Domain Layer)**: Business logic OOP thuần túy (`CarePatternAnalyzer`, `VisitPredictionService`, `RiskDetectionService`, `PricingEngine`).
* **Tầng 2 (DocType Layer)**: Controllers và Schema JSON định nghĩa các thực thể và quan hệ cơ sở dữ liệu.
* **Tầng 1 (Infrastructure Layer)**: Frappe Framework v15, MariaDB 11.x, Redis Cache & Queues.
* **Tầng 7 & 8 (Automation & Testing)**: Tác vụ nền định kỳ và bộ kiểm thử tự động 203 test cases.

---

## 🚀 Hướng Dẫn Cài Đặt & Chạy Sản Phẩm

### Cách 1: Khởi Chạy Nhanh Độc Lập (Chạy Ngay Không Cần Cài Đặt / Không Cần Docker)
> Thích hợp nhất để demo, chấm điểm đồ án hoặc kiểm tra giao diện & luồng nghiệp vụ ngay lập tức trên mọi hệ điều hành (Windows / macOS / Linux) mà không cần cài đặt MariaDB hay Frappe Bench.

```bash
# Chỉ cần cài đặt Python 3.10+ và chạy:
python start_preview.py
```
* **Cổng Khách Hàng & Thu Ngân POS**: `http://127.0.0.1:8080/`
* **Không Gian Làm Việc Frappe Desk**: `http://127.0.0.1:8080/desk` (hoặc `/app`)
* **Chạy 203 Bài Test Tự Động (100% PASS)**:
  ```bash
  python apps/petcare_crm/petcare_crm/tests/run_all_tests.py
  ```

---

### Cách 2: Khởi Chạy Toàn Bộ Bằng Docker Compose (Production / Full Stack)
```bash
# 1. Khởi động containers (sử dụng compose tại thư mục docker-local)
docker compose -f docker-local/compose.yaml up -d

# 2. Cài đặt app và migrate (nếu cần cập nhật schema)
docker exec -it petcare-frappe-local-backend-1 bench --site petcare.localhost migrate

# 3. Nạp dữ liệu demo thuần Việt chuẩn Prompt 10
docker exec -it petcare-frappe-local-backend-1 bench --site petcare.localhost execute petcare_crm.patches.v1_0.seed_demo_data.execute

# 4. Xác minh số lượng, quan hệ và trạng thái của dataset (kết quả phải PASS)
docker exec -it petcare-frappe-local-backend-1 bench --site petcare.localhost execute petcare_crm.patches.v1_0.validate_demo_data.execute
```
* **Địa chỉ truy cập**: `http://localhost:8088` (hoặc `http://localhost:8088/desk`)
* **Tài khoản quản trị**: `Administrator` / Mật khẩu cấu hình trong `docker-local/.env` (`PETCARE_ADMIN_PASSWORD`)

---

### Cách 3: Khởi Chạy Native Trên Frappe Bench
```bash
bench --site [ten_site] install-app petcare_crm
bench --site [ten_site] migrate
bench --site [ten_site] execute petcare_crm.patches.v1_0.seed_demo_data.execute
bench --site [ten_site] execute petcare_crm.patches.v1_0.validate_demo_data.execute
bench start
```

Tài liệu dataset, kịch bản demo và checklist ảnh minh chứng nằm tại [`deliverables/demo-data/DEMO_DATASET_EVIDENCE.md`](deliverables/demo-data/DEMO_DATASET_EVIDENCE.md).

* **Địa chỉ truy cập**: `http://localhost:8000` (hoặc `http://petcare.localhost:8000`)
* **Tài khoản quản trị**: `Administrator` / mật khẩu riêng đã cấu hình khi tạo site (không lưu trong Git)
* **Workspace chính**: `http://localhost:8000/app/petcare-crm`

---

## 🧪 Kiểm Thử Tự Động (Automated Testing)

Toàn bộ 203 kịch bản kiểm thử độc lập có thể chạy trực tiếp bằng Master Test Runner:

```powershell
python apps/petcare_crm/petcare_crm/tests/run_all_tests.py
```

Kết quả mong đợi:
```text
================================================================================
PETCARE CRM — AUTOMATED TEST SUITE & END-TO-END VALIDATOR
================================================================================
Executing Suite 1: CRM Core & Lead/Opportunity Lifecycle ... [PASS] (4 passed)
Executing Suite 2: PetCare Service Operations & Visit Catalog ... [PASS] (4 passed)
Executing Suite 3: Membership Lifecycle, Benefits & Redemption ... [PASS] (10 passed)
Executing Suite 4: Care Intelligence, Pattern Analytics & Dedup ... [PASS] (12 passed)
Executing Suite 5: Workflow Automation & Scheduled Jobs ... [PASS] (9 passed)
Executing Suite 6: Security, RBAC Matrix & Analytics KPIs ... [PASS] (11 passed)
Executing Suite 7: End-to-End (E2E) Scenarios A-F ... [PASS] (11 passed)
Executing Suite 8: Advanced Extensions & Resolved Limitations ... [PASS] (10 passed)
Executing Suite 9: WordPress Lead Capture Integration ... [PASS] (6 passed)
Executing Suite 10: Audit Remediation & System Hardening ... [PASS] (26 passed)
Executing Suite 11: WooCommerce Order Webhook Integration ... [PASS] (11 passed)
Executing Suite 12: Reproducible Demo Dataset Contract ... [PASS] (7 passed)
Executing Suite 13: Frappe Runtime Readiness Contract ... [PASS] (10 passed)
Executing Suite 14: Full System Public APIs & Controller Layer ... [PASS] (40 passed)
Executing Suite 15: Scheduled Background Tasks & 13 DocType Controllers ... [PASS] (17 passed)
Executing Suite 16: Live Preview Web Server & Utilities Engine ... [PASS] (15 passed)
================================================================================
Tổng số kịch bản kiểm thử : 203 | Thành công: 203 (100.0%)
================================================================================
```

---

## 📚 Hệ Thống Tài Liệu Kỹ Thuật (Documentation Index)

Toàn bộ tài liệu chi tiết được lưu trữ trong thư mục [`docs/`](docs/):

1. **[Báo Cáo Nghiệm Thu Tổng Thể](docs/FINAL_IMPLEMENTATION_REPORT.md)** (`FINAL_IMPLEMENTATION_REPORT.md`): Báo cáo chi tiết về tính năng, kiến trúc, thuật toán, kết quả test và bàn giao.
2. **[Kịch Bản Trình Diễn Đồ Án](docs/DEMO_SCRIPT.md)** (`DEMO_SCRIPT.md`): Hướng dẫn demo từng bước 3 câu chuyện cốt lõi (Lead, Service/Membership, Care Intelligence).
3. **[Hướng Dẫn Cài Đặt](docs/SETUP_GUIDE.md)** (`SETUP_GUIDE.md`): Cài đặt Docker, Native Bench, cấu hình môi trường và xử lý sự cố.
4. **[Quy Tắc Nghiệp Vụ](docs/BUSINESS_RULES.md)** (`BUSINESS_RULES.md`): Đặc tả toàn bộ quy tắc bất biến (Invariants) về định giá, chống trùng khách hàng, an toàn số dư và thuật toán chu kỳ.
5. **[Đặc Tả API](docs/API_DOCUMENTATION.md)** (`API_DOCUMENTATION.md`): Danh mục các REST/Whitelisted endpoints, tham số và mẫu JSON request/response.
6. **[Ma Trận Phân Quyền](docs/ROLE_PERMISSION_MATRIX.md)** (`ROLE_PERMISSION_MATRIX.md`): Bảng ma trận quyền hạn 5 vai trò (System Manager, CRM Manager, Sales, Technician, Analyst) và kiểm soát sở hữu chéo.
7. **[Hướng Dẫn Kiểm Thử](docs/TEST_GUIDE.md)** (`TEST_GUIDE.md`): Cấu trúc 16 test suites và phương pháp chạy kiểm thử.
8. **[Các Giới Hạn Hiện Tại & Hướng Mở Rộng](docs/KNOWN_LIMITATIONS.md)** (`KNOWN_LIMITATIONS.md`): Tuyên bố trung thực về phạm vi prototype nâng cao và lộ trình phát triển.
9. **[Kiến Trúc Tổng Thể](docs/SYSTEM_ARCHITECTURE.md)** (`SYSTEM_ARCHITECTURE.md`): Sơ đồ chi tiết 8 tầng kiến trúc Clean Architecture.
10. **[Hợp Đồng Dữ Liệu & ERD](docs/DATA_CONTRACT.md)** (`DATA_CONTRACT.md`): Sơ đồ ERD thực thể và quy tắc liên kết giữa Customer, Pet, Membership, Service Visit.
