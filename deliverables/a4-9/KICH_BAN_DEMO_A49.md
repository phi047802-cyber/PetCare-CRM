# Kịch bản demo A4.9 trên Frappe local

Đây là dữ liệu giả lập được thêm riêng vào site local ngày 30/11/2026. Không chạy lại script seed tổng vì script đó có thể thay đổi dữ liệu demo khác. Nhóm cần xác nhận tiêu chí chính thức năm nay trước khi nộp.

## Dữ liệu chuẩn bị

- Khách `DEMO A49 - Linh`, thú cưng `DEMO A49 - Milo`.
- Một Lead đã chuyển đổi, một cơ hội đã chốt, thẻ `DEMO A49 - Grooming` và hai lượt Grooming chưa dùng.
- Một lượt Grooming lịch sử 200.000 đồng đang ở trạng thái chưa thanh toán; đây là dữ liệu giả lập, không phải chứng từ đã thu tiền.
- Một đề xuất chăm sóc `DUE_SOON` đang mở.

Mã tạo dữ liệu: `apps/petcare_crm/petcare_crm/patches/v1_0/create_a49_journey_demo.py`. Script chỉ thêm mới; nếu đã tìm thấy khách đánh dấu `DEMO A49 - Linh` thì dừng và không chỉnh sửa dữ liệu đó. Không nhầm bản ghi giả lập với khách thật.

Khi cập nhật app lên một site Frappe khác đã tồn tại, cần sao lưu database và chạy migration để bổ sung trường chống trùng của `PetCare Appointment`, sau đó mới dùng tiếp nhận khách đến trực tiếp. Nếu cần tạo bộ mẫu trên site mới, chạy `bench --site <ten-site> execute petcare_crm.patches.v1_0.create_a49_journey_demo.execute`; kiểm tra tên site trước khi chạy.

## Trình bày

1. Đăng nhập site local `http://127.0.0.1:8088/`. Tìm khách `DEMO A49 - Linh` và kiểm tra thông tin, thú cưng, thẻ, lịch sử và đề xuất. Trong Desk có thể mở Lead và Opportunity liên kết nếu cần giải thích giai đoạn trước khi thành khách.
2. Vào **Tiếp nhận & POS**, chọn khách, thú cưng và dịch vụ `Grooming DEMO A49`; chọn **Tiếp nhận khách đến trực tiếp**. Hệ thống tạo lịch tiếp nhận và phiếu dịch vụ đang thực hiện. Gửi lại cùng yêu cầu trong trường hợp lỗi mạng được thiết kế để dùng lại mã yêu cầu.
3. Tại lịch vừa tạo, chọn **Hoàn tất dịch vụ**, sau đó kiểm tra đúng phiếu, thẻ và số lượt Grooming giảm một. Thành tiền và thanh toán là hai khái niệm khác nhau: thao tác này không ghi nhận đã thu tiền.
4. Vào **Theo dõi Chu kỳ & Nhắc lịch**, tìm đề xuất của khách. Chọn **Nhận theo dõi**, nhập ngày; sau khi thực sự mô phỏng cuộc gọi, chọn **Đã liên hệ** và ghi kết quả. Kiểm tra lịch sử liên hệ trong hồ sơ khách.
5. Chỉ chọn **Đã chuyển đổi** khi nhóm xác định tình huống minh họa đã đáp ứng điều kiện chuyển đổi. Trạng thái này sẽ đóng việc ToDo đang mở của đề xuất.
6. Mở liên kết **Báo cáo KPI trong Frappe**; lọc ngày phù hợp, so sánh số liệu với dữ liệu đầu vào. Bộ lọc ngày áp dụng cho Lead và Service Visit; các mục pipeline, hội viên và đề xuất là số liệu hiện tại/tích lũy.

Mỗi lần demo thao tác thật sẽ thay đổi dữ liệu mẫu. Không bấm hoàn tất lặp để cố tạo lượt mới: sau khi dùng hết quyền lợi, cần tạo thẻ hoặc bộ demo mới theo đúng nghiệp vụ. Không khẳng định đã gửi email/thanh toán nếu chưa có giao dịch thực tế.

## Minh chứng cần bổ sung

- Ảnh hồ sơ, số lượt trước và sau, lịch tiếp nhận, phiếu dịch vụ, việc theo dõi, lịch sử liên hệ và report.
- Bảng số liệu tính tay đối chiếu report; kết quả kiểm thử vai trò và các trường hợp sai/hết hạn/hết lượt.
- Tên nhóm, thành viên và đóng góp thực tế trong hai bản Word dự thảo.
