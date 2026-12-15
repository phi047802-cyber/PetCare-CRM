# Kịch Bản Tập Demo — PetCare CRM

> **Thời lượng mục tiêu:** 12–15 phút (khớp đúng thứ tự B11 trong `De_Bai_Nhom.pdf`)  
> **Môi trường:** `http://localhost:8080` · Tài khoản quản trị: `Administrator`

---

## 0. Chuẩn bị 1 phút trước khi quay

1. Mở sẵn **3 tab trình duyệt** (đã đăng nhập `Administrator`):
   - **Tab 1 — Web Portal & POS:** `http://localhost:8080/`
   - **Tab 2 — Frappe Desk Workspace:** `http://localhost:8080/desk/petcare-crm`
   - **Tab 3 — Form WordPress Lead Demo:** `http://localhost:8080/wordpress-lead-demo`
2. Bật chế độ không lộ thanh bookmark cá nhân; **tuyệt đối không để lộ API Key, Bot Token, Chat ID hoặc Webhook URL thật** trên màn hình.
3. Mở sẵn **Postman** (với Environment dùng biến `{{api_key}}` dạng secret) nếu quay phần gọi API trực tiếp.

---

## 1. Lộ trình demo 7 phần (14 phút)

### Phần 1 · Giới thiệu Case & Tổng quan hệ thống (B1, A1) — `1 phút 30 giây`
- **Mở:** Tab 2 (`http://localhost:8080/desk/petcare-crm`).
- **Thao tác:**
  1. Chỉ nhanh 4 thẻ KPI đầu trang, 2 biểu đồ (`Xu Hướng Lượt Dịch Vụ`, `Phễu Cơ Hội Bán Hàng`) và các nhóm nghiệp vụ.
  2. Mở nhanh `User` (`13` tài khoản, phân vai trò `PetCare Manager / Sales / Front Desk / Analyst`) và `PetCare Sales Team` (`Team Tư Vấn Online`, `Team Tại Quầy & Spa` có trưởng nhóm, thành viên & chỉ tiêu).
- **Ý chính cần nói:** Bài toán của PetCare (quản lý khách, thú cưng, gói hội viên, quên lịch chăm sóc định kỳ) và cách hệ thống giải quyết bằng Frappe CRM + Web Portal POS.

---

### Phần 2 · Quy trình CRM điển hình từ đầu đến cuối (B2, A2, A9) — `2 phút 30 giây`
- **Mở:** Tab 2 → `PetCare Lead` → `PetCare Opportunity` → `Kiểm tra chất lượng Pipeline`.
- **Thao tác:**
  1. Mở danh sách `PetCare Lead` (`30` bản ghi), chỉ rõ nguồn Lead và trạng thái.
  2. Mở `PetCare Opportunity` (`26` bản ghi), mở mẫu `OPP-2026-00033` (Proposal) để thấy: doanh thu dự kiến, xác suất, doanh thu có trọng số, ngày dự kiến chốt, Sales Team và ToDo kế tiếp.
  3. Mở nhanh 1 cơ hội `Closed Lost` (`OPP-2026-00035`) để chỉ lý do thất bại (nhánh thứ 2 của gateway).
  4. Mở báo cáo **`Kiểm tra chất lượng Pipeline`** (`PetCare Pipeline Hygiene`) → chỉ kết quả đạt chuẩn **100%** (`0` quá hạn >7 ngày, `0` thiếu trường dự báo, `0` lỗi cơ hội đã đóng).

---

### Phần 3 · API, Automation & Webhook n8n/Telegram (B5, A7, B9) — `2 phút`
- **Mở:** Postman + Tab 2 (`/desk/webhook`, `/desk/assignment-rule`).
- **Thao tác:**
  1. **Postman:** Chạy lần lượt 3 request (`search_read` cơ hội Won → `create` + `write` tạo/sửa Lead → 1 request cố ý sai field hoặc thiếu token để giải thích mã lỗi).
  2. **Desk Automation:**
     - Mở `/desk/assignment-rule` → chỉ rule **`Phân bổ Lead tự động PetCare`** (Round Robin cho Lead mới).
     - Mở `/desk/webhook` → mở **`PetCare-Closed-Won-n8n-Telegram`** (`PetCare Opportunity` → `on_update`, điều kiện `doc.stage == 'Closed Won'`, payload JSON bắn sang n8n để nhắn Telegram và ghi comment xác nhận lên cơ hội).

---

### Phần 4 · Tích hợp WordPress & WooCommerce (B6, A8) — `2 phút`
- **Mở:** Tab 3 (`http://localhost:8080/wordpress-lead-demo`) + Tab 2 (`/desk/petcare-lead`, `/desk/woocommerce-order-sync`).
- **Thao tác:**
  1. Trên Tab 3, điền thử 1 khách hàng hư cấu (email dạng `ten@petcare.example.com`, SĐT `09xxxxxxxx`), bấm **Gửi Thông Tin Đặt Lịch Ngay** → nhận mã `LEAD-2026-...`.
  2. Quay lại Tab 2 → `PetCare Lead` → F5 để thấy Lead vừa tạo xuất hiện ngay với nguồn **`Website WordPress`**.
  3. Mở `/desk/woocommerce-order-sync` → mở đơn **`WC-2026-1001`** (`950.000 đ`) và **`WC-2026-1002`** (`620.000 đ`), chỉ rõ khớp email khách hàng và mã SKU dịch vụ.

---

### Phần 5 · Chức năng tùy biến: POS, Hội viên, Care & Bồi thường (B7, A3, A6) — `3 phút`
- **Mở:** Tab 1 (`http://localhost:8080/`) + Tab 2 (`/desk/petcare-case/CASE-2026-00008`).
- **Thao tác trên Web Portal (Tab 1):**
  1. **Tab Hồ sơ & Hội viên:** Chọn khách **`Nguyễn Văn An`** → xem thú cưng **`Bơ (Corgi)`**, thẻ **`MEM-2026-00865`**, quyền lợi còn lại, số dư ví và lịch sử dịch vụ.
  2. **Tab Tiếp nhận & POS:** Chọn `Nguyễn Văn An` → `Bơ` → dịch vụ `Spa & Tắm Thảo Dược` → chỉ dòng kiểm tra quyền lợi tự động (`preflight`) báo thẻ có lượt khả dụng và cảnh báo nếu trùng phiếu trong ngày.
  3. **Tab Care Telemetry:** Chỉ các cảnh báo chu kỳ (`AT RISK`, `DUE SOON`, `Renewal`) được tính theo thuật toán EWMA.
  4. **Tab Điều hành & Outbox:** Chỉ **2 bản ghi Outbox** (`EMAIL` + `ZALO_ZNS`), mở nhanh modal **Gửi Email & Thông báo** để thấy mẫu tin tự động điền sẵn hotline `1900-6868`.
- **Thao tác trên Desk (Tab 2):**
  5. Mở `/desk/petcare-case/CASE-2026-00008` → chỉ phần **Bồi thường sau dịch vụ** (hoàn `1` lượt `Grooming`, cộng ví `50.000 đ`, voucher `100.000 đ`) và nút **`Duyệt & áp dụng bồi thường`** dành riêng cho Quản lý. *(Nếu muốn bấm duyệt thật khi quay, nhớ tạo thêm 1 Case bản sao để giữ bản sạch cho lần tập sau).*

---

### Phần 6 · Báo cáo, Dashboard & Mẫu in PDF (B3, B4, B8, A5) — `2 phút`
- **Mở:** Tab 2 (`http://localhost:8080/desk/petcare-crm`).
- **Thao tác:**
  1. Mở **`Báo cáo KPI`** (`PetCare KPI Overview`) → đổi bộ lọc `Sales Team` sang `Team Tư Vấn Online` để chứng minh số liệu và biểu đồ cập nhật động.
  2. Mở **`Pivot Sales Team × Tháng`** (`PetCare Sales Team Pivot`) → chỉ bảng chéo 2 chiều và biểu đồ xu hướng theo tháng.
  3. Mở **`Giá trị Vòng đời (CLV)`** (`PetCare Customer Lifetime Value`) → chỉ tổng CLV và phân nhóm khách hàng.
  4. **Mẫu in PDF:**
     - Mở `/desk/print/Customer%20Membership/MEM-2026-00865` → xem **`Sao Ke The Hoi Vien`** (logo, bảng quyền lợi, dòng tổng).
     - Mở `/desk/print/Service%20Visit/SV-2026-01445` → tự động ra mẫu **`PetCare - Phiếu dịch vụ & thanh toán`**.

---

### Phần 7 · Đề xuất khác biệt (B10) — `1 phút`
- **Mở:** Tab 2 → **`Phân khúc RFM & Chấm điểm Lead`** + Tab 1 (`Sổ QR`).
- **Thao tác:**
  1. Trên báo cáo `PetCare RFM And Lead Scoring`: xem chế độ **Phân khúc khách hàng (RFM)** (`Champions / Loyal / At-Risk`) → chuyển bộ lọc sang **Chấm điểm Lead (Lead Scoring)** (`Hot / Warm / Cold`, điểm 0–100 kèm giải thích lý do).
  2. Quay lại Tab 1 → bấm nút **`Sổ QR`** trên hồ sơ bé `Bơ` → hiện **Sổ Y Tế Thú Cưng Điện Tử (Pet Passport)** kèm mã QR và nút in.

---

## 2. Mẹo để demo mượt & không bị lỗi lúc quay

- **Bấm trực tiếp từ Workspace:** Cả `Radar Giữ chân & Rủi ro` và `Phân khúc RFM & Chấm điểm Lead` đều đã sửa link, mở trực tiếp trên Workspace không cần tìm ở Sidebar.
- **Không bấm nút gửi thật ở Webhook demo:** 2 Webhook trên Desk đang trỏ domain nội bộ `https://n8n.petcare-demo.local/...` để minh họa cấu hình an toàn. Khi cần quay cảnh Telegram nhận tin thật, chỉ cần thay URL bằng Production URL của n8n.
- **Nếu cần Reset dữ liệu sau khi tập:** Giữ nguyên dữ liệu gốc bằng cách không xóa `Nguyễn Văn An`, `MEM-2026-00865`, `SV-2026-01445`, `OPP-2026-00033`.
