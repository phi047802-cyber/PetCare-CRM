# A1 — Tên và nhận diện PetCare

## Đã thực hiện

- Đặt tên hiển thị hệ thống là **PetCare** trong Frappe Website Settings và System Settings.
- Tạo logo vector PetCare (dấu chân thú cưng màu xanh ngọc, wordmark PetCare) và biểu tượng vuông dùng cho Desk/favicon.
- Áp dụng logo vào Website Settings, thanh điều hướng Desk, favicon và tiêu đề trang PetCare.
- Dựng lại image Docker từ mã nguồn hiện tại để logo mới được phục vụ bởi giao diện local.
- Chuẩn hóa múi giờ hệ thống, mặc định chung và cả 3 tài khoản đang bật thành `Asia/Ho_Chi_Minh`.
- Kiểm tra tiền tệ mặc định hiện có là `VND`; giữ ngôn ngữ hệ thống `English` để không đổi ngôn ngữ giao diện ngoài ý muốn.

## Minh chứng giao diện

- [Trang PetCare](evidence/petcare-branding-home.png)
- [Đăng nhập Frappe](evidence/petcare-branding-frappe-login.png)
- [Frappe Desk sau đăng nhập](evidence/petcare-branding-frappe-desk.png)
- [System Settings: Vietnam, VND và Asia/Ho_Chi_Minh](evidence/a1-system-settings.png)

## Tiền tệ, múi giờ và người dùng

- Tiền tệ mặc định: `VND` (đã có sẵn).
- Múi giờ System Settings, mặc định chung và cả 3 tài khoản đang bật: `Asia/Ho_Chi_Minh`.
- Ngôn ngữ mặc định vẫn là English để không đổi giao diện Desk đột ngột.
- Kết quả rà tài khoản/role và việc cần chốt trước khi sửa quyền: [USER_ROLE_AUDIT.md](USER_ROLE_AUDIT.md).
- Ba mẫu tài liệu CRM và ảnh/PDF minh chứng: [PRINT_FORMATS.md](PRINT_FORMATS.md).

## Tài sản logo

- `apps/petcare_crm/petcare_crm/public/images/petcare-logo.svg`
- `apps/petcare_crm/petcare_crm/public/images/petcare-mark.svg`

## Phạm vi cần ghi đúng trong báo cáo

Site hiện cài Frappe Framework và app PetCare CRM, chưa cài ERPNext nên chưa có DocType `Company`. Vì vậy đây là tên/nhận diện hiển thị của hệ thống PetCare; chưa phải hồ sơ pháp nhân trong Company. VND được đặt làm tiền tệ mặc định ở System Settings. Ngôn ngữ vẫn là English; cần rà hỗ trợ song ngữ riêng.
