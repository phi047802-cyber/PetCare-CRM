# A4.9 — Kế hoạch triển khai và đối chiếu PetCare CRM

**Trạng thái:** bản làm việc, chưa phải hồ sơ nộp. Đối chiếu theo ảnh tiêu chí năm 2025 do nhóm cung cấp; tiêu chí năm nay dành cho Frappe chưa được xác nhận và có thể thay đổi. Tên nhóm, thành viên và phân công cần nhóm tự bổ sung đúng thực tế.

**Cập nhật 30/11/2026:** đã nối lịch hẹn và khách đến trực tiếp → check-in → hoàn tất dịch vụ; tạo dữ liệu giả lập A4.9; kiểm tra hai yêu cầu đồng thời cùng mã và hai phiếu tranh một lượt quyền lợi, lựa chọn thẻ cùng chủ/thú cưng, một số quyền lễ tân và phân tích. Đã sửa lọc ngày, trạng thái lượt dịch vụ, giá bằng 0 và nhãn một số KPI. Chưa nghiệm thu thanh toán và toàn bộ ma trận quyền; các Word/ZIP kèm theo là bản dự thảo.

## 1. Hai đầu việc theo tiêu chí 2025

| Mục | Nội dung trong tiêu chí | Sản phẩm theo tiêu chí |
|---|---|---|
| A4.9.1 | Lập trình/customize CRM: module chức năng hữu ích; ví dụ lưu tương tác mạng xã hội hoặc nhập đơn từ Shopee. | `[Tên module] - Nhóm XX.docx` và ZIP thư mục code. |
| A4.9.2 | Module báo cáo. | `Module Reporting - Nhóm XX.docx` và ZIP thư mục code. |

Đề xuất cho nhóm: chọn **hội viên và chăm sóc khách hàng** làm phạm vi chính của A4.9.1, vì có nghiệp vụ riêng của PetCare và có thể trình bày một luồng liên tục. Chọn **PetCare KPI Overview** làm điểm xuất phát cho A4.9.2. Tích hợp WooCommerce có thể giới thiệu là phần mở rộng liên quan, nếu nhóm thống nhất phạm vi; cần phân biệt với Lead Form WordPress ở A4.8. Việc chấp nhận phạm vi cuối cùng phụ thuộc giảng viên.

## 2. A4.9.1 — Module hội viên và chăm sóc

### Bài toán và phạm vi đề xuất

PetCare cần quản lý gói hội viên, các quyền lợi và theo dõi khách hàng cần chăm sóc lại. Kịch bản dự kiến: tạo gói và quyền lợi → đăng ký hội viên cho khách → ghi nhận lượt dịch vụ/sử dụng quyền lợi → theo dõi đề xuất chăm sóc. Mỗi bước phải được chạy và đối chiếu thực tế trước khi khẳng định luồng hoạt động hoàn chỉnh.

### Dấu vết trong mã nguồn

- `apps/petcare_crm/petcare_crm/petcare_crm/doctype/membership_plan/`: DocType gói hội viên.
- `apps/petcare_crm/petcare_crm/petcare_crm/doctype/customer_membership/`: DocType hội viên của khách hàng.
- `apps/petcare_crm/petcare_crm/petcare_crm/doctype/benefit_redemption_ledger/`: ghi nhận sử dụng quyền lợi.
- `apps/petcare_crm/petcare_crm/petcare_crm/doctype/service_visit/`: lượt dịch vụ.
- `apps/petcare_crm/petcare_crm/petcare_crm/doctype/care_recommendation/` và `apps/petcare_crm/petcare_crm/utils/care_pattern_service.py`: đề xuất và logic chăm sóc.
- `apps/petcare_crm/petcare_crm/tests/test_membership_lifecycle_mock.py` và `test_care_intelligence_mock.py`: các kịch bản kiểm thử giả lập liên quan.
- Các file JSON DocType, controller Python và JavaScript là dấu vết của cách xây dựng trên Frappe; tồn tại trong mã nguồn không đồng nghĩa đã kiểm chứng toàn bộ tính năng trên site thật.

### Nội dung file Word cần hoàn thiện

1. Bìa: tên module, môn học, nhóm, thành viên và công việc thực tế của từng người.
2. Bài toán, đối tượng sử dụng và lợi ích đối với PetCare.
3. Phạm vi, dữ liệu đầu vào/đầu ra và quy trình nghiệp vụ; minh họa quan hệ giữa khách, thú cưng, gói, hội viên, lượt dịch vụ và đề xuất chăm sóc.
4. Thiết kế trên Frappe: tên DocType, các trường quan trọng, vai trò, controller/API liên quan và vị trí code; mô tả đúng những gì đã kiểm tra.
5. Hướng dẫn cài và thao tác, dữ liệu mẫu, các trường hợp thành công và không hợp lệ.
6. Kết quả kiểm thử, ảnh màn hình thực tế, giới hạn và hướng phát triển; không dùng ảnh giả lập làm ảnh hệ thống thật.

### Kiểm thử trước khi nộp

- Tạo gói và đăng ký hội viên; kiểm tra khách và thú cưng liên kết đúng.
- Ghi nhận sử dụng quyền lợi hợp lệ, kiểm tra số lượt/số tiền và lịch sử thay đổi; thử quyền lợi hết lượt, hết hạn và liên kết sai khách.
- Tạo dữ liệu lịch sử chăm sóc và đối chiếu đề xuất với dữ liệu nguồn; xác định rõ điều kiện tạo và trạng thái đề xuất.
- Kiểm tra phân quyền các vai trò liên quan, làm mới trang và xem dữ liệu có còn sau khi lưu.
- Đối chiếu giao diện tùy biến với dữ liệu thật trên Frappe; ghi lại bước nào chưa nối hoặc chưa hỗ trợ.

## 3. A4.9.2 — Module Reporting

### Hiện trạng code

- `apps/petcare_crm/petcare_crm/petcare_crm/report/petcare_kpi_overview/`: khai báo Script Report, bộ lọc giao diện và hàm `execute` của Frappe.
- `apps/petcare_crm/petcare_crm/utils/analytics_service.py`: tính chỉ số lead, pipeline, hội viên, lượt dịch vụ và đề xuất chăm sóc. Report hiển thị một tập các chỉ số tổng hợp này.
- `apps/petcare_crm/petcare_crm/tests/test_security_and_reporting_mock.py`: có kiểm thử tính toán với dữ liệu giả lập; không thay thế kiểm thử truy vấn và phân quyền trên Frappe thật.
- Report JSON khai báo các vai trò `System Manager`, `PetCare Manager`, `PetCare Analyst`; cần kiểm tra quyền truy cập thực tế của từng vai trò và dữ liệu tổng hợp.

### Danh sách đối chiếu báo cáo (các vấn đề ban đầu và trạng thái)

1. **Lọc ngày bị ghi đè:** đã sửa điều kiện hai đầu; đã đối chiếu tổng Lead và lượt dịch vụ theo khoảng ngày với database. Cần thử thêm toàn bộ ranh giới và dữ liệu lớn.
2. **Phạm vi ngày chưa nhất quán:** dashboard truyền khoảng ngày cho lead và lượt dịch vụ; pipeline, hội viên và chăm sóc hiện không nhận khoảng ngày. Cần quyết định và giải thích rõ chỉ số theo kỳ hay ảnh chụp hiện tại.
3. **Định nghĩa lượt và doanh thu:** đã sửa chỉ tính `Completed` và gọi là giá trị sau giảm giá; vẫn cần đối chiếu nghiệp vụ thanh toán thực tế.
4. **Giá trị 0:** đã phân biệt giá cuối bằng 0 với giá trị thiếu trong tổng dịch vụ và so sánh chi nhánh; có kiểm thử giả lập và giao dịch miễn phí trên Frappe.
5. **Độ đầy đủ dữ liệu:** đã chỉ rõ `limit_page_length=0` cho truy vấn báo cáo; cần thử với tập lớn hơn giới hạn mặc định và đánh giá hiệu năng.
6. **Phân quyền:** các truy vấn tổng hợp dùng `ignore_permissions=True`. Cần kiểm tra phạm vi truy cập thực tế và chủ đích nghiệp vụ, nhất là khi dữ liệu báo cáo tổng hợp nhiều DocType.
7. **Chỉ số chăm sóc:** đã đổi nhãn thành số bản ghi đề xuất và nêu phạm vi trạng thái; cần đối chiếu công thức với nhu cầu của nhóm.
8. **Khả năng chạy thật:** đã mở report và đối chiếu một số tổng với database trên Frappe; cần kiểm tra xuất báo cáo, dữ liệu trống, phân quyền đầy đủ và lưu ảnh.

### Nội dung file Word cần hoàn thiện

1. Mục đích báo cáo, người dùng, nguồn dữ liệu và quyết định nghiệp vụ hỗ trợ.
2. Bảng định nghĩa từng KPI thực sự đưa vào bản nộp: công thức, đơn vị, điều kiện lọc, thời điểm/khoảng thời gian và ví dụ đối chiếu.
3. Thiết kế Script Report: DocType nguồn, bộ lọc, phân quyền, file Python/JSON/JS và các phụ thuộc.
4. Hướng dẫn mở, lọc và đọc kết quả; ảnh chụp và số liệu lấy từ lần chạy thực tế.
5. Các kịch bản kiểm thử, kết quả đối chiếu tay, hạn chế và hướng phát triển.

## 4. Dữ liệu, kiểm thử và minh chứng

- Tạo dữ liệu demo có thể giải thích: khách hàng, thú cưng, gói, hội viên, dịch vụ, lead và đề xuất chăm sóc; có các trường hợp nằm trong/ngoài khoảng ngày, đã hủy, đã hoàn tất và giá cuối bằng 0.
- Lập bảng số liệu đầu vào và kết quả kỳ vọng để tự tính tay một số KPI, rồi so với report trên Frappe. Không dùng dữ liệu cá nhân thật nếu không được phép.
- Kiểm tra site còn hoạt động, app được cài và migration hoàn tất; chụp bằng chứng từ hệ thống thật sau khi các lỗi được xử lý.
- Kết quả chạy ngày 30/11/2026: `python apps/petcare_crm/petcare_crm/tests/run_all_tests.py` báo 210/210 kịch bản đạt. Bộ này có sử dụng giả lập; các thử nghiệm Frappe/MariaDB được nêu riêng, chưa chứng minh tích hợp WooCommerce thật.

## 5. Thứ tự thực hiện và bàn giao

1. Nhóm thống nhất phạm vi A4.9.1, người phụ trách và xác nhận tiêu chí năm nay khi có thông báo.
2. Sửa các sai lệch báo cáo đã liệt kê, bổ sung kiểm thử có ý nghĩa và rà lại luồng hội viên/chăm sóc.
3. Chạy thử trên Frappe với dữ liệu mẫu; đối chiếu kết quả, quyền và lưu bằng chứng thật. Nếu có lỗi, sửa và chạy lại.
4. Hoàn thiện hai file Word theo kết quả thực tế; điền tên nhóm, thành viên, đóng góp và giới hạn còn lại.
5. Đóng gói ZIP code cho từng mục theo phạm vi đã chọn; kiểm tra phụ thuộc, hướng dẫn cài và loại mật khẩu, khóa, dữ liệu cá nhân, cache và môi trường cục bộ. Mở thử ZIP để kiểm tra.
6. Đối chiếu lại tên file và tiêu chí chính thức trước khi nộp. Không push GitHub khi chưa có yêu cầu của người dùng.
