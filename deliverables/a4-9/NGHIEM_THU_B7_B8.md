# Nghiệm thu B7 và B8 — PetCare CRM trên Frappe v15

**Ngày:** 09/12/2026 · **Phạm vi:** B7 (chức năng hữu ích: Hội viên và Chăm sóc theo chu kỳ), B8 (mẫu in, dashboard, KPI, hướng dẫn) theo đề *Đồ án môn học CRM: phần nhóm*.
**Môi trường kiểm tra:** Frappe 15.130.1, MariaDB 10.11, Python 3.12, site mới, cài app `petcare_crm`, nạp `seed_demo_data` và `create_a49_journey_demo`. Đây là site kiểm thử, **không phải database của nhóm**: ảnh minh chứng trong báo cáo vẫn phải chụp trên database nhóm.

## 1. Kết luận

| Tiêu chí | Trước nghiệm thu | Sau khi bổ sung |
|---|---|---|
| B7a Bài toán rõ, CRM chuẩn chưa đáp ứng | Có code, chưa có bài viết | Đã viết mục 7.1, gắn P2/P3 |
| B7b Code chạy đúng; trigger, điều kiện, hành động | Chạy được nhưng có 3 lỗi làm sai kết quả (mục 2) | Đã sửa và chạy lại trên Frappe thật |
| B7c Minh chứng đầu–cuối có tên bản ghi | Chưa có | Có kịch bản 6 bước; **nhóm chụp ảnh trên DB nhóm** |
| B8a Mẫu in có logo, bảng, dòng tổng | **Không có mẫu in** | Thêm `Sao Ke The Hoi Vien` (2 bảng, 2 dòng tổng) |
| B8b Dashboard ≥ 4 KPI, lọc thời gian và sales team | Script Report chỉ lọc ngày; **không có Sales Team** | Thêm Sales Team, Dashboard `PetCare CRM` (5 thẻ, 5 biểu đồ), report lọc ngày + team |
| B8c KPI gắn mục tiêu B1, có công thức | Chưa có B1; KPI pipeline tính sai | Bảng 7 KPI kèm công thức; mục tiêu là **đề xuất**, nhóm chốt với B1 |
| B8d Hướng dẫn 1 trang | Chưa có | Đã viết mục 8.3 |

## 2. Lỗi tìm thấy trên Frappe thật (bộ test giả lập 211/211 không bắt được)

| # | Lỗi | Hậu quả | Sửa |
|---|---|---|---|
| L1 | `Service Visit.on_submit/on_cancel` gán `self.status` sau khi Frappe đã ghi DB | Phiếu nộp từ Desk vẫn **Draft** nên không vào KPI và bộ quét chăm sóc; phiếu **Cancel vẫn Completed** nên vẫn tính doanh thu (đo được: hủy phiếu 500.000đ, KPI không giảm) | Chuyển sang `before_submit`/`before_cancel`; KPI lọc thêm `docstatus != 2`; patch sửa dữ liệu cũ |
| L2 | `frappe.db.get_list` không truyền `limit_page_length` trong engine chăm sóc và 6 job hằng ngày | Frappe mặc định 20 dòng: chỉ quét **20 thú cưng đầu**; lịch sử thú cưng > 20 lượt bị cắt mất các lượt mới nhất | Thêm `limit_page_length=0` cho 13 truy vấn hàng loạt; đã thử với 37 thú cưng |
| L3 | ToDo chăm sóc luôn giao cho `Administrator` | Nhân viên kinh doanh không thấy việc cần gọi | Giao cho người phụ trách cơ hội gần nhất của khách (hoặc người phụ trách Lead gốc) |
| L4 | Phiếu tạo từ luồng tiếp nhận có docstatus 0 + Completed: không Cancel được, không xóa được (đã có dòng sổ liên kết) | Cấn trừ nhầm **không có cách hoàn lượt** | Thêm API `void_service_visit` (chỉ PetCare Manager, bắt buộc lý do) và nút "Hủy phiếu & hoàn quyền lợi" |
| L5 | Bộ lọc SLA Case dùng trạng thái `Open`, `Pending Customer` không tồn tại | Case `New` quá hạn không bao giờ bị cảnh báo | Đổi thành `New`, `In Progress` |
| L6 | KPI "Tổng giá trị pipeline" cộng cả cơ hội **Closed Won** | Dự báo lẫn doanh thu đã chốt | Pipeline chỉ tính cơ hội đang mở; thêm Won, Lost, Win rate |
| L7 | `get_full_crm_dashboard(branch=…)` nhận tham số nhưng không dùng | Lọc chi nhánh không có tác dụng | Ghi chú trong docstring; **chưa sửa** (ngoài phạm vi B8) |

## 3. Kết quả kiểm tra trên Frappe thật

- Luồng B7: 9/10 đạt ở lần chạy đầu. Mục còn lại là kịch bản test sai, hệ thống chặn đúng việc đăng ký thẻ thứ hai cho cùng thú cưng; chạy lại với thú cưng mới thì đạt. Thêm 4 kiểm tra sau khi sửa: hoàn lượt khi hủy phiếu, ToDo tự đóng khi CONVERTED, Sales không hủy được phiếu, bắt buộc lý do hủy. Tất cả đạt.
- B8 và hồi quy: **30/31 đạt.** Mục còn lại là **xuất PDF**: `wkhtmltopdf` của Ubuntu là bản unpatched-qt, còn image Docker chuẩn của Frappe có sẵn bản đúng. HTML mẫu in đã render đúng (xem `sao_ke_the_hoi_vien_preview.png`). **Nhóm cần in thử PDF trên server thật để chèn ảnh B8a.**
- Bộ test giả lập: **220/220**, gồm Suite 17 mới cho các lỗi trên.
- Script kiểm tra: thư mục `nghiem_thu_scripts/`, chạy bằng `cd sites && ../env/bin/python <script>`.

## 4. Việc nhóm còn phải làm

1. `bench --site <site> migrate` trên server chung; tạo ≥ 2 Sales Team và gán thành viên.
2. Dữ liệu cũ của lỗi L1 được patch `fix_service_visit_status` tự sửa khi migrate (đã thử: 2 phiếu Draft → Completed, 1 phiếu hủy → Cancelled). Nên sao lưu database trước khi migrate.
3. Viết B1 với P1–P3 khớp bảng KPI ở mục 8.2 (số hiện tại/mục tiêu đang là đề xuất).
4. Chạy kịch bản 7.4 trên DB nhóm, chụp ảnh thấy URL và user, ghi tên bản ghi; in PDF mẫu in; chụp dashboard đang lọc team.
5. Xóa các dòng `[Hướng dẫn…]` còn lại trước khi nộp.
