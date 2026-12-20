# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt

"""UI-first configuration bridge for PetCare integrations (WordPress, WooCommerce, n8n, VietQR).

Reads configuration saved on the ``PetCare Integration Settings`` Single DocType
first, then falls back cleanly to ``frappe.conf`` (``site_config.json``) or
environment variables so both UI configuration and CLI/mock tests work seamlessly.
"""

from __future__ import annotations

import json
import os
import secrets
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple

try:
    import frappe
except ImportError:
    frappe = None

try:
    from frappe.utils import now_datetime
except ImportError:
    now_datetime = None


DOCTYPE_NAME = "PetCare Integration Settings"
ALLOWED_SECRET_FIELDS = {"woocommerce_webhook_secret", "vietqr_webhook_secret"}
DEFAULT_ENDPOINTS = {
    "wc_webhook_endpoint_info": "/api/method/petcare_crm.api.woocommerce_order_webhook",
    "wp_lead_endpoint_info": "/api/method/petcare_crm.api.create_lead",
    "vietqr_endpoint_info": "/api/method/petcare_crm.api.payment_webhook",
}


# Giá trị mặc định của tham số quy tắc; 0 hoặc để trống trên UI nghĩa là dùng giá trị này.
BUSINESS_RULE_DEFAULTS: Dict[str, Any] = {
    "care_due_soon_days": 5,
    "care_at_risk_ratio": 1.5,
    "care_dedup_window_days": 14,
    "grooming_due_soon_days": 5,
    "grooming_at_risk_ratio": 1.3,
    "spa_due_soon_days": 7,
    "spa_at_risk_ratio": 1.6,
    "nail_due_soon_days": 3,
    "nail_at_risk_ratio": 1.4,
    "vaccination_due_soon_days": 14,
    "vaccination_at_risk_ratio": 1.1,
    "lead_uncontacted_warning_hours": 24,
    "membership_expiration_warning_days": 7,
    "case_sla_warning_hours": 48,
    "no_show_grace_hours": 2,
    "lead_hot_score_threshold": 70,
    "lead_warm_score_threshold": 45,
    "rfm_champion_min_monetary": 3_000_000.0,
    "rfm_at_risk_days": 60,
}


# Giới hạn hợp lệ cho các tham số quy tắc chỉnh trên UI: (nhỏ nhất, lớn nhất, nhãn hiển thị).
# Hệ số rời bỏ phải > 1 vì tỷ lệ <= 1 nghĩa là khách chưa quá chu kỳ, gắn "nguy cơ rời bỏ" là vô nghĩa.
RULE_LIMITS: Dict[str, Tuple[float, float, str]] = {
    "care_at_risk_ratio": (1.01, 5.0, "Hệ số Nguy Cơ Rời Bỏ chung"),
    "grooming_at_risk_ratio": (1.01, 5.0, "Grooming: Hệ số Nguy Cơ Rời Bỏ"),
    "spa_at_risk_ratio": (1.01, 5.0, "Spa: Hệ số Nguy Cơ Rời Bỏ"),
    "nail_at_risk_ratio": (1.01, 5.0, "Nail Care: Hệ số Nguy Cơ Rời Bỏ"),
    "vaccination_at_risk_ratio": (1.01, 5.0, "Vaccination: Hệ số Nguy Cơ Rời Bỏ"),
    "care_due_soon_days": (1, 60, "Ngưỡng Sắp Đến Hạn chung"),
    "grooming_due_soon_days": (1, 60, "Grooming: Ngưỡng Sắp Đến Hạn"),
    "spa_due_soon_days": (1, 60, "Spa: Ngưỡng Sắp Đến Hạn"),
    "nail_due_soon_days": (1, 60, "Nail Care: Ngưỡng Sắp Đến Hạn"),
    "vaccination_due_soon_days": (1, 60, "Vaccination: Ngưỡng Sắp Đến Hạn"),
    "care_dedup_window_days": (1, 180, "Số ngày chống trùng đề xuất chăm sóc"),
    "lead_followup_days": (1, 30, "Hạn gọi Lead mới"),
    "proposal_followup_days": (1, 60, "Số ngày nhắc Follow-up Báo giá"),
    "lost_reengage_days": (1, 365, "Số ngày nuôi dưỡng lại Lost vì Giá"),
    "stale_opportunity_days": (1, 365, "Số ngày coi là Cơ hội nguội"),
    "lead_uncontacted_warning_hours": (1, 720, "Cảnh báo Lead chưa liên hệ (giờ)"),
    "membership_expiration_warning_days": (1, 90, "Cảnh báo Thẻ Hội viên sắp hết hạn"),
    "case_sla_warning_hours": (1, 720, "SLA cảnh báo Khiếu nại/Case (giờ)"),
    "no_show_grace_hours": (1, 72, "Số giờ quá hẹn tự chuyển No-Show"),
    "lead_hot_score_threshold": (1, 100, "Lead Scoring: Điểm tối thiểu mức Hot"),
    "lead_warm_score_threshold": (1, 100, "Lead Scoring: Điểm tối thiểu mức Warm"),
    "rfm_at_risk_days": (1, 365, "RFM At-Risk: Số ngày vắng mặt"),
    "vip_amount_threshold": (0, 1_000_000_000, "Ngưỡng Cơ hội VIP (VNĐ)"),
    "rfm_champion_min_monetary": (1, 1_000_000_000, "RFM Champions: Mức chi tiêu tối thiểu"),
}


def validate_rule_limits(values: Dict[str, Any]) -> List[str]:
    """Trả về danh sách lỗi (rỗng nếu hợp lệ). Ô để trống được bỏ qua và dùng giá trị mặc định."""
    errors: List[str] = []
    for field, (lo, hi, label) in RULE_LIMITS.items():
        raw = values.get(field)
        if raw in (None, "") or raw == 0:
            continue  # 0 hoặc trống = dùng giá trị mặc định (khớp cách đọc tham số)
        try:
            num = float(raw)
        except (TypeError, ValueError):
            errors.append(f"{label}: '{raw}' không phải là số.")
            continue
        if num < lo or num > hi:
            errors.append(f"{label}: {num:g} nằm ngoài khoảng cho phép {lo:g} – {hi:g}.")
    hot, warm = values.get("lead_hot_score_threshold"), values.get("lead_warm_score_threshold")
    try:
        if hot not in (None, "", 0) and warm not in (None, "", 0) and float(warm) >= float(hot):
            errors.append("Lead Scoring: điểm Warm phải nhỏ hơn điểm Hot.")
    except (TypeError, ValueError):
        pass
    return errors


def _conf_get(key: str, default: Any = None) -> Any:
    conf = getattr(frappe, "conf", None) if frappe else None
    if conf is None:
        return default
    if hasattr(conf, "get"):
        val = conf.get(key)
        return default if val is None else val
    return getattr(conf, key, default)


def _is_truthy(val: Any, default: bool = True) -> bool:
    if val is None or val == "":
        return default
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(int(val))
    return str(val).strip().lower() not in {"0", "false", "no", "off"}


class IntegrationConfigService:
    """Unified accessor for PetCare CRM integration settings."""

    @staticmethod
    def clear_cache() -> None:
        if frappe and hasattr(frappe, "clear_document_cache"):
            try:
                frappe.clear_document_cache(DOCTYPE_NAME, DOCTYPE_NAME)
            except Exception:
                pass

    @staticmethod
    def _has_settings_doctype() -> bool:
        if not frappe or not hasattr(frappe, "db") or not frappe.db:
            return False
        if type(frappe.db).__name__ == "MagicMock":
            return False
        try:
            exists_val = frappe.db.exists("DocType", DOCTYPE_NAME)
            return isinstance(exists_val, (str, bool, int)) and bool(exists_val)
        except Exception:
            return False

    @classmethod
    def get_settings_doc(cls) -> Optional[Any]:
        if not cls._has_settings_doctype():
            return None
        try:
            return frappe.get_cached_doc(DOCTYPE_NAME)
        except Exception:
            try:
                return frappe.get_doc(DOCTYPE_NAME)
            except Exception:
                return None

    @staticmethod
    def get_field_secret(doc: Any, fieldname: str) -> str:
        """Read decrypted password field from a DocType instance without leaking dummy masks."""
        if doc is None:
            return ""
        raw = getattr(doc, fieldname, None)
        if frappe and hasattr(doc, "get_password"):
            try:
                decrypted = doc.get_password(fieldname, raise_exception=False)
                if isinstance(decrypted, str) and decrypted.strip():
                    return decrypted.strip()
            except Exception:
                pass
        if isinstance(raw, str) and raw.strip() and set(raw.strip()) != {"*"}:
            return raw.strip()
        return ""

    @classmethod
    def get_secret(cls, fieldname: str, conf_key: str, env_key: Optional[str] = None) -> str:
        doc = cls.get_settings_doc()
        secret = cls.get_field_secret(doc, fieldname)
        if not secret and frappe and hasattr(frappe, "db") and cls._has_settings_doctype():
            try:
                from frappe.utils.password import get_decrypted_password

                db_secret = get_decrypted_password(
                    DOCTYPE_NAME, DOCTYPE_NAME, fieldname, raise_exception=False
                )
                if db_secret:
                    secret = str(db_secret).strip()
            except Exception:
                pass
        if secret:
            return secret

        conf_val = str(_conf_get(conf_key, "") or "").strip()
        if conf_val:
            return conf_val
        if env_key:
            return str(os.environ.get(env_key, "") or "").strip()
        return ""

    @classmethod
    def get_woocommerce_webhook_secret(cls) -> str:
        return cls.get_secret("woocommerce_webhook_secret", "woocommerce_webhook_secret")

    @classmethod
    def get_vietqr_webhook_secret(cls) -> str:
        return cls.get_secret("vietqr_webhook_secret", "vietqr_webhook_secret", "PETCARE_WEBHOOK_SECRET")

    @classmethod
    def is_woocommerce_sync_enabled(cls) -> bool:
        doc = cls.get_settings_doc()
        if doc is not None and getattr(doc, "enable_woocommerce_sync", None) is not None:
            return _is_truthy(getattr(doc, "enable_woocommerce_sync"), default=True)
        return _is_truthy(_conf_get("enable_woocommerce_sync", 1), default=True)

    @classmethod
    def get_woocommerce_sales_owner(cls) -> str:
        doc = cls.get_settings_doc()
        owner = (getattr(doc, "woocommerce_sales_owner", None) or "").strip() if doc else ""
        return owner or str(_conf_get("woocommerce_sales_owner", "Administrator") or "Administrator")

    @classmethod
    def get_n8n_won_webhook_url(cls) -> str:
        doc = cls.get_settings_doc()
        if doc is not None:
            if not _is_truthy(getattr(doc, "enable_n8n_won_webhook", 1), default=True):
                return ""
            url = (getattr(doc, "n8n_won_webhook_url", None) or "").strip()
            if url:
                return url
        return str(_conf_get("n8n_won_webhook_url", "") or "").strip()

    @classmethod
    def get_n8n_lead_webhook_url(cls) -> str:
        doc = cls.get_settings_doc()
        if doc is not None:
            if not _is_truthy(getattr(doc, "enable_n8n_lead_webhook", 1), default=True):
                return ""
            url = (getattr(doc, "n8n_lead_webhook_url", None) or "").strip()
            if url:
                return url
        return str(_conf_get("n8n_lead_webhook_url", "") or "").strip()

    @classmethod
    def get_telegram_chat_id(cls) -> str:
        doc = cls.get_settings_doc()
        val = (getattr(doc, "telegram_chat_id", None) or "").strip() if doc else ""
        if val:
            return val
        return str(_conf_get("telegram_chat_id", "") or os.environ.get("PETCARE_TELEGRAM_CHAT_ID", "") or "").strip()

    @classmethod
    def get_telegram_bot_token(cls) -> str:
        return cls.get_secret("telegram_bot_token", "telegram_bot_token", "PETCARE_TELEGRAM_BOT_TOKEN")

    @classmethod
    def is_direct_telegram_fallback_enabled(cls) -> bool:
        doc = cls.get_settings_doc()
        if doc is not None and getattr(doc, "enable_direct_telegram_fallback", None) is not None:
            return _is_truthy(getattr(doc, "enable_direct_telegram_fallback"), default=False)
        return _is_truthy(_conf_get("enable_direct_telegram_fallback", 0), default=False)

    @classmethod
    def send_telegram_direct(cls, text: str, chat_id: Optional[str] = None) -> Dict[str, Any]:
        """Gửi tin nhắn Telegram trực tiếp qua Bot API (dùng để test hoặc dự phòng khi n8n chưa bật)."""
        token = cls.get_telegram_bot_token()
        target_chat = (chat_id or "").strip() or cls.get_telegram_chat_id()
        if not token:
            return {"success": False, "status_code": 0, "message": "Chưa nhập Telegram Bot Token trong Cài đặt Tích hợp."}
        if not target_chat:
            return {"success": False, "status_code": 0, "message": "Chưa nhập Telegram Chat ID trong Cài đặt Tích hợp."}

        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {"chat_id": target_chat, "text": text}
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                body = resp.read().decode("utf-8", errors="replace")[:300]
                msg = f"Đã gửi Telegram trực tiếp thành công (HTTP {resp.status}) tới Chat ID {target_chat}."
                cls._record_test_status(msg)
                return {"success": 200 <= resp.status < 300, "status_code": resp.status, "message": msg, "response_body": body}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:300] if hasattr(exc, "read") else ""
            msg = f"Telegram API báo lỗi HTTP {exc.code}: {body or exc.reason}. Kiểm tra lại Bot Token, Chat ID hoặc đã thêm Bot vào nhóm chưa."
            cls._record_test_status(msg)
            return {"success": False, "status_code": exc.code, "message": msg}
        except Exception as exc:
            msg = f"Không kết nối được tới Telegram API: {exc}"
            cls._record_test_status(msg)
            return {"success": False, "status_code": 0, "message": msg}

    @classmethod
    def test_telegram_direct(cls, chat_id: Optional[str] = None) -> Dict[str, Any]:
        sample_text = (
            "🐾 [TEST TỪ PETCARE CRM]\n"
            "Kết nối Bot Telegram hoạt động bình thường!\n"
            "Bạn có thể yên tâm sử dụng Chat ID này cho n8n hoặc gửi dự phòng."
        )
        return cls.send_telegram_direct(sample_text, chat_id=chat_id)

    @classmethod
    def get_automation_rule_params(cls) -> Dict[str, Any]:
        """Tham số tất cả 7 Automation Rules A7/B9 có thể chỉnh ngay trên UI."""
        doc = cls.get_settings_doc()
        params: Dict[str, Any] = {
            "enable_rule_a7_1_lead": True,
            "lead_followup_days": 1,
            "enable_rule_a7_2_proposal": True,
            "proposal_followup_days": 3,
            "enable_rule_a7_3_won": True,
            "enable_rule_a7_4_lost": True,
            "lost_reengage_days": 30,
            "enable_rule_a7_5_vip": True,
            "vip_amount_threshold": 5_000_000.0,
            "enable_rule_a7_6_reply": True,
            "enable_rule_a7_7_stale": True,
            "stale_opportunity_days": 14,
            "online_lead_sources": "Website,Website WordPress,Facebook,Zalo",
            "lost_reengage_reason": "Price Too High",
        }
        if doc is None:
            return params

        for flag in (
            "enable_rule_a7_1_lead",
            "enable_rule_a7_2_proposal",
            "enable_rule_a7_3_won",
            "enable_rule_a7_4_lost",
            "enable_rule_a7_5_vip",
            "enable_rule_a7_6_reply",
            "enable_rule_a7_7_stale",
        ):
            val = getattr(doc, flag, None)
            if val is not None:
                params[flag] = _is_truthy(val, default=True)

        for int_field in ("lead_followup_days", "proposal_followup_days", "lost_reengage_days", "stale_opportunity_days"):
            try:
                raw_int = getattr(doc, int_field, None)
                if raw_int not in (None, "") and int(raw_int) >= 1:
                    params[int_field] = int(raw_int)
            except (TypeError, ValueError):
                pass

        try:
            raw_vip = getattr(doc, "vip_amount_threshold", None)
            if raw_vip not in (None, "") and float(raw_vip) > 0:
                params["vip_amount_threshold"] = float(raw_vip)
        except (TypeError, ValueError):
            pass

        for str_field in ("online_lead_sources", "lost_reengage_reason"):
            raw_str = getattr(doc, str_field, None)
            if isinstance(raw_str, str) and raw_str.strip():
                params[str_field] = raw_str.strip()

        return params

    @classmethod
    def get_business_rule_params(cls) -> Dict[str, Any]:
        """Tham số quy tắc Care Intelligence, SLA, No-Show, Scoring & RFM cấu hình trên UI."""
        params: Dict[str, Any] = dict(BUSINESS_RULE_DEFAULTS)
        doc = cls.get_settings_doc()
        if doc is None:
            return params

        int_fields = (
            "care_due_soon_days",
            "care_dedup_window_days",
            "grooming_due_soon_days",
            "spa_due_soon_days",
            "nail_due_soon_days",
            "vaccination_due_soon_days",
            "lead_uncontacted_warning_hours",
            "membership_expiration_warning_days",
            "case_sla_warning_hours",
            "no_show_grace_hours",
            "lead_hot_score_threshold",
            "lead_warm_score_threshold",
            "rfm_at_risk_days",
        )
        float_fields = (
            "care_at_risk_ratio",
            "grooming_at_risk_ratio",
            "spa_at_risk_ratio",
            "nail_at_risk_ratio",
            "vaccination_at_risk_ratio",
            "rfm_champion_min_monetary",
        )
        for key in int_fields:
            try:
                raw = getattr(doc, key, None)
                if raw not in (None, "") and int(raw) >= 1:
                    params[key] = int(raw)
            except (TypeError, ValueError):
                pass
        for key in float_fields:
            try:
                raw = getattr(doc, key, None)
                if raw not in (None, "") and float(raw) > 0:
                    params[key] = float(raw)
            except (TypeError, ValueError):
                pass
        return params

    @classmethod
    def save_automation_rule_params(cls, updates: Dict[str, Any]) -> Dict[str, Any]:
        """Cập nhật trực tiếp trạng thái bật/tắt và ngưỡng tất cả Rule (A7, Care, SLA, RFM) từ UI."""
        allowed_flags = {
            "enable_rule_a7_1_lead",
            "enable_rule_a7_2_proposal",
            "enable_rule_a7_3_won",
            "enable_rule_a7_4_lost",
            "enable_rule_a7_5_vip",
            "enable_rule_a7_6_reply",
            "enable_rule_a7_7_stale",
        }
        allowed_ints = {
            "lead_followup_days",
            "proposal_followup_days",
            "lost_reengage_days",
            "stale_opportunity_days",
            "care_due_soon_days",
            "care_dedup_window_days",
            "grooming_due_soon_days",
            "spa_due_soon_days",
            "nail_due_soon_days",
            "vaccination_due_soon_days",
            "lead_uncontacted_warning_hours",
            "membership_expiration_warning_days",
            "case_sla_warning_hours",
            "no_show_grace_hours",
            "lead_hot_score_threshold",
            "lead_warm_score_threshold",
            "rfm_at_risk_days",
        }
        allowed_floats = {
            "vip_amount_threshold",
            "care_at_risk_ratio",
            "grooming_at_risk_ratio",
            "spa_at_risk_ratio",
            "nail_at_risk_ratio",
            "vaccination_at_risk_ratio",
            "rfm_champion_min_monetary",
        }
        if cls._has_settings_doctype():
            doc = frappe.get_doc(DOCTYPE_NAME)
            for key, val in (updates or {}).items():
                if key in allowed_flags:
                    setattr(doc, key, 1 if _is_truthy(val, default=True) else 0)
                elif key in allowed_ints:
                    iv = int(val)
                    if iv < 1 or iv > 365:
                        raise ValueError(f"Giá trị '{key}' phải nằm trong khoảng 1..365.")
                    setattr(doc, key, iv)
                elif key in allowed_floats:
                    fv = float(val)
                    if fv <= 0:
                        raise ValueError(f"Giá trị '{key}' phải lớn hơn 0.")
                    setattr(doc, key, fv)
                elif key in ("online_lead_sources", "lost_reengage_reason"):
                    sv = str(val or "").strip()
                    if key == "lost_reengage_reason" and sv not in ("Price Too High", "All Closed Lost"):
                        raise ValueError("Lý do Closed Lost chỉ chấp nhận 'Price Too High' hoặc 'All Closed Lost'.")
                    setattr(doc, key, sv)
            doc.save(ignore_permissions=True)
            frappe.db.commit()
            cls.clear_cache()
        merged = cls.get_automation_rule_params()
        merged.update(cls.get_business_rule_params())
        return merged

    @classmethod
    def get_woocommerce_stage_mapping(cls) -> Dict[str, str]:
        """Ánh xạ trạng thái đơn hàng WooCommerce -> Stage cơ hội bán hàng (đọc từ UI)."""
        mapping = {
            "processing": "Closed Won",
            "completed": "Closed Won",
            "on-hold": "Negotiation",
            "pending": "Proposal",
            "cancelled": "Closed Lost",
        }
        doc = cls.get_settings_doc()
        if doc is None:
            return mapping
        field_map = {
            "processing": "wc_map_processing_stage",
            "completed": "wc_map_completed_stage",
            "on-hold": "wc_map_on_hold_stage",
            "pending": "wc_map_pending_stage",
            "cancelled": "wc_map_cancelled_stage",
        }
        for wc_status, fname in field_map.items():
            val = getattr(doc, fname, None)
            if isinstance(val, str) and val.strip():
                mapping[wc_status] = val.strip()
        return mapping

    @classmethod
    def save_woocommerce_stage_mapping(cls, mapping_updates: Dict[str, str]) -> Dict[str, str]:
        allowed_stages = {"Prospecting", "Qualification", "Proposal", "Negotiation", "Closed Won", "Closed Lost"}
        field_map = {
            "processing": "wc_map_processing_stage",
            "completed": "wc_map_completed_stage",
            "on-hold": "wc_map_on_hold_stage",
            "pending": "wc_map_pending_stage",
            "cancelled": "wc_map_cancelled_stage",
        }
        if cls._has_settings_doctype():
            doc = frappe.get_doc(DOCTYPE_NAME)
            for wc_status, fname in field_map.items():
                if wc_status in (mapping_updates or {}):
                    stage = str(mapping_updates[wc_status] or "").strip()
                    if stage not in allowed_stages:
                        raise ValueError(f"Stage '{stage}' không hợp lệ.")
                    setattr(doc, fname, stage)
            doc.save(ignore_permissions=True)
            frappe.db.commit()
            cls.clear_cache()
        return cls.get_woocommerce_stage_mapping()

    @classmethod
    def get_output_templates(cls) -> Dict[str, str]:
        """Mẫu Output (ToDo & Telegram) có thể sửa trực tiếp trên UI."""
        defaults = {
            "tpl_a7_1_lead_todo": "[Rule A7-1] Gọi tư vấn Lead '{lead_name}' (nguồn: {lead_source}) trong {hours}h.",
            "tpl_a7_3_won_todo": "[Rule A7-3] Bàn giao CSKH sau chốt đơn cho '{title}'.",
            "tpl_telegram_won": "🎉 CHÚC MỪNG CHỐT ĐƠN THÀNH CÔNG!\n• Mã cơ hội: {opportunity}\n• Khách hàng: {customer_name}\n• Doanh thu: {amount} VNĐ\n• Phụ trách: {sales_person}",
            "tpl_telegram_lead": "🆕 LEAD MỚI TỪ WEBSITE WORDPRESS!\n• Mã Lead: {lead_id}\n• Khách hàng: {lead_name}\n• SĐT: {phone}\n• Nguồn: {lead_source}\n• Sales Team: {sales_team}\n• Nhu cầu: {pet_info}",
        }
        doc = cls.get_settings_doc()
        if doc is None:
            return defaults
        for key in list(defaults.keys()):
            val = getattr(doc, key, None)
            if isinstance(val, str) and val.strip():
                defaults[key] = val.strip()
        return defaults

    @classmethod
    def save_output_templates(cls, updates: Dict[str, str]) -> Dict[str, str]:
        if cls._has_settings_doctype():
            doc = frappe.get_doc(DOCTYPE_NAME)
            for key in ("tpl_a7_1_lead_todo", "tpl_a7_3_won_todo", "tpl_telegram_won", "tpl_telegram_lead"):
                if key in (updates or {}):
                    val = str(updates[key] or "").strip()
                    if val:
                        setattr(doc, key, val)
            doc.save(ignore_permissions=True)
            frappe.db.commit()
            cls.clear_cache()
        return cls.get_output_templates()

    @classmethod
    def get_custom_business_rules(cls) -> list:
        """Đọc danh sách Quy tắc Nghiệp vụ Tùy biến (Input -> Điều kiện -> Output) từ UI."""
        doc = cls.get_settings_doc()
        raw = getattr(doc, "custom_business_rules_json", None) if doc else None
        if not raw or not isinstance(raw, str):
            return []
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, list) else []
        except Exception:
            return []

    @classmethod
    def save_custom_business_rules(cls, rules: list) -> list:
        cleaned = []
        for idx, item in enumerate(rules or [], start=1):
            if not isinstance(item, dict):
                continue
            cleaned.append({
                "id": str(item.get("id") or f"CR-{idx}"),
                "name": str(item.get("name") or f"Custom Rule {idx}").strip(),
                "enabled": bool(item.get("enabled", True)),
                "input_doctype": str(item.get("input_doctype") or "PetCare Lead").strip(),
                "cond_field": str(item.get("cond_field") or "lead_source").strip(),
                "cond_op": str(item.get("cond_op") or "==").strip(),
                "cond_value": str(item.get("cond_value") or "").strip(),
                "output_action": str(item.get("output_action") or "tag_and_todo").strip(),
                "output_tag": str(item.get("output_tag") or "").strip(),
                "output_message": str(item.get("output_message") or "").strip(),
            })
        if cls._has_settings_doctype():
            doc = frappe.get_doc(DOCTYPE_NAME)
            doc.custom_business_rules_json = json.dumps(cleaned, ensure_ascii=False, indent=2)
            doc.save(ignore_permissions=True)
            frappe.db.commit()
            cls.clear_cache()
        return cleaned

    @classmethod
    def generate_secret(cls, fieldname: str) -> str:
        if fieldname not in ALLOWED_SECRET_FIELDS:
            raise ValueError(f"Unsupported secret field: {fieldname}")
        new_secret = secrets.token_urlsafe(32)
        if cls._has_settings_doctype():
            doc = frappe.get_doc(DOCTYPE_NAME)
            setattr(doc, fieldname, new_secret)
            doc.save(ignore_permissions=True)
            frappe.db.commit()
            cls.clear_cache()
        return new_secret

    @classmethod
    def test_n8n_webhook(
        cls,
        event_type: str = "won",
        override_url: Optional[str] = None,
    ) -> Dict[str, Any]:
        ev = (event_type or "won").strip().lower()
        if override_url and str(override_url).strip():
            target_url = str(override_url).strip()
        elif ev == "lead":
            target_url = cls.get_n8n_lead_webhook_url()
        else:
            target_url = cls.get_n8n_won_webhook_url()

        if not target_url:
            msg = f"Chưa cấu hình URL Webhook n8n cho sự kiện '{ev}'."
            cls._record_test_status(msg)
            return {"success": False, "status_code": 0, "message": msg, "url": ""}

        chat_id = cls.get_telegram_chat_id()
        tpls = cls.get_output_templates()

        class _SafeDict(dict):
            def __missing__(self, key):
                return ""

        if ev == "lead":
            payload = {
                "event": "lead_created_test",
                "is_test": True,
                "lead_id": "LEAD-TEST-UI",
                "lead_name": "Khách Test Kết Nối UI",
                "phone": "0901234567",
                "email": "test.ui@example.com",
                "lead_source": "Website WordPress",
                "sales_team": "Team Tư Vấn Online",
                "initial_pet_info": "Kiểm tra kết nối từ PetCare Integration Settings",
                "telegram_chat_id": chat_id,
            }
            payload["telegram_message"] = str(tpls.get("tpl_telegram_lead", "")).format_map(_SafeDict({
                "lead_id": payload["lead_id"],
                "lead_name": payload["lead_name"],
                "phone": payload["phone"],
                "lead_source": payload["lead_source"],
                "sales_team": payload["sales_team"],
                "pet_info": payload["initial_pet_info"],
            })).strip()
        else:
            payload = {
                "event": "opportunity_won_test",
                "is_test": True,
                "opportunity": "OPP-TEST-UI",
                "opportunity_title": "Kiểm tra kết nối Webhook n8n từ UI",
                "customer": "CUST-TEST",
                "customer_name": "Khách Test Kết Nối UI",
                "expected_amount": 950000,
                "sales_person": getattr(getattr(frappe, "session", None), "user", "Administrator") if frappe else "Administrator",
                "sales_team": "Team Tư Vấn Online",
                "telegram_chat_id": chat_id,
            }
            payload["telegram_message"] = str(tpls.get("tpl_telegram_won", "")).format_map(_SafeDict({
                "opportunity": payload["opportunity"],
                "customer_name": payload["customer_name"],
                "amount": f"{payload['expected_amount']:,.0f}",
                "sales_person": payload["sales_person"],
            })).strip()

        try:
            req = urllib.request.Request(
                target_url,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                body = resp.read().decode("utf-8", errors="replace")[:300]
                msg = f"Webhook '{ev}' phản hồi HTTP {resp.status}: {body or 'OK'}"
                cls._record_test_status(msg)
                return {
                    "success": 200 <= resp.status < 300,
                    "status_code": resp.status,
                    "message": msg,
                    "response_body": body,
                }
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:300] if hasattr(exc, "read") else ""
            msg = f"Webhook '{ev}' trả về HTTP {exc.code}: {body or exc.reason}"
            cls._record_test_status(msg)
            return {"success": False, "status_code": exc.code, "message": msg}
        except Exception as exc:
            msg = f"Không kết nối được tới '{target_url}': {exc}"
            cls._record_test_status(msg)
            return {"success": False, "status_code": 0, "message": msg}

    @classmethod
    def _record_test_status(cls, status_text: str) -> None:
        if not cls._has_settings_doctype() or not frappe or not hasattr(frappe, "db"):
            return
        try:
            frappe.db.set_single_value(
                DOCTYPE_NAME,
                {
                    "last_tested_at": now_datetime() if now_datetime else None,
                    "last_test_status": status_text[:500],
                },
            )
            frappe.db.commit()
        except Exception:
            pass
