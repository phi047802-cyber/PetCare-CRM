# Kiểm tra nối luồng hội viên và chăm sóc

Ngày kiểm tra: 14/12/2026. Môi trường: Frappe v15/MariaDB trong Docker local.

## Thay đổi

- Trong cơ hội `Closed Won`, nút **Hành Động → Tạo Thẻ Hội Viên** mở hộp chọn gói và gọi API đăng ký chung với giao diện PetCare. Quyền lợi và thời hạn lấy từ gói; thao tác chưa thu tiền.
- Backend kiểm tra quyền tạo hội viên, quyền sửa cơ hội, trạng thái cơ hội và thú cưng thuộc đúng khách. Timeline của cơ hội và thẻ có liên kết qua lại.
- Đăng ký kiểm tra trùng bằng locking read trong cùng giao dịch; đồng bộ CRM từ đăng ký không tự commit giữa chừng.
- Quản lý có nút **Chạy phân tích chăm sóc** ở danh sách Care Recommendation và tab theo dõi chăm sóc của PetCare.
- Quét thủ công dùng cùng `CareEngineAutomation.run_care_scan` với lịch hằng ngày, gồm tạo nhiệm vụ và kiểm tra nhiệm vụ đang mở.
- Kết quả hiển thị số tạo mới, cập nhật, nhiệm vụ và lỗi; cập nhật đề xuất cũ không được tính thành tạo mới. Quét lấy đầy đủ danh sách thú cưng, gồm trường hợp trên 20 thú cưng.
- API chạy toàn bộ automation hằng ngày sử dụng ngày kiểm tra được truyền vào.

## Kết quả kiểm tra

| Kiểm tra | Kết quả |
|---|---|
| 8 ca hồi quy trên Frappe/MariaDB thật trong `test_membership_care_journey_live.py` | Đạt |
| 11 ca kiểm tra schema, API, RBAC và tài liệu API | Đạt |
| 9 ca hồi quy automation dùng mock | Đạt |
| Trình duyệt: từ cơ hội tạo thẻ và mở thẻ có 4 lượt quyền lợi | Đạt; gọi API thật |
| Trình duyệt: nút phân tích trên Desk và PetCare gọi POST, hiển thị phản hồi và tải lại | Đạt; phản hồi quét được mock để không thay đổi dữ liệu khách demo |

8 ca database gồm: đăng ký và liên kết timeline; chặn Lost/thiếu thú cưng; chặn sai chủ; chặn thiếu quyền; quét thủ công và lịch chạy không tạo trùng đề xuất/nhiệm vụ; quét 21 thú cưng; báo lỗi một phần; truyền đúng ngày cho automation.

Dữ liệu nghiệp vụ trong các ca database được rollback. Dữ liệu tạm dùng kiểm tra trình duyệt đã được xóa. Email chào mừng và đồng bộ CRM được mock trong các ca database; không dùng kết quả này làm minh chứng gửi email thật.

## Thao tác xem trên máy demo

1. Mở một **PetCare Opportunity** có khách và thú cưng; lưu trạng thái **Closed Won**.
2. Chọn **Hành Động → Tạo Thẻ Hội Viên**, chọn gói, bấm **Đăng ký**.
3. Kiểm tra gói, ngày hiệu lực, quyền lợi và timeline trên thẻ vừa mở. Nếu thú cưng đã có gói đang hoạt động, hệ thống sẽ chặn đăng ký trùng.
4. Bằng tài khoản quản lý, vào **Care Recommendation** hoặc tab **Theo dõi chăm sóc** trên PetCare và chọn **Chạy phân tích chăm sóc**.
5. Chạy lại để đối chiếu số cập nhật và nhiệm vụ đang mở. Không có lịch sử đủ điều kiện thì số đề xuất mới có thể bằng 0.

Phạm vi kiểm tra này chưa xác nhận cấu hình Notification/Assignment Rule, gửi email thật hoặc n8n/Telegram. Các mục đó cần minh chứng riêng trước khi ghi là hoàn tất trong báo cáo.
