# Frappe PetCare trên Docker (máy cá nhân)

Môi trường này dành cho thử nghiệm local, tách riêng khỏi các container khác. Dữ liệu của site được lưu trong Docker volumes `petcare-frappe-local_sites` và `petcare-frappe-local_db-data`.

1. Mở Docker Desktop và chờ Docker chạy.
2. Tạo file cấu hình local từ mẫu. Thay tất cả mật khẩu mẫu, không commit `.env` (bao gồm hai mật khẩu WordPress nếu chạy demo WordPress):

   ```powershell
   Copy-Item docker-local/.env.example docker-local/.env
   notepad docker-local/.env
   ```

3. Tại thư mục dự án, build image và khởi động:

   ```powershell
   docker compose -f docker-local/compose.yaml up -d --build
   ```

4. Mở `http://127.0.0.1:8088/login` và đăng nhập `Administrator`. Mật khẩu nằm trong `.env` local tại dòng `PETCARE_ADMIN_PASSWORD`.
5. Truy cập `http://127.0.0.1:8088/` hoặc Frappe Desk tại `http://127.0.0.1:8088/app`.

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
