// Nhãn trạng thái theo trường nghiệp vụ `status`, không theo docstatus.
// Phiếu tạo từ cổng tiếp nhận có docstatus = 0 nhưng status = Completed; trước đây Frappe gắn
// nhãn "Bản nháp" cho mọi phiếu chưa Submit, kể cả phiếu đã làm xong (phát hiện 14/12/2026).
frappe.listview_settings["Service Visit"] = {
    add_fields: ["status", "docstatus"],
    has_indicator_for_draft: true,
    has_indicator_for_cancelled: true,

    get_indicator: function (doc) {
        if (doc.docstatus === 2 || doc.status === "Cancelled") {
            return [__("Đã hủy"), "grey", "status,=,Cancelled"];
        }
        if (doc.status === "Completed") {
            return [__("Hoàn thành"), "green", "status,=,Completed"];
        }
        if (doc.status === "In Progress") {
            return [__("Đang phục vụ"), "orange", "status,=,In Progress"];
        }
        return [__("Nháp"), "red", "status,=,Draft"];
    },
};
