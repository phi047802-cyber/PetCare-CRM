# Dựng WordPress → PetCare Lead trên Docker local

1. Tạo `docker-local/.env` từ `docker-local/.env.example` và đặt các mật khẩu Frappe, WordPress trong đó. Chạy Frappe bằng `docker compose -f docker-local/compose.yaml up -d` rồi chạy WordPress bằng `docker compose -f docker-local/woocommerce-demo.compose.yaml up -d`.
2. Ở WordPress `http://127.0.0.1:8090`, cài site lần đầu nếu chưa có; kích hoạt plugin **PetCare Lead Capture** đã gắn từ thư mục `deliverables/wordpress/petcare-lead-capture`.
3. Tạo trang WordPress chứa shortcode `[petcare_lead_form]`. Site local hiện tại dùng `http://127.0.0.1:8090/?page_id=12`.
4. Trong Frappe, dùng một **System User tích hợp riêng** có role `PetCare Sales` và API Key/Secret. Vào cấu hình plugin WordPress, đặt CRM URL là `http://petcare-frappe-local-frontend-1:8080` và nhập khóa của user này. URL này là tên container trong mạng Docker, không phải URL trình duyệt.
5. Gửi form trên trang WordPress, ghi lại mã Lead trả về, rồi mở danh sách `PetCare Lead` trên Frappe để đối chiếu mã, trạng thái và nguồn `Website WordPress`.

Site local đã kiểm tra bằng trình duyệt ngày 15/12/2026: Lead `LEAD-2026-00011` được tạo từ form. Ảnh: [wp-lead-form-success-2026-12-15.png](evidence/wp-lead-form-success-2026-12-15.png).

API Secret và mật khẩu demo không nằm trong Compose, mã plugin hoặc tài liệu. File credential tạm trong `scratch/` được Git bỏ qua; khi chuyển máy, tạo lại khóa trên Frappe và nhập vào WordPress Admin.
