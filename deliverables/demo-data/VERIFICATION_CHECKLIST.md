# CHECKLIST XÁC MINH DATASET DEMO

> Chỉ đánh dấu hoàn thành sau khi có bằng chứng trên Frappe site thật.

## A. Chuẩn bị môi trường

- [x] Frappe v15 chạy trong Docker; `petcare.localhost list-apps` có `frappe 15.78.1` và `petcare_crm 1.0.0` (03/12/2026).
- [x] `bench --site petcare.localhost migrate` hoàn thành không lỗi (03/12/2026).
- [x] Kiểm tra trên Frappe Desk thật, không dùng `preview.html` làm bằng chứng runtime.

## B. Nạp và kiểm tra dữ liệu

- [x] Chạy `petcare_crm.patches.v1_0.seed_demo_data.execute` thành công sau khi sửa cleanup field WooCommerce (03/12/2026).
- [ ] Chạy lại seed lần hai vẫn không tăng số lượng demo.
- [x] Chạy `petcare_crm.patches.v1_0.validate_demo_data.execute` nhận `status: PASS` (03/12/2026).
- [x] `failed_checks` là danh sách rỗng.
- [ ] Lưu log hoặc ảnh terminal vào `02-seed-command-pass.png`.

## C. Kiểm tra dữ liệu quan hệ

- [x] Validator xác nhận chủ nuôi nhiều thú cưng (Nguyễn Văn An có Bơ và Đậu Đậu).
- [x] Validator xác nhận số lượng bản ghi Service Visit, Appointment, Membership, Recommendation và ToDo theo bộ mẫu.
- [ ] Chụp ảnh đối chiếu quan hệ Contact/Pet/Visit/Membership/Recommendation trên Desk.

## D. Kiểm tra hai module

- [x] Validator xác nhận Recommendation có DUE_SOON, AT_RISK, RENEWAL và các trạng thái NEW/CONTACTED/CONVERTED.
- [ ] `PetCare KPI Overview` mở được và không rỗng.
- [ ] KPI Lead/Opportunity/Revenue/Membership/At-Risk đối chiếu được với List View.

## E. Kiểm tra WooCommerce A4.8

- [ ] Trước demo không có bản ghi sync của order ID sắp gửi.
- [ ] Gửi payload thật qua WordPress/WooCommerce hoặc Postman đúng chữ ký HMAC.
- [ ] Frappe tạo `WooCommerce Order Sync`.
- [ ] Contact, Pet và Opportunity được tạo hoặc tái sử dụng đúng.
- [ ] Gửi lại cùng Delivery ID không tạo bản ghi trùng.
- [ ] Đổi trạng thái đơn cập nhật đúng Sales Pipeline.

## F. Bằng chứng bàn giao

- [ ] Có đủ 11 ảnh theo `DEMO_DATASET_EVIDENCE.md`.
- [ ] Ảnh có tiêu đề Frappe Desk hoặc URL site.
- [ ] Không để lộ mật khẩu, API key, webhook secret hoặc `site_config.json`.
- [ ] Không commit database backup lên Git.
- [ ] Ghi ngày chạy, người thực hiện và commit hash vào báo cáo nhóm.

## Biên bản chạy

| Thông tin | Giá trị |
|---|---|
| Ngày chạy | 03/12/2026 |
| Người thực hiện | Codex hỗ trợ kiểm tra; sinh viên cần chụp/lưu minh chứng giao diện |
| Site | `petcare.localhost` |
| Commit hash | Chưa điền |
| Seed result | PASS; lần chạy lại kiểm tra tính lặp còn chưa thực hiện |
| Validator result | PASS, `failed_checks: []` (03/12/2026) |
| WooCommerce live result | Chưa thực hiện |
