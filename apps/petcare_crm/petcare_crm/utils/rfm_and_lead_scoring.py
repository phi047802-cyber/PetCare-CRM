# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt
"""
Đề xuất B10: Predictive Lead Scoring & Phân khúc khách hàng RFM.
Hoàn toàn độc lập với B7 (Hội viên & Care Engine), B8 (Dashboard/Mẫu in) và B9 (Automation Rules).
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

import frappe

SOURCE_SCORES = {
    "Referral": 30,
    "Website WordPress": 25,
    "Website": 25,
    "Walk-in": 22,
    "Zalo": 18,
    "Hotline": 18,
    "Facebook Ads": 14,
}


def _to_date(val) -> Optional[date]:
    if not val:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()
    if len(s) >= 10:
        try:
            return datetime.strptime(s[:10], "%Y-%m-%d").date()
        except ValueError:
            return None
    return None


def score_lead_record(lead: Dict[str, Any], has_reply_tag: bool = False) -> Dict[str, Any]:
    """Tính điểm Lead từ 0 đến 100 dựa trên nguồn, độ đầy đủ hồ sơ, trạng thái và ưu tiên."""
    score = SOURCE_SCORES.get(lead.get("lead_source") or "", 10)
    reasons: List[str] = [f"Nguồn {lead.get('lead_source') or 'Khác'} (+{score})"]

    phone = str(lead.get("phone") or "").strip()
    if len(phone) >= 9:
        score += 15
        reasons.append("Có SĐT (+15)")
    if str(lead.get("email") or "").strip():
        score += 10
        reasons.append("Có Email (+10)")
    pet_info = str(lead.get("initial_pet_info") or "").strip()
    if len(pet_info) >= 10:
        score += 15
        reasons.append("Nhu cầu thú cưng rõ (+15)")

    status = lead.get("status") or "New"
    if status == "Qualified":
        score += 20
        reasons.append("Qualified (+20)")
    elif status == "Contacted":
        score += 12
        reasons.append("Đã liên hệ (+12)")
    elif status == "New":
        score += 5
    elif status == "Unqualified":
        score -= 20

    if lead.get("priority") == "High":
        score += 10
        reasons.append("Ưu tiên High (+10)")
    elif lead.get("priority") == "Medium":
        score += 5

    if has_reply_tag:
        score += 10
        reasons.append("Khách đã phản hồi (+10)")

    from petcare_crm.utils.config import get_dynamic_rule_params

    dyn = get_dynamic_rule_params()
    hot_min = int(dyn.get("lead_hot_score_threshold", 70) or 70)
    warm_min = int(dyn.get("lead_warm_score_threshold", 45) or 45)

    score = max(0, min(100, int(score)))
    if score >= hot_min:
        tier = f"Hot (>={hot_min})"
        action = "Gọi chốt lịch hẹn ngay trong 2 giờ & gán tư vấn viên chính"
    elif score >= warm_min:
        tier = f"Warm ({warm_min}-{max(warm_min, hot_min - 1)})"
        action = "Gửi bảng giá gói chăm sóc qua Zalo/Email trong 24h"
    else:
        tier = f"Cold (<{warm_min})"
        action = "Đưa vào luồng nuôi dưỡng định kỳ & nhắc ưu đãi cuối tháng"

    return {
        "lead_id": lead.get("name"),
        "lead_name": lead.get("lead_name") or lead.get("name"),
        "lead_source": lead.get("lead_source") or "",
        "status": status,
        "score": score,
        "tier": tier,
        "reasons": ", ".join(reasons),
        "recommended_action": action,
    }


def compute_all_lead_scores() -> List[Dict[str, Any]]:
    if not frappe or not hasattr(frappe, "db"):
        return []
    leads = frappe.get_all(
        "PetCare Lead",
        filters={"status": ["!=", "Converted"]},
        fields=["name", "lead_name", "lead_source", "phone", "email", "initial_pet_info", "status", "priority", "_user_tags"],
        limit_page_length=0,
    )
    results = []
    for l in leads:
        tags = str(l.get("_user_tags") or "")
        results.append(score_lead_record(l, has_reply_tag=("Khách đã phản hồi" in tags)))
    results.sort(key=lambda r: r["score"], reverse=True)
    return results


def _r_score(days_since: int, at_risk_days: int = 60) -> int:
    if days_since <= 14:
        return 5
    if days_since <= 30:
        return 4
    if days_since <= at_risk_days:
        return 3
    if days_since <= max(at_risk_days + 30, 90):
        return 2
    return 1


def _f_score(freq: int) -> int:
    if freq >= 6:
        return 5
    if freq >= 4:
        return 4
    if freq >= 3:
        return 3
    if freq >= 2:
        return 2
    return 1


def _m_score(monetary: float, champ_min: float = 3_000_000.0) -> int:
    if monetary >= champ_min:
        return 5
    if monetary >= champ_min * 0.5:
        return 4
    if monetary >= champ_min * 0.25:
        return 3
    if monetary >= 350_000:
        return 2
    return 1


def classify_rfm_segment(r: int, f: int, m: int):
    if r >= 4 and f >= 4 and m >= 4:
        return "Champions", "Chăm sóc đặc quyền VIP, mời nâng hạng gói Kim Cương"
    if r >= 3 and f >= 3:
        return "Loyal Customers", "Bán chéo Spa thảo dược & nhắc gia hạn gói định kỳ"
    if r <= 2 and f >= 2:
        return "At-Risk (Cần giữ chân)", "Gọi CSKH hỏi thăm & gửi voucher ưu đãi quay lại 15%"
    if r >= 4 and f <= 2:
        return "New / Potential", "Mời trải nghiệm lần 2 & giới thiệu thẻ thành viên tiết kiệm"
    return "Hibernating (Ngủ đông)", "Chạy chiến dịch Email/Zalo ZNS tái kích hoạt theo mùa"


def compute_rfm_segments(reference_date: Optional[date] = None) -> List[Dict[str, Any]]:
    if reference_date is None:
        reference_date = date.today()
    if not frappe or not hasattr(frappe, "db"):
        return []

    rows = frappe.db.sql(
        """
        SELECT
            sv.customer,
            COALESCE(NULLIF(TRIM(CONCAT(COALESCE(c.first_name, ''), ' ', COALESCE(c.last_name, ''))), ''), sv.customer) AS customer_name,
            MAX(sv.visit_date) AS last_visit_date,
            COUNT(*) AS visit_count,
            COALESCE(SUM(sv.final_price), 0) AS total_spent
        FROM `tabService Visit` sv
        LEFT JOIN `tabContact` c ON c.name = sv.customer
        WHERE sv.status = 'Completed' AND sv.docstatus != 2
          AND sv.customer IS NOT NULL AND sv.customer != ''
        GROUP BY sv.customer
        ORDER BY total_spent DESC
        """,
        as_dict=True,
    )

    from petcare_crm.utils.config import get_dynamic_rule_params

    dyn = get_dynamic_rule_params()
    at_risk_days = int(dyn.get("rfm_at_risk_days", 60) or 60)
    champ_min = float(dyn.get("rfm_champion_min_monetary", 3_000_000.0) or 3_000_000.0)

    results = []
    for row in rows:
        last_d = _to_date(row.last_visit_date) or reference_date
        recency_days = max(0, (reference_date - last_d).days)
        freq = int(row.visit_count or 0)
        monetary = float(row.total_spent or 0)

        r = _r_score(recency_days, at_risk_days=at_risk_days)
        f = _f_score(freq)
        m = _m_score(monetary, champ_min=champ_min)
        segment, action = classify_rfm_segment(r, f, m)

        results.append({
            "customer": row.customer,
            "customer_name": row.customer_name,
            "recency_days": recency_days,
            "frequency": freq,
            "monetary": monetary,
            "rfm_code": f"{r}{f}{m}",
            "segment": segment,
            "recommended_action": action,
        })
    return results
