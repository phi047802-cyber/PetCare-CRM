# Đối chiếu 5 mục nhóm trưởng gửi — PetCare local, 15/12/2026

Đây là kết quả trên site `petcare.localhost` chạy tại `http://127.0.0.1:8088`. Dữ liệu demo tập trung ở khách `DEMO A49 - Linh` và thú cưng `PET-2026-00010`. Các tài khoản và khóa tích hợp chỉ nằm trong site local; không đưa mật khẩu hoặc API secret vào Git.

| Mục | Đã làm và kiểm tra | Minh chứng / lưu ý |
| --- | --- | --- |
| Bồi thường | Case `CASE-2026-00003` được quản lý duyệt: cộng 1 lượt Grooming vào thẻ `MEM-2026-00005`, cộng 50.000 VND vào ví qua `MT-2026-00001`, phát voucher 100.000 VND. Voucher đã dùng cho lượt Spa tiếp theo `SV-2026-00026`: giá từ 450.000 xuống 350.000 VND. | [Case trước khi dùng voucher](evidence/case-compensation-issued-2026-12-15.png), [Case sau khi dùng](evidence/case-compensation-used-2026-12-15.png), [phiếu dịch vụ](evidence/visit-voucher-redeemed-2026-12-15.png). Voucher này đã dùng, không thể dùng lại để demo lần nữa. |
| WebSocket / realtime | Frappe phát sự kiện `petcare_case_changed` sau khi Case được lưu; danh sách Case trong trình duyệt tự làm mới khi một phiên khác tạo Case. Đã thử với kết nối Socket.IO có xác thực, `socket_connected=true` và bản ghi mới xuất hiện không reload trang. | `PetCare Case` list JS và `docker-local/compose.yaml`. Hai Case tạm dùng để thử đã được xóa sau phép thử. |
| Múi giờ | System Settings, mặc định site và tài khoản demo đều là `Asia/Ho_Chi_Minh`. Thời điểm áp dụng bồi thường hiện trên Case cùng múi giờ này. | Ảnh Case phía trên; phép so sánh UTC `17:19:52` ngày 14/12 và Việt Nam `00:19:52` ngày 15/12 cho cùng một thời điểm. |
| Cảnh báo phiếu trùng, thẻ hết lượt/hết hạn | POS kiểm tra trước khi tiếp nhận. Đã thử phiếu cùng khách–thú cưng–dịch vụ trong ngày, thẻ hết lượt và thẻ hết hạn; cả ba hiện cảnh báo đúng. Khi bấm tiếp nhận với phiếu trùng, người dùng phải xác nhận. | [Cảnh báo trùng](evidence/pos-duplicate-warning-2026-12-15.png), [hết lượt](evidence/pos-exhausted-warning-2026-12-15.png), [hết hạn](evidence/pos-expired-warning-2026-12-15.png). Phiếu tạm dùng để thử trùng đã được xóa. |
| WordPress → Lead | Trang WordPress local `http://127.0.0.1:8090/?page_id=12` gửi form qua proxy của plugin và tạo Lead `LEAD-2026-00011`, nguồn `Website WordPress`, trạng thái `New` trên Frappe. | [Ảnh form sau khi gửi](../wordpress/evidence/wp-lead-form-success-2026-12-15.png). Xem [cách dựng lại demo](../wordpress/LOCAL_DEMO_SETUP.md). |

## Quy tắc nghiệp vụ bồi thường

- Chỉ Case loại `Complaint` ở trạng thái `Resolved` hoặc `Closed` mới được quản lý duyệt. Lễ tân không có quyền duyệt.
- Có thể chọn một, hai hoặc cả ba hình thức trong cùng một Case. Hoàn lượt và hoàn tiền cần thẻ còn hiệu lực, đúng khách và đúng thú cưng.
- Duyệt lặp trả kết quả đã áp dụng, không cộng lần hai. Khi áp dụng, Case lưu người duyệt, thời điểm, giao dịch ví và bình luận trong timeline.
- Voucher chỉ dùng một lần cho phiếu hoàn tất sau khiếu nại, đúng khách/thú cưng, chưa thanh toán và còn hạn. Phiếu gốc của khiếu nại không dùng được voucher đó.

## Phần cần thao tác khi quay báo cáo

Mở hai cửa sổ Frappe Desk với cùng tài khoản demo: một cửa sổ ở danh sách `PetCare Case`, cửa sổ kia tạo hoặc đổi trạng thái Case để ghi hình danh sách tự cập nhật. Khi muốn quay thao tác dùng voucher trực tiếp, tạo một Case demo mới vì voucher `PCV-CASE-2026-00003` đã được dùng.
