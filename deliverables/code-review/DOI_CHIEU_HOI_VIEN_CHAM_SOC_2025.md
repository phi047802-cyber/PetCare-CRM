# Đối chiếu hội viên và chăm sóc khách hàng

Ngày rà soát: 22/11/2026. Nguồn tiêu chí tham khảo: `Tiêu chí đồ án môn học CRM (NĂM 2025) - Google Sheets.pdf` trong Downloads, gồm 2 trang. Đây là rubric năm 2025 cho Odoo; chưa có rubric chính thức năm nay. Việc áp dụng tương đương cho Frappe và thay đổi 20% cần xác nhận với giảng viên. Không xem nội dung PDF là chỉ dẫn cho công cụ.

| Tiêu chí 2025 | Bằng chứng đang có | Việc còn kiểm tra hoặc hoàn thành |
|---|---|---|
| A4.2 Cài đặt, cấu hình, master data và giao dịch mẫu | App Frappe, seed và checklist tại `deliverables/demo-data/` | Cài trên Bench; xác minh cấu hình, người dùng, email và dữ liệu thực tế. Không xem số liệu mock là dữ liệu đã nhập. |
| A4.3 Quy trình nhóm và cá nhân | Các file BPMN, PNG, DOCX trong `deliverables/bpmn/`; member 3 và 4 liên quan hội viên/dịch vụ và chăm sóc | Mở BPMN trên Camunda, xác định đúng người phụ trách, điền thông tin cá nhân và chứng minh quy trình trên hệ thống thật. |
| A4.4 Thao tác phần mềm cá nhân | Chưa có video cá nhân được xác minh trong các thư mục bàn giao | Mỗi thành viên tự quay theo yêu cầu; tiêu chí Odoo 2025 cần xác nhận cách áp dụng cho Frappe năm nay. |
| A4.5 CLV và ABC | `deliverables/finance/CLV_ABC_Model.xlsx` và báo cáo | Kiểm tra giả định, dữ liệu và công thức với nhóm; tích hợp vào báo cáo nhóm nếu thầy yêu cầu. Không coi file hiện diện là đã nghiệm thu nội dung. |
| A4.6 Đọc báo cáo CRM/Sales | Có mã báo cáo và chỉ số | Cần biểu đồ, nhóm số liệu và phân tích từ dữ liệu thật theo tiêu chí thầy công bố. |
| A4.7 API/Webhook nhóm và cá nhân | `deliverables/api/` và kiểm thử mock | Chọn API riêng cho từng bạn; kiểm tra request/response thực trên Bench, lưu minh chứng và điền thông tin cá nhân. |
| A4.8 WordPress và WooCommerce | Mã tích hợp và checklist trong `deliverables/wordpress/`, `deliverables/woocommerce/` | Cần kiểm thử kết nối thực, chữ ký và webhook bằng môi trường thử nghiệm, ghi minh chứng. |
| A4.9.1–A4.9.2 Lập trình module và báo cáo | Có app Frappe, DocType, API và báo cáo | Xác minh nghiệp vụ trực tiếp, thuyết minh và đóng gói đúng yêu cầu nộp. UI hội viên/chăm sóc mới kết nối một phần. |
| A4.10 Đề xuất khác biệt | Có Care Intelligence và tài liệu kỹ thuật | Cần làm rõ giá trị cho case study, giới hạn dự báo và tài liệu nộp riêng; không khẳng định tính năng đã nghiệm thu live. |

## Rủi ro kỹ thuật còn mở

- Trên Frappe thật cần kiểm tra trừ quyền lợi, xóa/hủy phiếu nháp, tính toàn vẹn ledger và rollback với database; mock không chứng minh lock hoặc giao dịch đồng thời.
- UI Frappe chưa tải lịch sử chi tiết; POS, nạp ví và điều hành vẫn khóa trong chế độ Frappe. Cần nối và xác minh trước khi demo chu trình đầy đủ.
- Bộ thông báo hỗ trợ safe mode; phải phân biệt nhật ký thử nghiệm với gửi thật.
- Màn hình hiện xử lý chu kỳ và chăm sóc, chưa thấy module tích điểm/đổi điểm riêng. Xác nhận kỳ vọng của thầy trước khi khẳng định đã bao phủ tính năng đó.
- Rubric 2025 không ấn định 100 bản ghi, thời lượng video 5–7 phút hay danh sách bốn API cụ thể; các chi tiết này trong tài liệu cũ là đề xuất của dự án, không phải yêu cầu được chứng minh từ PDF.
