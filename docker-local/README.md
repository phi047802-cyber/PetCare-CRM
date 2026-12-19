# Frappe PetCare trên Docker (máy cá nhân)

Môi trường này dành cho thử nghiệm local, tách riêng khỏi các container khác. Dữ liệu của site được lưu trong Docker volumes `petcare-frappe-local_sites` và `petcare-frappe-local_db-data`.

1. Mở Docker Desktop và chờ Docker chạy.
2. Tạo file cấu hình local từ mẫu. Thay tất cả mật khẩu mẫu, không commit `.env` (bao gồm hai mật khẩu WordPress nếu chạy demo WordPress):

   ```powershell
   Copy-Item docker-local/.env.example docker-local/.env
   notepad docker-local/.env
   ```

3. Tại thư mục dự án, build image và khởi động **toàn bộ stack hợp nhất (Frappe PetCare CRM + n8n + WordPress & WooCommerce Store)**:

   ```powershell
   docker compose -f docker-local/compose.yaml up -d --build
   ```

4. Truy cập các giao diện ngay trên trình duyệt:
   - **PetCare CRM Portal & POS:** `http://localhost:8080/` (`Administrator` / `PETCARE_ADMIN_PASSWORD` trong `.env`)
   - **Frappe Desk Workspace:** `http://localhost:8080/desk/petcare-crm`
   - **n8n Automation:** `http://localhost:5678/`
   - **WordPress & Cửa hàng WooCommerce thật:** `http://localhost:8090/` (WP Admin: `http://localhost:8090/wp-admin`)

Tắt các container nhưng giữ dữ liệu:

```powershell
docker compose -f docker-local/compose.yaml stop
```

Xem trạng thái hoặc log:

```powershell
docker compose -f docker-local/compose.yaml ps -a
docker compose -f docker-local/compose.yaml logs --tail=50 backend
```

Compose build image từ `apps/petcare_crm/Dockerfile` và mã nguồn trong repo. Khi cập nhật code, chạy lại `docker compose -f docker-local/compose.yaml up -d --build`. Dữ liệu site được lưu trong Docker volumes, độc lập với image. Không chạy lại seed/reset trên site có dữ liệu cần giữ vì script sẽ xóa hoặc cập nhật các bản ghi demo tương ứng.

Sau khi tạo lại container frontend, liên kết các tài nguyên giao diện cục bộ bằng `docker compose -f docker-local/compose.yaml exec frontend bench build --app petcare_crm`. Bước này không đặt lại dữ liệu site.

`.env` chứa mật khẩu thử nghiệm và được Git bỏ qua. Cổng chỉ mở trên `127.0.0.1`; không dùng cấu hình/mật khẩu này để triển khai công khai. Đây là môi trường thử nghiệm, không khẳng định mọi tính năng đã được nghiệm thu.

## Chuẩn bị máy demo nhóm (làm trên máy sẽ quay video)

Repo chỉ mang **code**; dữ liệu nằm trong database của từng máy. **Không** sao lưu/khôi phục database của người khác sang máy demo: khôi phục sẽ ghi đè và xoá dữ liệu C1–C8 cá nhân trên máy nhận. Thay vào đó, mọi máy chạy cùng một script để có cùng trạng thái dữ liệu demo.

1. Lấy code mới nhất, build, migrate (patch dữ liệu tự chạy ở bước migrate):

   ```bash
   git checkout main && git pull
   docker compose -f docker-local/compose.yaml up -d --build
   docker compose -f docker-local/compose.yaml exec backend bench --site petcare.localhost migrate
   docker compose -f docker-local/compose.yaml exec backend bench --site petcare.localhost clear-cache
   ```

2. Múi giờ (một lần, trước khi tạo dữ liệu demo): Desk → **System Settings → Time Zone = Asia/Ho_Chi_Minh**. Nếu để UTC, giờ trên bản ghi lệch 7 tiếng, quy tắc vắng hẹn chạy trễ 7 tiếng và từ 0h–7h sáng hệ thống vẫn coi là "hôm qua". Bản ghi cũ đã lưu theo UTC sẽ hiển thị lệch sau khi đổi; dữ liệu demo tạo sau đó hiển thị đúng.

3. Chạy script chuẩn bị dữ liệu, **lần đầu chỉ xem trước** (không ghi gì), kiểm tra danh sách in ra rồi mới ghi thật:

   ```bash
   docker compose -f docker-local/compose.yaml exec backend bench --site petcare.localhost execute petcare_crm.demo_prep.prepare_demo
   docker compose -f docker-local/compose.yaml exec backend bench --site petcare.localhost execute petcare_crm.demo_prep.prepare_demo --kwargs "{'dry_run': 0}"
   ```

   Script chỉ sửa dữ liệu seed do Administrator tạo: phiếu cũ chưa thanh toán → đã thanh toán, ghi chú `[Dữ liệu mẫu]` (giữ lại 1 phiếu nợ của bé Bơ để demo nút "Thu tiền mặt"); lịch hẹn quá 2 tiếng → Vắng hẹn + ToDo gọi lại; quét chăm sóc. Chạy lại nhiều lần vẫn an toàn.

4. Trình duyệt: đăng nhập lại, mở DevTools Console chạy `localStorage.clear(); location.reload()` để nạp giao diện mới.

### n8n + Telegram trên máy demo

Bot Telegram và chat_id là của người quay video; mỗi người có thể tự tạo bot trong 2 phút qua @BotFather.

1. **n8n (`http://localhost:5678`):** import `n8n/n8n_petcare_closed_won.json` (Won -> Telegram -> Chatter) và `n8n/n8n_petcare_wordpress_lead.json` (Lead WordPress -> Telegram), gắn credential Telegram của mình và thay `YOUR_TELEGRAM_CHAT_ID`.
2. **Frappe Desk → `Trung tâm API & Fields` (`petcare-api-hub`) → Tab 2 (API Keys):** bấm **`Sinh API Key/Secret mới`** cho `Administrator` và dán vào node HTTP Request của `n8n` (và vào WP Admin → `PetCare CRM`). Không commit key này.
3. Trong mạng Docker hợp nhất, node HTTP Request gọi `http://frontend:8080/api/method/petcare_crm.api.add_opportunity_log_note`.
4. **Cấu hình Webhook ngay trên giao diện (`Cài đặt Tích hợp & Webhook`):** nhập `http://n8n:5678/webhook/petcare-won` và `http://n8n:5678/webhook/petcare-lead`, bấm Lưu và dùng nút **`Test Webhook Won (n8n)`** ngay trên form (không cần gõ `bench set-config`).

5. Kiểm tra: chuyển một cơ hội sang Closed Won → Telegram nhận tin → chatter của cơ hội có dòng "Đã gửi chúc mừng Telegram…".

### Kiểm tra cuối trước khi quay

- [ ] Nút **⚡ Quét chăm sóc ngay** (Care Recommendation) và **⏱ Kiểm tra lịch vắng hẹn** (PetCare Appointment) hiện trên Desk.
- [ ] Danh sách Service Visit hiện "Hoàn thành / Đã hủy", không còn "Bản nháp".
- [ ] DevTools Console không còn lỗi `socket.io … ECONNREFUSED`.
- [ ] Hồ sơ Nguyễn Văn An còn đúng 1 phiếu nợ (bé Bơ) có nút "Thu tiền mặt".
- [ ] Không còn lịch hẹn quá giờ ở trạng thái "Đã đặt".
