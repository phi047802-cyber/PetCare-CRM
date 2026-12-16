# Kịch Bản Demo Trực Quan Trên UI & Hỏi Đáp Kỹ Thuật — PetCare CRM

> **Nguyên tắc demo:** Mở sẵn đúng 3 Tab lúc đầu, sau đó **100% thao tác bằng click vào nút/mục nhìn thấy trên màn hình** (không gõ URL). Luôn **show kết quả nhìn thấy trên giao diện trước**; chỉ bật VS Code / Postman khi Thầy hỏi minh chứng phía sau.

---

## 0. Lưu ý thực tế về n8n & Telegram

- File [n8n_petcare_closed_won.json](file:///c:/Users/pc/Documents/Doan_CRM/n8n/n8n_petcare_closed_won.json) (do Hồng Thấm push) **không chứa Bot Token hay Chat ID thật** (`YOUR_TELEGRAM_CHAT_ID`, `YOUR_FRAPPE_API_KEY:YOUR_FRAPPE_API_SECRET`) để đảm bảo bảo mật Git. Máy hiện tại cũng chưa bật n8n server.
- **Để demo Telegram ting-ting thật lúc quay/báo cáo:**
  1. Nhờ **Hồng Thấm** bật n8n trên máy bạn ấy (đã gắn sẵn Bot Token + nhóm Telegram) hoặc dán Production URL của bạn ấy vào mục **`Webhook (n8n)`** trên Frappe Desk; **hoặc**
  2. Import [n8n_petcare_closed_won.json](file:///c:/Users/pc/Documents/Doan_CRM/n8n/n8n_petcare_closed_won.json) lên n8n Cloud/Docker rồi điền Bot Token + Chat ID nhóm + API Key của máy bạn.

---

## 1. Chuẩn bị trước khi bấm quay (3 Tab)

- **Tab 1 — Form Website WordPress:** `http://localhost:8080/wordpress-lead-demo`
- **Tab 2 — Cổng Lễ Tân & POS (Portal):** `http://localhost:8080/` *(có nút **`Frappe Desk`** trên góc phải)*
- **Tab 3 — Trang Quản Trị (`Workspace PetCare CRM`):** `http://localhost:8080/desk/petcare-crm` *(mọi mục đều bấm trực tiếp từ 6 cột trong **`Danh mục nghiệp vụ`**)*
- **Thu nhỏ sẵn dưới taskbar (chỉ mở khi Thầy hỏi):** Postman + VS Code mở sẵn `api.py`, `compensation_service.py`, `crm_automation_rules.py`, `care_pattern_service.py`, `n8n_petcare_closed_won.json`.

---

## 2. Lộ trình Demo 7 phần (UI trước → Minh chứng sau)

### Phần 1 · Quy trình BPMN, Nhân sự, Phân quyền & Sales Team (`1p30`)
1. **Trên UI:**
   - Mở ảnh BPMN, đọc to **tên quy trình**, chỉ 3 lane, Start → Gateway → End.
   - Chuyển sang **Tab 3 (Workspace)**, lướt nhanh 4 thẻ KPI & 2 biểu đồ.
   - Bấm **`Tài khoản (Users)`** (cột `Kết nối WooCommerce`) → chỉ 4 thành viên UIT (`Nguyễn Cao Phi`, `Lê Thị Thảo Nhi`, `Huỳnh Thị Hồng Thấm`, `Nguyễn Nam Bình`) → mở **`Nguyễn Cao Phi`** chỉ Role `PetCare Manager`, ngôn ngữ `Tiếng Việt`, múi giờ `Asia/Ho_Chi_Minh`.
   - Quay về Workspace → bấm **`Phân quyền (RBAC)`** → chọn `PetCare Front Desk` để thấy không có quyền `Delete`.
   - Quay về Workspace → bấm **`Sales Team`** → mở `Team Tư Vấn Online` và `Team Tại Quầy & Spa`.
2. **Khi Thầy hỏi minh chứng:** So sánh `PetCare Manager` (All, có `Delete` + duyệt Case) vs `PetCare Sales / Front Desk` ngay trên màn hình RBAC.

### Phần 2 · Khách đặt lịch WordPress → Lead & WooCommerce (`2p`)
1. **Trên UI:**
   - Mở **Tab 1 (Form WordPress)** → điền tên/SĐT/email hư cấu → bấm **`Gửi Thông Tin Đặt Lịch Ngay`** → thấy khung xanh hiện mã **`[LEAD-2026-...]`**.
   - Chuyển sang **Tab 3 (Workspace)** → bấm **`Khách tiềm năng`** → thấy Lead mới nằm trên cùng, nguồn **`Website WordPress`**.
   - Quay về Workspace → bấm **`Đơn hàng WooCommerce`** → mở **`WC-2026-1001`** (950.000 đ) chỉ thông tin khách & `Raw Payload` 2 SKU.
2. **Khi Thầy hỏi *"API/URL nào chuyển về? WooCommerce đẩy sang thế nào?"*:** Mới bật VS Code mở `api.py` (`submit_website_lead`, `woocommerce_order_webhook`) và `petcare-lead-capture.php`.

### Phần 3 · Pipeline sạch, Phân bổ Lead & Webhook n8n (`2p30`)
1. **Trên UI:**
   - Workspace → **`Cơ hội bán hàng`** → mở `OPP-2026-00033` (`Proposal`, Weighted Amount 894.000đ, ToDo kế tiếp) và `OPP-2026-00035` (`Closed Lost`, có Lý do thất bại).
   - Workspace → **`Kiểm tra chất lượng Pipeline`** → chỉ 4 thẻ xanh `100% / 0 / 0 / 0`.
   - Workspace → **`Phân bổ Lead`** → mở `Phân bổ Lead tự động PetCare` (Round Robin 3 thành viên UIT).
   - Workspace → **`Webhook (n8n)`** → mở `PetCare-Closed-Won-n8n-Telegram` (`doc.stage == 'Closed Won'`).
2. **Khi Thầy Stress-Test hoặc hỏi *"Tại sao dùng n8n? Cái gì ghi log Timeline?"*:**
   - Tạo nhanh 1 cơ hội ở `Prospecting` để chứng minh Webhook không chạy nhầm.
   - Bật VS Code mở `n8n_petcare_closed_won.json` chỉ 3 node: `Webhook` → `Telegram` → `HTTP Request` (`add_comment`).

### Phần 4 · Postman & Xác thực API (`1p30`)
1. **Trên UI:**
   - Workspace → **`Tài khoản (Users)`** → mở `Administrator` → kéo xuống mục **`API Access`** chỉ chỗ lấy Key/Secret (không bấm Generate lại).
   - Mở **Postman** chạy 3 request: lấy danh sách cơ hội → tạo Lead (F5 trên CRM thấy ngay) → sửa sai token/field để đọc mã lỗi chặn.
2. **Khi Thầy hỏi *"API cài ở đâu?"*:** Mở `api.py` chỉ `@frappe.whitelist()` và `require_any_role()`.

### Phần 5 · Portal 360, POS Preflight, Outbox & Bồi thường (`3p`)
1. **Trên UI:**
   - Mở **Tab 2 (Web Portal)**, tab **`Hồ sơ & Hội viên`** → chọn **`Nguyễn Văn An`** → chỉ bé **`Bơ`**, mã thẻ **`MEM-2026-00865`**, bấm **`Sổ QR`** xem Pet Passport rồi **`Đóng`**.
   - Bấm tab **`Tiếp nhận & POS`** → chọn **`Nguyễn Văn An`** → **`Bơ`** → bấm **`Spa & Tắm Thảo Dược`** → chỉ dòng kiểm tra tự động báo thẻ khả dụng.
   - Bấm tab **`Điều hành & Outbox`** → chỉ 2 dòng Outbox (`EMAIL` + `ZALO_ZNS`), mở **`Soạn & Gửi Email / Test Mail`** thấy hotline `1900-6868`.
   - Sang **Tab 3 (Workspace)** → bấm **`Phản hồi & Khiếu nại`** → mở **`CASE-2026-00008`** → chỉ phần Bồi thường (`1` lượt Grooming, ví `50.000đ`, voucher `100.000đ`) và nút **`Duyệt & áp dụng bồi thường`**.
2. **Khi Thầy hỏi *"Chính sách bồi thường? Voucher tạo tay hay auto?"*:** Mở `compensation_service.py` chỉ `apply_case_compensation` và `redeem_case_voucher` (chặn dùng trên phiếu gốc).

### Phần 6 · Báo cáo KPI, Pivot 2 chiều, CLV & Mẫu in PDF (`2p`)
1. **Trên UI:**
   - Workspace → **`Báo cáo KPI`** → đổi lọc `Sales Team` sang `Team Tư Vấn Online` thấy số liệu tự tính lại.
   - Workspace → **`Pivot Sales Team × Tháng`** và **`Giá trị Vòng đời (CLV)`**.
   - Workspace → **`Thẻ hội viên`** → mở `MEM-2026-00865` → bấm biểu tượng **Máy in (Print)** (`Sao Ke The Hoi Vien`).
   - Workspace → **`Lượt dịch vụ`** → mở `SV-2026-01445` → bấm biểu tượng **Máy in (Print)** (tự ra `PetCare - Phiếu dịch vụ & thanh toán`).
2. **Khi Thầy Stress-Test Live:** Tạo thêm 1 phiếu dịch vụ/cơ hội rồi bấm **Refresh** Dashboard & KPI Overview để số nhảy `+1` ngay; dùng menu **`...` → `Add Column`** trên báo cáo khi thầy yêu cầu thêm cột.

### Phần 7 · RFM, Lead Scoring & Care AI EWMA (`1p30`)
1. **Trên UI:**
   - Workspace → **`Phân khúc RFM & Chấm điểm Lead`** → xem bảng RFM rồi đổi ô lọc đầu tiên sang **`Chấm điểm Lead (Lead Scoring)`** để thấy biểu đồ 3 cột (`Hot (70+)`, `Warm (45-69)`, `Cold (dưới 45)`) và bảng điểm 0–100.
   - Workspace → **`Radar Giữ chân & Rủi ro`**, và trên **Tab 2 (Portal)** mở tab **`Care Telemetry`** chỉ cảnh báo `AT RISK` / `DUE SOON`.
2. **Khi Thầy hỏi *"Ngưỡng At-Risk / Lead Hot setup ở đâu?"*:** Mở `care_pattern_service.py` (IQR + EWMA) và `rfm_and_lead_scoring.py`.
