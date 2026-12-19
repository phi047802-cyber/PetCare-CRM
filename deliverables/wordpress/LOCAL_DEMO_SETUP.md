# Dựng Hệ Thống Hợp Nhất: PetCare CRM + n8n + WordPress & WooCommerce Thật

1. Tạo `docker-local/.env` từ `docker-local/.env.example` và đặt đầy đủ mật khẩu Frappe, WordPress DB và WordPress Admin (`PETCARE_WP_ADMIN_USER`, `PETCARE_WP_ADMIN_PASSWORD`).
2. Khởi động toàn bộ stack hợp nhất bằng **một lệnh duy nhất**:
   ```powershell
   docker compose -f docker-local/compose.yaml up -d --build
   ```
   Hệ thống sẽ tự khởi tạo:
   - **PetCare CRM (Frappe):** `http://localhost:8080` (Desk: `http://localhost:8080/desk/petcare-crm`)
   - **n8n Automation:** `http://localhost:5678`
   - **WordPress + WooCommerce Store thật:** `http://localhost:8090` (WP Admin: `http://localhost:8090/wp-admin`)
3. Chạy `bench migrate` nếu nâng cấp từ phiên bản cũ để nạp DocType `PetCare Integration Settings`, `WooCommerce Order Item`, và Page `petcare-api-hub`:
   ```powershell
   docker compose -f docker-local/compose.yaml exec backend bench --site petcare.localhost migrate
   docker compose -f docker-local/compose.yaml exec backend bench --site petcare.localhost clear-cache
   ```
4. **Cấu hình 100% trên giao diện (không cần dòng lệnh):**
   - **Trên PetCare CRM (`http://localhost:8080/desk/petcare-crm`):**
     1. Mở **`Trung tâm API & Fields`** → Tab **2. API Keys & Tài khoản** → bấm **`Sinh API Key/Secret mới`** cho user tích hợp (ví dụ `Administrator` hoặc `PetCare Sales`) và sao chép.
     2. Mở **`Cài đặt Tích hợp & Webhook`** → Tab **WordPress & WooCommerce** → bấm **`Sinh Woo Secret mới`** ở menu **Bảo mật & Khóa** và sao chép Secret.
     3. Sang Tab **Webhook n8n & Telegram** → nhập URL n8n (`http://n8n:5678/webhook/petcare-won` và `http://n8n:5678/webhook/petcare-lead`) → Lưu → bấm **`Test Webhook Won (n8n)`** / **`Test Webhook Lead (n8n)`** ngay trên form.
   - **Trên WordPress Admin (`http://localhost:8090/wp-admin` → `PetCare CRM`):**
     1. Tab **1. Kết nối & Bảo mật**: kiểm tra URL `http://frontend:8080`, dán **Frappe API Key**, **Frappe API Secret**, **WooCommerce Webhook Secret** → bấm **Lưu Cấu Hình Kết Nối** → bấm **`🔌 Kiểm Tra Kết Nối CRM Ngay`** (phải hiện thông báo xanh).
     2. Tab **2. Đồng bộ Dịch vụ ↔ WooCommerce**: bấm **`🔄 Đồng Bộ Dịch Vụ Sang WooCommerce Ngay`** để đồng bộ toàn bộ `PetCare Service` (`SRV-GROOM`, `SRV-SPA`, `SRV-VACCINE`, `SRV-CHECKUP`) sang sản phẩm WooCommerce khớp SKU.
5. **Kiểm tra thực tế trên giao diện Web thật:**
   - Mở `http://localhost:8090/dat-lich-tu-van/` (trang WordPress thật chạy `[petcare_lead_form]`) → gửi thông tin → kiểm tra `LEAD-...` trên Frappe CRM, Telegram (n8n), và Tab **3. Nhật ký Đồng bộ** trong WP Admin.
   - Mở `http://localhost:8090/shop/` → thêm ≥ 2 sản phẩm vào giỏ → sang `http://localhost:8090/checkout/` → nhập thông tin khách + **Tên/Loài/Giống thú cưng** → Đặt hàng → kiểm tra bản ghi `WooCommerce Order Sync` (có bảng SKU khớp `PetCare Service`), `Contact`, `Pet`, `PetCare Opportunity` trên Frappe CRM.
