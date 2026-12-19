# Hướng Dẫn Demo 100% Bằng Giao Diện — PetCare CRM (Chuẩn `De_Bai_Nhom` & `De_Bai_CaNhan`)

> Tài liệu này được rà soát và sắp xếp **khớp 100% với cấu trúc chấm điểm trong `De_Bai_Nhom.pdf` (A1–A9, B1–B12) và `De_Bai_CaNhan.pdf` (C1–C8)** — chỉ thao tác trực tiếp bằng chuột trên giao diện (`PetCare CRM`, `WordPress / Contact Form 7 / WooCommerce`, `n8n`, `Telegram`), không cần sửa code hay chạy lệnh terminal khi trình bày.
>
> **Khởi động 1-Click trước khi demo:** Nháy đúp **`start_petcare.bat`** ở thư mục gốc (tự bật & đồng bộ Docker, tự mở trình duyệt).

---

## Phần 0 · Tài Khoản Sinh Viên (`xxxxxxxx@gm.uit.edu.vn`) & Nguyên Tắc Bảo Mật Khi Demo

1. **Không đăng nhập bằng `Administrator` khi demo** — sử dụng đúng tài khoản sinh viên của nhóm:
   - **`24521323@gm.uit.edu.vn`** *(Nguyễn Cao Phi — Trưởng nhóm / `PetCare Manager` + quyền Quản trị hệ thống)*: Dùng trình bày toàn bộ phần cấu hình nhóm (`A1–A9`, `B5–B10`, Dashboard, RBAC, Tích hợp).
   - **`24521261@gm.uit.edu.vn`** *(Lê Thị Thảo Nhi — `PetCare Front Desk`)*, **`24521600@gm.uit.edu.vn`** *(Huỳnh Thị Hồng Thấm — `PetCare Sales`)*, **`24520198@gm.uit.edu.vn`** *(Nguyễn Nam Bình — `PetCare Technician` / `Analyst` / `Sales`)*: Dùng thực hiện phần cá nhân (`C1–C8`), chia phần trình bày video `B11`, và kiểm chứng **phân quyền RBAC** (nút quản trị ẩn, trang cấu hình bị chặn HTTP 403).
2. **Quy tắc che bí mật khi quay video & chụp ảnh (`B5.5`, `B6.3`, `B11c`):**
   - **Tuyệt đối không để lộ** `API Key/Secret`, `Bot Token Telegram`, `Chat ID`, `URL Webhook` thật trong ảnh/video. Giao diện `Cài Đặt Tích Hợp` và `WP Admin` đã tự che dạng `••••`; khi thử API hoặc mở n8n chỉ show màn hình kết quả/thông báo đã che khóa.
3. **Mở sẵn các Tab trình duyệt (copy từng dòng riêng biệt):**
   - **Tab 1 (PetCare CRM):** `http://localhost:8080/desk/petcare-crm`
   - **Tab 2a (WP Admin):** `http://localhost:8090/wp-admin`
   - **Tab 2b (Form Contact Form 7):** `http://localhost:8090/dat-lich-cf7/`
   - **Tab 2c (Cửa hàng WooCommerce):** `http://localhost:8090/shop/`
   - **Tab 3 (n8n Automation):** `http://localhost:5678`
   - **Tab 4 (Telegram):** Nhóm Telegram PetCare

---

## Phần A · Kiểm Tra & Show Mục Cấu Hình Nhóm (`A1–A9` của `De_Bai_Nhom`)

| Mã Đề Bài | Nội dung kiểm tra trên DB | Mở ở đâu trên Giao diện (UI) | Thao tác Show nhanh cho thầy |
|---|---|---|---|
| **A1 · Công ty & Người dùng** | Múi giờ `Asia/Ho_Chi_Minh`, Tiếng Việt, phân quyền, tài khoản sinh viên | • Góc phải trên → **My Settings** (Avatar, Timezone)<br>• Sidebar `Quản Trị & Phân Quyền` → **`Tài Khoản (Users)`**, **`Vai Trò (Roles)`**, **`Phân Quyền (RBAC)`** | Show 4 user `@gm.uit.edu.vn`, chỉnh trực tiếp quyền trên **`Phân Quyền (RBAC)`** (`/desk/permission-manager`) — có hiệu lực đồng bộ cả UI lẫn Backend API; đăng nhập `24521261@gm.uit.edu.vn` để chứng minh giới hạn quyền. |
| **A2 · Sales Team & Pipeline** | ≥ 2 Sales Team (trưởng nhóm, thành viên, target), ≥ 5 Stage, ≥ 5 Tag, Lost Reasons | Sidebar → **`Đội Ngũ Bán Hàng (Sales Team)`** & **`Cơ Hội Bán Hàng`** | Mở `Team Tư Vấn Online` & `Team Tại Quầy & Spa`; mở Kanban/List `PetCare Opportunity` chỉ các giai đoạn (`Prospecting`, `Qualification`, `Proposal`, `Negotiation`, `Closed Won`, `Closed Lost`) và `lost_reason`. |
| **A3 · Email & Giao tiếp** | Gửi email từ Chatter & ghi nhận phản hồi | Mở một **`Cơ Hội Bán Hàng`** → mục **Activity / `+ New Email`** | Chỉ các email cảm ơn / phản hồi trong Chatter và Tag `Khách đã phản hồi` (`Rule A7-6`). |
| **A4 · Dữ liệu chuẩn** | ≥ 30 Contact (`*.example.com`), ≥ 15 Dịch vụ, ≥ 50 Lead/Cơ hội, ≥ 10 Won, ≥ 5 Lost | Sidebar: **`Khách Hàng`**, **`Danh Mục Dịch Vụ`**, **`Khách Tiềm Năng`**, **`Cơ Hội Bán Hàng`** | Mở từng List View để thấy bộ số liệu sạch đúng miền `*.example.com` và phân bổ đều các tháng/team. |
| **A5 · Báo cáo & Pivot** | ≥ 6 báo cáo (CRM + Sales, nhóm theo team, tháng, nhân viên, Pivot 2 chiều) | Sidebar mục **`Báo Cáo & Phân Tích`** (7 báo cáo sẵn có) | Mở **`Pivot Sales Team × Tháng`** (`PetCare Sales Team Pivot`), **`PetCare KPI Overview`**, **`Phân Tích Doanh Thu DV`**; lưu bộ lọc bằng menu Filter/Save. |
| **A6 · Module Tùy biến, Mẫu In, Dashboard** | Model/DocType riêng, Mẫu in PDF có logo, Dashboard | • Sidebar **`Hội Viên & Quyền Lợi`**, **`Đề Xuất Chăm Sóc`**, **`Phản Hồi & Khiếu Nại`**<br>• Nút **Print** trên Phiếu dịch vụ/Thẻ hội viên<br>• Trang chủ **`Tổng Quan PetCare`** | Bấm biểu tượng **Print** trên 1 `Service Visit` / `Customer Membership` để show mẫu in PDF có logo & bảng tổng tiền; mở `/desk/dashboard/PetCare%20CRM` để show Dashboard. |
| **A7 · Automation Rules & Webhook** | ≥ 5 rule (≥ 4 trigger, ≥ 4 action, có domain) + Webhook Lead & Won n8n | **`Trung Tâm API & Rules` → Tab 5 (`Automation Rules (A7/B9)`)** & **`Cài Đặt Tích Hợp`** | Show đủ 7 rule `A7-1`..`A7-7` (On Create, On Update/Stage, After Creation/Last Update, Based on Date Field, On Incoming Message) + Webhook Won/Lead + Chatter Log Note. |
| **A8 · WordPress & WooCommerce** | Form WordPress + WooCommerce (`WC-<số>`, không trùng email, SKU khớp) | `http://localhost:8090/dat-lich-cf7/`, `http://localhost:8090/shop/`, `WP Admin → PetCare CRM` | Show đồng bộ SKU (`Tab 2`), Ánh xạ trường CF7 (`Tab 3`), Nhật ký (`Tab 4`), và trong CRM mở **`Đơn Hàng WooCommerce`**. |
| **A9 · Pipeline sạch** | Cơ hội mở có việc kế tiếp, không quá hạn > 7 ngày, đủ Revenue/Closing, Won/Lost chuẩn | Sidebar → **`Kiểm Tra Pipeline Sạch`** (`PetCare Pipeline Hygiene`) & **`Cơ Hội Bán Hàng`** | Mở báo cáo **`Kiểm Tra Pipeline Sạch`** để chứng minh 0 lỗi quá hạn và đầy đủ `Expected Amount`, `Expected Closing`, `Sales Team`. |

---

## Phần B · Kịch Bản Demo & Quay Video Theo ĐÚNG THỨ TỰ `De_Bai_Nhom` (`B1 → B2 → B5 → B6 → B7 → B8 → B9 → B10 → B11`)

> **Thứ tự bắt buộc trong video B11 (tối đa 15 phút, mọi thành viên đều trình bày một phần):**
> `B1 (Case & Pain point)` → `B2 (Quy trình trên CRM)` → `B5 (API Postman & Webhook n8n/Telegram)` → `B6 (WordPress CF7 & WooCommerce)` → `B7 (Chức năng tùy biến)` → `B8 (Dashboard & Mẫu in)` → `B9 (Test Rule Thỏa/Không thỏa)` → `B10 (Lead Scoring & RFM)`.

### B1 · Giới thiệu Case Study & Pain Point *(~1.5 phút)*
- Trình bày bối cảnh **PetCare Spa & Clinic**, sơ đồ 3+ bộ phận (`Đội Ngũ Bán Hàng`), các pain point và KPI đo bằng con số đối chiếu trên **`Tổng Quan PetCare`** (`/desk/petcare-crm`).

### B2 · Chạy trực tiếp Quy trình CRM từ đầu đến cuối + Cả 2 nhánh Gateway *(~2.5 phút)*
1. **Nhánh 1 (Chốt đơn thành công):**
   - Vào **`Khách Tiềm Năng (Lead)` → `+ Add PetCare Lead`** → tạo Lead mới (tên, SĐT, email `*.example.com`, nguồn, nhu cầu) → bấm **Save** (`Rule A7-1` tự gán `Sales Team` + tạo `ToDo` 24h).
   - Bấm **`Chuyển Đổi Lead`** → tạo Khách hàng, Thú cưng và **`Cơ Hội Bán Hàng`**.
   - Trên **`Cơ Hội Bán Hàng`**: nhập `Expected Amount`, `Expected Closing`, kéo qua **`Proposal`** (`Rule A7-2` tự tạo `ToDo` follow-up) → tạo **`Lịch Hẹn Dịch Vụ`** → viết Comment/Log Note ở Chatter → đánh dấu **`Closed Won`** (`Rule A7-3` tự tạo ToDo CSKH + gửi Email + bắn Webhook).
   - Tạo **`Phiếu Dịch Vụ` (`Service Visit`)** → ghi nhận thanh toán → hoàn tất.
2. **Nhánh 2 (Thất bại & Chăm sóc sau bán):**
   - Trên 1 Cơ hội khác → chuyển **`Closed Lost`** với lý do `Price Too High` (`Rule A7-4` tự gắn tag Re-engage & tạo `ToDo` nuôi dưỡng).
   - Vào **`Phản Hồi & Khiếu Nại` (`PetCare Case`)** → tạo Case → giải quyết (`Resolved`) & cấp bồi thường.

### B5 · Demo API (Postman UI / Postman) & Webhook n8n → Telegram → Chatter *(~2.5 phút)*
1. **Cách tìm Model/Fields & API Keys trên UI (không lộ Secret):**
   - Mở **`Trung Tâm API & Rules` (`/desk/petcare-api-hub`)**:
     - **Tab 3 (`Tra cứu Model & Fields`):** Chọn `PetCare Lead`, `PetCare Opportunity` để show tên field, kiểu dữ liệu và REST endpoint.
     - **Tab 2 (`API Keys & Tài khoản`):** Chỉ cơ chế sinh API Key/Secret theo user (che secret khi quay).
2. **Gọi thử các API (trên **Tab 4 `Trình thử API (Postman UI)`** hoặc app Postman dùng biến Environment loại `secret`):**
   - **Request 1 (`GET` / Đọc danh sách Won):** Chọn API lấy summary/danh sách cơ hội (`get_pipeline_summary` hoặc `get_lead_list`) → bấm **`Gửi Request thử trên UI`** → đối chiếu JSON trả về khớp DB.
   - **Request 2 (`POST` Tạo Lead & Cập nhật):** Chọn `create_lead` (đặt tên `Lead tao tu Postman`) → gửi thành công lấy `lead_id` → chọn `update_opportunity_stage` / cập nhật giá trị & kiểm tra trực tiếp trên giao diện CRM.
   - **Request 3 (Cố ý gây ≥ 1 lỗi & giải thích):** Sửa JSON truyền sai SĐT / thiếu trường bắt buộc / sai token (trên Postman) → bấm Gửi → đọc rõ mã lỗi (`400`/`401`/`403` `ValidationError` / `AuthenticationError`) và giải thích cơ chế bảo vệ của hệ thống.
3. **Webhook Chốt Đơn `PetCare CRM → n8n → Telegram → Ghi ngược Chatter`:**
   - Mở **`Cài Đặt Tích Hợp` → Tab `Webhook n8n & Telegram`**: chỉ URL n8n, `Telegram Chat ID`, nút **`Tải Workflow n8n (Đã điền sẵn)`** và **`Test Webhook Won (n8n)`** *(nhớ che token/URL thật khi dựng video)*.
   - Trên một **`Cơ Hội Bán Hàng`** đang mở → đổi Stage sang **`Closed Won`** → bấm **Save**.
   - **Show đủ 3 bằng chứng:**
     1. Nhóm **Telegram**: nhận tin nhắn chúc mừng có tên cơ hội, khách hàng, doanh thu, phụ trách.
     2. **n8n (`Executions`)**: thấy lượt chạy xanh gồm 3 node (`Webhook` → `Telegram` → `HTTP Request`).
     3. Quay lại **`Cơ Hội Bán Hàng` → mục Activity/Chatter**: hiện dòng **`Đã gửi chúc mừng Telegram: Cơ hội ...`** xuất hiện sau thời điểm chuyển `Closed Won`.

### B6 · Kết nối WordPress (`Contact Form 7`, `WooCommerce`) ↔ PetCare CRM *(~2 phút)*
1. **Show cấu hình kết nối & Bảng ánh xạ trường trên UI:**
   - Mở **WP Admin → `PetCare CRM`**:
     - **Tab 1 (`Kết nối & Bảo mật`):** Bấm **`🔌 Kiểm Tra Kết Nối CRM Ngay`** → hiện hộp xanh báo kết nối thành công.
     - **Tab 2 (`Đồng bộ Dịch vụ ↔ WooCommerce`):** Bấm **`🔄 Đồng Bộ Dịch Vụ Sang WooCommerce Ngay`** → sản phẩm WooCommerce khớp SKU = `service_code`.
     - **Tab 3 (`Ánh xạ Dữ liệu (CF7 → CRM)`):** Show bảng ánh xạ tag Contact Form 7 (`your-name`, `your-phone`, `your-email`, `your-service`, `your-message`) → trường `PetCare Lead`.
   - Mở CRM **`Trung Tâm API & Rules` → Tab 5**: Show bảng **Ánh xạ Trạng thái WooCommerce (`processing`, `completed`, `on-hold`, `pending`, `cancelled`) → Stage CRM**.
2. **Chạy thực tế 2 luồng trên giao diện:**
   - **Contact Form 7 (`http://localhost:8090/dat-lich-cf7/`):** Điền form & Gửi → show **Tab 4 Nhật ký Đồng bộ** trên WP + **`Khách Tiềm Năng (Lead)`** mới có `Source = Contact Form 7 (...)` trên CRM + tin nhắn **Telegram** *(hoặc gửi trên `/dat-lich-tu-van/` có `Source = Website WordPress`)*.
   - **WooCommerce (`http://localhost:8090/shop/`):** Đặt 1 đơn có **≥ 2 dịch vụ** (`Pending`/`On-Hold`) → show trên CRM **`Đơn Hàng WooCommerce`** (`WC-...`, khách không bị trùng email, khớp đúng 2 dòng SKU) và Cơ hội ở **`Proposal`/`Negotiation`** → sang WP Admin **`WooCommerce → Orders`** đổi trạng thái đơn sang **`Processing`** → Cơ hội tự nhảy **`Closed Won`** và nổ **Telegram + Chatter Log Note**.

### B7 · Tùy biến Chức năng Hữu ích *(~2 phút)*
- **Hội viên & Ví (`Thẻ Hội Viên`, `Gói Hội Viên`, `Giao Dịch Ví`):** Tạo/mở **`Phiếu Dịch Vụ`** (`Service Visit`) hoặc **`Cổng Lễ Tân & POS`** (`/`) → chọn khách có thẻ hội viên → hệ thống tự khấu trừ lượt ưu đãi `FREE` / `%` hoặc trừ tiền Ví (và thử bấm nút **`Hủy phiếu & hoàn quyền lợi`** với quyền Quản lý).
- **Care Intelligence (`Đề Xuất Chăm Sóc`):** Bấm **`Chạy phân tích chăm sóc`** → hệ thống phân tích chu kỳ từng thú cưng và sinh cảnh báo `DUE_SOON` / `AT_RISK` / `RENEWAL`.
- **Khiếu nại & Bồi thường Voucher (`Phản Hồi & Khiếu Nại`):** Tạo `PetCare Case` loại `Complaint` → **`Hoàn Tất Xử Lý (Resolve)`** → **`Duyệt & áp dụng bồi thường`** (sinh voucher `PCV-...`) → qua `Service Visit` bấm **`Áp dụng voucher bồi thường`**.

### B8 · Báo cáo, Mẫu in PDF & Dashboard Real-time *(~1.5 phút)*
1. **Mẫu in PDF có logo & bảng tổng tiền:** Mở 1 `Phiếu Dịch Vụ` hoặc `Thẻ Hội Viên` → bấm biểu tượng **In (Print)** → chọn mẫu in `PetCare - Phiếu dịch vụ & thanh toán` để show logo, bảng dịch vụ và dòng tổng tiền.
2. **Dashboard Real-time & Sửa trực tiếp trên UI:**
   - Mở **`Tổng Quan PetCare`** (`/desk/petcare-crm`): chỉ 4 KPI card và 2 biểu đồ (`Xu Hướng Lượt Dịch Vụ`, `Phễu Cơ Hội Bán Hàng`) vừa nhảy số liệu sau đơn WooCommerce.
   - Mở **`Dashboard`** (`/desk/dashboard/PetCare%20CRM`) hoặc **`Dashboard Chart`**: chỉ cho thầy thấy quyền thêm biểu đồ/trường (`Add row`, `Save`).

### B9 · Chứng minh Cấu hình & Kiểm thử Automation Rules trên UI (Thỏa & Không Thỏa Điều kiện) *(~1.5 phút)*
- Mở **`Trung Tâm API & Rules` → Tab 5 (`Automation Rules (A7/B9)`)**:
  1. Show 7 Rule `A7-1`..`A7-7`, chỉnh trực tiếp 1 ngưỡng (VD: đổi ngưỡng `VIP` ở `A7-5` thành `2.000.000` VNĐ) và chỉnh 1 ngưỡng ở bảng **Quy tắc Chăm sóc / SLA / No-Show**.
  2. **Chứng minh 2 trường hợp (theo yêu cầu `B9`):**
     - **Trường hợp THỎA điều kiện:** Tạo Cơ hội `expected_amount = 3.000.000` (`>= 2.000.000`) → hệ thống tự gắn tag **`VIP`** và tạo **ToDo** báo Trưởng nhóm.
     - **Trường hợp KHÔNG THỎA điều kiện:** Tạo Cơ hội `expected_amount = 500.000` (`< 2.000.000`) → mở lại Cơ hội đó chứng minh **không có tag `VIP`** và **không sinh ToDo VIP**.
  3. **Show Rule Tùy biến (`Input → Điều kiện → Output`):** Bấm **`+ Thêm Quy tắc (Input → Điều kiện → Output)`** tạo nhanh 1 rule và bấm **`✨ Tạo Rule Phân Bổ Lead (Không viết code)`** bằng dropdown.

### B10 · Đề xuất Khác biệt: Predictive Lead Scoring & Phân khúc RFM *(~1.5 phút)*
1. Mở Sidebar **`Báo Cáo & Phân Tích` → `RFM & Lead Scoring`** (`PetCare RFM And Lead Scoring`):
   - Show bảng chấm điểm Lead tự động (`Hot` / `Warm` / `Cold`) kèm lý do cộng điểm và hành động gợi ý.
   - Show phân khúc khách hàng **RFM** (`Champions`, `Loyal Customers`, `At-Risk`, `New / Potential`, `Hibernating`) cùng khuyến nghị chiến dịch giữ chân.
2. Mở **`Trung Tâm API & Rules` → Tab 5**: chỉ 4 ô cấu hình ngưỡng `Lead Hot`, `Lead Warm`, `RFM Champions (VNĐ)` và `RFM At-Risk (ngày)` chỉnh trực tiếp không cần code.

---

## Phần C · Hướng Dẫn Thao Tác Phần Cá Nhân (`C1–C8` của `De_Bai_CaNhan`) Cho Từng Thành Viên

> **Quy ước bắt buộc khi từng sinh viên tự thao tác để lấy 30% điểm cá nhân:**
> - Phải đăng nhập bằng **đúng email `@gm.uit.edu.vn` của chính mình** (hệ thống ghi `Owner / Created by` theo user đang đăng nhập).
> - Tên mọi bản ghi cá nhân tạo mới phải kết thúc bằng **` - <MSSV>`** (VD: `Cần tắm Spa - 24521261`).
> - Email khách hàng cá nhân hư cấu dùng đuôi **`@<MSSV>.example.com`** (VD: `linh@24521261.example.com`).
> - Tạo 100% bằng tay trên giao diện, **không xóa dữ liệu**.

| Quy trình | Thao tác trực tiếp trên UI bằng tài khoản `@gm.uit.edu.vn` của bạn | Tự kiểm tra đạt điểm |
|---|---|---|
| **C1 · Hồ sơ & Khách hàng** | 1. Vào **My Settings** đặt Avatar & Timezone `Asia/Ho_Chi_Minh`.<br>2. Vào **`Khách Hàng (Contact)` → `+ Add Contact`**: tạo **≥ 3 khách hàng/công ty** tên kết thúc `- <MSSV>`, email `@<MSSV>.example.com`, SĐT đầy đủ (kèm ≥ 2 liên hệ/người thân gắn với mỗi nhóm khách). | Gõ `<MSSV>` vào ô tìm kiếm `Contact` + lọc `Created By = mình` thấy đủ bản ghi. |
| **C2 · Tiếp nhận Lead** | 1. Vào **`Khách Tiềm Năng (Lead)` → `+ Add PetCare Lead`**: tạo **≥ 6 Lead** (tên `- <MSSV>`, email `@<MSSV>.example.com`, SĐT, Nguồn, gắn ≥ 1 Tag, Salesperson = mình).<br>2. Trên mỗi Lead tạo **1 ToDo / Lịch gọi** (`+` ở Assign/ToDo).<br>3. Bấm **`Chuyển Đổi Lead`** cho **≥ 4 Lead** (≥ 1 Lead gắn với Khách hàng ở C1).<br>4. **2 Lead** còn lại đặt trạng thái `Lost` + chọn lý do thất bại. | Lọc `Created By = mình` trong `PetCare Lead` thấy đủ 6 Lead (4 Converted, 2 Lost). |
| **C3 · Bán hàng Thành công** | Chọn **2 Cơ hội** từ C2: nhập `Expected Amount`, `Expected Closing`, `Priority` → đổi qua ≥ 3 Stage → tạo **`Lịch Hẹn Dịch Vụ`** → ghi **1 Comment/Log note** + gửi **1 Email** ở Chatter → đóng (`Closed`) ≥ 1 ToDo → tạo **`Phiếu Dịch Vụ` (`Service Visit`)** có ≥ 2 dòng dịch vụ/giảm giá & ghi nhận thanh toán → đặt Cơ hội thành **`Closed Won`**. | 2 Cơ hội có `stage = Closed Won`, đủ Chatter, Lịch hẹn, ToDo `Closed` và Phiếu dịch vụ đã thanh toán. |
| **C4 · Thất bại & Nuôi dưỡng lại** | Chọn **1 Cơ hội** khác ở C2: đánh dấu **`Closed Lost`** (nhập lý do thất bại & ghi chú) → mở lại và khôi phục Stage sang `Qualification`/`Proposal` → tạo **ToDo** với hạn **≥ 30 ngày sau** đặt tiêu đề **`Liên hệ lại - <MSSV>`**. | Mở Cơ hội thấy lịch sử từng `Closed Lost` đã khôi phục và có ToDo `Liên hệ lại - <MSSV>` hạn ≥ 30 ngày. |
| **C5 · Bán thêm (Upsell)** | Chọn 1 khách đã mua ở C3 → tạo **1 Cơ hội mới** tên `Bán thêm <dịch vụ> - <MSSV>`, gắn Tag **`Upsell`** → tạo `Service Visit` chứa dịch vụ khách chưa mua ở C3 → chốt **`Closed Won`**. | Cơ hội mới tạo sau đơn C3, có Tag `Upsell` và trạng thái `Closed Won`. |
| **C6 · Chăm sóc sau bán** | Vào **`Phản Hồi & Khiếu Nại` (`PetCare Case`) → `+ Add PetCare Case`**: chọn khách ở C3, tiêu đề `<vấn đề> - <MSSV>`, giao cho chính mình → ghi phản hồi ở Chatter → chuyển trạng thái sang **`Resolved`** (hoặc `Closed`). | Case mang tên kết thúc `- <MSSV>`, có phản hồi ở Chatter và trạng thái đã giải quyết. |
| **C7 · Automation Rule Cá Nhân** | Vào **`Trung Tâm API & Rules` → Tab 5 → `+ Thêm Quy tắc (Input → Điều kiện → Output)`**: đặt tên `Nhắc gọi lead mới - <MSSV>`, Input `PetCare Lead`, Điều kiện `lead_name contains <MSSV>`, Output `tag_and_todo`, Nội dung `Gọi lead mới - <MSSV>` → Lưu rule → tạo 1 Lead mới tên kết thúc `- <MSSV>` để kiểm tra rule tự chạy. | Rule cá nhân đang bật không dùng code; Lead tạo sau tự động có ToDo/Tag chứa `<MSSV>`. |
| **C8 · Lưu bộ lọc cá nhân** | 1. Mở **`Cơ Hội Bán Hàng`**: lọc `Sales Person = mình`, nhóm theo Stage → bấm **`Save Filter`** (chế độ cá nhân) đặt tên `Pipeline của tôi - <MSSV>`.<br>2. Mở **`Phân Tích Doanh Thu DV`** / **`Báo cáo`**: lọc theo mình → lưu bộ lọc tên `Doanh số theo khách hàng - <MSSV>`. | Trong menu Filter bên trái thấy đủ 2 bộ lọc cá nhân mang đuôi `- <MSSV>`. |
