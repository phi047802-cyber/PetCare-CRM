"""Tạo bản thuyết minh và ZIP mã nguồn dự thảo cho A4.9.

Chạy từ thư mục gốc dự án: python deliverables/a4-9/tao_ho_so_du_thao.py
Cần python-docx. Không đóng gói Docker, database, tài khoản hay dữ liệu cá nhân.
"""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from docx import Document
from docx.shared import Pt


ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
APP = ROOT / "apps" / "petcare_crm"


def document(title, sections, filename):
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Arial"
    style.font.size = Pt(11)
    doc.add_heading(title, 0)
    doc.add_paragraph("BẢN DỰ THẢO — cần xác nhận tiêu chí năm nay, bổ sung tên nhóm, thành viên, ảnh và kết quả kiểm thử trước khi nộp.")
    doc.add_paragraph("Môn học: CRM | Nhóm: [điền số nhóm] | Thành viên và đóng góp: [điền theo thực tế]")
    for heading, paragraphs in sections:
        doc.add_heading(heading, level=1)
        for paragraph in paragraphs:
            doc.add_paragraph(paragraph)
    doc.save(OUT / filename)


def package(filename, scope):
    with ZipFile(OUT / filename, "w", ZIP_DEFLATED) as archive:
        archive.writestr("README_BAN_DU_THAO.txt", f"Phạm vi thuyết minh: {scope}\nBản dự thảo chứa mã ứng dụng Frappe đầy đủ để giữ các phụ thuộc chung. Cần Frappe Bench tương thích và cài app trước khi chạy. Không chứa cấu hình mật khẩu hoặc database. Cần kiểm tra lại trước khi nộp.\n")
        for root in [APP / "petcare_crm", *[APP / x for x in ("pyproject.toml", "requirements.txt", "license.txt", "README.md")]]:
            paths = root.rglob("*") if root.is_dir() else [root]
            for path in sorted(paths):
                if not path.is_file() or "__pycache__" in path.parts or path.suffix in (".pyc", ".log") or path.name.startswith(".env"):
                    continue
                archive.write(path, "petcare_crm/" + path.relative_to(APP).as_posix())


document("A4.9.1 — Module hội viên và chăm sóc PetCare", [
    ("1. Bài toán và mục tiêu", ["PetCare cần liên kết quá trình tư vấn, hồ sơ chủ nuôi và thú cưng, hội viên, dịch vụ và chăm sóc sau dịch vụ. Module hỗ trợ nhân viên xem thông tin và theo dõi công việc trên cùng dữ liệu Frappe."]),
    ("2. Hành trình nghiệp vụ", ["Lead được chuyển thành khách hàng; hồ sơ khách liên kết thú cưng, gói và quyền lợi. Nhân viên đặt lịch hoặc tiếp nhận khách đến trực tiếp; sau check-in, nhân viên hoàn tất phiếu dịch vụ để tính quyền lợi. Đề xuất chăm sóc có thể được giao cho người xử lý, ghi lịch sử liên hệ và cập nhật kết quả.", "Hoàn tất dịch vụ không tự xác nhận đã thu tiền. Các tình huống phức tạp và toàn bộ vai trò vẫn cần kiểm thử thêm trước nghiệm thu."]),
    ("3. Thiết kế trên Frappe", ["Dữ liệu được mô hình bằng Contact, Pet, Membership Plan, Customer Membership, Benefit Redemption Ledger, PetCare Appointment, Service Visit, Care Recommendation, ToDo và Communication. Controller Python và API xử lý nghiệp vụ; giao diện truy cập API của app.", "Mã chính: petcare_crm/api.py; petcare_crm/utils/service_operations.py; petcare_crm/utils/customer_service.py; petcare_crm/petcare_crm/doctype/; petcare_crm/www/frontend.html. DocType JSON và Script Report thể hiện phần tùy biến trên Frappe."]),
    ("4. Dữ liệu và kịch bản trình bày", ["Dữ liệu giả lập trên site local gồm khách DEMO A49 - Linh, thú cưng DEMO A49 - Milo, lead đã chuyển đổi, cơ hội, thẻ Grooming, một lượt dịch vụ và một đề xuất chăm sóc. Có thể tiếp nhận lượt mới, hoàn tất dịch vụ và xem lịch sử. Dữ liệu là giả lập; cần tạo lại trên site khác bằng script create_a49_journey_demo nếu cần.", "[Bổ sung ảnh thật: hồ sơ khách, thẻ và số lượt trước/sau, lịch tiếp nhận, phiếu dịch vụ, việc chăm sóc và lịch sử liên hệ.]"]),
    ("5. Kiểm thử và giới hạn", ["Đã thử trên Frappe/MariaDB: gửi lại yêu cầu tiếp nhận và hoàn tất; thử hai yêu cầu đồng thời cùng mã; thử hai phiếu đồng thời với một quyền lợi còn lại và xác nhận chỉ một phiếu được giảm giá. Đã thử lựa chọn thẻ theo số tiền giảm, loại thẻ của thú cưng khác, giao việc và lưu tương tác. Dữ liệu kiểm thử được rollback hoặc dọn sau thử. Bộ kiểm thử standalone dùng cả giả lập.", "Đã thử vai trò lễ tân và phân tích ở một số thao tác; cần mở rộng kiểm thử hết lượt, hết hạn, sai chủ và toàn bộ ma trận quyền. Chưa coi tích hợp thanh toán là đã nghiệm thu. [Điền ngày, kết quả, người kiểm thử và bằng chứng.]"]),
], "DU_THAO_Module_Chuc_Nang_Nhom_XX.docx")

document("A4.9.2 — Module báo cáo PetCare", [
    ("1. Mục đích", ["Báo cáo PetCare KPI Overview hỗ trợ theo dõi chuyển đổi lead, pipeline, hội viên, lượt dịch vụ và đề xuất chăm sóc. Đây là Script Report của Frappe, truy cập từ Desk theo quyền được cấp."]),
    ("2. Chỉ số và phạm vi", ["Tỷ lệ chuyển đổi lead = số lead đã chuyển đổi / tổng lead × 100. Khoảng ngày áp dụng theo ngày tạo lead. Giá trị dịch vụ sau giảm giá là tổng final_price của lượt Completed trong khoảng ngày; số này không mặc định là số tiền đã thu.", "Pipeline, thẻ hội viên và đề xuất chăm sóc được trình bày theo trạng thái hiện tại hoặc tích lũy, không cùng phạm vi thời gian với lượt dịch vụ. Chỉ số chăm sóc đếm số bản ghi đề xuất, không mặc định là số khách hay thú cưng duy nhất."]),
    ("3. Thiết kế", ["Mã tính toán nằm tại petcare_crm/utils/analytics_service.py. Khai báo report, bộ lọc và hiển thị nằm tại petcare_crm/petcare_crm/report/petcare_kpi_overview/. Báo cáo khai báo các vai trò System Manager, PetCare Manager và PetCare Analyst; cần kiểm tra quyền thực tế trên site."]),
    ("4. Kiểm thử và đối chiếu", ["Trên site local, đã đối chiếu số lead theo khoảng ngày và số lượt, tổng giá niêm yết, giá sau giảm của lượt Completed với truy vấn database. [Bổ sung bảng dữ liệu đầu vào, phép tính tay, kết quả trên giao diện và ảnh thật cho lần demo cuối.]", "Cần thử dữ liệu rỗng, biên khoảng ngày, tập dữ liệu lớn, xuất báo cáo và tài khoản được/không được phép xem. Kiểm tra chính sách phân quyền vì dịch vụ tổng hợp có truy vấn bỏ qua quyền dòng."]),
    ("5. Giới hạn và bàn giao", ["Mã nguồn nằm trong ZIP kèm theo cùng các phụ thuộc của app. Đây là bản dự thảo theo tiêu chí 2025; cần xác nhận tiêu chí năm nay và hoàn thiện tên nhóm, thành viên, bằng chứng trước khi nộp."]),
], "DU_THAO_Module_Reporting_Nhom_XX.docx")

package("DU_THAO_Code_Module_Chuc_Nang.zip", "A4.9.1: hội viên và chăm sóc")
package("DU_THAO_Code_Module_Reporting.zip", "A4.9.2: Script Report và analytics")
print("Created two draft Word documents and two draft source archives.")
