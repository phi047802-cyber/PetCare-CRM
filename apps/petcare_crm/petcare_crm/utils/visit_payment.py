"""
Quy tắc thanh toán phiếu dịch vụ (đợt 1, 14/12/2026).

Lỗi trước đây: phiếu hoàn tất bằng quyền lợi hội viên (thành tiền 0đ) vẫn ghi
"Chưa thanh toán, còn phải trả 0đ"; và cổng tiếp nhận không có cách ghi nhận khách
trả tiền mặt hoặc quẹt thẻ tại quầy, nên mọi phiếu có tiền đều treo "Chưa thanh toán".
Chuyển khoản vẫn đi qua luồng VietQR + webhook đối soát sẵn có (payment_gateway.py).
"""

from typing import Dict, Optional, Tuple

COUNTER_METHODS = {"Cash": "Tiền mặt", "Card": "Quẹt thẻ"}


def _num(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def normalize_payment(status: Optional[str], final_price, payment_status: Optional[str], paid_amount) -> Dict:
    """Trả về các trường cần sửa để trạng thái thanh toán nhất quán với số tiền."""
    final = _num(final_price)
    paid = _num(paid_amount)
    pstatus = payment_status or "Unpaid"
    updates: Dict = {}
    if pstatus == "Refunded":
        return updates
    # Phiếu đã làm xong và khách không phải trả đồng nào (dùng quyền lợi miễn phí)
    if status == "Completed" and final <= 0 and pstatus in ("Unpaid", "Partially Paid"):
        updates["payment_status"] = "Paid"
        updates["paid_amount"] = 0.0
    # "Đã thanh toán" nhưng số đã trả bằng 0 cho phiếu có tiền (tracker #43)
    elif pstatus == "Paid" and final > 0 and paid <= 0:
        updates["paid_amount"] = final
    return updates


def apply_counter_payment(final_price, paid_amount, amount) -> Tuple[float, str]:
    """Cộng một khoản thu tại quầy; trả về (tổng đã trả mới, trạng thái mới)."""
    final = _num(final_price)
    new_paid = round(_num(paid_amount) + _num(amount), 2)
    if new_paid + 0.5 >= final:
        return min(new_paid, final), "Paid"
    if new_paid > 0:
        return new_paid, "Partially Paid"
    return 0.0, "Unpaid"


def remaining_amount(final_price, paid_amount) -> float:
    return max(0.0, round(_num(final_price) - _num(paid_amount), 2))
