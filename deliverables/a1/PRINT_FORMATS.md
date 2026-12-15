# A1 — Mẫu tài liệu CRM PetCare

Đã tạo 3 mẫu in Jinja trong Frappe, theo dữ liệu thật của các DocType PetCare. Các mẫu dùng chung logo, màu sắc và cách trình bày PetCare; có thể mở ở Print Format trong Desk hoặc chọn khi in từng chứng từ.

| Mẫu | DocType | Thông tin chính |
| --- | --- | --- |
| PetCare - Phiếu đăng ký hội viên | Customer Membership | Khách hàng, thú cưng, gói, thời hạn, trạng thái và quyền lợi còn lại |
| PetCare - Phiếu dịch vụ & thanh toán | Service Visit | Dịch vụ, nhân viên, giá, giảm trừ quyền lợi, số đã trả và trạng thái thanh toán |
| PetCare - Phiếu hẹn chăm sóc | PetCare Appointment | Ngày giờ, khách hàng, thú cưng, dịch vụ, chi nhánh, trạng thái và lưu ý |

Phiếu dịch vụ được ghi rõ là phiếu CRM, không thay thế chứng từ kế toán/hóa đơn thuế.

## Mã nguồn và đồng bộ

- HTML Jinja và CSS: `apps/petcare_crm/petcare_crm/print_formats/`
- Fixture Frappe: `apps/petcare_crm/petcare_crm/fixtures/print_format.json`
- Fixture được khai báo trong `hooks.py` để đồng bộ khi cài/migrate app.

## Minh chứng bản in từ dữ liệu demo

- [Phiếu đăng ký hội viên — ảnh](evidence/print-formats/membership.png) · [PDF](evidence/print-formats/membership.pdf)
- [Phiếu dịch vụ — ảnh](evidence/print-formats/service.png) · [PDF](evidence/print-formats/service.pdf)
- [Phiếu hẹn — ảnh](evidence/print-formats/appointment.png) · [PDF](evidence/print-formats/appointment.pdf)

## Cách mở trong Frappe

1. Vào `http://127.0.0.1:8088/app/print-format` để xem danh sách mẫu.
2. Hoặc mở chứng từ Customer Membership, Service Visit hay PetCare Appointment; chọn Print và chọn mẫu PetCare tương ứng.

Các mẫu đã được nạp trên site local và kiểm tra hiển thị với một bản ghi demo của mỗi DocType.

Ngày 14/12/2026, đã dựng lại image, chạy `bench --site petcare.localhost migrate`, xác nhận ba mẫu có tên tiếng Việt đúng dấu và dọn ba bản trùng bị lỗi dấu từ lần nhập trước. `frappe.get_print` tạo HTML thành công với bản ghi `MEM-2026-00010`, `SV-2026-00025` và `APT-2026-00009`.
