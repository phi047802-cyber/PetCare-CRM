# A1 — Rà soát người dùng và vai trò

## Hiện trạng

- Có 3 tài khoản đang bật: 2 tài khoản System User và 1 Website User.
- Tài khoản System User ngoài Administrator đang được gán nhiều vai trò quản trị chuẩn của Frappe/ERPNext cùng lúc và toàn bộ vai trò nghiệp vụ PetCare. Cấu hình này quá rộng nếu đây là tài khoản nhân viên thông thường.
- Tài khoản Website User hiện không có vai trò được gán.
- Vai trò `PetCare Customer Portal` hiện chưa có quyền DocPerm; cần xác định portal đang dùng cơ chế quyền nào trước khi kết luận đây là lỗi.
- Sáu vai trò PetCare đã có: Front Desk, Technician, Manager, Sales, Analyst và Customer Portal.

## Ma trận vai trò đề xuất để đối chiếu với nhóm

| Chức danh | Vai trò PetCare dự kiến |
| --- | --- |
| Lễ tân | PetCare Front Desk |
| Nhân viên chăm sóc/kỹ thuật | PetCare Technician |
| Tư vấn bán hàng/hội viên | PetCare Sales |
| Quản lý | PetCare Manager |
| Phân tích/báo cáo | PetCare Analyst |
| Khách hàng dùng portal | PetCare Customer Portal |

## Việc cần chốt trước khi sửa phân quyền

Nhóm cần xác nhận mỗi tài khoản đang bật đại diện cho chức danh nào. Chưa thay đổi role assignment để tránh khóa quyền của thành viên hoặc làm sai dữ liệu đăng nhập. Sau khi chốt người–chức danh, chỉ gán vai trò cần thiết và kiểm tra quyền trên các DocType CRM.

## Cấu hình liên quan đã hoàn tất

- Tiền tệ mặc định: `VND`.
- Múi giờ System Settings, mặc định chung và 3 tài khoản đang bật: `Asia/Ho_Chi_Minh`.
- Ngôn ngữ mặc định hệ thống vẫn là English; chưa đổi ngôn ngữ theo từng tài khoản.
- Ảnh System Settings sau khi xác minh: [a1-system-settings.png](evidence/a1-system-settings.png).

## Tài khoản demo kiểm thử quy trình 1

Đã tạo `demo.frontdesk.petcare@example.com` làm System User độc lập, chỉ có role chuẩn `Desk User` và role nghiệp vụ `PetCare Front Desk`. Tài khoản đăng nhập thành công và mở được Workspace PetCare. Tài khoản này phù hợp để quay quy trình đăng ký/gán Membership mà không cần dùng Administrator.

- [Workspace PetCare khi đăng nhập bằng tài khoản lễ tân demo](evidence/frontdesk-demo-workspace.png)
- Mật khẩu demo chỉ được gửi trực tiếp cho người dùng, không lưu trong Git hoặc tài liệu báo cáo.
- Tài khoản System User cũ có quyền rộng và Website User hiện tại được giữ nguyên cho đến khi xác định chủ tài khoản/mục đích.

## Cập nhật kiểm chứng trên site local (14/12/2026)

- Đã đặt ảnh đại diện cho tài khoản lễ tân demo bằng biểu tượng PetCare tại `/assets/petcare_crm/images/petcare-mark.svg`; URL ảnh trả về HTTP 200.
- Tài khoản demo vẫn dùng `en` và múi giờ `Asia/Ho_Chi_Minh`; chưa đổi ngôn ngữ của tài khoản thật khi chưa chốt nhu cầu của nhóm.
- Tài khoản có nhiều quyền quản trị vẫn giữ nguyên để tránh ảnh hưởng người đang sử dụng. Khi trình bày phân quyền, dùng tài khoản lễ tân demo và kiểm tra quyền theo vai trò cụ thể.
