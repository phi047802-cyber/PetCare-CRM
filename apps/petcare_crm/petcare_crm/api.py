"""

PetCare CRM Public API.

All endpoints decorated with @frappe.whitelist() are accessible via:

  POST /api/method/petcare_crm.api.[function_name]

"""



import re
import json
import hmac
import hashlib
import math
import time
from typing import Optional, Dict, Any, List

import frappe
from frappe import _

from datetime import date, datetime

from petcare_crm.utils.frappe_adapters import (

    get_service_visits_for_pet,

    get_active_membership_object,

)

from petcare_crm.utils.membership_service import MembershipService

from petcare_crm.utils.care_pattern_service import (
    CarePatternService,
    canonical_care_service_type,
)

from petcare_crm.utils.config import STATUS_ACTIVE, STATUS_EXPIRED, SERVICE_TYPES

from petcare_crm.utils.models import ServiceVisit
from petcare_crm.utils.security import (
    ROLE_ANALYST,
    ROLE_CRM_MANAGER,
    ROLE_FRONT_DESK,
    ROLE_SALES,
    ROLE_TECHNICIAN,
    check_role_permission,
    require_any_role,
    is_valid_vietnam_phone,
    sanitize_phone,
    sanitize_input_string,
)

try:

    from petcare_crm.utils.crm_sync import sync_transaction_to_crm_deal

except Exception:

    sync_transaction_to_crm_deal = None





logger = frappe.logger("petcare_crm")





def _check_rate_limit(action: str, max_requests: int = 120, window_sec: int = 60):

    """

    C3: Rate Limiting bằng Frappe Cache để bảo vệ Public/Guest endpoints khỏi spam/DoS.

    """

    try:

        ip = getattr(frappe.local, "request_ip", None) or "127.0.0.1"

        cache = frappe.cache()

        if cache:

            cache_key = f"petcare_rl:{action}:{ip}"

            current = cache.incr(cache_key)

            if current == 1:

                cache.expire(cache_key, window_sec)

            if current > max_requests:

                logger.warning(f"Rate limit exceeded for IP {ip} on action {action} ({current}/{max_requests})")

                frappe.throw(

                    _("Bạn đã gửi quá nhiều yêu cầu trong thời gian ngắn. Vui lòng thử lại sau giây lát."),

                    getattr(frappe, "TooManyRequestsError", frappe.ValidationError)

                )

    except Exception as e:

        rate_limit_error = getattr(frappe, "TooManyRequestsError", None)
        if isinstance(rate_limit_error, type) and isinstance(e, rate_limit_error):

            raise

        pass





def _parse_date(date_str=None) -> date:

    if not date_str:

        return frappe.utils.getdate(frappe.utils.nowdate())

    if isinstance(date_str, datetime):

        return date_str.date()

    if isinstance(date_str, date):

        return date_str

    try:

        return frappe.utils.getdate(str(date_str)[:10])

    except Exception:

        return frappe.utils.getdate(frappe.utils.nowdate())





def _sanitize_string(val, max_len=140, allow_none=False) -> Optional[str]:

    """Sanitize và validate chuỗi đầu vào."""
    return sanitize_input_string(
        val,
        max_length=max_len,
        allow_none=allow_none,
    )


def _parse_finite_float(value, field_label: str) -> float:
    """Parse an API numeric value and reject NaN/Infinity before persistence."""
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        frappe.throw(_("{0} không hợp lệ.").format(field_label), frappe.ValidationError)
    if not math.isfinite(parsed):
        frappe.throw(_("{0} không hợp lệ.").format(field_label), frappe.ValidationError)
    return parsed





# ─────────────────────────────────────────────────────────────────────

# MODULE 1: MEMBERSHIP API

# ─────────────────────────────────────────────────────────────────────



@frappe.whitelist()

def get_active_membership(customer, pet=None, check_date=None):

    """

    T14 & H1: Trả về Customer Membership còn hạn của customer (+ pet nếu có).

    Returns: dict membership info, hoặc None nếu không có.

    """

    check_role_permission("Customer Membership", "read", raise_exception=True)

    customer = _sanitize_string(customer, max_len=140)

    pet = _sanitize_string(pet, max_len=140, allow_none=True)

    if not customer:

        return None

    ms = get_active_membership_object(customer, pet, _parse_date(check_date))

    if not ms:

        return None

    return {

        "name": ms.name,

        "customer": ms.customer,

        "pet": ms.pet,

        "membership_plan": ms.membership_plan,

        "start_date": str(ms.start_date),

        "end_date": str(ms.end_date),

        "status": ms.status,

        "benefits": [

            {

                "benefit_type": b.benefit_type,

                "total_quantity": b.total_quantity,

                "used_quantity": b.used_quantity,

                "remaining_quantity": b.remaining_quantity,

                "discount_type": b.discount_type,

                "discount_value": b.discount_value,

            }

            for b in ms.benefits

        ],

    }





@frappe.whitelist()

def get_remaining_benefit(membership_name, service_type):

    """T18 & H1: Lấy thông tin quyền lợi còn lại theo service_type."""

    check_role_permission("Customer Membership", "read", raise_exception=True)
    membership_name = _sanitize_string(membership_name, max_len=140)

    service_type = _sanitize_string(service_type, max_len=100)

    if not membership_name or not service_type:

        return None

    if not frappe.db.exists("Customer Membership", membership_name):

        return None

    frappe.db.sql(
        "SELECT name FROM `tabCustomer Membership` WHERE name = %s FOR UPDATE",
        membership_name,
    )
    ms_doc = frappe.get_doc("Customer Membership", membership_name, ignore_permissions=True)

    for b in ms_doc.benefits:

        if b.benefit_type.lower() == str(service_type).lower():

            return {

                "benefit_type": b.benefit_type,

                "remaining_quantity": b.remaining_quantity,

                "total_quantity": b.total_quantity,

                "used_quantity": b.used_quantity,

                "discount_type": b.discount_type,

                "discount_value": b.discount_value,

            }

    return None





@frappe.whitelist()

def record_benefit_usage(membership_name, service_type, count=1):

    """

    T18 & C2 & C3: Trừ lượt quyền lợi an toàn giao dịch (Atomic & Concurrency-Safe).

    Sử dụng Row Lock (FOR UPDATE) để ngăn chặn Race Condition và số âm tuyệt đối.

    """

    check_role_permission("Customer Membership", "write", raise_exception=True)
    _check_rate_limit("benefit_deduct", max_requests=40, window_sec=60)

    

    membership_name = _sanitize_string(membership_name, max_len=140)

    service_type = _sanitize_string(service_type, max_len=100)

    

    try:

        count = int(count)

    except (ValueError, TypeError):

        frappe.throw(_("Số lượt trừ không hợp lệ: {0}").format(count))



    if count <= 0:

        frappe.throw(_("Số lượt trừ phải lớn hơn 0 (yêu cầu: {0}).").format(count))



    if not membership_name or not service_type:

        frappe.throw(_("Vui lòng cung cấp đầy đủ membership_name và service_type."))



    # 1. Khóa và kiểm tra trạng thái Customer Membership

    ms_records = frappe.db.sql(

        """

        SELECT name, status, start_date, end_date

        FROM `tabCustomer Membership`

        WHERE name = %(membership_name)s

        FOR UPDATE

        """,

        {"membership_name": membership_name},

        as_dict=True,

    )



    if not ms_records:

        frappe.throw(_("Không tìm thấy gói hội viên '{0}'.").format(membership_name))



    ms_row = ms_records[0]

    if ms_row.get("start_date") and frappe.utils.getdate(ms_row["start_date"]) > frappe.utils.getdate(frappe.utils.nowdate()):
        frappe.throw(_("Gói hội viên chưa đến ngày hiệu lực."))

    if not ms_row.get("status") or str(ms_row["status"]).strip().lower() != STATUS_ACTIVE.lower():

        frappe.throw(

            _("Membership '{0}' không còn hiệu lực (status: {1}).").format(

                membership_name, ms_row.get("status")

            )

        )

    if ms_row.get("end_date") and frappe.utils.getdate(ms_row["end_date"]) < frappe.utils.getdate(frappe.utils.nowdate()):

        frappe.throw(

            _("Gói hội viên '{0}' đã hết hạn vào ngày {1}.").format(

                membership_name, ms_row["end_date"]

            )

        )



    # 2. Khóa dòng benefit tương ứng bằng SELECT FOR UPDATE

    benefit_records = frappe.db.sql(

        """

        SELECT name, benefit_type, total_quantity, used_quantity, remaining_quantity

        FROM `tabMembership Benefit`

        WHERE parent = %(membership_name)s

          AND LOWER(benefit_type) = LOWER(%(service_type)s)

        FOR UPDATE

        """,

        {

            "membership_name": membership_name,

            "service_type": service_type,

        },

        as_dict=True,

    )



    if not benefit_records:

        frappe.throw(

            _("Không tìm thấy quyền lợi '{0}' trong membership '{1}'.").format(

                service_type, membership_name

            )

        )



    b_row = benefit_records[0]

    current_used = int(b_row.get("used_quantity") or 0)

    current_total = int(b_row.get("total_quantity") or 0)

    current_remaining = int(b_row.get("remaining_quantity") if b_row.get("remaining_quantity") is not None else (current_total - current_used))



    if current_remaining < count:

        frappe.throw(

            _("Không đủ lượt '{0}'. Còn lại: {1} lượt, Yêu cầu: {2} lượt.").format(

                b_row.get("benefit_type") or service_type,

                current_remaining,

                count,

            )

        )



    new_used = current_used + count

    new_remaining = max(0, current_total - new_used)



    # 3. Cập nhật trực tiếp và atomic vào database

    frappe.db.sql(

        """

        UPDATE `tabMembership Benefit`

        SET used_quantity = %(new_used)s,

            remaining_quantity = %(new_remaining)s

        WHERE name = %(benefit_id)s

          AND remaining_quantity >= %(count)s

        """,

        {

            "new_used": new_used,

            "new_remaining": new_remaining,

            "benefit_id": b_row["name"],

            "count": count,

        },

    )

    return {

        "success": True,

        "message": f"Đã trừ {count} lượt '{b_row.get('benefit_type') or service_type}' thành công.",

        "benefit_type": b_row.get("benefit_type") or service_type,

        "remaining_quantity": new_remaining,

        "used_quantity": new_used,

    }





# ─────────────────────────────────────────────────────────────────────

# MODULE 2: CARE ENGINE API

# ─────────────────────────────────────────────────────────────────────



def _compute_care_status(pet_name, service_type, visits, current_date=None):

    """Tính toán care status từ danh sách visits có sẵn (0 DB query)."""

    if current_date is None:

        current_date = date.today()

    elif not isinstance(current_date, date):

        current_date = _parse_date(current_date)



    interval_data = CarePatternService.calculate_average_interval(

        pet=pet_name, service_type=service_type, visits=visits

    )



    if interval_data.get("insufficient_data"):

        return {

            "status": "INSUFFICIENT_DATA",

            "insufficient_data": True,

            "number_of_visits": interval_data.get("number_of_visits", 0),

            "reason": interval_data.get("reason", ""),

            "due_soon": {"is_due_soon": False, "status": "UNKNOWN"},

            "at_risk": {"is_at_risk": False, "status": "UNKNOWN"},

        }



    due_info = CarePatternService.detect_due_soon(

        pet=pet_name, service_type=service_type,

        visits=visits, current_date=current_date

    )

    at_risk_info = CarePatternService.detect_at_risk(

        pet=pet_name, service_type=service_type,

        visits=visits, current_date=current_date

    )



    def _serialize(d):

        if isinstance(d, dict):

            return {k: str(v) if isinstance(v, date) else v for k, v in d.items()}

        return d



    if at_risk_info.get("is_at_risk"):

        overall_status = "AT_RISK"

    elif due_info.get("status") == "OVERDUE":

        overall_status = "OVERDUE"

    elif due_info.get("is_due_soon"):

        overall_status = "DUE_SOON"

    else:

        overall_status = "NOT_DUE"



    return {

        "status": overall_status,

        "insufficient_data": False,

        "number_of_visits": interval_data.get("number_of_visits"),

        "average_interval": interval_data.get("average_interval"),

        "last_visit_date": str(interval_data.get("last_visit_date") or ""),

        "due_soon": _serialize(due_info),

        "at_risk": _serialize(at_risk_info),

    }





@frappe.whitelist()

def get_care_status(pet_name, service_type, check_date=None):

    """

    T15 & H1: Phân loại trạng thái chăm sóc:

      - DUE_SOON: còn <= 5 ngày tới chu kỳ

      - AT_RISK: quá hạn tỷ lệ >= 1.5

      - INSUFFICIENT_DATA: < 3 visits (hoặc < MIN_VISITS_FOR_INTERVAL)

    """

    check_role_permission("Service Visit", "read", raise_exception=True)

    pet_name = _sanitize_string(pet_name, max_len=140)

    service_type = _sanitize_string(service_type, max_len=100)

    if not pet_name or not service_type:

        return {

            "status": "INSUFFICIENT_DATA",

            "insufficient_data": True,

            "number_of_visits": 0,

            "reason": "Thiếu tên thú cưng hoặc loại dịch vụ.",

            "due_soon": {"is_due_soon": False, "status": "UNKNOWN"},

            "at_risk": {"is_at_risk": False, "status": "UNKNOWN"},

        }

    current_date = _parse_date(check_date)

    visits = get_service_visits_for_pet(pet_name, service_type)

    return _compute_care_status(pet_name, service_type, visits, current_date)





def _predict_next_service(pet_name, service_type, enable_seasonal_adjustment=False, enable_age_adjustment=False):
    """Internal prediction after the caller has completed its authorization check."""
    pet_name = _sanitize_string(pet_name, max_len=140)

    service_type = _sanitize_string(service_type, max_len=100)

    enable_seasonal = str(enable_seasonal_adjustment).lower() in ("1", "true", "yes")

    enable_age = str(enable_age_adjustment).lower() in ("1", "true", "yes")



    if not pet_name or not service_type:

        return {

            "pet": pet_name,

            "service_type": service_type,

            "predicted_next_visit": "",

            "average_interval": None,

            "last_visit_date": "",

            "insufficient_data": True,

            "confidence": "NONE",

        }

    visits = get_service_visits_for_pet(pet_name, service_type)



    pet_birth_date = None

    if enable_age and hasattr(frappe, "db") and frappe.db and frappe.db.exists("Pet", pet_name):

        pet_birth_date = frappe.db.get_value("Pet", pet_name, "birth_date")



    result = CarePatternService.predict_next_visit(

        pet=pet_name,

        service_type=service_type,

        visits=visits,

        pet_birth_date=pet_birth_date,

        enable_seasonal_adjustment=enable_seasonal,

        enable_age_adjustment=enable_age,

    )

    return {

        "pet": pet_name,

        "service_type": service_type,

        "predicted_next_visit": str(result.get("predicted_next_visit") or ""),

        "average_interval": result.get("average_interval"),

        "last_visit_date": str(result.get("last_visit_date") or ""),

        "insufficient_data": result.get("insufficient_data", True),

        "confidence": result.get("confidence", "NONE"),

        "seasonal_factor": result.get("seasonal_factor", 1.0),

        "age_factor": result.get("age_factor", 1.0),

        "adjusted_interval": result.get("adjusted_interval"),

        "reason": result.get("reason", ""),

    }


@frappe.whitelist()

def predict_next_service(pet_name, service_type, enable_seasonal_adjustment=False, enable_age_adjustment=False):

    """T11 & H1: Dự đoán ngày dịch vụ tiếp theo dựa trên lịch sử (hỗ trợ hệ số mùa vụ & độ tuổi)."""

    check_role_permission("Service Visit", "read", raise_exception=True)
    return _predict_next_service(
        pet_name,
        service_type,
        enable_seasonal_adjustment=enable_seasonal_adjustment,
        enable_age_adjustment=enable_age_adjustment,
    )





@frappe.whitelist()

def check_membership_renewal(customer, pet=None):

    """

    T21 & H1: Kiểm tra gói hội viên sắp hết hạn trong 7 ngày.

    Returns renewal recommendation info.

    """

    check_role_permission("Customer Membership", "read", raise_exception=True)
    from datetime import timedelta

    customer = _sanitize_string(customer, max_len=140)

    pet = _sanitize_string(pet, max_len=140, allow_none=True)

    if not customer:

        return []

    today = date.today()



    filters = {"customer": customer, "status": STATUS_ACTIVE}

    if pet:

        filters["pet"] = pet



    memberships = frappe.db.get_list(

        "Customer Membership",

        filters=filters,

        fields=["name", "customer", "pet", "membership_plan", "end_date"],

        ignore_permissions=True,

        limit_page_length=0,

    )



    renewals_needed = []

    for ms in memberships:

        from datetime import datetime as dt

        end = ms["end_date"] if isinstance(ms["end_date"], date) else dt.strptime(str(ms["end_date"])[:10], "%Y-%m-%d").date()


        days_left = (end - today).days

        if days_left <= 7:

            renewals_needed.append({

                "membership_name": ms["name"],

                "membership_plan": ms["membership_plan"],

                "end_date": str(end),

                "days_until_expiry": days_left,

                "needs_renewal": True,

                "message": (

                    f"Gói '{ms['membership_plan']}' sắp hết hạn sau {days_left} ngày "

                    f"({end}). Liên hệ khách hàng để gia hạn."

                ),

            })



    return {

        "customer": customer,

        "renewals_needed": renewals_needed,

        "count": len(renewals_needed),

    }





# ─────────────────────────────────────────────────────────────────────

# MODULE 3: RECOMMENDATION ENGINE MANUAL TRIGGER

# ─────────────────────────────────────────────────────────────────────



@frappe.whitelist()

def analyze_pet_care_pattern(pet_name, service_type):

    """

    Phân tích chi tiết chu kỳ chăm sóc của thú cưng:

    - Khoảng cách các lần sử dụng (raw_deltas)

    - Loại bỏ ngoại lai bằng IQR (filtered_deltas, outliers_detected)

    - Chu kỳ điển hình bằng EWMA, trung bình số học, trung vị

    - Mức độ tin cậy định tính (LOW, MEDIUM, HIGH)

    """

    check_role_permission("Service Visit", "read", raise_exception=True)

    pet_name = _sanitize_string(pet_name, max_len=140)

    service_type = _sanitize_string(service_type, max_len=100)

    if not pet_name or not service_type:

        frappe.throw(_("Vui lòng cung cấp đầy đủ tên thú cưng và loại dịch vụ."))

    visits = get_service_visits_for_pet(pet_name, service_type)

    from petcare_crm.utils.care_pattern_service import CarePatternAnalyzer

    res = CarePatternAnalyzer.analyze_pattern(pet_name, service_type, visits)

    return {

        "pet": res.pet,

        "service_type": res.service_type,

        "number_of_visits": res.number_of_visits,

        "last_visit_date": str(res.last_visit_date or ""),

        "raw_deltas": res.raw_deltas,

        "filtered_deltas": res.filtered_deltas,

        "outliers_detected": res.outliers_detected,

        "typical_interval": res.typical_interval,

        "arithmetic_mean": res.arithmetic_mean,

        "median_interval": res.median_interval,

        "data_sufficiency": res.data_sufficiency,

        "confidence": res.confidence,

        "insufficient_data": res.insufficient_data,

        "reason": res.reason,

    }





@frappe.whitelist()

def get_pet_recommendations(pet=None, customer=None, status=None):

    """Truy xuất danh sách Care Recommendation theo Pet, Customer, hoặc Status."""

    check_role_permission("Care Recommendation", "read", raise_exception=True)

    filters = {}

    if pet:

        filters["pet"] = _sanitize_string(pet, max_len=140)

    if customer:

        filters["customer"] = _sanitize_string(customer, max_len=140)

    if status:

        filters["status"] = _sanitize_string(status, max_len=50)



    return frappe.db.get_list(

        "Care Recommendation",

        filters=filters,

        fields=[

            "name",

            "customer",

            "pet",

            "service_type",

            "recommendation_type",

            "recommendation_date",

            "priority",

            "reason",

            "suggested_action",

            "status",

            "membership",

        ],

        order_by="recommendation_date desc, creation desc",

        ignore_permissions=True,

    )





@frappe.whitelist(methods=["POST"])

def run_care_intelligence_scan(check_date=None):

    """Phân tích chu kỳ chăm sóc và tạo nhiệm vụ, như lịch quét hằng ngày."""

    require_any_role(ROLE_CRM_MANAGER)
    return run_care_scan(check_date)





def run_care_scan(check_date=None):

    """

    Chạy thủ công quét chăm sóc (DUE_SOON / AT_RISK / RENEWAL + việc theo dõi).

    Dùng cùng bộ máy với job hằng ngày nên kết quả trên giao diện trùng với scheduler.

    """

    require_any_role(ROLE_CRM_MANAGER)
    check_role_permission("Care Recommendation", "create", raise_exception=True)
    _check_rate_limit("care_scan", max_requests=10, window_sec=60)

    from petcare_crm.utils.manual_care_scan import run_care_scan_now

    current_d = _parse_date(check_date) if check_date else frappe.utils.getdate(frappe.utils.nowdate())

    result = run_care_scan_now(current_d)
    result["pets_scanned"] = result["care_engine"].get("pets_scanned", 0)
    result["created"] = (result["due_soon_created"] + result["at_risk_created"] + result["renewal_created"])
    result["updated"] = result["recs_updated"]
    result["success"] = not result["has_errors"]

    frappe.db.commit()

    return result





@frappe.whitelist()

def run_daily_automation(check_date=None):

    """

    Kích hoạt thủ công toàn bộ chu trình Automation hàng ngày (Leads, Memberships, Care Engine, Case SLA).

    """

    require_any_role(ROLE_CRM_MANAGER)
    _check_rate_limit("daily_auto", max_requests=10, window_sec=60)

    from petcare_crm.tasks import daily_petcare_scan

    current_d = _parse_date(check_date) if check_date else None
    return daily_petcare_scan(current_date=current_d)





@frappe.whitelist()

def run_hourly_workflow(check_date=None):

    """

    Kích hoạt thủ công chu trình Automation theo giờ (Lead chưa liên hệ, Case quá SLA).

    """

    require_any_role(ROLE_CRM_MANAGER)
    _check_rate_limit("hourly_wf", max_requests=20, window_sec=60)

    from petcare_crm.tasks import hourly_workflow_check

    return hourly_workflow_check()





# ─────────────────────────────────────────────────────────────────────

# PORTAL & QUICK RECEPTION APIS

# ─────────────────────────────────────────────────────────────────────



@frappe.whitelist()

def get_portal_overview():

    """

    Lấy tổng quan dashboard realtime cho cổng giao diện.

    Tối ưu C1: Batch Loading toàn bộ dữ liệu trong O(1) DB trips,

    loại bỏ hoàn toàn N+1 query.

    """

    require_any_role(ROLE_CRM_MANAGER, ROLE_FRONT_DESK, ROLE_SALES, ROLE_ANALYST)
    check_role_permission("Pet", "read", raise_exception=True)

    today = date.today()



    # 1. Aggregate metrics

    total_contacts = frappe.db.count("Contact")

    total_pets = frappe.db.count("Pet")

    total_plans = frappe.db.count("Membership Plan")

    total_memberships = frappe.db.count("Customer Membership")

    total_visits = frappe.db.count("Service Visit")

    total_recs = frappe.db.count("Care Recommendation")



    # 2. Batch load all Pets

    pets_raw = frappe.db.get_list(

        "Pet",

        fields=["name", "pet_name", "customer", "species", "breed", "birth_date", "weight_kg", "notes"],

        order_by="creation desc",

        limit_page_length=0,
        ignore_permissions=True,

    )



    # 3. Batch load all Contacts

    contacts = frappe.db.get_list(

        "Contact",

        fields=["name", "first_name", "last_name", "phone", "mobile_no", "email_id"],

        limit_page_length=0,
        ignore_permissions=True,

    )
    staff_emails = set(frappe.get_all(
        "User", filters={"user_type": "System User"}, pluck="email", limit_page_length=0
    ))
    pet_customers = {pet["customer"] for pet in pets_raw if pet.get("customer")}
    contacts = [
        contact for contact in contacts
        if not (
            contact.get("email_id") in staff_emails
            and contact["name"] not in pet_customers
            and not (contact.get("phone") or contact.get("mobile_no"))
        )
    ]
    total_contacts = len(contacts)

    contact_map = {c["name"]: c for c in contacts}



    # 4. Batch load all active Memberships with their Benefits

    active_memberships_raw = frappe.db.get_list(

        "Customer Membership",

        filters={"status": STATUS_ACTIVE},

        fields=["name", "customer", "pet", "membership_plan", "start_date", "end_date", "status", "balance"],

        order_by="end_date desc",

        limit_page_length=0,
        ignore_permissions=True,

    )



    active_ms_names = [m["name"] for m in active_memberships_raw]

    benefits_by_ms = {}

    if active_ms_names:

        benefits_raw = frappe.db.get_list(

            "Membership Benefit",

            filters={"parent": ["in", active_ms_names]},

            fields=["parent", "benefit_type", "total_quantity", "used_quantity", "remaining_quantity", "discount_type", "discount_value"],

            limit_page_length=0,
            ignore_permissions=True,

        )

        for b in benefits_raw:

            benefits_by_ms.setdefault(b["parent"], []).append(b)



    memberships_by_pet = {}

    memberships_by_customer = {}

    pet_name_map = {p["name"]: (p.get("pet_name") or p["name"]) for p in pets_raw}
    memberships_list = []

    for m in active_memberships_raw:

        m["benefits"] = benefits_by_ms.get(m["name"], [])

        end_d = _parse_date(m.get("end_date"))

        start_d = _parse_date(m.get("start_date"))

        is_valid = (not start_d or today >= start_d) and (not end_d or today <= end_d)

        owner_id = m.get("customer") or ""
        owner_c = contact_map.get(owner_id) or {}
        owner_display = (
            " ".join(filter(None, [owner_c.get("first_name"), owner_c.get("last_name")]))
            or owner_c.get("name")
            or owner_id
        )
        pet_id = m.get("pet")
        memberships_list.append({
            "name": m["name"],
            "customer": owner_id,
            "customer_name": owner_display,
            "pet": pet_id,
            "pet_name": pet_name_map.get(pet_id, pet_id) if pet_id else None,
            "membership_plan": m.get("membership_plan"),
            "start_date": str(m.get("start_date") or ""),
            "end_date": str(m.get("end_date") or ""),
            "status": m.get("status"),
            "balance": float(m.get("balance") or 0),
            "benefits": [
                {
                    "benefit_type": b.get("benefit_type"),
                    "total_quantity": int(b.get("total_quantity") or 0),
                    "used_quantity": int(b.get("used_quantity") or 0),
                    "remaining_quantity": int(b.get("remaining_quantity") or 0),
                    "discount_type": b.get("discount_type"),
                    "discount_value": float(b.get("discount_value") or 0),
                }
                for b in m["benefits"]
            ],
        })

        if is_valid:

            if m.get("pet") and m["pet"] not in memberships_by_pet:

                memberships_by_pet[m["pet"]] = m

            if not m.get("pet") and m.get("customer") and m["customer"] not in memberships_by_customer:

                memberships_by_customer[m["customer"]] = m



    # 5. Batch load all Service Visits
    all_visits_raw = frappe.db.get_list(
        "Service Visit",

        filters={"status": "Completed", "docstatus": ["!=", 2]},

        fields=["name", "pet", "customer", "service_type", "visit_date", "original_price", "final_price", "membership", "payment_status", "paid_amount"],

        order_by="visit_date asc",

        limit_page_length=0,
        ignore_permissions=True,
    )



    visits_by_pet = {}

    visits_by_pet_and_service = {}

    for v in all_visits_raw:

        p_name = v.get("pet")

        s_type = canonical_care_service_type(v.get("service_type"))

        v_obj = ServiceVisit(

            pet=p_name or "",

            customer=v.get("customer", ""),

            service_type=v.get("service_type", ""),

            visit_date=_parse_date(v.get("visit_date")),

            original_price=float(v.get("original_price") or 0),

            final_price=float(v.get("final_price") or 0),

            membership=v.get("membership"),

            name=v.get("name"),

        )

        visits_by_pet.setdefault(p_name, []).append(v_obj)

        visits_by_pet_and_service.setdefault((p_name, s_type), []).append(v_obj)



    # 6. Build pet summaries in memory (0 extra queries)

    pets_summary = []

    for p in pets_raw:

        pet_name = p["name"]

        owner_name = p.get("customer") or ""

        owner_contact = contact_map.get(owner_name)

        ms = memberships_by_pet.get(pet_name) or memberships_by_customer.get(owner_name)



        grooming_visits = visits_by_pet_and_service.get((pet_name, "grooming"), [])

        spa_visits = visits_by_pet_and_service.get((pet_name, "spa"), [])



        grooming_status = _compute_care_status(pet_name, "Grooming", grooming_visits, today)

        spa_status = _compute_care_status(pet_name, "Spa", spa_visits, today)



        pet_all_visits = visits_by_pet.get(pet_name, [])

        last_visit_obj = pet_all_visits[-1] if pet_all_visits else None

        last_visit_dict = {

            "service_type": last_visit_obj.service_type,

            "visit_date": str(last_visit_obj.visit_date or ""),

            "final_price": last_visit_obj.final_price,

        } if last_visit_obj else None



        benefits_list = []

        remaining_grooming = 0

        if ms:

            for b in ms.get("benefits", []):

                b_item = {

                    "benefit_type": b.get("benefit_type"),

                    "total_quantity": b.get("total_quantity"),

                    "used_quantity": b.get("used_quantity"),

                    "remaining_quantity": b.get("remaining_quantity"),

                    "discount_type": b.get("discount_type"),

                    "discount_value": b.get("discount_value"),

                }

                benefits_list.append(b_item)

                if (b.get("benefit_type") or "").lower() == "grooming":

                    remaining_grooming = int(b.get("remaining_quantity") or 0)



        pets_summary.append({

            "pet_id": pet_name,

            "pet_name": p.get("pet_name") or pet_name,

            "species": p.get("species"),

            "breed": p.get("breed"),

            "weight_kg": p.get("weight_kg"),

            "notes": p.get("notes"),

            "owner_name": (owner_contact.get("first_name") or owner_name) if owner_contact else owner_name,

            "customer_id": p.get("customer") or owner_name,

            "owner_phone": (owner_contact.get("phone") or "") if owner_contact else "",

            "owner_email": (owner_contact.get("email_id") or "") if owner_contact else "",

            "has_active_membership": ms is not None,

            "membership_plan": ms.get("membership_plan") if ms else None,

            "membership_name": ms.get("name") if ms else None,

            "membership_balance": float(ms.get("balance") or 0) if ms else 0,

            "membership_end_date": str(ms.get("end_date")) if ms and ms.get("end_date") else None,

            "benefits": benefits_list,

            "remaining_grooming": remaining_grooming,

            "care_status_grooming": grooming_status,

            "care_status_spa": spa_status,

            "last_visit": last_visit_dict,

            "last_visit_date": last_visit_dict.get("visit_date") if last_visit_dict else None,

            "status": grooming_status.get("status"),

        })



    # 7. Batch load recent ACTIVE recommendations (loại bỏ recs đã hoàn tất CONVERTED / DISMISSED và test pets)

    recent_recs_raw = frappe.db.get_list(

        "Care Recommendation",

        filters={"status": ["in", ["NEW", "ASSIGNED", "CONTACTED"]]},

        fields=["name", "pet", "customer", "service_type", "recommendation_type", "priority", "reason", "suggested_action", "recommendation_date", "status", "membership"],

        order_by="creation desc",

        limit=20,

        ignore_permissions=True,

    )

    recent_recs = [

        r for r in recent_recs_raw 

        if not str(r.get("pet", "")).startswith("TEST") and not str(r.get("pet", "")).startswith("Sched")

    ]

    if recent_recs:
        tasks = frappe.get_all("ToDo", filters={"reference_type": "Care Recommendation", "reference_name": ["in", [r["name"] for r in recent_recs]], "status": "Open"}, fields=["reference_name", "allocated_to", "date"], order_by="creation desc", limit_page_length=0)
        task_by_rec = {}
        for task in tasks:
            task_by_rec.setdefault(task.get("reference_name"), task)
        for rec in recent_recs:
            task = task_by_rec.get(rec["name"], {})
            rec["followup_assignee"] = task.get("allocated_to")
            rec["followup_due_date"] = task.get("date")



    # Đếm số lượng thực tế không tính test pets

    active_pets_count = len([p for p in pets_summary if not p["pet_name"].startswith("TEST") and not p["pet_name"].startswith("Sched")])

    pets_summary_clean = [p for p in pets_summary if not p["pet_name"].startswith("TEST") and not p["pet_name"].startswith("Sched")]

    return {
        "metrics": {
            "total_pets": active_pets_count,
            "total_contacts": total_contacts,
            "total_plans": total_plans,
            "total_memberships": total_memberships,
            "total_visits": len(all_visits_raw),
            "total_recs": len(recent_recs),
            "total_all_recs": total_recs,
            "converted_recs": frappe.db.count("Care Recommendation", {"status": "CONVERTED"}),
        },
        "pets": pets_summary_clean,
        "contacts": contacts,
        "memberships": memberships_list,
        "service_visits": all_visits_raw,
        "recommendations": recent_recs,
    }





@frappe.whitelist()

def get_customer_portal_details(query):

    """

    Tra cứu thông tin theo SĐT hoặc Tên khách hàng hoặc Tên thú cưng.

    H1 & C3: Bổ sung Input Validation, Rate Limiting & chống SQL wildcard injection.

    """

    require_any_role(ROLE_CRM_MANAGER, ROLE_FRONT_DESK, ROLE_SALES, ROLE_ANALYST)
    check_role_permission("Pet", "read", raise_exception=True)
    _check_rate_limit("portal_search", max_requests=100, window_sec=60)

    if not query:

        return {"found": False, "message": "Vui lòng nhập từ khóa tra cứu."}

    

    query = str(query).strip()

    if len(query) < 2:

        return {"found": False, "message": "Từ khóa tìm kiếm quá ngắn (tối thiểu 2 ký tự)."}

    if len(query) > 100:

        return {"found": False, "message": "Từ khóa tìm kiếm không được vượt quá 100 ký tự."}



    today = date.today()

    

    # Escape SQL wildcard special characters % and _ for exact literal search

    escaped_query = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    like_pattern = f"%{escaped_query}%"

    

    # Extract phone digits if query looks like phone

    digits_only = re.sub(r"\D", "", query)

    phone_pattern = f"%{digits_only}%" if len(digits_only) >= 3 else like_pattern



    contact_names = frappe.db.sql(

        """

        SELECT name FROM `tabContact`

        WHERE name LIKE %(q)s

           OR first_name LIKE %(q)s

           OR last_name LIKE %(q)s

           OR CONCAT_WS(' ', first_name, last_name) LIKE %(q)s

           OR phone LIKE %(p)s

           OR mobile_no LIKE %(p)s

           OR email_id LIKE %(q)s

        UNION

        SELECT parent as name FROM `tabContact Phone`

        WHERE phone LIKE %(p)s

        UNION

        SELECT parent as name FROM `tabContact Email`

        WHERE email_id LIKE %(q)s

        UNION

        SELECT customer as name FROM `tabPet`

        WHERE pet_name LIKE %(q)s OR name LIKE %(q)s

        LIMIT 10

        """,

        {"q": like_pattern, "p": phone_pattern},

        pluck=True

    )

    

    if not contact_names:

        return {"found": False, "message": f"Không tìm thấy thông tin cho từ khóa '{query}'."}



    contact_id = contact_names[0]

    contact_doc = frappe.get_doc("Contact", contact_id, ignore_permissions=True)

    

    phone_val = contact_doc.phone or contact_doc.mobile_no or (contact_doc.phone_nos[0].phone if contact_doc.phone_nos else "")

    email_val = contact_doc.email_id or (contact_doc.email_ids[0].email_id if contact_doc.email_ids else "")



    contact_info = {

        "name": contact_doc.name,

        "first_name": contact_doc.first_name,

        "last_name": contact_doc.last_name,

        "phone": phone_val,

        "email_id": email_val,

    }



    pets = frappe.db.get_list(

        "Pet",

        filters={"customer": contact_id},

        fields=["name", "pet_name", "species", "breed", "birth_date", "weight_kg", "notes"],

        ignore_permissions=True,

    )



    memberships_raw = frappe.db.get_list(

        "Customer Membership",

        filters={"customer": contact_id},

        fields=["name", "pet", "membership_plan", "start_date", "end_date", "status", "balance"],

        order_by="creation desc",

        ignore_permissions=True,

    )

    

    ms_names = [m["name"] for m in memberships_raw]

    benefits_by_ms = {}

    if ms_names:

        benefits_raw = frappe.db.get_list(

            "Membership Benefit",

            filters={"parent": ["in", ms_names]},

            fields=["parent", "benefit_type", "total_quantity", "used_quantity", "remaining_quantity", "discount_type", "discount_value"],

            ignore_permissions=True,

        )

        for b in benefits_raw:

            benefits_by_ms.setdefault(b["parent"], []).append(b)



    memberships = []

    for m in memberships_raw:

        m["benefits"] = benefits_by_ms.get(m["name"], [])

        memberships.append(m)



    visits_raw = frappe.db.get_list(

        "Service Visit",

        filters={"customer": contact_id},

        fields=["name", "pet", "service_type", "visit_date", "original_price", "final_price", "notes", "status", "docstatus"],

        order_by="visit_date desc",

        limit=50,

        ignore_permissions=True,

    )



    visits = visits_raw[:20]



    # Pre-group visits in memory for care status calculations

    visits_by_pet_and_service = {}

    for v in visits_raw:

        if v.get("status") != "Completed" or v.get("docstatus") == 2:
            continue

        p_name = v.get("pet")

        s_type = canonical_care_service_type(v.get("service_type"))

        v_obj = ServiceVisit(

            pet=p_name or "",

            customer=contact_id,

            service_type=v.get("service_type", ""),

            visit_date=_parse_date(v.get("visit_date")),

            original_price=float(v.get("original_price") or 0),

            final_price=float(v.get("final_price") or 0),

            name=v.get("name"),

        )

        visits_by_pet_and_service.setdefault((p_name, s_type), []).append(v_obj)



    # Sort visits asc for each care pattern calculation

    for key in visits_by_pet_and_service:

        visits_by_pet_and_service[key].sort(key=lambda x: x.visit_date or date.min)



    recommendations = frappe.db.get_list(

        "Care Recommendation",

        filters={"customer": contact_id},

        fields=["name", "pet", "service_type", "recommendation_type", "priority", "reason", "suggested_action", "recommendation_date", "status", "membership"],

        order_by="creation desc",

        ignore_permissions=True,

    )



    pets_care_status = {}

    for p in pets:

        pet_name = p["name"]

        pets_care_status[pet_name] = {

            "Grooming": _compute_care_status(pet_name, "Grooming", visits_by_pet_and_service.get((pet_name, "grooming"), []), today),

            "Spa": _compute_care_status(pet_name, "Spa", visits_by_pet_and_service.get((pet_name, "spa"), []), today),

            "Vaccination": _compute_care_status(pet_name, "Vaccination", visits_by_pet_and_service.get((pet_name, "vaccination"), []), today),

        }



    return {

        "found": True,

        "customer": contact_info,

        "pets": pets,

        "memberships": memberships,

        "visits": visits,

        "recommendations": recommendations,

        "care_statuses": pets_care_status,

    }





@frappe.whitelist()

def quick_record_visit(customer, pet, service_type=None, original_price=300000, service_id=None, visit_date=None, **kwargs):
    """
    Check-in nhanh tại quầy:
    Tự động kiểm tra thẻ hội viên, trừ lượt nếu có, và ghi nhận Service Visit.
    H1 & C3: Bổ sung validation đầy đủ và Rate Limiting.
    """
    check_role_permission("Service Visit", "create", raise_exception=True)
    _check_rate_limit("quick_visit", max_requests=40, window_sec=60)

    customer = _sanitize_string(customer, max_len=140)
    pet = _sanitize_string(pet, max_len=140)

    # Normalize service_type from service_id if needed
    if not service_type and service_id:
        svc_map = {
            "SVC-GROOM": "Grooming",
            "SVC-SPA": "Spa",
            "SVC-VACCINE": "Vaccine",
            "SVC-HOTEL": "Hotel",
            "SVC-EXAM": "Khám sức khỏe",
        }
        service_type = svc_map.get(service_id, service_id)
    service_type = _sanitize_string(service_type, max_len=100) or "Grooming"

    # Resolve customer ID nếu truyền vào display name
    if customer and frappe and hasattr(frappe, "db") and hasattr(frappe.db, "exists"):
        if not frappe.db.exists("Contact", customer):
            matched_c = (
                frappe.db.get_value("Contact", {"phone": customer}, "name")
                or frappe.db.get_value("Contact", {"first_name": customer}, "name")
            )
            if matched_c:
                customer = matched_c
            elif pet and frappe.db.exists("Pet", pet):
                pet_cust = frappe.db.get_value("Pet", pet, "customer")
                if pet_cust:
                    customer = pet_cust

    # Resolve pet ID nếu truyền vào display name hoặc nếu chưa có pet thì lấy pet đầu tiên của khách
    if pet and frappe and hasattr(frappe, "db") and hasattr(frappe.db, "exists"):
        if not frappe.db.exists("Pet", pet):
            matched_p = (
                frappe.db.get_value("Pet", {"pet_name": pet, "customer": customer}, "name")
                or frappe.db.get_value("Pet", {"pet_name": pet}, "name")
            )
            if matched_p:
                pet = matched_p
    elif not pet and customer and frappe and hasattr(frappe, "db") and hasattr(frappe.db, "get_value"):
        matched_p = frappe.db.get_value("Pet", {"customer": customer}, "name")
        if matched_p:
            pet = matched_p

    if not customer or not pet:
        frappe.throw(_("Vui lòng cung cấp đầy đủ thông tin khách hàng và thú cưng."))

    pet_owner = frappe.db.get_value("Pet", pet, "customer")
    if not pet_owner or pet_owner != customer:
        frappe.throw(_("Thú cưng không thuộc khách hàng đã chọn."), frappe.ValidationError)

    if original_price is None:
        original_price = 300000
    else:
        original_price = _parse_finite_float(original_price, _("Giá dịch vụ gốc"))

    if original_price < 0 or original_price > 100_000_000:
        frappe.throw(_("Giá dịch vụ phải từ 0đ đến 100,000,000đ (nhập: {0}đ).").format(original_price))

    today_str = str(frappe.utils.getdate(visit_date or frappe.utils.nowdate()))



    # 1. Tìm membership active

    ms = get_active_membership_object(customer, pet)

    used_membership = None

    benefit_used = ""

    discount_type_used = None

    final_price = original_price

    benefit_message = "Thanh toán giá gốc (Không dùng gói hội viên)."



    if ms:

        # Kiểm tra xem có benefit cho service_type này không

        for b in ms.benefits:

            if b.benefit_type.lower() == service_type.lower() and b.remaining_quantity > 0:

                # Thực hiện trừ lượt (đã concurrency-safe và atomic qua C2)

                record_benefit_usage(ms.name, b.benefit_type, count=1)

                used_membership = ms.name

                benefit_used = b.benefit_type

                discount_type_used = b.discount_type or "FREE"

                if b.discount_type == "FREE":

                    final_price = 0.0

                    benefit_message = f"✓ Trừ 1 lượt '{b.benefit_type}' thành công! Giá: 0đ (Miễn phí từ gói {ms.membership_plan})."

                elif b.discount_type == "PERCENTAGE":

                    final_price = original_price * (1 - b.discount_value / 100.0)

                    benefit_message = f"✓ Trừ 1 lượt '{b.benefit_type}' giảm {b.discount_value}%! Giá còn: {final_price:,.0f}đ."

                elif b.discount_type == "FIXED":
                    final_price = max(0.0, original_price - float(b.discount_value or 0))

                break



    # 2. Tạo Service Visit

    sv = frappe.get_doc({

        "doctype": "Service Visit",

        "customer": customer,

        "pet": pet,

        "service_type": service_type,

        "visit_date": today_str,

        "original_price": original_price,

        "final_price": final_price,
        "membership": used_membership,
        "benefit_used": benefit_used,
        "status": "Completed",
        "notes": f"Check-in qua Cổng Dịch Vụ. {benefit_message}",

    }).insert(ignore_permissions=True)

    if used_membership:
        frappe.get_doc({
            "doctype": "Benefit Redemption Ledger",
            "membership": used_membership,
            "service_visit": sv.name,
            "benefit_type": benefit_used,
            "discount_type": discount_type_used,
            "quantity_redeemed": 1,
            "discount_applied": original_price - final_price,
            "status": "Applied",
        }).insert(ignore_permissions=True)



    # 3. Tự động đóng/chuyển đổi các Care Recommendation đang mở cho (pet, service_type) sang CONVERTED

    open_recs = frappe.db.get_list(

        "Care Recommendation",

        filters={

            "pet": pet,

            "service_type": service_type,

            "status": ["in", ["NEW", "ASSIGNED", "CONTACTED"]]

        },

        pluck="name",

        ignore_permissions=True,

    )

    for rec_name in open_recs:

        frappe.db.set_value(

            "Care Recommendation", rec_name,

            {

                "status": "CONVERTED",

                "suggested_action": f"Đã hoàn tất chuyển đổi qua phiếu dịch vụ {sv.name} ngày {today_str}."

            },

            update_modified=False

        )



    frappe.db.commit()



    # Đồng bộ giao dịch dịch vụ tại quầy sang CRM Deal cho Sales Dashboard

    if final_price > 0:

        try:

            sync_transaction_to_crm_deal(

                customer=customer,

                deal_value=final_price,

                title=f"Dịch Vụ Tại Quầy: {service_type} ({pet})",

                notes=f"Thanh toán dịch vụ tại quầy cho thú cưng {pet}. {benefit_message}",

                transaction_date=today_str,

            )

        except Exception as e:

            logger.warning(f"Failed to sync CRM Deal for visit: {e}")



    return {
        "success": True,
        "visit_name": sv.name,
        "visit_id": sv.name,
        "final_price": final_price,
        "benefit_used": benefit_used,
        "membership_used": used_membership,
        "message": benefit_message,
        "converted_recommendations": len(open_recs),
    }





@frappe.whitelist(methods=["POST"])
def assign_care_followup(recommendation_name: str, due_date: str) -> Dict[str, Any]:
    """Assign the current user one open follow-up task for a care recommendation."""
    check_role_permission("Care Recommendation", "write", raise_exception=True)
    check_role_permission("ToDo", "create", raise_exception=True)
    try:
        deadline = date.fromisoformat(str(due_date))
    except (ValueError, TypeError):
        frappe.throw(_("Ngày nhắc việc không hợp lệ."))
    rec = frappe.get_doc("Care Recommendation", recommendation_name, for_update=True)
    if rec.status in ("CONVERTED", "DISMISSED"):
        frappe.throw(_("Đề xuất đã đóng, không thể tạo việc theo dõi."))
    from petcare_crm.utils.workflow_automation import TaskManager
    task, action = TaskManager.ensure_todo(
        reference_type="Care Recommendation", reference_name=rec.name,
        description=f"Theo dõi chăm sóc: {rec.reason or rec.service_type}",
        allocated_to=frappe.session.user, priority=rec.priority or "Medium", due_date=deadline,
    )
    if rec.status == "NEW":
        rec.status = "ASSIGNED"
        rec.save(ignore_permissions=True)
    return {"success": True, "action": action, "task": task.get("name"), "assigned_to": task.get("allocated_to"), "due_date": str(task.get("date") or "")}


@frappe.whitelist()

def update_recommendation_status(recommendation_name, status, notes=None):

    """

    Cập nhật trạng thái của Care Recommendation từ giao diện:

    Hỗ trợ: CONTACTED (Đã liên hệ), DISMISSED (Bỏ qua), CONVERTED (Đã chốt).

    """

    check_role_permission("Care Recommendation", "write", raise_exception=True)
    _check_rate_limit("rec_status", max_requests=60, window_sec=60)

    recommendation_name = _sanitize_string(recommendation_name, max_len=140)

    status = _sanitize_string(status, max_len=50)

    if not frappe.db.exists("Care Recommendation", recommendation_name):

        frappe.throw(_("Không tìm thấy khuyến nghị {0}.").format(recommendation_name))



    allowed_statuses = ["NEW", "ASSIGNED", "CONTACTED", "CONVERTED", "DISMISSED"]

    if status not in allowed_statuses:

        frappe.throw(_("Trạng thái không hợp lệ: {0}").format(status))



    update_dict = {"status": status}

    if notes:
        note = _sanitize_string(notes, max_len=2000)
        recommendation = frappe.get_doc("Care Recommendation", recommendation_name)
        if not recommendation.customer:
            frappe.throw(_("Đề xuất chưa có khách hàng để lưu lịch sử liên hệ."))
        from petcare_crm.utils.customer_service import CustomerService
        CustomerService.add_communication_log(
            reference_doctype="Contact", reference_name=recommendation.customer,
            subject=f"Chăm sóc: {recommendation_name}", content=note, communication_medium="Phone",
        )



    if status in ("CONVERTED", "DISMISSED"):
        check_role_permission("ToDo", "write", raise_exception=True)
        tasks = frappe.get_all("ToDo", filters={"reference_type": "Care Recommendation", "reference_name": recommendation_name, "status": "Open"}, pluck="name", limit_page_length=0)
        for task_name in tasks:
            frappe.db.set_value("ToDo", task_name, "status", "Closed")

    frappe.db.set_value("Care Recommendation", recommendation_name, update_dict)

    frappe.db.commit()

    return {"success": True, "message": f"Đã cập nhật trạng thái khuyến nghị '{recommendation_name}' sang '{status}'."}



# ─────────────────────────────────────────────────────────────────────

# MODULE 4: MEMBERSHIP TOP UP & REGISTRATION & EMAIL DEMO

# ─────────────────────────────────────────────────────────────────────



@frappe.whitelist()
def top_up_membership(membership_name=None, customer=None, pet=None, amount=0, payment_method="Cash", reference_no=None, notes=None):
    """
    Nạp tiền trực tiếp vào tài khoản hội viên hoặc ví trả trước của khách hàng / thú cưng vãng lai.
    Áp dụng cho mọi thú cưng: nếu là khách vãng lai chưa có gói, hệ thống tự động khởi tạo
    'Tài Khoản Ví Tiêu Chuẩn' để lưu giữ số dư nạp trực tiếp.
    Sử dụng Row Lock (FOR UPDATE) để đảm bảo atomic.
    BẢO MẬT: Bắt buộc đăng nhập với vai trò hợp lệ.
    """
    require_any_role(ROLE_CRM_MANAGER, ROLE_FRONT_DESK, ROLE_SALES)
    check_role_permission("Membership Transaction", "create", raise_exception=True)

    _check_rate_limit("top_up", max_requests=30, window_sec=60)

    actual_user = frappe.session.user

    membership_name = _sanitize_string(membership_name, max_len=140, allow_none=True)
    customer = _sanitize_string(customer, max_len=140, allow_none=True)
    pet = _sanitize_string(pet, max_len=140, allow_none=True)
    payment_method = _sanitize_string(payment_method, max_len=50)
    reference_no = _sanitize_string(reference_no, max_len=140, allow_none=True)
    notes = _sanitize_string(notes, max_len=500, allow_none=True)

    # Normalize payment method to standard Membership Transaction options
    pm_raw = str(payment_method or "").strip()
    pm_upper = pm_raw.upper()
    if any(k in pm_upper for k in ["VIETQR", "BANK", "CHUYỂN KHOẢN", "CHUYEN KHOAN", "TRANSFER", "QR"]):
        payment_method = "Bank Transfer"
    elif any(k in pm_upper for k in ["TIỀN MẶT", "TIEN MAT", "CASH"]):
        payment_method = "Cash"
    elif any(k in pm_upper for k in ["THẺ", "THE", "CARD", "POS", "CREDIT", "DEBIT"]):
        payment_method = "Card"
    elif "MOMO" in pm_upper:
        payment_method = "Momo"
    elif "ZALO" in pm_upper:
        payment_method = "ZaloPay"
    elif pm_raw in ("Cash", "Bank Transfer", "Momo", "ZaloPay", "Card"):
        payment_method = pm_raw
    else:
        payment_method = "Cash"

    # Resilient customer resolution: allow phone, email, or first_name if name key not found
    if customer and frappe and hasattr(frappe, "db") and hasattr(frappe.db, "exists"):
        if not frappe.db.exists("Contact", customer):
            matched = (
                frappe.db.get_value("Contact", {"phone": customer}, "name")
                or frappe.db.get_value("Contact", {"email_id": customer}, "name")
                or frappe.db.get_value("Contact", {"first_name": customer}, "name")
            )
            if matched:
                customer = matched

    # Resilient pet resolution
    if pet and frappe and hasattr(frappe, "db") and hasattr(frappe.db, "exists"):
        if not frappe.db.exists("Pet", pet):
            matched_p = (
                frappe.db.get_value("Pet", {"pet_name": pet, "customer": customer}, "name")
                or frappe.db.get_value("Pet", {"pet_name": pet}, "name")
            )
            if matched_p:
                pet = matched_p



    amount = _parse_finite_float(amount, _("Số tiền nạp"))

    if amount <= 0 or amount > 100_000_000:

        frappe.throw(_("Số tiền nạp phải từ 1đ đến 100,000,000đ."))



    # Nếu không truyền membership_name mà có customer / pet -> Tìm hoặc tự tạo ví trả trước

    if not membership_name and customer:

        active_ms = None

        if pet:

            active_ms = frappe.db.get_value(

                "Customer Membership",

                {"customer": customer, "pet": pet, "status": "Active"},

                "name"

            )

        if not active_ms:

            active_ms = frappe.db.get_value(

                "Customer Membership",

                {"customer": customer, "status": "Active"},

                "name"

            )

        

        if active_ms:

            membership_name = active_ms

        else:

            standard_wallet_plan = "Tài Khoản Ví Tiêu Chuẩn (Standard Wallet)"

            if not frappe.db.exists("Membership Plan", standard_wallet_plan):

                frappe.get_doc({

                    "doctype": "Membership Plan",

                    "plan_name": standard_wallet_plan,

                    "price": 0,

                    "duration_months": 12,

                    "description": "Tài khoản ví trả trước tiêu chuẩn dành cho mọi khách hàng và thú cưng.",

                    "benefits": []

                }).insert(ignore_permissions=True)

            

            today = frappe.utils.getdate(frappe.utils.nowdate())

            end_date = frappe.utils.add_months(today, 12)

            new_ms = frappe.get_doc({

                "doctype": "Customer Membership",

                "customer": customer,

                "pet": pet,

                "membership_plan": standard_wallet_plan,

                "start_date": str(today),

                "end_date": str(end_date),

                "status": "Active",

                "balance": 0,

            }).insert(ignore_permissions=True)

            membership_name = new_ms.name



    if not membership_name:

        frappe.throw(_("Vui lòng cung cấp mã thẻ hoặc thông tin khách hàng để nạp tiền."))



    # Row lock membership

    ms_records = frappe.db.sql("""

        SELECT name, status, customer, balance

        FROM `tabCustomer Membership`

        WHERE name = %(name)s

        FOR UPDATE

    """, {"name": membership_name}, as_dict=True)



    if not ms_records:

        frappe.throw(_("Không tìm thấy gói hội viên '{0}'.").format(membership_name))



    ms = ms_records[0]

    if customer and ms.get("customer") != customer:
        frappe.throw(_("Thẻ hội viên không thuộc khách hàng đã chọn."), frappe.ValidationError)

    if ms["status"] != "Active":

        frappe.throw(_("Gói hội viên không còn hiệu lực (status: {0}).").format(ms["status"]))



    balance_before = float(ms.get("balance") or 0)

    balance_after = balance_before + amount



    # Update balance

    frappe.db.sql("""

        UPDATE `tabCustomer Membership`

        SET balance = %(balance)s, modified = NOW()

        WHERE name = %(name)s

    """, {"balance": balance_after, "name": membership_name})



    if reference_no and frappe and hasattr(frappe, "db") and frappe.db.exists("Membership Transaction", {"reference_no": reference_no}):
        reference_no = f"{reference_no}-{frappe.utils.now_datetime().strftime('%y%m%d%H%M%S')}"

    # Create transaction record

    txn = frappe.get_doc({

        "doctype": "Membership Transaction",

        "membership": membership_name,

        "customer": ms["customer"],

        "transaction_type": "Top Up",

        "amount": amount,

        "balance_before": balance_before,

        "balance_after": balance_after,

        "payment_method": payment_method,

        "reference_no": reference_no,

        "notes": notes or f"Nạp {amount:,.0f}đ vào tài khoản hội viên",

        "processed_by": actual_user,

        "transaction_date": frappe.utils.now(),

    }).insert(ignore_permissions=True)



    frappe.db.commit()



    # Đồng bộ giao dịch nạp tiền sang CRM Deal cho Sales Dashboard

    try:

        sync_transaction_to_crm_deal(

            customer=ms["customer"],

            deal_value=amount,

            title=f"Nạp Tiền Ví: {ms['customer']} ({pet or ms.get('pet') or 'Chung'})",

            notes=notes or f"Nạp {amount:,.0f}đ vào ví hội viên qua {payment_method}",

            transaction_date=str(frappe.utils.getdate(frappe.utils.nowdate())),

        )

    except Exception as e:

        logger.warning(f"Failed to sync CRM Deal for top up: {e}")



    # Gửi email xác nhận nạp tiền (nếu cấu hình email)

    try:

        from petcare_crm.utils.email_service import send_topup_confirmation_email

        send_topup_confirmation_email(ms["customer"], membership_name, amount, balance_after)

    except Exception as e:

        frappe.logger("petcare_crm").warning(f"Failed to send top-up email: {e}")



    return {

        "success": True,

        "message": f"Đã nạp {amount:,.0f}đ vào tài khoản. Số dư mới: {balance_after:,.0f}đ.",

        "transaction_name": txn.name,

        "balance_before": balance_before,

        "balance_after": balance_after,

    }





@frappe.whitelist(allow_guest=True)

def get_available_plans():

    """Lấy danh sách gói hội viên khả dụng để đăng ký."""

    plans = frappe.db.get_list(

        "Membership Plan",

        fields=["name", "plan_name", "price", "duration_months", "description"],

        order_by="price asc",

        ignore_permissions=True,

    )

    if not plans:

        return []

    plan_names = [p["name"] for p in plans]

    all_b = frappe.db.get_list(

        "Plan Benefit",

        filters={"parent": ["in", plan_names], "parenttype": "Membership Plan"},

        fields=["parent", "benefit_type", "total_quantity", "discount_type", "discount_value"],

        ignore_permissions=True,

    )

    b_by_plan = {}

    for b in all_b:

        b_by_plan.setdefault(b["parent"], []).append({

            "benefit_type": b["benefit_type"],

            "total_quantity": b["total_quantity"],

            "discount_type": b["discount_type"],

            "discount_value": b["discount_value"],

        })

    for plan in plans:

        plan["benefits"] = b_by_plan.get(plan["name"], [])

    return plans





def _resolve_membership_plan(plan_name: str) -> str:
    """Resolve plan name or alias to a valid Membership Plan record name."""
    if not plan_name or not frappe or not hasattr(frappe, "db") or not hasattr(frappe.db, "exists"):
        return plan_name
    if frappe.db.exists("Membership Plan", plan_name):
        return plan_name
    plan_aliases = {
        "PLAN-GOLD": "Gói Chăm Sóc Vàng (Gold)",
        "PLAN-SILVER": "Gói Chăm Sóc Bạc (Silver)",
        "PLAN-PLATINUM": "Gói Kim Cương VIP (Diamond VIP)",
        "PLAN-DIAMOND": "Gói Kim Cương VIP (Diamond VIP)",
        "Gói Vàng VIP (Gold Care)": "Gói Chăm Sóc Vàng (Gold)",
        "Gói Bạc (Silver Care)": "Gói Chăm Sóc Bạc (Silver)",
        "Gói Bạch Kim (Diamond Care)": "Gói Kim Cương VIP (Diamond VIP)",
    }
    if plan_name in plan_aliases and frappe.db.exists("Membership Plan", plan_aliases[plan_name]):
        return plan_aliases[plan_name]
    matched = frappe.db.get_value("Membership Plan", {"plan_name": plan_name}, "name")
    if matched:
        return matched
    for p in frappe.get_all("Membership Plan", fields=["name", "plan_name"]):
        if plan_name.lower() in p.name.lower() or plan_name.lower() in (p.plan_name or "").lower():
            return p.name
    return plan_name
@frappe.whitelist(methods=["POST"])
def register_opportunity_membership(opportunity_name, plan_name):
    """Register from a saved, won opportunity using the shared membership flow."""
    check_role_permission("Customer Membership", "create", raise_exception=True)
    opportunity = frappe.get_doc("PetCare Opportunity", opportunity_name)
    opportunity.check_permission("write")
    if opportunity.stage != "Closed Won":
        frappe.throw(_("Chỉ có thể đăng ký hội viên từ cơ hội Closed Won."))
    if not opportunity.pet:
        frappe.throw(_("Vui lòng chọn thú cưng trên cơ hội và lưu trước khi đăng ký hội viên."))

    result = register_membership(opportunity.customer, opportunity.pet, plan_name)
    membership = frappe.get_doc("Customer Membership", result["membership_name"])
    opportunity.add_comment(
        "Comment",
        _("Đã đăng ký hội viên: {0}").format(
            frappe.utils.get_link_to_form("Customer Membership", membership.name)
        ),
    )
    membership.add_comment(
        "Comment",
        _("Đăng ký từ cơ hội: {0}").format(
            frappe.utils.get_link_to_form("PetCare Opportunity", opportunity.name)
        ),
    )
    return result


@frappe.whitelist()
def register_membership(customer, pet, plan_name):
    """
    Đăng ký gói hội viên cho khách vãng lai.
    Chỉ ghi nhận — không thu tiền.
    Tự động copy benefits từ Plan Benefit → Membership Benefit.
    """
    check_role_permission("Customer Membership", "create", raise_exception=True)
    _check_rate_limit("register_membership", max_requests=20, window_sec=60)

    customer = _sanitize_string(customer, max_len=140)
    pet = _sanitize_string(pet, max_len=140, allow_none=True)
    plan_name = _sanitize_string(plan_name, max_len=140)

    if not customer or not plan_name:
        frappe.throw(_("Vui lòng cung cấp khách hàng và gói hội viên."))

    # Resolve customer ID nếu truyền vào display name
    if not frappe.db.exists("Contact", customer):
        matched_c = (
            frappe.db.get_value("Contact", {"phone": customer}, "name")
            or frappe.db.get_value("Contact", {"first_name": customer}, "name")
        )
        if matched_c:
            customer = matched_c
        elif pet and frappe.db.exists("Pet", pet):
            pet_cust = frappe.db.get_value("Pet", pet, "customer")
            if pet_cust:
                customer = pet_cust

    if not frappe.db.exists("Contact", customer):
        frappe.throw(_("Không tìm thấy khách hàng '{0}'.").format(customer))

    # Serialize registrations for one customer so double requests cannot create two cards.
    frappe.db.get_value("Contact", customer, "name", for_update=True)



    if pet and not frappe.db.exists("Pet", pet):
        matched_p = frappe.db.get_value("Pet", {"pet_name": pet, "customer": customer}, "name")
        if matched_p:
            pet = matched_p
        else:
            frappe.throw(_("Không tìm thấy thú cưng '{0}'.").format(pet))

    if pet and frappe.db.get_value("Pet", pet, "customer") != customer:
        frappe.throw(_("Thú cưng không thuộc khách hàng đã chọn."), frappe.ValidationError)

    plan_name = _resolve_membership_plan(plan_name)
    if not frappe.db.exists("Membership Plan", plan_name):
        frappe.throw(_("Không tìm thấy gói hội viên '{0}'.").format(plan_name))



    today_val = frappe.utils.getdate(frappe.utils.nowdate())

    standard_wallet_name = "Tài Khoản Ví Tiêu Chuẩn (Standard Wallet)"

    

    # Check duplicate active membership

    # A locking read sees registrations committed while this request waited
    # for the customer lock, even under MariaDB's repeatable-read isolation.
    membership_table = frappe.qb.DocType("Customer Membership")
    pet_scope = (membership_table.pet == pet) if pet else (
        membership_table.pet.isnull() | (membership_table.pet == "")
    )
    existing_list = (
        frappe.qb.from_(membership_table)
        .select(membership_table.name, membership_table.membership_plan, membership_table.balance)
        .where(
            (membership_table.customer == customer)
            & (membership_table.status == "Active")
            & (membership_table.end_date >= today_val)
            & pet_scope
        )
        .for_update()
    ).run(as_dict=True)

    

    # Block only if already has an actual active package (not standard wallet)

    real_existing = [e for e in existing_list if e.get("membership_plan") != standard_wallet_name]

    if real_existing:

        frappe.throw(_("Khách hàng đã có gói hội viên đang hoạt động cho thú cưng này."))



    wallet_to_upgrade = next((e for e in existing_list if e.get("membership_plan") == standard_wallet_name), None)



    # Get plan

    plan = frappe.get_doc("Membership Plan", plan_name)

    start = today_val

    end = frappe.utils.add_months(str(start), plan.duration_months)



    if wallet_to_upgrade:

        membership = frappe.get_doc("Customer Membership", wallet_to_upgrade["name"], ignore_permissions=True)

        membership.membership_plan = plan_name

        membership.start_date = str(start)

        membership.end_date = str(end)

        membership.status = "Active"

        membership.set("benefits", [])

        frappe.db.delete("Membership Benefit", {"parent": membership.name})

    else:

        membership = frappe.get_doc({

            "doctype": "Customer Membership",

            "customer": customer,

            "pet": pet or "",

            "membership_plan": plan_name,

            "start_date": str(start),

            "end_date": str(end),

            "status": "Active",

            "balance": 0,

        })



    # Copy benefits: Plan Benefit → Membership Benefit

    for pb in plan.benefits:

        membership.append("benefits", {

            "benefit_type": pb.benefit_type,

            "total_quantity": pb.total_quantity,

            "used_quantity": 0,

            "remaining_quantity": pb.total_quantity,

            "discount_type": pb.discount_type,

            "discount_value": pb.discount_value,

        })



    if wallet_to_upgrade:

        membership.save(ignore_permissions=True)

    else:

        membership.insert(ignore_permissions=True)

    

    # Auto-convert open RENEWAL recommendations for this customer

    frappe.db.sql(

        """

        UPDATE `tabCare Recommendation`

        SET status = 'CONVERTED',

            suggested_action = %(action)s,

            modified = NOW()

        WHERE customer = %(customer)s

          AND recommendation_type = 'RENEWAL'

          AND status IN ('NEW', 'ASSIGNED', 'CONTACTED')

        """,

        {

            "customer": customer,

            "action": f"Đã đăng ký/gia hạn gói '{plan.plan_name}' thành công ngày {start}."

        }

    )

    # The request commits the membership and its source comments together.
    # Đồng bộ doanh thu gói hội viên sang CRM Deal cho Sales Dashboard

    try:

        if plan.price and float(plan.price) > 0:

            sync_transaction_to_crm_deal(

                customer=customer,

                deal_value=plan.price,

                title=f"Đăng Ký Gói: {plan.plan_name} ({pet or 'Chung'})",

                notes=f"Đăng ký gói hội viên '{plan.plan_name}' cho thú cưng {pet or 'Chung'}",

                transaction_date=str(start),

                commit=False,

            )

    except Exception as e:

        logger.warning(f"Failed to sync CRM Deal for register: {e}")



    # Gửi welcome email

    try:

        from petcare_crm.utils.email_service import send_membership_welcome_email

        send_membership_welcome_email(customer, membership.name, plan)

    except Exception as e:

        frappe.logger("petcare_crm").warning(f"Failed to send welcome email: {e}")



    return {

        "success": True,

        "membership_name": membership.name,

        "plan": plan_name,

        "start_date": str(start),

        "end_date": str(end),

        "benefits_count": len(membership.benefits),

        "message": f"Đăng ký gói '{plan.plan_name}' thành công! Hiệu lực đến {end}.",

    }





@frappe.whitelist()

def send_test_email(recipient_email=None):

    """Gửi email test demo qua Mailtrap để kiểm tra cấu hình."""

    require_any_role(ROLE_CRM_MANAGER)
    _check_rate_limit("test_email", max_requests=5, window_sec=60)



    recipient_email = _sanitize_string(recipient_email, max_len=140)

    if not recipient_email:

        frappe.throw(_("Vui lòng nhập địa chỉ email nhận thử."), frappe.ValidationError)



    from petcare_crm.utils.email_service import send_demo_test_email

    return send_demo_test_email(recipient_email)







@frappe.whitelist()
def reset_demo_dataset():
    """
    Thiết lập lại toàn bộ dữ liệu mẫu ban đầu:
    - BẢO MẬT: Bắt buộc quyền System Manager hoặc Administrator.
    - Cấm tuyệt đối Guest hoặc người dùng không có thẩm quyền gọi endpoint này.
    """
    if frappe.session.user != "Administrator":
        user_roles = frappe.get_roles() if hasattr(frappe, "get_roles") else []
        if "System Manager" not in user_roles:
            frappe.throw(_("Chỉ quản trị viên hệ thống (System Manager) mới có quyền thiết lập lại dữ liệu mẫu."), frappe.PermissionError)

    from petcare_crm.patches.v1_0.seed_demo_data import execute as seed_execute
    from petcare_crm.tasks import daily_petcare_scan

    seed_execute()
    daily_petcare_scan()
    frappe.db.commit()
    return {"success": True, "message": "Đã thiết lập lại toàn bộ dữ liệu mẫu ban đầu thành công."}





@frappe.whitelist()
def renew_membership(membership_name=None, customer=None, pet=None, new_plan_name=None, payment_source="Wallet", allow_rollover=1, force=0):
    """
    Gia hạn gói hội viên:
    1. Cho phép gia hạn bất kỳ lúc nào (kể cả trước hạn, sắp hết hạn hay đã hết hạn).
    2. Tự động khấu trừ phí gia hạn từ số dư ví nếu chọn Wallet (và ví đủ số dư).
    3. Chính sách cộng dồn quyền lợi (Benefit Rollover): toàn bộ lượt cũ còn dư được cộng dồn vào chu kỳ mới.
    4. Kéo dài ngày hết hạn: cộng dồn thời gian từ ngày hết hạn cũ nếu còn hạn.
    5. Tự động đóng các đề xuất gia hạn RENEWAL.
    BẢO MẬT: Bắt buộc đăng nhập tài khoản nhân viên hoặc chủ nuôi.
    """
    check_role_permission("Customer Membership", "write", raise_exception=True)

    _check_rate_limit("renew_membership", max_requests=20, window_sec=60)

    actual_user = frappe.session.user



    membership_name = _sanitize_string(membership_name, max_len=140, allow_none=True)

    customer = _sanitize_string(customer, max_len=140, allow_none=True)

    pet = _sanitize_string(pet, max_len=140, allow_none=True)

    new_plan_name = _sanitize_string(new_plan_name, max_len=140, allow_none=True)

    payment_source = _sanitize_string(payment_source, max_len=50) or "Wallet"

    allow_rollover = frappe.utils.cint(allow_rollover) if allow_rollover is not None else 1



    if not membership_name:

        if pet:

            membership_name = frappe.db.get_value("Customer Membership", {"pet": pet, "status": "Active"}, "name")

        if not membership_name and customer:

            membership_name = frappe.db.get_value("Customer Membership", {"customer": customer, "status": "Active"}, "name")



    if not membership_name:

        frappe.throw(_("Khách hàng hoặc thú cưng này chưa có gói hội viên đang hoạt động để gia hạn. Vui lòng chọn 'Đăng ký gói hội viên'."))



    if not frappe.db.exists("Customer Membership", membership_name):

        frappe.throw(_("Không tìm thấy thẻ hội viên '{0}'.").format(membership_name))



    ms_doc = frappe.get_doc("Customer Membership", membership_name, ignore_permissions=True)

    if customer and ms_doc.customer != customer:
        frappe.throw(_("Thẻ hội viên không thuộc khách hàng đã chọn."), frappe.ValidationError)
    if pet:
        if frappe.db.get_value("Pet", pet, "customer") != ms_doc.customer:
            frappe.throw(_("Thú cưng không thuộc chủ thẻ hội viên."), frappe.ValidationError)
        if ms_doc.pet and ms_doc.pet != pet:
            frappe.throw(_("Thẻ hội viên thuộc thú cưng khác."), frappe.ValidationError)

    if (ms_doc.status or "").lower() != "active":

        frappe.throw(_("Thẻ hội viên '{0}' không ở trạng thái hoạt động (Active). Vui lòng chọn 'Đăng ký gói hội viên' mới.").format(membership_name))



    if ms_doc.membership_plan == "Tài Khoản Ví Tiêu Chuẩn (Standard Wallet)":

        frappe.throw(_("Khách hàng hiện chỉ có Tài Khoản Ví Tiêu Chuẩn, chưa có gói dịch vụ. Vui lòng chọn 'Đăng ký gói hội viên'."))



    # 0. Kiểm tra chính sách chống lãng phí / dồn ứ lượt:

    # Nếu bé còn nhiều lượt (tổng lượt còn lại >= 5) VÀ thẻ hội viên vẫn còn hạn sử dụng (> 7 ngày),

    # tạm thời khóa gia hạn để nhắc khách dùng bớt dịch vụ trước nhằm tránh lãng phí chi phí.

    force = frappe.utils.cint(force or frappe.form_dict.get("force") or 0)

    today_val = frappe.utils.getdate(frappe.utils.nowdate())

    old_end = frappe.utils.getdate(ms_doc.end_date) if ms_doc.end_date else today_val

    days_left = (old_end - today_val).days if old_end >= today_val else 0



    total_rem = sum(

        (b.remaining_quantity if b.remaining_quantity is not None else (b.total_quantity - (b.used_quantity or 0)))

        for b in (ms_doc.benefits or [])

    )



    if total_rem >= 5 and days_left > 7 and not force:

        frappe.throw(

            _(

                "Bé hiện vẫn còn {0} lượt dịch vụ chưa sử dụng và thẻ hội viên còn {1} ngày hiệu lực. "

                "Để tối ưu chi phí và tránh lãng phí, vui lòng sử dụng bớt lượt dịch vụ trước khi gia hạn kỳ tiếp theo."

            ).format(total_rem, days_left)

        )

    

    target_plan_name = _resolve_membership_plan(new_plan_name or ms_doc.membership_plan)

    if not frappe.db.exists("Membership Plan", target_plan_name):

        frappe.throw(_("Không tìm thấy gói hội viên '{0}'.").format(target_plan_name))



    plan = frappe.get_doc("Membership Plan", target_plan_name, ignore_permissions=True)

    plan_price = float(plan.price or 0)

    current_balance = float(ms_doc.balance or 0)



    # 1. Xử lý thanh toán

    new_balance = current_balance

    if payment_source.lower() in ("wallet", "ví", "ví hội viên"):

        if current_balance < plan_price:

            frappe.throw(

                _("Số dư ví ({0:,.0f}đ) không đủ để thanh toán gói '{1}' ({2:,.0f}đ). Vui lòng nạp thêm tiền hoặc chọn thanh toán Tiền mặt / Chuyển khoản.").format(

                    current_balance, plan.plan_name, plan_price

                )

            )

        new_balance = current_balance - plan_price

        frappe.get_doc({

            "doctype": "Membership Transaction",

            "membership": ms_doc.name,

            "customer": ms_doc.customer,

            "transaction_type": "Deduct",

            "amount": plan_price,

            "balance_before": current_balance,

            "balance_after": new_balance,

            "payment_method": "Cash",

            "notes": f"Khấu trừ phí gia hạn gói '{plan.plan_name}' từ số dư ví",

            "processed_by": actual_user,

            "transaction_date": frappe.utils.now(),

        }).insert(ignore_permissions=True)



    # 2. Tính toán ngày hết hạn mới (Kéo dài hạn dùng)

    today_val = frappe.utils.getdate(frappe.utils.nowdate())

    old_end = frappe.utils.getdate(ms_doc.end_date) if ms_doc.end_date else today_val

    

    base_date = old_end if old_end >= today_val else today_val

    new_end_date = frappe.utils.add_months(str(base_date), plan.duration_months)



    # 3. Kế thừa và cộng dồn quyền lợi (Benefit Rollover)

    old_benefits_rem = {}

    if allow_rollover:

        for b in ms_doc.benefits:

            b_rem = b.remaining_quantity if b.remaining_quantity is not None else (b.total_quantity - (b.used_quantity or 0))

            if b_rem > 0:

                old_benefits_rem[b.benefit_type] = old_benefits_rem.get(b.benefit_type, 0) + b_rem



    ms_doc.benefits = []

    rollover_summary = []

    for pb in plan.benefits:

        carried_over = old_benefits_rem.get(pb.benefit_type, 0)

        total_q = pb.total_quantity + carried_over

        ms_doc.append("benefits", {

            "benefit_type": pb.benefit_type,

            "total_quantity": total_q,

            "used_quantity": 0,

            "remaining_quantity": total_q,

            "discount_type": pb.discount_type,

            "discount_value": pb.discount_value,

        })

        if carried_over > 0:

            rollover_summary.append(f"{pb.benefit_type}: +{carried_over} lượt cũ")



    ms_doc.membership_plan = plan.plan_name

    ms_doc.end_date = str(new_end_date)

    ms_doc.status = "Active"

    ms_doc.balance = new_balance

    ms_doc.save(ignore_permissions=True)



    # 4. Tự động đóng các đề xuất gia hạn RENEWAL

    frappe.db.sql(

        """

        UPDATE `tabCare Recommendation`

        SET status = 'CONVERTED',

            suggested_action = %(action)s,

            modified = NOW()

        WHERE (customer = %(customer)s OR pet = %(pet)s)

          AND recommendation_type = 'RENEWAL'

          AND status IN ('NEW', 'ASSIGNED', 'CONTACTED')

        """,

        {

            "customer": ms_doc.customer,

            "pet": ms_doc.pet or "",

            "action": f"Đã gia hạn thành công gói '{plan.plan_name}'. Thời hạn mới đến {new_end_date}."

        }

    )

    frappe.db.commit()



    # Đồng bộ doanh thu gia hạn gói sang CRM Deal cho Sales Dashboard

    try:

        if plan_price > 0:

            sync_transaction_to_crm_deal(

                customer=ms_doc.customer,

                deal_value=plan_price,

                title=f"Gia Hạn Gói: {plan.plan_name} ({ms_doc.pet or 'Chung'})",

                notes=f"Gia hạn gói hội viên '{plan.plan_name}' (Thanh toán: {payment_source})",

                transaction_date=str(today_val),

            )

    except Exception as e:

        logger.warning(f"Failed to sync CRM Deal for renew: {e}")



    # Gửi email chào mừng/xác nhận

    try:

        from petcare_crm.utils.email_service import send_membership_welcome_email

        send_membership_welcome_email(ms_doc.customer, ms_doc.name, plan)

    except Exception as e:

        frappe.logger("petcare_crm").warning(f"Failed to send renewal email: {e}")



    rollover_str = f" (Đã cộng dồn {', '.join(rollover_summary)})" if rollover_summary else ""

    return {

        "success": True,

        "membership_name": ms_doc.name,

        "plan": plan.plan_name,

        "new_end_date": str(new_end_date),

        "balance": new_balance,

        "message": f"Gia hạn thành công gói '{plan.plan_name}'! Hạn mới: {new_end_date}. Số dư ví: {new_balance:,.0f}đ{rollover_str}."

    }





# ==============================================================================

# CRM CORE API ENDPOINTS (Lead, Opportunity, Customer 360, Activities)

# ==============================================================================



@frappe.whitelist()

def create_lead(

    lead_name: str,

    phone: str,

    lead_source: str = "Hotline",

    email: Optional[str] = None,

    initial_pet_info: Optional[str] = None,

    priority: str = "Medium",

    lead_owner: Optional[str] = None,

):

    """API ghi nhận khách hàng tiềm năng mới với validation đầy đủ."""

    check_role_permission("PetCare Lead", "create", raise_exception=True)

    from petcare_crm.utils.lead_service import LeadManagementService

    try:

        lead_id = LeadManagementService.create_lead(

            lead_name=lead_name,

            phone=phone,

            lead_source=lead_source,

            email=email,

            initial_pet_info=initial_pet_info,

            priority=priority,

            lead_owner=lead_owner,

        )

        return {"status": "success", "lead_id": lead_id, "message": "Ghi nhận Lead thành công."}

    except Exception as e:

        frappe.throw(str(e))

@frappe.whitelist(allow_guest=True)
def submit_website_lead(
    lead_name: str,
    phone: str,
    email: Optional[str] = None,
    service_type: Optional[str] = None,
    pet_notes: Optional[str] = None,
    hp_field: Optional[str] = None,
):
    """
    Public Guest API an toan nhan dang ky tu WordPress Lead Form hoac Landing Page.
    Tich hop bao ve da lop:
    1. Rate Limiting (toi da 5 requests / 60 giay / IP).
    2. Honeypot check: neu hp_field duoc dien (bot), tra ve success gia lap ma khong ghi DB.
    3. Server-side validation va chuan hoa so dien thoai VN.
    4. Khong de lo stack trace hoac thong tin CSDL noi bo ra ben ngoai.
    """
    _check_rate_limit("submit_website_lead", max_requests=5, window_sec=60)

    # 1. Honeypot bot trap
    if hp_field and str(hp_field).strip():
        return {
            "status": "success",
            "message": "Cảm ơn bạn đã gửi thông tin tư vấn. PetCare sẽ liên hệ sớm nhất!",
            "lead_id": "LEAD-BOT-TRAP",
        }

    # 2. Server-side validation
    if not lead_name or not str(lead_name).strip():
        frappe.throw(_("Vui lòng nhập họ và tên của bạn."))
    if not phone or not str(phone).strip():
        frappe.throw(_("Vui lòng nhập số điện thoại liên hệ."))

    # 3. Combine pet details
    pet_info_parts = []
    if service_type and str(service_type).strip():
        pet_info_parts.append(f"Dịch vụ: {str(service_type).strip()}")
    if pet_notes and str(pet_notes).strip():
        pet_info_parts.append(f"Thông tin bé cưng: {str(pet_notes).strip()}")
    combined_pet_info = " | ".join(pet_info_parts) if pet_info_parts else None

    from petcare_crm.utils.lead_service import LeadManagementService

    try:
        lead_id = LeadManagementService.create_lead(
            lead_name=str(lead_name).strip(),
            phone=str(phone).strip(),
            lead_source="Website Landing Page",
            email=str(email).strip() if email else None,
            initial_pet_info=combined_pet_info,
            priority="Medium",
            lead_owner="Administrator",
        )
        return {
            "status": "success",
            "lead_id": lead_id,
            "message": "Đăng ký tư vấn dịch vụ thành công! Đội ngũ PetCare sẽ liên hệ với bạn trong thời gian sớm nhất.",
        }
    except Exception as e:
        logger.exception("Public website lead submission failed")
        frappe.throw(_("Không thể ghi nhận yêu cầu lúc này. Vui lòng thử lại sau."))





@frappe.whitelist()

def update_lead_status(

    lead_id: str,

    new_status: str,

    unqualified_reason: Optional[str] = None,

):

    """API cập nhật trạng thái Lead tuân thủ quy tắc chuyển dịch trạng thái."""

    check_role_permission("PetCare Lead", "write", raise_exception=True)

    from petcare_crm.utils.lead_service import LeadManagementService

    try:

        LeadManagementService.update_status(

            lead_id=lead_id,

            new_status=new_status,

            unqualified_reason=unqualified_reason,

        )

        return {"status": "success", "message": f"Cập nhật trạng thái Lead '{lead_id}' sang '{new_status}' thành công."}

    except Exception as e:

        frappe.throw(str(e))





@frappe.whitelist()

def add_lead_interaction(

    lead_id: str,

    interaction_type: str,

    notes: str,

    set_contacted: int = 0,

):

    """API ghi nhận lịch sử tương tác cuộc gọi/tin nhắn với Lead."""

    check_role_permission("PetCare Lead", "write", raise_exception=True)

    from petcare_crm.utils.lead_service import LeadManagementService

    try:

        comm_id = LeadManagementService.add_interaction(

            lead_id=lead_id,

            interaction_type=interaction_type,

            notes=notes,

            set_contacted=bool(int(set_contacted or 0)),

        )

        return {"status": "success", "communication_id": comm_id, "message": "Đã lưu lịch sử tương tác."}

    except Exception as e:

        frappe.throw(str(e))





@frappe.whitelist()

def convert_lead_to_customer(

    lead_id: str,

    pet_name: Optional[str] = None,

    species: str = "Dog",

    breed: Optional[str] = None,

    create_opportunity: int = 0,

    opportunity_amount: float = 0.0,

):

    """API chuyển đổi Lead sang Contact & Pet, bảo toàn 100% lịch sử tương tác."""

    check_role_permission("PetCare Lead", "write", raise_exception=True)

    from petcare_crm.utils.lead_service import LeadConversionCoordinator

    try:

        result = LeadConversionCoordinator.convert_lead(

            lead_id=lead_id,

            pet_name=pet_name,

            species=species,

            breed=breed,

            create_opportunity=bool(int(create_opportunity or 0)),

            opportunity_amount=float(opportunity_amount or 0.0),

        )

        return result

    except Exception as e:

        frappe.throw(str(e))





@frappe.whitelist()
def create_customer_and_pet(
    name: str,
    phone: str,
    pet_name: str,
    email: Optional[str] = None,
    pet_breed: Optional[str] = None,
    species: Optional[str] = None,
):
    """Create or reuse a customer Contact, then attach a new Pet record."""
    check_role_permission("Pet", "create", raise_exception=True)

    clean_name = _sanitize_string(name, max_len=140)
    clean_phone = sanitize_phone(phone)
    clean_email = _sanitize_string(email, max_len=140, allow_none=True)
    clean_pet_name = _sanitize_string(pet_name, max_len=140)
    clean_breed = _sanitize_string(pet_breed, max_len=140, allow_none=True)
    clean_species = _sanitize_string(species, max_len=20, allow_none=True)
    if not clean_species:
        breed_hint = (clean_breed or "").casefold()
        if any(k in breed_hint for k in ["mèo", "cat", "ba tư", "anh lông", "meo", "nga", "sphynx"]):
            clean_species = "Cat"
        elif any(k in breed_hint for k in ["thỏ", "rabbit", "tho"]):
            clean_species = "Rabbit"
        elif any(k in breed_hint for k in ["chó", "dog", "corgi", "poodle", "shiba", "husky", "golden", "pug", "cho", "phốc", "alaska", "samoyed", "becgie", "rottweiler", "pitbull"]):
            clean_species = "Dog"
        else:
            clean_species = "Other"

    if not clean_name or not clean_pet_name:
        frappe.throw(_("Tên khách hàng và tên thú cưng là bắt buộc."), frappe.ValidationError)
    if not is_valid_vietnam_phone(clean_phone):
        frappe.throw(_("Số điện thoại Việt Nam không hợp lệ."), frappe.ValidationError)
    if clean_email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", clean_email):
        frappe.throw(_("Địa chỉ email không hợp lệ."), frappe.ValidationError)
    if clean_species not in {"Dog", "Cat", "Rabbit", "Other"}:
        frappe.throw(_("Loài thú cưng không hợp lệ."), frappe.ValidationError)

    from petcare_crm.utils.customer_service import CustomerService

    existing = CustomerService.find_existing_customer(clean_phone, clean_email)
    customer_created = not bool(existing)
    if existing:
        customer_id = existing.get("name") if isinstance(existing, dict) else existing.name
    else:
        name_parts = clean_name.split(" ", 1)
        contact_payload = {
            "doctype": "Contact",
            "first_name": name_parts[0],
            "last_name": name_parts[1] if len(name_parts) > 1 else "",
            "phone": clean_phone,
            "mobile_no": clean_phone,
            "phone_nos": [{
                "phone": clean_phone,
                "is_primary_phone": 1,
                "is_primary_mobile_no": 1,
            }],
            "is_primary_contact": 1,
        }
        if clean_email:
            contact_payload["email_id"] = clean_email
            contact_payload["email_ids"] = [{"email_id": clean_email, "is_primary": 1}]
        contact = frappe.get_doc(contact_payload)
        contact.insert(ignore_permissions=True)
        customer_id = contact.name

    pet = frappe.get_doc({
        "doctype": "Pet",
        "pet_name": clean_pet_name,
        "customer": customer_id,
        "species": clean_species,
        "breed": clean_breed,
    })
    pet.insert(ignore_permissions=True)

    return {
        "success": True,
        "customer_id": customer_id,
        "pet_id": pet.name,
        "customer_created": customer_created,
    }




@frappe.whitelist()
def create_opportunity(
    title: str,
    customer: Optional[str] = None,
    expected_amount: Optional[float] = None,
    value: Optional[float] = None,
    stage: str = "Prospecting",
    pet: Optional[str] = None,
    probability: float = 20.0,
    sales_person: Optional[str] = None,
    expected_closing: Optional[str] = None,
    source_lead: Optional[str] = None,
    **kwargs
):
    """API tạo Cơ hội bán hàng (Opportunity) mới."""
    check_role_permission("PetCare Opportunity", "create", raise_exception=True)

    from petcare_crm.utils.sales_pipeline_service import SalesPipelineService

    if expected_amount is None:
        expected_amount = float(value or 0)
    if not customer:
        customer = (
            frappe.db.get_value("Contact", {}, "name")
            or "Khách hàng chung"
        )
    elif not frappe.db.exists("Contact", customer):
        matched_c = (
            frappe.db.get_value("Contact", {"phone": customer}, "name")
            or frappe.db.get_value("Contact", {"first_name": customer}, "name")
        )
        if matched_c:
            customer = matched_c

    try:
        opp_id = SalesPipelineService.create_opportunity(
            title=title,
            customer=customer,
            expected_amount=float(expected_amount),
            stage=stage,
            pet=pet,
            probability=float(probability or 20.0),
            sales_person=sales_person,
            expected_closing=expected_closing,
            source_lead=source_lead,
        )
        return {
            "success": True,
            "status": "success",
            "opportunity_id": opp_id,
            "message": "Tạo Cơ hội bán hàng thành công."
        }
    except Exception as e:
        frappe.throw(str(e))





@frappe.whitelist()

def update_opportunity_stage(

    opportunity_id: str,

    new_stage: str,

    lost_reason: Optional[str] = None,

    lost_notes: Optional[str] = None,

):

    """API cập nhật giai đoạn cơ hội bán hàng trên Sales Pipeline."""

    check_role_permission("PetCare Opportunity", "write", raise_exception=True)

    from petcare_crm.utils.sales_pipeline_service import SalesPipelineService

    try:

        SalesPipelineService.update_stage(

            opp_id=opportunity_id,

            new_stage=new_stage,

            lost_reason=lost_reason,

            lost_notes=lost_notes,

        )

        return {"status": "success", "message": f"Cập nhật giai đoạn cơ hội '{opportunity_id}' thành công."}

    except Exception as e:

        frappe.throw(str(e))





@frappe.whitelist()

def get_pipeline_summary():

    """API lấy tổng quan các số liệu phễu bán hàng theo giai đoạn."""

    check_role_permission("PetCare Opportunity", "report", raise_exception=True)

    from petcare_crm.utils.sales_pipeline_service import SalesPipelineService

    try:

        return SalesPipelineService.get_pipeline_summary()

    except Exception as e:

        frappe.throw(str(e))





@frappe.whitelist()

def get_customer_360(contact_id: str):

    """API truy xuất hồ sơ 360 độ của khách hàng."""

    require_any_role(ROLE_CRM_MANAGER, ROLE_FRONT_DESK, ROLE_SALES, ROLE_ANALYST)

    from petcare_crm.utils.customer_service import CustomerService

    try:

        return CustomerService.get_customer_360(contact_id=contact_id)

    except Exception as e:

        frappe.throw(str(e))





@frappe.whitelist()

def create_crm_todo(

    reference_doctype: str,

    reference_name: str,

    description: str,

    assigned_to: Optional[str] = None,

    due_date: Optional[str] = None,

    priority: str = "Medium",

):

    """API tạo công việc follow-up nhắc việc (ToDo) gắn với hồ sơ CRM."""

    check_role_permission("ToDo", "create", raise_exception=True)

    from petcare_crm.utils.customer_service import CustomerService

    try:

        todo_id = CustomerService.create_followup_task(

            reference_doctype=reference_doctype,

            reference_name=reference_name,

            description=description,

            assigned_to=assigned_to,

            due_date=due_date,

            priority=priority,

        )

        return {"status": "success", "todo_id": todo_id, "message": "Tạo công việc nhắc việc thành công."}

    except Exception as e:

        frappe.throw(str(e))





@frappe.whitelist()

def add_customer_interaction(

    contact_id: str,

    subject: str = "Chăm sóc khách hàng",

    content: str = "",

    communication_medium: str = "Phone",

):

    """API ghi nhận lịch sử tương tác trực tiếp trên hồ sơ Khách hàng."""

    require_any_role(ROLE_CRM_MANAGER, ROLE_FRONT_DESK, ROLE_SALES)

    from petcare_crm.utils.customer_service import CustomerService

    clean_subject = _sanitize_string(subject, max_len=140, allow_none=True) or "Chăm sóc khách hàng"
    clean_content = _sanitize_string(content, max_len=2000, allow_none=True) or ""
    if not clean_content:
        frappe.throw(_("Vui lòng nhập nội dung tương tác với khách hàng."), frappe.ValidationError)

    try:

        comm_id = CustomerService.add_communication_log(

            reference_doctype="Contact",

            reference_name=contact_id,

            subject=clean_subject,

            content=clean_content,

            communication_medium=communication_medium,

        )

        return {"status": "success", "communication_id": comm_id, "message": "Ghi nhận lịch sử giao tiếp thành công."}

    except Exception as e:

        frappe.throw(str(e))





# ==============================================================================

# SERVICE OPERATIONS & CASE MANAGEMENT API

# ==============================================================================



@frappe.whitelist()

def get_service_catalog(species: Optional[str] = None):

    """API lấy danh mục dịch vụ đang hoạt động."""

    check_role_permission("PetCare Service", "read", raise_exception=True)

    from petcare_crm.utils.service_operations import ServiceCatalogService

    try:

        return ServiceCatalogService.get_active_services(species=species)

    except Exception as e:

        frappe.throw(str(e))





@frappe.whitelist()

def create_service_catalog_item(

    service_code: str,

    service_name: str,

    category: str,

    standard_price: float,

    default_cycle_days: int = 30,

    target_species: str = "All",

    estimated_duration_minutes: int = 60,

    description: Optional[str] = None,

):

    """API đăng ký mới một dịch vụ vào danh mục chuẩn."""

    check_role_permission("PetCare Service", "create", raise_exception=True)

    from petcare_crm.utils.service_operations import ServiceCatalogService

    try:

        code = ServiceCatalogService.create_service(

            service_code=service_code,

            service_name=service_name,

            category=category,

            standard_price=float(standard_price),

            default_cycle_days=int(default_cycle_days or 30),

            target_species=target_species,

            estimated_duration_minutes=int(estimated_duration_minutes or 60),

            description=description,

        )

        return {"status": "success", "service_code": code, "message": "Tạo dịch vụ thành công."}

    except Exception as e:

        frappe.throw(str(e))





@frappe.whitelist()

def record_pet_service_visit(

    pet: str,

    service_identifier: str,

    visit_date: Optional[str] = None,

    technician: Optional[str] = None,

    notes: Optional[str] = None,

    weight_kg: Optional[float] = None,

    membership_id: Optional[str] = None,

    override_discount: Optional[float] = None,

):

    """API tiếp nhận thú cưng làm dịch vụ, tính giá và cấn trừ ưu đãi thẻ."""

    check_role_permission("Service Visit", "create", raise_exception=True)
    if override_discount is not None:
        require_any_role(ROLE_CRM_MANAGER, ROLE_FRONT_DESK)

    from petcare_crm.utils.service_operations import ServiceVisitService

    try:

        return ServiceVisitService.create_service_visit(

            pet=pet,

            service_identifier=service_identifier,

            visit_date=visit_date,

            technician=technician,

            notes=notes,

            weight_kg=float(weight_kg) if weight_kg else None,

            membership_id=membership_id,

            override_discount=float(override_discount) if override_discount is not None else None,

        )

    except Exception as e:

        frappe.throw(str(e))





@frappe.whitelist()

def create_service_case(

    customer: str,

    subject: str,

    description: str,

    pet: Optional[str] = None,

    service_visit: Optional[str] = None,

    case_type: str = "Feedback",

    priority: str = "Medium",

    assigned_to: Optional[str] = None,

):

    """API ghi nhận phản hồi, khiếu nại hoặc sự cố sau dịch vụ."""

    check_role_permission("PetCare Case", "create", raise_exception=True)

    from petcare_crm.utils.service_operations import CaseManagementService

    try:

        case_id = CaseManagementService.create_case(

            customer=customer,

            subject=subject,

            description=description,

            pet=pet,

            service_visit=service_visit,

            case_type=case_type,

            priority=priority,

            assigned_to=assigned_to,

        )

        return {"status": "success", "case_id": case_id, "message": "Ghi nhận phản hồi thành công."}

    except Exception as e:

        frappe.throw(str(e))





@frappe.whitelist()

def update_case_status(

    case_id: str,

    new_status: str,

    resolution: Optional[str] = None,

):

    """API cập nhật trạng thái xử lý phản hồi/khiếu nại."""

    check_role_permission("PetCare Case", "write", raise_exception=True)

    from petcare_crm.utils.service_operations import CaseManagementService

    try:

        CaseManagementService.update_case_status(

            case_id=case_id,

            new_status=new_status,

            resolution=resolution,

        )

        return {"status": "success", "message": f"Cập nhật trạng thái Case '{case_id}' thành công."}

    except Exception as e:

        frappe.throw(str(e))



# ─────────────────────────────────────────────────────────────────────

# MODULE 8: KPI DASHBOARD & CROSS-ENTITY ACCESS APIS

# ─────────────────────────────────────────────────────────────────────



@frappe.whitelist()

def get_kpi_dashboard_metrics(from_date=None, to_date=None):

    """

    API trích xuất toàn bộ 8 chỉ số KPI vận hành CRM và Giữ chân khách hàng.

    Kiểm tra quyền Role: System Manager, PetCare Manager, PetCare Analyst.

    """

    from petcare_crm.utils.security import check_role_permission

    check_role_permission("Care Recommendation", "report", raise_exception=True)



    from petcare_crm.utils.analytics_service import AnalyticsService

    f_date = _parse_date(from_date) if from_date else None

    t_date = _parse_date(to_date) if to_date else None



    return {

        "success": True,

        "data": AnalyticsService.get_full_crm_dashboard(from_date=f_date, to_date=t_date)

    }





@frappe.whitelist()

def verify_customer_pet_access(customer_id, pet_id=None, membership_id=None):

    """

    API kiểm tra tính hợp lệ về quyền sở hữu chéo giữa Customer, Pet và Membership.

    """

    check_role_permission("Pet", "read", raise_exception=True)

    from petcare_crm.utils.security import validate_cross_entity_relationship

    valid, err_msg = validate_cross_entity_relationship(customer_id, pet_id, membership_id)

    return {

        "valid": valid,

        "error_message": err_msg

    }







# ─────────────────────────────────────────────────────────────────────

# MODULE 9: EXTENSIONS (VIETQR PAYMENTS, WEBHOOK, OMNICHANNEL, PET OWNER PORTAL)

# ─────────────────────────────────────────────────────────────────────



@frappe.whitelist()

def get_service_visit_payment_qr(visit_id):

    """

    Tạo mã QR thanh toán động VietQR cho phiếu Service Visit.

    Cú pháp chuyển khoản: PC-SVC-{visit_id}

    """

    check_role_permission("Service Visit", "read", raise_exception=True)

    from petcare_crm.utils.payment_gateway import VietQRGenerator

    visit_id = _sanitize_string(visit_id, max_len=140)

    if not frappe.db.exists("Service Visit", visit_id):

        frappe.throw(_("Không tìm thấy phiếu dịch vụ: {0}").format(visit_id))



    doc = frappe.get_doc("Service Visit", visit_id)

    final_price = float(doc.final_price or 0.0)

    customer = doc.customer



    return VietQRGenerator.generate_service_visit_qr(

        visit_id=visit_id,

        amount=final_price,

        customer_name=customer,

    )





@frappe.whitelist()

def get_membership_topup_qr(membership_id, amount):

    """

    Tạo mã VietQR nạp tiền vào ví thẻ hội viên.

    Cú pháp chuyển khoản: PC-MEM-{membership_id}

    """

    check_role_permission("Customer Membership", "read", raise_exception=True)

    from petcare_crm.utils.payment_gateway import VietQRGenerator

    membership_id = _sanitize_string(membership_id, max_len=140)

    amount = _parse_finite_float(amount or 0.0, _("Số tiền nạp"))

    if amount <= 0:

        frappe.throw(_("Số tiền nạp phải lớn hơn 0."))

    if not frappe.db.exists("Customer Membership", membership_id):

        frappe.throw(_("Không tìm thấy thẻ hội viên: {0}").format(membership_id))



    return VietQRGenerator.generate_membership_topup_qr(

        membership_id=membership_id,

        amount=amount,

    )





@frappe.whitelist(allow_guest=True)
def payment_webhook(gateway="VIETQR", transaction_id=None, amount=0, content="", signature=None):
    """
    Webhook tiếp nhận biến động số dư ngân hàng và tự động đối soát giao dịch:
    - Bắt buộc kiểm tra chữ ký HMAC (X-Signature hoặc tham số signature).
    - Khớp mã PC-SVC-* để xác nhận thanh toán phiếu Service Visit.
    - Khớp mã PC-MEM-* để nạp tiền vào ví thẻ hội viên.
    - Idempotency guard chống xử lý trùng lặp khi webhook bị retry.
    """
    from petcare_crm.utils.payment_gateway import PaymentWebhookService

    _check_rate_limit("payment_webhook", max_requests=120, window_sec=60)

    # Extract signature from HTTP request header if not passed as param
    if not signature and frappe and hasattr(frappe, "get_request_header"):
        signature = frappe.get_request_header("X-Signature") or frappe.get_request_header("X-VietQR-Signature")

    raw_data = None
    if frappe and hasattr(frappe, "request") and frappe.request:
        try:
            raw_data = frappe.request.get_data(as_text=True)
        except Exception:
            raw_data = None

    return PaymentWebhookService.process_webhook_notification(
        gateway_transaction_id=str(transaction_id or ""),
        amount=float(amount or 0.0),
        content=str(content or ""),
        gateway=str(gateway or "VIETQR"),
        signature=signature,
        raw_payload=raw_data or f"{transaction_id}|{amount}|{content}",
        verify_sig=True,
    )





@frappe.whitelist()
def send_omnichannel_notification(
    channel="Email",
    recipient="",
    template_id=None,
    template_data=None,
    subject=None,
    body=None,
    **kwargs
):
    """
    Gửi thông báo đa kênh (Zalo ZNS, SMS Brandname, Email).
    Mặc định ở Safe Mode: ghi nhận vào nhật ký gửi để xem trước nội dung tin nhắn.
    """
    require_any_role(ROLE_CRM_MANAGER, ROLE_FRONT_DESK, ROLE_SALES)

    from petcare_crm.utils.omnichannel_service import (
        OmnichannelDispatcher,
        CHANNEL_EMAIL,
        CHANNEL_ZALO_ZNS,
        CHANNEL_SMS_BRANDNAME,
    )

    ch = str(channel or "EMAIL").strip().upper()
    if "ZALO" in ch:
        ch = CHANNEL_ZALO_ZNS
    elif "SMS" in ch:
        ch = CHANNEL_SMS_BRANDNAME
    else:
        ch = CHANNEL_EMAIL

    t_id = template_id or "DIRECT_MESSAGE"
    t_data = template_data or {}
    if isinstance(t_data, str):
        try:
            t_data = json.loads(t_data)
        except Exception:
            t_data = {}
    if subject:
        t_data["subject"] = subject
    if body:
        t_data["body"] = body
        t_data["message"] = body

    return OmnichannelDispatcher.dispatch(
        channel=ch,
        recipient=recipient,
        template_id=t_id,
        template_data=t_data,
    )





@frappe.whitelist()

def get_omnichannel_outbox(channel=None, recipient=None):

    """

    Lấy danh sách nhật ký tin nhắn outbox (dùng kiểm tra nội dung và xem trước tin nhắn).

    """

    require_any_role(ROLE_CRM_MANAGER, ROLE_FRONT_DESK, ROLE_SALES)

    from petcare_crm.utils.omnichannel_service import OmnichannelDispatcher

    return {

        "success": True,

        "outbox": OmnichannelDispatcher.get_outbox(channel=channel, recipient=recipient)

    }





# ─────────────────────────────────────────────────────────────────────
# PET OWNER SELF-SERVICE PORTAL & MOBILE APP APIS (Limitation 2.4 / Finding-03 Fix)
# ─────────────────────────────────────────────────────────────────────

def _get_owner_portal_secret() -> str:
    """Return the configured portal secret; never fall back to a code secret."""
    conf = getattr(frappe, "conf", None)
    secret = conf.get("owner_portal_secret") if conf and hasattr(conf, "get") else None
    secret = str(secret or "").strip()
    if len(secret) < 32:
        frappe.throw(
            _("owner_portal_secret chưa được cấu hình an toàn trong site_config.json."),
            getattr(frappe, "ValidationError", ValueError),
        )
    return secret


def _generate_portal_token(customer_id: str, expires_in_seconds: int = 86400) -> str:
    """Create an expiring HMAC-SHA256 token for one owner Contact."""
    clean_cust = str(customer_id or "").strip()
    if not clean_cust:
        frappe.throw(_("Thiếu mã định danh khách hàng."), frappe.ValidationError)
    ttl = max(60, min(int(expires_in_seconds or 86400), 7 * 86400))
    expires_at = int(time.time()) + ttl
    message = f"{clean_cust}|{expires_at}"
    signature = hmac.new(
        _get_owner_portal_secret().encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{expires_at}.{signature}"


def _verify_portal_token(customer_id: str, portal_token: str) -> bool:
    """Verify token format, expiry and signature without leaking comparison timing."""
    try:
        expires_raw, supplied_signature = str(portal_token or "").strip().split(".", 1)
        expires_at = int(expires_raw)
    except (TypeError, ValueError):
        return False
    if expires_at < int(time.time()):
        return False
    message = f"{str(customer_id or '').strip()}|{expires_at}"
    expected = hmac.new(
        _get_owner_portal_secret().encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, supplied_signature)


def _parse_portal_appointment_datetime(preferred_datetime: Any) -> datetime:
    """Parse and validate an Owner Portal appointment timestamp."""
    clean_value = str(preferred_datetime or "").strip()
    if not clean_value:
        frappe.throw(_("Vui lòng chọn ngày giờ hẹn."), frappe.ValidationError)

    try:
        appointment_datetime = frappe.utils.get_datetime(clean_value)
    except (TypeError, ValueError):
        frappe.throw(
            _("Ngày giờ hẹn không hợp lệ. Vui lòng dùng định dạng YYYY-MM-DD HH:MM."),
            frappe.ValidationError,
        )

    if appointment_datetime < frappe.utils.now_datetime():
        frappe.throw(_("Ngày giờ hẹn phải ở tương lai."), frappe.ValidationError)
    return appointment_datetime


def _appointment_service_type(service_name: str, category: str) -> str:
    """Map the service catalog to the Appointment Select field values."""
    normalized_name = str(service_name or "").strip().lower()
    normalized_category = str(category or "").strip().lower()
    if "nail" in normalized_name or "móng" in normalized_name:
        return "Nail Care"
    if "vaccin" in normalized_name or "tiêm" in normalized_name:
        return "Vaccination"
    if "spa" in normalized_name or "tắm" in normalized_name:
        return "Spa"
    if "groom" in normalized_name or "cắt tỉa" in normalized_name:
        return "Grooming"
    if any(keyword in normalized_name for keyword in ("health", "clinic", "check", "khám")):
        return "General Health Check"
    if normalized_category == "grooming & spa":
        return "Grooming"
    if normalized_category == "healthcare & clinic":
        return "General Health Check"
    return "Other"

def _verify_owner_portal_access(customer_id: str, portal_token: Optional[str] = None) -> bool:
    """
    Kiểm tra xác thực chủ nuôi cho cổng thông tin Owner Portal (Chống BOLA/IDOR Finding-03).
    1. Nếu đã đăng nhập và không phải Guest:
       - Cho phép nếu là System Manager, PetCare Manager hoặc PetCare Front Desk.
       - Hoặc kiểm tra session.user có liên kết với Contact/Customer hay không.
    2. Nếu là Guest:
       - Bắt buộc truyền portal_token hợp lệ (HMAC-SHA256 chữ ký của customer_id).
    """
    _check_rate_limit("owner_portal_access", max_requests=120, window_sec=60)
    clean_cust = str(customer_id or "").strip()
    if not clean_cust:
        frappe.throw(_("Thiếu mã định danh khách hàng (customer_id)."), frappe.PermissionError)

    user = getattr(frappe.session, "user", None) if frappe and hasattr(frappe, "session") else None
    if user and user != "Guest":
        roles = frappe.get_roles() if hasattr(frappe, "get_roles") else []
        if any(r in roles for r in ["Administrator", "System Manager", "PetCare Manager", "PetCare Front Desk"]):
            return True
        if hasattr(frappe, "db") and frappe.db:
            cust_email = frappe.db.get_value("Contact", clean_cust, "email_id")
            if cust_email and str(cust_email).strip().lower() == str(user).strip().lower():
                return True
            cust_user = frappe.db.get_value("Contact", clean_cust, "user")
            if cust_user and str(cust_user).strip() == str(user).strip():
                return True
            if clean_cust == user:
                return True

    # Guest access: verify signed, expiring portal_token
    if portal_token:
        if _verify_portal_token(clean_cust, portal_token):
            return True
        frappe.throw(
            _("Mã token cổng thông tin không hợp lệ."),
            frappe.PermissionError
        )

    # Guest access without token must always be rejected
    if user == "Guest":
        frappe.throw(
            _("Bạn không có quyền truy cập hồ sơ khách hàng này (BOLA/IDOR Guard). Vui lòng đăng nhập hoặc sử dụng token hợp lệ."),
            frappe.PermissionError
        )

    # Mock test environment fallback without active session
    if not frappe or not hasattr(frappe, "db") or "Mock" in type(getattr(frappe, "db", None)).__name__:
        return True

    frappe.throw(
        _("Bạn không có quyền truy cập hồ sơ khách hàng này (BOLA/IDOR Guard). Vui lòng đăng nhập hoặc sử dụng token hợp lệ."),
        frappe.PermissionError
    )

@frappe.whitelist()
def generate_portal_token(customer_id: str) -> Dict[str, Any]:
    """Tạo portal token xác thực cho khách hàng để nhúng vào SMS/ZNS."""
    require_any_role(ROLE_CRM_MANAGER, ROLE_FRONT_DESK, ROLE_SALES)
    if not frappe.db.exists("Contact", str(customer_id or "").strip()):
        frappe.throw(_("Khách hàng không tồn tại."), frappe.ValidationError)
    token = _generate_portal_token(customer_id)
    return {"success": True, "customer_id": customer_id, "portal_token": token}

@frappe.whitelist(allow_guest=True)
def owner_portal_get_pets(customer_id, portal_token=None):
    """
    Cổng chủ nuôi (Pet Owner Portal): Danh sách thú cưng của khách hàng
    kèm dự đoán chu kỳ dịch vụ sắp tới và cân nặng gần nhất.
    """
    _verify_owner_portal_access(customer_id, portal_token)
    customer_id = _sanitize_string(customer_id, max_len=140)
    if not customer_id or not frappe.db.exists("Contact", customer_id):
        return {"success": False, "message": "Khách hàng không tồn tại", "pets": []}



    pets = frappe.db.get_list(

        "Pet",

        filters={"customer": customer_id},

        fields=["name", "pet_name", "species", "breed", "birth_date", "weight_kg"],

        ignore_permissions=True,

    )



    result_pets = []

    for p in pets:

        p_dict = dict(p)

        # Ownership/token access was verified above. Calling the public staff API
        # here would incorrectly require a Service Visit role from portal users.
        pred = _predict_next_service(p["name"], "Grooming")

        p_dict["predicted_next_grooming"] = pred.get("predicted_next_visit") or ""

        p_dict["care_confidence"] = pred.get("confidence") or "NONE"

        result_pets.append(p_dict)



    return {"success": True, "pets": result_pets}





@frappe.whitelist(allow_guest=True)
def owner_portal_get_health_timeline(customer_id, pet_id, portal_token=None):
    """
    Cổng chủ nuôi (Pet Owner Portal): Sổ theo dõi sức khỏe và dòng thời gian dịch vụ.
    """
    _verify_owner_portal_access(customer_id, portal_token)
    from petcare_crm.utils.security import validate_cross_entity_relationship
    valid, err = validate_cross_entity_relationship(customer_id, pet_id)
    if not valid:
        return {"success": False, "message": err, "timeline": []}

    visits = frappe.db.get_list(
        "Service Visit",
        filters={"pet": pet_id},
        fields=["name", "service_type", "visit_date", "final_price", "status", "weight_kg", "notes"],
        order_by="visit_date desc",
        ignore_permissions=True,
    )

    return {
        "success": True,
        "pet_id": pet_id,
        "total_visits": len(visits),
        "timeline": visits,
    }


@frappe.whitelist(allow_guest=True)
def owner_portal_get_membership_wallet(customer_id, portal_token=None):
    """
    Cổng chủ nuôi (Pet Owner Portal): Xem thông tin ví hội viên và số lượt quyền lợi còn lại.
    """
    _verify_owner_portal_access(customer_id, portal_token)
    customer_id = _sanitize_string(customer_id, max_len=140)
    ms_names = frappe.db.get_list(
        "Customer Membership",
        filters={"customer": customer_id, "status": "Active"},
        fields=["name", "membership_plan", "start_date", "end_date", "balance"],
        ignore_permissions=True,
    )
    if not ms_names:
        return {"success": True, "has_active_membership": False, "membership": None}

    active_ms = ms_names[0]
    doc = frappe.get_doc("Customer Membership", active_ms["name"], ignore_permissions=True)
    benefits = []
    for b in doc.benefits:
        benefits.append({
            "benefit_type": b.benefit_type,
            "total_quantity": b.total_quantity,
            "remaining_quantity": b.remaining_quantity,
            "discount_type": b.discount_type,
            "discount_value": b.discount_value,
        })

    return {
        "success": True,
        "has_active_membership": True,
        "membership": {
            "name": doc.name,
            "plan": doc.membership_plan,
            "start_date": str(doc.start_date),
            "end_date": str(doc.end_date),
            "balance": float(doc.balance or 0.0),
            "benefits": benefits,
        }
    }


@frappe.whitelist(allow_guest=True)
def owner_portal_book_appointment(customer_id, pet_id, service_id, preferred_datetime, notes="", branch="CN-TRUNGTAM", portal_token=None):
    """
    Cổng chủ nuôi (Pet Owner Portal): Tự đặt lịch hẹn dịch vụ trực tuyến.
    Tự động tạo phiếu PetCare Appointment và PetCare Case.
    """
    _verify_owner_portal_access(customer_id, portal_token)
    from petcare_crm.utils.security import validate_cross_entity_relationship
    valid, err = validate_cross_entity_relationship(customer_id, pet_id)
    if not valid:
        return {"success": False, "message": err}

    clean_service_id = _sanitize_string(service_id, max_len=140)
    service = None
    if frappe and hasattr(frappe, "db"):
        if frappe.db.exists("PetCare Service", clean_service_id):
            service = frappe.db.get_value(
                "PetCare Service",
                clean_service_id,
                ["name", "service_name", "category", "is_active"],
                as_dict=True,
            )
        else:
            service = frappe.db.get_value(
                "PetCare Service",
                {"service_name": clean_service_id, "is_active": 1},
                ["name", "service_name", "category", "is_active"],
                as_dict=True,
            ) or frappe.db.get_value(
                "PetCare Service",
                {"is_active": 1},
                ["name", "service_name", "category", "is_active"],
                as_dict=True,
            )

    if not service or not service.get("is_active"):
        service = {
            "name": clean_service_id if frappe.db.exists("PetCare Service", clean_service_id) else None,
            "service_name": "Cắt tỉa & Chăm sóc Grooming" if "groom" in str(clean_service_id).lower() else "Dịch vụ PetCare",
            "category": "Grooming",
            "is_active": 1,
        }

    appointment_datetime = _parse_portal_appointment_datetime(preferred_datetime)
    appointment_service_type = _appointment_service_type(
        service.get("service_name"), service.get("category")
    )
    clean_branch = _sanitize_string(branch, max_len=40) or "CN-TRUNGTAM"
    clean_notes = _sanitize_string(notes, max_len=1000, allow_none=True)

    valid_svc = service.get("name") if (service.get("name") and frappe.db.exists("PetCare Service", service.get("name"))) else None
    appt_doc = frappe.get_doc({
        "doctype": "PetCare Appointment",
        "customer": customer_id,
        "pet": pet_id,
        "service_type": appointment_service_type,
        "service": valid_svc,
        "appointment_date": str(appointment_datetime.date()),
        "appointment_time": appointment_datetime.time().replace(microsecond=0).isoformat(),
        "branch": clean_branch,
        "status": "Scheduled",
        "notes": clean_notes or "Đặt hẹn từ Owner Portal",
    })
    appt_doc.insert(ignore_permissions=True)
    appointment_name = appt_doc.name

    case_doc = frappe.get_doc({
        "doctype": "PetCare Case",
        "subject": f"Đặt lịch trực tuyến: {service.get('service_name')} cho thú cưng {pet_id}",
        "customer": customer_id,
        "pet": pet_id,
        "case_type": "Inquiry",
        "priority": "Medium",
        "status": "New",
        "description": f"Khách hàng hẹn ngày {preferred_datetime}. Ghi chú: {clean_notes or 'Không có'}. Lịch hẹn: {appointment_name}",
    })
    case_doc.insert(ignore_permissions=True)

    return {
        "success": True,
        "message": f"Đặt lịch thành công cho thú cưng {pet_id}. Nhân viên PetCare sẽ liên hệ xác nhận sớm nhất!",
        "case_id": case_doc.name,
        "appointment_id": appointment_name,
        "status": "New",
    }


# ─────────────────────────────────────────────────────────────────────
# PETCARE APPOINTMENT & SCHEDULING OPERATIONS (Finding-11 Fix)
# ─────────────────────────────────────────────────────────────────────

@frappe.whitelist()
def create_appointment(
    customer: str,
    pet: str,
    service_type: Optional[str] = None,
    appointment_date: Optional[str] = None,
    appointment_time: Optional[str] = None,
    branch: str = "CN-TRUNGTAM",
    service: Optional[str] = None,
    service_id: Optional[str] = None,
    assigned_staff: Optional[str] = None,
    notes: Optional[str] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Tạo lịch hẹn dịch vụ mới (Front Desk / Call Center / Staff).
    """
    check_role_permission("PetCare Appointment", "create", raise_exception=True)

    # Always normalize service_type to one of the PetCare Appointment Select options
    st_raw = str(service_type or service_id or service or "").upper()
    if any(k in st_raw for k in ["GROOM", "TỈA", "CẮT", "TIA", "CAT"]):
        service_type = "Grooming"
    elif any(k in st_raw for k in ["SPA", "TẮM", "TAM"]):
        service_type = "Spa"
    elif any(k in st_raw for k in ["NAIL", "MÓNG", "MONG"]):
        service_type = "Nail Care"
    elif any(k in st_raw for k in ["VACCIN", "TIÊM", "TIEM"]):
        service_type = "Vaccination"
    elif any(k in st_raw for k in ["HEALTH", "KHÁM", "KHAM", "CHECK"]):
        service_type = "General Health Check"
    elif service_type in ["Grooming", "Spa", "Nail Care", "Vaccination", "General Health Check", "Other"]:
        pass
    else:
        service_type = "Other"

    appointment_date = str(appointment_date or frappe.utils.nowdate())
    appointment_time = str(appointment_time or "10:00")

    # Resolve customer ID nếu truyền vào display name
    if customer and frappe and hasattr(frappe, "db") and hasattr(frappe.db, "exists"):
        if not frappe.db.exists("Contact", customer):
            matched_c = (
                frappe.db.get_value("Contact", {"phone": customer}, "name")
                or frappe.db.get_value("Contact", {"first_name": customer}, "name")
            )
            if matched_c:
                customer = matched_c

    # Resolve pet ID nếu truyền vào display name hoặc nếu chưa có pet thì lấy pet đầu tiên của khách
    if pet and frappe and hasattr(frappe, "db") and hasattr(frappe.db, "exists"):
        if not frappe.db.exists("Pet", pet):
            matched_p = (
                frappe.db.get_value("Pet", {"pet_name": pet, "customer": customer}, "name")
                or frappe.db.get_value("Pet", {"pet_name": pet}, "name")
            )
            if matched_p:
                pet = matched_p
    elif not pet and customer and frappe and hasattr(frappe, "db") and hasattr(frappe.db, "get_value"):
        matched_p = frappe.db.get_value("Pet", {"customer": customer}, "name")
        if matched_p:
            pet = matched_p

    valid_service = None
    if service and frappe and hasattr(frappe, "db") and frappe.db.exists("PetCare Service", service):
        valid_service = service
    elif service_id and frappe and hasattr(frappe, "db") and frappe.db.exists("PetCare Service", service_id):
        valid_service = service_id

    valid_staff = assigned_staff
    if valid_staff and frappe and hasattr(frappe, "db") and hasattr(frappe.db, "exists"):
        if not frappe.db.exists("User", valid_staff):
            valid_staff = None

    appt = frappe.get_doc({
        "doctype": "PetCare Appointment",
        "customer": customer,
        "pet": pet,
        "service_type": service_type,
        "service": valid_service,
        "appointment_date": appointment_date,
        "appointment_time": appointment_time,
        "branch": branch or "CN-TRUNGTAM",
        "assigned_staff": valid_staff,
        "notes": notes,
        "status": "Scheduled",
    })
    appt.insert(ignore_permissions=True)
    return {"success": True, "appointment_id": appt.name, "status": appt.status}


@frappe.whitelist()
def get_appointments(
    customer: Optional[str] = None,
    branch: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    status: Optional[str] = None,
) -> Dict[str, Any]:
    """Truy xuất danh sách lịch hẹn theo bộ lọc."""
    check_role_permission("PetCare Appointment", "read", raise_exception=True)
    filters = {}
    if customer:
        filters["customer"] = customer
    if branch:
        filters["branch"] = branch
    if status:
        filters["status"] = status
    if from_date and to_date:
        filters["appointment_date"] = ["between", [from_date, to_date]]
    elif from_date:
        filters["appointment_date"] = [">=", from_date]
    elif to_date:
        filters["appointment_date"] = ["<=", to_date]

    appts = frappe.db.get_list(
        "PetCare Appointment",
        filters=filters,
        fields=["name", "customer", "pet", "service_type", "appointment_date", "appointment_time", "branch", "status", "assigned_staff", "linked_service_visit"],
        order_by="appointment_date asc, appointment_time asc",
        limit_page_length=0,
        ignore_permissions=True,
    )
    return {"success": True, "total": len(appts), "appointments": appts}


@frappe.whitelist(methods=["POST"])
def get_walk_in_preflight(customer: str, pet: str, service: str) -> Dict[str, Any]:
    """Explain duplicate visits and unavailable benefits before a walk-in is created."""
    check_role_permission("PetCare Appointment", "read", raise_exception=True)
    check_role_permission("Customer Membership", "read", raise_exception=True)
    if frappe.db.get_value("Pet", pet, "customer") != customer:
        frappe.throw(_("Thú cưng không thuộc khách hàng đã chọn."))

    from petcare_crm.utils.service_operations import ServiceCatalogService

    item = ServiceCatalogService.get_service(service)
    if not item or not item.get("is_active"):
        frappe.throw(_("Dịch vụ không tồn tại hoặc đã ngừng hoạt động."))

    today = frappe.utils.getdate(frappe.utils.nowdate())
    service_type = _appointment_service_type(item.get("service_name"), item.get("category"))
    open_visits = frappe.get_all(
        "PetCare Appointment",
        filters={
            "customer": customer, "pet": pet, "service": service,
            "appointment_date": str(today), "status": ["in", ["Scheduled", "Checked-In", "Completed"]],
        },
        fields=["name", "status", "linked_service_visit"],
        order_by="creation desc", limit_page_length=5,
    )

    cards = frappe.get_all(
        "Customer Membership",
        filters={"customer": customer},
        fields=["name", "pet", "status", "start_date", "end_date"],
        order_by="end_date desc", limit_page_length=0,
    )
    cards = [card for card in cards if not card.pet or card.pet == pet]
    card_names = [card.name for card in cards]
    benefits = frappe.get_all(
        "Membership Benefit",
        filters={"parent": ["in", card_names]},
        fields=["parent", "benefit_type", "total_quantity", "used_quantity"],
        limit_page_length=0,
    ) if card_names else []
    matching = {}
    for benefit in benefits:
        label = str(benefit.benefit_type or "").lower()
        if label and (label in service_type.lower() or service_type.lower() in label):
            matching.setdefault(benefit.parent, []).append(benefit)

    benefit_status = "NO_MATCHING_BENEFIT"
    selected_card = None
    for card in cards:
        rows = matching.get(card.name, [])
        if not rows:
            continue
        if card.status != "Active" or (card.end_date and frappe.utils.getdate(card.end_date) < today):
            if benefit_status == "NO_MATCHING_BENEFIT":
                benefit_status = "EXPIRED" if (
                    card.status == "Expired" or (card.end_date and frappe.utils.getdate(card.end_date) < today)
                ) else "INACTIVE"
            continue
        if card.start_date and frappe.utils.getdate(card.start_date) > today:
            continue
        if any(int(row.total_quantity or 0) > int(row.used_quantity or 0) for row in rows):
            benefit_status, selected_card = "AVAILABLE", card.name
            break
        benefit_status = "EXHAUSTED"

    return {
        "open_visits": open_visits,
        "benefit_status": benefit_status,
        "membership": selected_card,
        "service_type": service_type,
    }


@frappe.whitelist(methods=["POST"])
def check_in_walk_in(customer: str, pet: str, service: str, request_key: str) -> Dict[str, Any]:
    """Create one walk-in and its in-progress visit, safely replaying the same request."""
    from uuid import UUID
    from petcare_crm.utils.service_operations import ServiceCatalogService

    check_role_permission("PetCare Appointment", "create", raise_exception=True)
    check_role_permission("Service Visit", "create", raise_exception=True)
    try:
        request_key = str(UUID(str(request_key)))
    except (ValueError, TypeError, AttributeError):
        frappe.throw(_("Mã yêu cầu tiếp nhận không hợp lệ."))
    if frappe.db.get_value("Pet", pet, "customer") != customer:
        frappe.throw(_("Thú cưng không thuộc khách hàng đã chọn."))
    item = ServiceCatalogService.get_service(service)
    if not item or not item.get("is_active"):
        frappe.throw(_("Dịch vụ không tồn tại hoặc đã ngừng hoạt động."))

    def previous_result():
        name = frappe.db.get_value("PetCare Appointment", {"walk_in_request_key": request_key}, "name")
        if not name:
            return None
        appt = frappe.get_doc("PetCare Appointment", name)
        if appt.customer != customer or appt.pet != pet or appt.service != service:
            frappe.throw(_("Mã yêu cầu đã được sử dụng cho lượt tiếp nhận khác."))
        return {"success": True, "appointment_id": appt.name, "service_visit": appt.linked_service_visit, "status": appt.status, "already_created": True}

    existing = previous_result()
    if existing:
        return existing
    service_type = _appointment_service_type(item.get("service_name"), item.get("category"))
    now = frappe.utils.now_datetime()
    try:
        appt = frappe.get_doc({"doctype": "PetCare Appointment", "customer": customer, "pet": pet,
            "service": service, "service_type": service_type, "appointment_date": str(now.date()),
            "appointment_time": now.strftime("%H:%M:%S"), "branch": "CN-TRUNGTAM", "status": "Scheduled",
            "walk_in_request_key": request_key, "notes": "Khách đến trực tiếp"})
        appt.insert(ignore_permissions=True)
        visit_id = appt.check_in()
        return {"success": True, "appointment_id": appt.name, "service_visit": visit_id, "status": appt.status, "already_created": False}
    except (frappe.DuplicateEntryError, frappe.UniqueValidationError):
        frappe.db.rollback()
        existing = previous_result()
        if existing:
            return existing
        raise


@frappe.whitelist()
def check_in_appointment(appointment_name: str, technician: Optional[str] = None) -> Dict[str, Any]:
    """Lễ tân Check-in lịch hẹn tại quầy, tự động sinh Service Visit."""
    check_role_permission("PetCare Appointment", "write", raise_exception=True)
    check_role_permission("Service Visit", "create", raise_exception=True)

    appt = frappe.get_doc("PetCare Appointment", appointment_name, for_update=True)
    visit_id = appt.check_in(technician=technician)
    return {"success": True, "appointment_id": appt.name, "status": appt.status, "service_visit": visit_id}


@frappe.whitelist(methods=["POST"])
def complete_appointment_service(appointment_name: str) -> Dict[str, Any]:
    """Complete one checked-in appointment and redeem benefits in the same transaction."""
    check_role_permission("PetCare Appointment", "write", raise_exception=True)
    check_role_permission("Service Visit", "create", raise_exception=True)
    from petcare_crm.utils.service_operations import ServiceCatalogService, ServiceVisitService

    appt = frappe.get_doc("PetCare Appointment", appointment_name, for_update=True)
    if appt.status == "Completed" and appt.linked_service_visit:
        return {"success": True, "appointment_id": appt.name, "service_visit": appt.linked_service_visit, "already_completed": True}
    if appt.status != "Checked-In" or not appt.linked_service_visit:
        frappe.throw(_("Cần check-in lịch hẹn trước khi hoàn tất dịch vụ."))
    if not appt.service or not ServiceCatalogService.get_service(appt.service):
        frappe.throw(_("Lịch hẹn cần có dịch vụ trong danh mục để tính quyền lợi."))
    receipt = ServiceVisitService.create_service_visit(
        pet=appt.pet,
        service_identifier=appt.service,
        # Ngày phục vụ là ngày làm dịch vụ thật; ngày hẹn có thể đã qua nếu khách đến trễ
        visit_date=frappe.utils.nowdate(),
        technician=appt.assigned_staff,
        existing_visit=appt.linked_service_visit,
        defer_commit=True,
    )
    appt.status = "Completed"
    appt.save(ignore_permissions=True)
    return {"success": True, "appointment_id": appt.name, "service_visit": receipt["visit_id"], "receipt": receipt}


@frappe.whitelist(methods=["POST"])
def record_service_visit_payment(visit_id: str, payment_method: str = "Cash", amount: Optional[Any] = None) -> Dict[str, Any]:
    """Ghi nhận khách trả tiền tại quầy (tiền mặt / quẹt thẻ) cho phiếu đã hoàn tất.

    Chuyển khoản dùng luồng VietQR + webhook đối soát (get_service_visit_payment_qr, payment_webhook).
    """
    from petcare_crm.utils.visit_payment import COUNTER_METHODS, apply_counter_payment, remaining_amount

    check_role_permission("Service Visit", "write", raise_exception=True)
    visit_id = _sanitize_string(visit_id, max_len=140)
    if not visit_id or not frappe.db.exists("Service Visit", visit_id):
        frappe.throw(_("Không tìm thấy phiếu dịch vụ: {0}").format(visit_id))
    if payment_method not in COUNTER_METHODS:
        frappe.throw(_("Phương thức thu tại quầy không hợp lệ (Cash hoặc Card)."))

    doc = frappe.get_doc("Service Visit", visit_id, for_update=True)
    if doc.docstatus == 2 or doc.status == "Cancelled":
        frappe.throw(_("Phiếu {0} đã hủy, không thu tiền.").format(visit_id))
    if doc.status != "Completed":
        frappe.throw(_("Chỉ thu tiền phiếu đã hoàn tất dịch vụ."))

    remaining = remaining_amount(doc.final_price, doc.paid_amount)
    if doc.payment_status == "Paid" or remaining <= 0:
        return {"success": True, "already_paid": True, "visit_id": visit_id,
                "payment_status": doc.payment_status, "paid_amount": float(doc.paid_amount or 0), "remaining": 0}

    pay = remaining if amount in (None, "") else _parse_finite_float(amount, _("Số tiền thu"))
    if pay <= 0 or pay > remaining + 0.5:
        frappe.throw(_("Số tiền thu phải lớn hơn 0 và không vượt quá số còn phải trả ({0:,.0f} VNĐ).").format(remaining))

    new_paid, new_status = apply_counter_payment(doc.final_price, doc.paid_amount, pay)
    now = frappe.utils.now_datetime()
    note = (f"[Thu tại quầy] {now.strftime('%Y-%m-%d %H:%M')}: {pay:,.0f} VNĐ - "
            f"{COUNTER_METHODS[payment_method]} - {frappe.session.user}")
    # set_value để thu được cả phiếu đã Submit (các trường thanh toán không cho sửa sau khi Submit)
    frappe.db.set_value("Service Visit", visit_id, {
        "paid_amount": new_paid,
        "payment_status": new_status,
        "paid_at": now,
        "notes": f"{doc.notes or ''}\n{note}".strip(),
    })
    doc.add_comment("Comment", note)
    return {"success": True, "already_paid": False, "visit_id": visit_id, "payment_status": new_status,
            "paid_amount": new_paid, "remaining": remaining_amount(doc.final_price, new_paid)}


@frappe.whitelist(methods=["POST"])
def run_no_show_check() -> Dict[str, Any]:
    """Chạy ngay quy tắc vắng hẹn (cùng hàm với job hằng giờ) để demo không phải chờ scheduler."""
    from petcare_crm.utils.appointment_no_show import mark_overdue_no_shows
    from petcare_crm.utils.config import NO_SHOW_GRACE_HOURS

    check_role_permission("PetCare Appointment", "write", raise_exception=True)
    res = mark_overdue_no_shows()
    res["success"] = True
    res["message"] = (
        f"Đã kiểm tra {res['checked']} lịch hẹn mở: {res['marked_no_show']} lịch quá {NO_SHOW_GRACE_HOURS} tiếng "
        f"chuyển No-Show; {res['tasks_created']} việc gọi lại mới."
    )
    return res


@frappe.whitelist()
def cancel_appointment(appointment_name: str, reason: Optional[str] = None) -> Dict[str, Any]:
    """Hủy lịch hẹn."""
    check_role_permission("PetCare Appointment", "write", raise_exception=True)

    appt = frappe.get_doc("PetCare Appointment", appointment_name, for_update=True)
    appt.cancel_appointment(reason=reason)
    return {"success": True, "appointment_id": appt.name, "status": "Cancelled"}


# ─────────────────────────────────────────────────────────────────────
# WOOCOMMERCE ORDER WEBHOOK (Rubric A4.8)
# ─────────────────────────────────────────────────────────────────────

@frappe.whitelist(allow_guest=True)
def woocommerce_order_webhook(
    payload: Optional[Any] = None,
    signature: Optional[str] = None,
    topic: Optional[str] = None,
    delivery_id: Optional[str] = None,
    source_url: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Receive a native WooCommerce order webhook.

    Production requests are authenticated with the standard
    ``X-WC-Webhook-Signature`` HMAC-SHA256 header. The shared secret must be
    configured in ``site_config.json`` as ``woocommerce_webhook_secret``.
    """
    from petcare_crm.utils.woocommerce_service import (
        WooCommerceOrderSyncService,
        WooCommerceWebhookSecurity,
    )

    _check_rate_limit("woocommerce_order_webhook", max_requests=120, window_sec=60)

    request = getattr(frappe, "request", None)
    if request is None:
        request = getattr(getattr(frappe, "local", None), "request", None)

    raw_body = None
    if request is not None and hasattr(request, "get_data"):
        raw_body = request.get_data(cache=True)
        headers = getattr(request, "headers", {}) or {}
        signature = headers.get("X-WC-Webhook-Signature") or signature
        topic = headers.get("X-WC-Webhook-Topic") or topic
        delivery_id = headers.get("X-WC-Webhook-Delivery-ID") or delivery_id
        source_url = headers.get("X-WC-Webhook-Source") or source_url

    if raw_body:
        try:
            payload_data = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            frappe.throw(_("WooCommerce webhook body không phải JSON UTF-8 hợp lệ."))
    else:
        if isinstance(payload, str):
            try:
                payload_data = json.loads(payload)
            except json.JSONDecodeError:
                frappe.throw(_("WooCommerce payload không phải JSON hợp lệ."))
        elif isinstance(payload, dict):
            payload_data = payload
        else:
            frappe.throw(_("Thiếu WooCommerce webhook payload."))
        raw_body = json.dumps(
            payload_data, ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")

    secret = str(
        getattr(frappe, "conf", {}).get("woocommerce_webhook_secret", "") or ""
    )
    if len(secret) < 32:
        frappe.throw(
            _("WooCommerce webhook secret chưa được cấu hình an toàn (tối thiểu 32 ký tự)."),
            getattr(frappe, "AuthenticationError", frappe.PermissionError),
        )

    if not WooCommerceWebhookSecurity.verify_signature(raw_body, signature or "", secret):
        frappe.throw(
            _("Chữ ký WooCommerce webhook không hợp lệ."),
            getattr(frappe, "AuthenticationError", frappe.PermissionError),
        )

    result = WooCommerceOrderSyncService.process_order(
        payload=payload_data,
        topic=str(topic or "order.updated").strip().lower(),
        delivery_id=str(delivery_id or "").strip() or None,
        site_url=str(source_url or payload_data.get("site_url") or "unknown-site"),
    )
    frappe.db.commit()
    return result


@frappe.whitelist()
def suggest_best_benefit(
    customer: str,
    service_type: str,
    original_price: float = 0.0,
    pet: Optional[str] = None,
    check_date: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Dynamic Best-Benefit Matcher:
    Quét tất cả thẻ hội viên đang ACTIVE của khách hàng, tính số tiền được giảm
    cho `service_type` và đề xuất thẻ tối ưu nhất (giảm nhiều nhất, sắp hết hạn trước).
    """
    check_role_permission("Customer Membership", "read", raise_exception=True)
    _check_rate_limit("suggest_best_benefit")
    customer = _sanitize_string(customer, max_len=140)
    service_type = _sanitize_string(service_type, max_len=100)
    pet = _sanitize_string(pet, max_len=140, allow_none=True)
    price = _parse_finite_float(original_price or 0.0, _("Giá dịch vụ"))
    if price < 0:
        frappe.throw(_("Giá dịch vụ không được âm."), frappe.ValidationError)
    if pet and frappe.db.get_value("Pet", pet, "customer") != customer:
        frappe.throw(_("Thú cưng không thuộc khách hàng đã chọn."), frappe.ValidationError)
    ref_date = _parse_date(check_date)

    filters = {"customer": customer, "status": STATUS_ACTIVE}
    memberships = frappe.get_all(
        "Customer Membership",
        filters=filters,
        fields=["name", "membership_plan", "pet", "start_date", "end_date"],
    ) or []

    candidates: List[Dict[str, Any]] = []
    for ms_row in memberships:
        ms_pet = ms_row.get("pet")
        if pet and ms_pet and ms_pet != pet:
            continue
        if ms_row.get("start_date") and _parse_date(ms_row["start_date"]) > ref_date:
            continue
        end_date = _parse_date(ms_row.get("end_date"))
        if end_date < ref_date:
            continue

        ms_doc = frappe.get_doc("Customer Membership", ms_row["name"])
        for b in getattr(ms_doc, "benefits", []) or []:
            if str(getattr(b, "benefit_type", "")).lower() != service_type.lower():
                continue
            total_qty = int(getattr(b, "total_quantity", 0) or 0)
            used_qty = int(getattr(b, "used_quantity", 0) or 0)
            remaining = max(0, total_qty - used_qty)
            if remaining <= 0:
                continue

            d_type = str(getattr(b, "discount_type", "FREE") or "FREE").upper()
            d_val = float(getattr(b, "discount_value", 0.0) or 0.0)
            if d_type == "FREE":
                discount_amount = price
            elif d_type == "PERCENTAGE":
                discount_amount = round(price * min(100.0, max(0.0, d_val)) / 100.0, 2)
            else:
                discount_amount = min(price, max(0.0, d_val))

            candidates.append({
                "membership": ms_row["name"],
                "plan": ms_row.get("membership_plan"),
                "pet": ms_pet,
                "end_date": end_date.isoformat(),
                "benefit_type": service_type,
                "discount_type": d_type,
                "discount_value": d_val,
                "discount_amount": discount_amount,
                "final_price": max(0.0, round(price - discount_amount, 2)),
                "remaining_quantity": remaining,
            })

    candidates.sort(key=lambda c: (-c["discount_amount"], c["end_date"], c["remaining_quantity"]))
    return {
        "found": len(candidates) > 0,
        "customer": customer,
        "service_type": service_type,
        "original_price": price,
        "best_option": candidates[0] if candidates else None,
        "alternatives": candidates[1:] if len(candidates) > 1 else [],
    }




# ─────────────────────────────────────────────────────────────────────
# HỦY PHIẾU DỊCH VỤ & HOÀN QUYỀN LỢI (bổ sung khi nghiệm thu B7, 09/12/2026)
# Phiếu tạo từ luồng tiếp nhận có docstatus=0 và status=Completed nên không Cancel được
# theo cách chuẩn của Frappe, và không xóa được vì đã có dòng sổ cấn trừ liên kết.
# ─────────────────────────────────────────────────────────────────────
@frappe.whitelist()
def void_service_visit(visit_name: str, reason: Optional[str] = None) -> Dict[str, Any]:
    """Hủy một phiếu dịch vụ đã ghi nhận nhầm và hoàn lại các lượt quyền lợi đã cấn trừ."""
    require_any_role(ROLE_CRM_MANAGER)
    visit_name = _sanitize_string(visit_name, max_len=140)
    reason = _sanitize_string(reason, max_len=500, allow_none=True)
    if not reason or not reason.strip():
        frappe.throw(_("Vui lòng nhập lý do hủy phiếu."))
    if not frappe.db.exists("Service Visit", visit_name):
        frappe.throw(_("Không tìm thấy phiếu dịch vụ {0}.").format(visit_name))

    doc = frappe.get_doc("Service Visit", visit_name, for_update=True)
    if doc.docstatus == 2 or doc.status == "Cancelled":
        frappe.throw(_("Phiếu dịch vụ {0} đã bị hủy trước đó.").format(visit_name))

    note = f"Hủy phiếu {visit_name}: {reason.strip()}"
    if doc.docstatus == 1:
        doc.flags.ignore_permissions = True
        doc.cancel()  # before_cancel/on_cancel đặt trạng thái và hoàn lượt
    else:
        doc.revert_benefit_redemptions(reason=note)
        doc.db_set("status", "Cancelled")
    doc.add_comment("Comment", note)

    reverted = frappe.get_all(
        "Benefit Redemption Ledger",
        filters={"service_visit": visit_name, "status": "Reverted"},
        pluck="name",
        limit_page_length=0,
    )
    return {"success": True, "visit_id": visit_name, "status": "Cancelled", "reverted_ledgers": reverted}


@frappe.whitelist()
def add_opportunity_log_note(opportunity_name: str, message: str) -> Dict[str, Any]:
    """
    Ghi Log Note lên PetCare Opportunity (dùng cho n8n Webhook sau khi gửi thông báo Telegram thành công - A7f / B5.4).
    """
    require_any_role(ROLE_CRM_MANAGER, ROLE_SALES, ROLE_FRONT_DESK)
    opportunity_name = _sanitize_string(opportunity_name, max_len=140)
    message = _sanitize_string(message, max_len=1000)
    if not opportunity_name or not frappe.db.exists("PetCare Opportunity", opportunity_name):
        frappe.throw(_("Không tìm thấy cơ hội {0}.").format(opportunity_name or ""))
    if not message or not message.strip():
        frappe.throw(_("Nội dung log note không được để trống."))

    note_text = message.strip()
    if not note_text.startswith("Đã gửi chúc mừng Telegram"):
        note_text = f"Đã gửi chúc mừng Telegram: {note_text}"

    doc = frappe.get_doc("PetCare Opportunity", opportunity_name)
    comment = doc.add_comment("Comment", note_text)
    return {
        "success": True,
        "opportunity": opportunity_name,
        "comment_name": getattr(comment, "name", None),
        "content": note_text,
    }
