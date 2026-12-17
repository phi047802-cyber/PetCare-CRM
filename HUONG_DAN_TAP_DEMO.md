# Kịch Bản Tập Demo Chính Thức — PetCare CRM (Bản Mới Nhất)

> **Trạng thái hệ thống:** Cả 2 chiều **CRM ↔ n8n ↔ Telegram thật** đều đã cấu hình sẵn và chạy thông 100% trên Docker cục bộ (`localhost:8080` + `localhost:5678`).  
> **Nguyên tắc demo:** Mở sẵn 4 Tab lúc đầu, từ đó **100% thao tác click nút/mục nhìn thấy trên màn hình** (không gõ URL). Luôn **demo giao diện nhìn thấy trước**; chỉ bật VS Code / Postman khi Thầy hỏi minh chứng kỹ thuật phía sau.

---

## 1. Chuẩn bị trước khi quay / báo cáo (1 phút)

- **Tab 1 — Form Website WordPress:** `http://localhost:8080/wordpress-lead-demo`
- **Tab 2 — Cổng Lễ Tân & POS (Portal):** `http://localhost:8080/` *(góc phải có nút **`Frappe Desk`**)*
- **Tab 3 — Trang Quản Trị (`Workspace PetCare CRM`):** `http://localhost:8080/desk/petcare-crm` *(mọi mục nằm sẵn trong 6 cột mục **`Danh mục nghiệp vụ`**)*
- **Tab 4 — Giao diện n8n Local:** `http://localhost:5678` *(có 2 workflow live: Chốt đơn Closed Won & Cảnh báo Lead WordPress)*
- **Cửa sổ Telegram bên cạnh:** Mở sẵn nhóm **`Petcare CRM Thông báo chốt đơn`** (`@Petcare_crm_bot`).
- **Thu nhỏ dưới taskbar (chỉ mở khi Thầy hỏi kỹ thuật):** Postman (`{{api_key}}` dạng secret) + VS Code (`api.py`, `compensation_service.py`, `workflow_automation.py`, `care_pattern_service.py`, `n8n_petcare_closed_won.json`).
- **Bảo mật:** Không để lộ API Key, Secret, Bot Token hay Chat ID lên màn hình quay/chụp.

---

## 2. Lộ trình Demo 7 phần (~14 phút — UI trước → Minh chứng sau)

### Phần 1 · BPMN, Nhân sự UIT, Phân quyền & Sales Team (`1p30`)
1. **Thao tác UI:**
   - Mở ảnh BPMN → đọc to **tên quy trình**, chỉ 3 lane (`Start → Gateway → End`).
   - Sang **Tab 3 (Workspace)** → chỉ 4 thẻ KPI & 2 biểu đồ.
   - Bấm **`Tài khoản (Users)`** → chỉ 4 thành viên UIT (`Nguyễn Cao Phi`, `Lê Thị Thảo Nhi`, `Huỳnh Thị Hồng Thấm`, `Nguyễn Nam Bình`) → mở **`Nguyễn Cao Phi`** (`PetCare Manager`, `Tiếng Việt`, `Asia/Ho_Chi_Minh`).
   - Quay về Workspace → bấm **`Phân quyền (RBAC)`** → chọn `PetCare Front Desk` (thấy bỏ trống `Delete`).
   - Quay về Workspace → bấm **`Sales Team`** → mở `Team Tư Vấn Online` và `Team Tại Quầy & Spa` (đủ trưởng nhóm & thành viên UIT).
2. **Khi Thầy hỏi minh chứng:** Đối chiếu ngay trên RBAC `PetCare Manager` (All, `Delete=1`, duyệt Case) vs `PetCare Sales / Front Desk` (`Delete=0`).

### Phần 2 · Form WordPress → Lead + Telegram & WooCommerce (`2p`)
1. **Thao tác UI:**
   - **Tab 1 (Form WordPress):** điền khách hư cấu → bấm **`Gửi Thông Tin Đặt Lịch Ngay`** → thấy khung xanh **`[LEAD-2026-...]`** và **Telegram ting-ting** báo `🆕 LEAD MỚI TỪ WEBSITE WORDPRESS!`.
   - **Tab 3 (Workspace)** → bấm **`Khách tiềm năng`** → thấy Lead mới nằm trên cùng, nguồn **`Website WordPress`**, đã tự chia nhân viên.
   - Quay về Workspace → bấm **`Đơn hàng WooCommerce`** → mở **`WC-2026-1001`** (950.000 đ) chỉ email khách khớp & `Raw Payload` 2 SKU.
2. **Khi Thầy hỏi kỹ thuật:** Bật VS Code mở `api.py` (`submit_website_lead`, `woocommerce_order_webhook`) và `petcare-lead-capture.php`.

### Phần 3 · Pipeline sạch, Phân bổ Lead & Webhook Chốt Đơn n8n ↔ Telegram 2 Chiều (`3p`)
1. **Thao tác UI:**
   - Workspace → **`Cơ hội bán hàng`** → mở `OPP-2026-00033` (`Proposal`, Weighted 894.000đ, ToDo kế tiếp) & `OPP-2026-00035` (`Closed Lost`, Lý do thất bại).
   - Workspace → **`Kiểm tra chất lượng Pipeline`** → chỉ 4 thẻ xanh `100% / 0 / 0 / 0`.
   - Workspace → **`Phân bổ Lead`** & **`Webhook (n8n)`** (cả 2 Webhook đều đang Bật).
   - **Demo chốt đơn thật:** Chuyển 1 cơ hội sang `Closed Won` + bấm **Save** (hoặc mở `OPP-2026-00050` đã chạy mẫu) → mở **Telegram** thấy tin `🎉 CHÚC MỪNG CHỐT ĐƠN THÀNH CÔNG!` → bấm **F5** trên cơ hội đó xem Timeline tự ghi: *"Đã gửi chúc mừng Telegram: Cơ hội ..."*.
   - Sang **Tab 4 (n8n `localhost:5678`)** → mở workflow → bấm tab **`Executions`** chỉ lượt chạy xanh (`status: success`) của cả 2 luồng.
2. **Khi Thầy Stress-Test / hỏi n8n:** Tạo nhanh 1 cơ hội ở `Prospecting` để chứng minh Webhook không chạy nhầm; chỉ Node 3 `HTTP Request` gọi `add_comment`.

### Phần 4 · Postman & Xác thực API (`1p30`)
1. **Thao tác UI:**
   - Workspace → **`Tài khoản (Users)`** → `Administrator` → mục **`API Access`** (KHÔNG bấm `Generate Keys` lại).
   - **Postman:** chạy 3 request (lấy cơ hội Won → tạo Lead mới & F5 thấy trên CRM → cố ý sai token/thiếu trường để giải thích mã lỗi 401/403).
2. **Khi Thầy hỏi kỹ thuật:** Mở `api.py` chỉ `@frappe.whitelist()` + `require_any_role()`.

### Phần 5 · Portal 360, POS Preflight, Hội viên, Outbox & Bồi thường (`3p`)
1. **Thao tác UI:**
   - **Tab 2 (Portal)** → tab **`Hồ sơ & Hội viên`** → chọn **`Nguyễn Văn An`** → chỉ bé **`Bơ`**, mã thẻ **`MEM-2026-00865`** → bấm **`Sổ QR`** xem Pet Passport rồi **`Đóng`**.
   - Bấm tab **`Tiếp nhận & POS`** → chọn **`Nguyễn Văn An`** → **`Bơ`** → **`Spa & Tắm Thảo Dược`** → chỉ dòng kiểm tra tự động báo thẻ khả dụng & danh sách lịch hẹn đang hoạt động.
   - Bấm tab **`Điều hành & Outbox`** → chỉ 2 dòng Outbox (`EMAIL` + `ZALO_ZNS`), mở **`Soạn & Gửi Email / Test Mail`** thấy hotline `1900-6868`.
   - Sang **Tab 3 (Workspace)** → bấm **`Phản hồi & Khiếu nại`** → mở **`CASE-2026-00008`** → chỉ phần Bồi thường (`1` lượt Grooming, ví `50.000đ`, voucher `100.000đ`) và nút **`Duyệt & áp dụng bồi thường`**.
2. **Khi Thầy hỏi kỹ thuật:** Mở `compensation_service.py` chỉ `apply_case_compensation` và `redeem_case_voucher` (chặn dùng lại phiếu gốc).

### Phần 6 · Báo cáo KPI, Pivot, CLV, Dashboard Real-time & Mẫu in PDF (`2p`)
1. **Thao tác UI:**
   - Workspace → **`Báo cáo KPI`** → đổi lọc `Sales Team` sang `Team Tư Vấn Online` thấy số liệu tự tính lại.
   - Workspace → **`Pivot Sales Team × Tháng`** & **`Giá trị Vòng đời (CLV)`**.
   - Workspace → **`Thẻ hội viên`** → mở `MEM-2026-00865` → bấm biểu tượng **Máy in** (`Sao Ke The Hoi Vien`).
   - Workspace → **`Lượt dịch vụ`** → mở `SV-2026-01445` → bấm biểu tượng **Máy in** (tự ra `PetCare - Phiếu dịch vụ & thanh toán`).
2. **Khi Thầy Live Stress-Test:** Tạo thêm 1 phiếu dịch vụ/cơ hội rồi bấm **Refresh** để số KPI nhảy `+1`; dùng menu **`...` → `Add Column`** trên báo cáo khi thầy yêu cầu thêm cột.

### Phần 7 · RFM, Chấm điểm Lead & Care AI EWMA (`1p30`)
1. **Thao tác UI:**
   - Workspace → **`Phân khúc RFM & Chấm điểm Lead`** → xem RFM rồi đổi ô lọc sang **`Chấm điểm Lead (Lead Scoring)`** để thấy biểu đồ 3 cột (`Hot (70+)`, `Warm (45-69)`, `Cold (dưới 45)`).
   - Workspace → **`Radar Giữ chân & Rủi ro`** & **Tab 2 (Portal)** tab **`Care Telemetry`**.
2. **Khi Thầy hỏi kỹ thuật:** Mở `care_pattern_service.py` (IQR + EWMA) và `rfm_and_lead_scoring.py`.
