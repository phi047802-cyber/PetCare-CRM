# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt
"""
Event-driven & Time-based CRM Automation Rules (tương đương Odoo Automation Rules A7 / B9).

Danh sách 7 Rule:
1. Rule A7-1 (On create Lead): Tự phân Sales Team theo nguồn + tạo ToDo "Gọi tư vấn Lead trong 24h".
2. Rule A7-2 (Stage -> Proposal): Tạo ToDo nhắc follow-up báo giá sau 3 ngày.
3. Rule A7-3 (Stage -> Closed Won): Đóng ToDo mở, tạo ToDo CSKH sau bán, gửi email cảm ơn & bắn Webhook n8n/Telegram.
4. Rule A7-4 (Stage -> Closed Lost vì Price Too High): Gắn tag "Re-engage 30d" + tạo ToDo nuôi dưỡng lại sau 30 ngày.
5. Rule A7-5 (High-value Opportunity >= 5,000,000 VND): Gắn tag "VIP" + thông báo Trưởng nhóm Sales Team.
6. Rule A7-6 (On incoming Communication): Đánh dấu tag "Khách đã phản hồi" + cập nhật Lead sang Contacted nếu đang New.
7. Rule A7-7 (Scheduled Stale & Overdue Closing): Gắn tag "Nguội" cho cơ hội mở > 14 ngày không cập nhật & nhắc cơ hội quá Expected Closing.
"""

import json
import urllib.request
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

import frappe

HIGH_VALUE_OPPORTUNITY_THRESHOLD = 5_000_000.0
STALE_OPPORTUNITY_DAYS = 14


def _safe_add_tag(doctype: str, name: str, tag: str) -> bool:
    if not frappe or not hasattr(frappe, "db") or not name or not tag:
        return False
    try:
        from frappe.desk.doctype.tag.tag import add_tag
        add_tag(tag=tag, dt=doctype, dn=name)
        return True
    except Exception:
        pass
    try:
        doc = frappe.get_doc(doctype, name)
        if hasattr(doc, "add_tag"):
            doc.add_tag(tag)
            return True
    except Exception:
        pass
    return False


def _ensure_rule_todo(
    reference_type: str,
    reference_name: str,
    owner: str,
    due_date: date,
    description: str,
    priority: str = "Medium",
    dedup_prefix: Optional[str] = None,
) -> bool:
    if not frappe or not hasattr(frappe, "db") or not reference_name:
        return False
    try:
        key = dedup_prefix or description[:40]
        existing = frappe.db.exists(
            "ToDo",
            {
                "reference_type": reference_type,
                "reference_name": reference_name,
                "status": "Open",
                "description": ["like", f"%{key}%"],
            },
        )
        if existing:
            return False

        target_owner = owner or "Administrator"
        if target_owner != "Administrator" and not frappe.db.get_value("User", target_owner, "enabled"):
            target_owner = "Administrator"

        todo = frappe.get_doc({
            "doctype": "ToDo",
            "allocated_to": target_owner,
            "reference_type": reference_type,
            "reference_name": reference_name,
            "description": description,
            "date": str(due_date),
            "priority": priority,
            "status": "Open",
        })
        todo.insert(ignore_permissions=True)
        return True
    except Exception:
        return False


def _resolve_team_by_source(lead_source: Optional[str]) -> Optional[str]:
    """Phân bổ Sales Team mặc định khi Lead chưa có team dựa trên từ khóa nguồn cấu hình trên UI."""
    if not frappe or not hasattr(frappe, "db"):
        return None
    try:
        from petcare_crm.utils.integration_settings import IntegrationConfigService

        teams = frappe.get_all(
            "PetCare Sales Team",
            filters={"is_active": 1},
            fields=["name", "team_name"],
            order_by="creation asc",
            limit_page_length=0,
        )
        if not teams:
            return None
        params = IntegrationConfigService.get_automation_rule_params()
        raw_sources = str(params.get("online_lead_sources") or "website,facebook,zalo")
        online_keywords = [k.strip().lower() for k in raw_sources.split(",") if k.strip()] or ["website", "facebook", "zalo"]
        src = (lead_source or "").lower()
        if any(k in src for k in online_keywords) and len(teams) >= 2:
            return teams[1]["name"]
        return teams[0]["name"]
    except Exception:
        return None


def _render_output_template(template_str: str, context: Dict[str, Any], fallback: str) -> str:
    class _SafeDict(dict):
        def __missing__(self, key):
            return ""

    try:
        rendered = str(template_str or "").format_map(_SafeDict(context)).strip()
        return rendered or fallback
    except Exception:
        return fallback


def _dispatch_won_webhook(doc: Any) -> Dict[str, Any]:
    """Gửi Webhook chúc mừng cơ hội Won sang n8n nếu đã cấu hình URL qua UI hoặc site_config."""
    from petcare_crm.utils.integration_settings import IntegrationConfigService

    payload = {
        "event": "opportunity_won",
        "opportunity": getattr(doc, "name", ""),
        "opportunity_title": getattr(doc, "opportunity_title", ""),
        "customer": getattr(doc, "customer", ""),
        "customer_name": getattr(doc, "customer", ""),
        "expected_amount": float(getattr(doc, "expected_amount", 0) or 0),
        "sales_person": getattr(doc, "sales_person", "") or "Administrator",
        "sales_team": getattr(doc, "sales_team", "") or "",
        "telegram_chat_id": IntegrationConfigService.get_telegram_chat_id(),
        "timestamp": datetime.now().isoformat(),
    }
    if frappe and hasattr(frappe, "db") and payload["customer"]:
        try:
            c = frappe.db.get_value("Contact", payload["customer"], ["first_name", "last_name"], as_dict=True)
            if c:
                full = " ".join(filter(None, [c.get("first_name"), c.get("last_name")]))
                if full:
                    payload["customer_name"] = full
        except Exception:
            pass

    tpls = IntegrationConfigService.get_output_templates()
    fallback_won_msg = (
        f"🎉 CHÚC MỪNG CHỐT ĐƠN THÀNH CÔNG!\n"
        f"• Mã cơ hội: {payload['opportunity']}\n"
        f"• Khách hàng: {payload['customer_name']}\n"
        f"• Doanh thu: {payload['expected_amount']:,.0f} VNĐ\n"
        f"• Phụ trách: {payload['sales_person']}"
    )
    tg_text = _render_output_template(
        tpls.get("tpl_telegram_won", ""),
        {
            "opportunity": payload["opportunity"],
            "customer_name": payload["customer_name"],
            "amount": f"{payload['expected_amount']:,.0f}",
            "sales_person": payload["sales_person"],
        },
        fallback_won_msg,
    )
    payload["telegram_message"] = tg_text

    webhook_url = IntegrationConfigService.get_n8n_won_webhook_url()
    if webhook_url:
        try:
            req = urllib.request.Request(
                webhook_url,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                return {"dispatched": True, "status_code": resp.status, "payload": payload}
        except Exception as exc:
            if frappe and hasattr(frappe, "log_error"):
                frappe.log_error(f"n8n Won Webhook error: {exc}", "PetCare Automation Webhook")
            if not IntegrationConfigService.is_direct_telegram_fallback_enabled():
                return {"dispatched": False, "error": str(exc), "payload": payload}

    if IntegrationConfigService.is_direct_telegram_fallback_enabled():
        tg_res = IntegrationConfigService.send_telegram_direct(tg_text)
        return {"dispatched": bool(tg_res.get("success")), "via": "telegram_direct", "telegram": tg_res, "payload": payload}

    return {"dispatched": False, "reason": "no_webhook_url", "payload": payload}


def _dispatch_lead_webhook(doc: Any) -> Dict[str, Any]:
    """Gửi Webhook thông báo Lead mới (WordPress/Web) sang n8n nếu đã cấu hình URL."""
    from petcare_crm.utils.integration_settings import IntegrationConfigService

    payload = {
        "event": "lead_created",
        "lead_id": getattr(doc, "name", ""),
        "lead_name": getattr(doc, "lead_name", ""),
        "phone": getattr(doc, "phone", "") or "",
        "email": getattr(doc, "email", "") or "",
        "lead_source": getattr(doc, "lead_source", "") or "",
        "sales_team": getattr(doc, "sales_team", "") or "",
        "priority": getattr(doc, "priority", "") or "Medium",
        "initial_pet_info": getattr(doc, "initial_pet_info", "") or "",
        "telegram_chat_id": IntegrationConfigService.get_telegram_chat_id(),
        "timestamp": datetime.now().isoformat(),
    }
    tpls = IntegrationConfigService.get_output_templates()
    fallback_lead_msg = (
        f"🆕 LEAD MỚI TỪ WEBSITE WORDPRESS!\n"
        f"• Mã Lead: {payload['lead_id']}\n"
        f"• Khách hàng: {payload['lead_name']}\n"
        f"• SĐT: {payload['phone']}\n"
        f"• Nguồn: {payload['lead_source']}\n"
        f"• Sales Team: {payload['sales_team']}\n"
        f"• Nhu cầu: {payload['initial_pet_info']}"
    )
    tg_text = _render_output_template(
        tpls.get("tpl_telegram_lead", ""),
        {
            "lead_id": payload["lead_id"],
            "lead_name": payload["lead_name"],
            "phone": payload["phone"],
            "lead_source": payload["lead_source"],
            "sales_team": payload["sales_team"],
            "pet_info": payload["initial_pet_info"],
        },
        fallback_lead_msg,
    )
    payload["telegram_message"] = tg_text

    webhook_url = IntegrationConfigService.get_n8n_lead_webhook_url()
    if webhook_url:
        try:
            req = urllib.request.Request(
                webhook_url,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                return {"dispatched": True, "status_code": resp.status, "payload": payload}
        except Exception as exc:
            if frappe and hasattr(frappe, "log_error"):
                frappe.log_error(f"n8n Lead Webhook error: {exc}", "PetCare Automation Webhook")
            if not IntegrationConfigService.is_direct_telegram_fallback_enabled():
                return {"dispatched": False, "error": str(exc), "payload": payload}

    if IntegrationConfigService.is_direct_telegram_fallback_enabled():
        tg_res = IntegrationConfigService.send_telegram_direct(tg_text)
        return {"dispatched": bool(tg_res.get("success")), "via": "telegram_direct", "telegram": tg_res, "payload": payload}

    return {"dispatched": False, "reason": "no_webhook_url", "payload": payload}


def _matching_ui_assignment_rule(doctype: str, doc: Any) -> Optional[str]:
    """
    Tên Assignment Rule (cấu hình trên giao diện, không code) đang bật và khớp điều kiện với doc.

    Frappe chỉ áp Assignment Rule khi bản ghi CHƯA được giao việc. Rule A7-1 chạy ở after_insert,
    TRƯỚC Assignment Rule (on_update), nên nếu A7-1 tạo ToDo trước thì Assignment Rule bị bỏ qua.
    Khi có Assignment Rule khớp, A7-1 nhường cho rule đó: rule cấu hình trên giao diện được ưu tiên.
    Điều kiện được đánh giá như Frappe làm: biểu thức Python với các trường của bản ghi là biến
    (vd. "24520198" in (lead_name or "")).
    """
    if not frappe or not hasattr(frappe, "get_all"):
        return None
    try:
        rules = frappe.get_all(
            "Assignment Rule",
            filters={"document_type": doctype, "disabled": 0},
            fields=["name", "assign_condition"],
        )
        if not isinstance(rules, list):
            return None
        values = doc.as_dict() if hasattr(doc, "as_dict") else dict(vars(doc))
        for rule in rules:
            condition = (rule.get("assign_condition") or "").strip()
            if not condition:
                continue
            try:
                if frappe.safe_eval(condition, None, values):
                    return rule.get("name")
            except Exception:
                continue
    except Exception:
        return None
    return None


def on_lead_after_insert(doc: Any, method: Optional[str] = None) -> Dict[str, Any]:
    """Rule A7-1: Lead mới tạo -> tự phân Sales Team (nếu trống) + giao ToDo gọi trong hạn cấu hình."""
    if getattr(frappe.flags, "in_import", False) or getattr(frappe.flags, "in_migrate", False):
        return {"skipped": True}

    from petcare_crm.utils.integration_settings import IntegrationConfigService

    auto_params = IntegrationConfigService.get_automation_rule_params()
    actions: List[str] = []

    if auto_params.get("enable_rule_a7_1_lead", True):
        if not getattr(doc, "sales_team", None):
            assigned_team = _resolve_team_by_source(getattr(doc, "lead_source", None))
            if assigned_team and frappe and hasattr(frappe, "db"):
                frappe.db.set_value("PetCare Lead", doc.name, "sales_team", assigned_team, update_modified=False)
                doc.sales_team = assigned_team
                actions.append(f"assigned_team:{assigned_team}")

        ui_rule = _matching_ui_assignment_rule("PetCare Lead", doc)
        if ui_rule:
            actions.append(f"deferred_to_assignment_rule:{ui_rule}")
        else:
            lead_days = int(auto_params.get("lead_followup_days", 1) or 1)
            due = date.today() + timedelta(days=lead_days)
            owner = getattr(doc, "lead_owner", None) or "Administrator"
            lead_label = getattr(doc, "lead_name", None) or getattr(doc, "name", "")
            tpls = IntegrationConfigService.get_output_templates()
            todo_desc = _render_output_template(
                tpls.get("tpl_a7_1_lead_todo", ""),
                {
                    "lead_name": lead_label,
                    "lead_source": getattr(doc, "lead_source", "N/A"),
                    "hours": lead_days * 24,
                },
                f"[Rule A7-1] Gọi tư vấn Lead '{lead_label}' (nguồn: {getattr(doc, 'lead_source', 'N/A')}) trong {lead_days * 24}h.",
            )
            if _ensure_rule_todo(
                "PetCare Lead",
                doc.name,
                owner,
                due,
                todo_desc,
                priority="High" if getattr(doc, "priority", "") == "High" else "Medium",
            ):
                actions.append("created_24h_todo")
    else:
        actions.append("rule_a7_1_disabled")

    lead_wh = _dispatch_lead_webhook(doc)
    actions.append("lead_webhook_sent" if lead_wh.get("dispatched") else "lead_webhook_prepared")
    actions.extend(evaluate_custom_business_rules("PetCare Lead", doc))
    return {"rule": "A7-1", "actions": actions}


def on_opportunity_change(doc: Any, method: Optional[str] = None) -> Dict[str, Any]:
    """
    Xử lý các Automation Rule trên PetCare Opportunity khi tạo/cập nhật:
    - Rule A7-2: Stage -> Proposal => ToDo follow-up sau 3 ngày.
    - Rule A7-3: Stage -> Closed Won => Đóng ToDo mở, tạo ToDo CSKH, ghi nhận cảm ơn & bắn Webhook n8n.
    - Rule A7-4: Stage -> Closed Lost (Price Too High) => Tag "Re-engage 30d" + ToDo nuôi dưỡng sau 30 ngày.
    - Rule A7-5: Expected Amount >= 5,000,000 VND => Tag "VIP" + ToDo báo Trưởng nhóm Sales Team.
    """
    if getattr(frappe.flags, "in_import", False) or getattr(frappe.flags, "in_migrate", False):
        return {"skipped": True}

    actions: List[str] = []
    prev_doc = doc.get_doc_before_save() if hasattr(doc, "get_doc_before_save") else None
    prev_stage = getattr(prev_doc, "stage", None) if prev_doc else None
    stage = getattr(doc, "stage", "")
    stage_changed = prev_doc is None or prev_stage != stage
    owner = getattr(doc, "sales_person", None) or "Administrator"
    title = getattr(doc, "opportunity_title", None) or getattr(doc, "name", "")

    from petcare_crm.utils.integration_settings import IntegrationConfigService

    auto_params = IntegrationConfigService.get_automation_rule_params()
    proposal_days = auto_params["proposal_followup_days"]
    lost_days = auto_params["lost_reengage_days"]
    vip_threshold = auto_params["vip_amount_threshold"]
    enable_vip_rule = auto_params["enable_rule_a7_5_vip"]

    # Rule A7-2: Stage is set to Proposal
    if auto_params.get("enable_rule_a7_2_proposal", True) and stage == "Proposal" and stage_changed:
        if _ensure_rule_todo(
            "PetCare Opportunity",
            doc.name,
            owner,
            date.today() + timedelta(days=proposal_days),
            f"[Rule A7-2] Theo dõi báo giá cơ hội '{title}' sau {proposal_days} ngày.",
            priority="Medium",
        ):
            actions.append("proposal_followup_todo")

    # Rule A7-3: Stage is set to Closed Won
    if auto_params.get("enable_rule_a7_3_won", True) and stage == "Closed Won" and stage_changed:
        if frappe and hasattr(frappe, "db"):
            open_todos = frappe.get_all(
                "ToDo",
                filters={"reference_type": "PetCare Opportunity", "reference_name": doc.name, "status": "Open"},
                pluck="name",
                limit_page_length=0,
            )
            for td in open_todos:
                frappe.db.set_value("ToDo", td, "status", "Closed")
            if open_todos:
                actions.append(f"closed_todos:{len(open_todos)}")

        from petcare_crm.utils.workflow_automation import _care_owner_for_customer
        cskh_owner = _care_owner_for_customer(getattr(doc, "customer", None))
        tpls = IntegrationConfigService.get_output_templates()
        won_todo_desc = _render_output_template(
            tpls.get("tpl_a7_3_won_todo", ""),
            {
                "title": title,
                "opportunity": getattr(doc, "name", ""),
                "customer_name": getattr(doc, "customer", ""),
            },
            f"[Rule A7-3] Bàn giao CSKH sau chốt đơn cho '{title}'.",
        )
        if _ensure_rule_todo(
            "PetCare Opportunity",
            doc.name,
            cskh_owner,
            date.today() + timedelta(days=1),
            won_todo_desc,
            priority="High",
        ):
            actions.append("won_cskh_todo")

        if frappe and hasattr(frappe, "db") and getattr(doc, "customer", None):
            raw_info = frappe.db.get_value(
                "Contact", doc.customer, ["email_id", "first_name", "last_name"], as_dict=True
            )
            c_info = raw_info if isinstance(raw_info, dict) else {}
            cust_email = c_info.get("email_id")
            if cust_email:
                cust_name = " ".join(filter(None, [c_info.get("first_name"), c_info.get("last_name")])) or doc.customer
                amt = float(getattr(doc, "expected_amount", 0) or 0)
                try:
                    from petcare_crm.utils.omnichannel_service import OmnichannelDispatcher, CHANNEL_EMAIL
                    OmnichannelDispatcher.dispatch(
                        channel=CHANNEL_EMAIL,
                        recipient=cust_email,
                        template_id="OPPORTUNITY_WON_THANKS",
                        template_data={
                            "customer_name": cust_name,
                            "opportunity": doc.name,
                            "opportunity_title": title,
                            "amount": f"{amt:,.0f}",
                            "subject": f"[PetCare CRM] Cảm ơn quý khách đã chốt gói {title}",
                        },
                    )
                    actions.append("won_thank_you_dispatched")
                except Exception:
                    pass

        wh_res = _dispatch_won_webhook(doc)
        actions.append("won_webhook_sent" if wh_res.get("dispatched") else "won_webhook_prepared")

    # Rule A7-4: Closed Lost re-engagement (configurable lost reason & days)
    prev_reason = getattr(prev_doc, "lost_reason", None) if prev_doc else None
    target_reason = str(auto_params.get("lost_reengage_reason") or "Price Too High").strip()
    cur_reason = getattr(doc, "lost_reason", "") or ""
    if target_reason == "All Closed Lost":
        lost_price_triggered = stage == "Closed Lost" and stage_changed
    else:
        lost_price_triggered = (
            stage == "Closed Lost"
            and cur_reason == target_reason
            and (stage_changed or prev_reason != target_reason)
        )
    if auto_params.get("enable_rule_a7_4_lost", True) and lost_price_triggered:
        if _safe_add_tag("PetCare Opportunity", doc.name, f"Re-engage {lost_days}d"):
            actions.append(f"tagged_reengage_{lost_days}d")
        if _ensure_rule_todo(
            "PetCare Opportunity",
            doc.name,
            owner,
            date.today() + timedelta(days=lost_days),
            f"[Rule A7-4] Nuôi dưỡng lại cơ hội '{title}' sau {lost_days} ngày (Lý do: {cur_reason or target_reason}).",
            priority="Low",
        ):
            actions.append("lost_price_reengage_todo")

    # Rule A7-5: High-value opportunity (>= threshold VND)
    amount = float(getattr(doc, "expected_amount", 0) or 0)
    if enable_vip_rule and amount >= vip_threshold and stage not in ("Closed Won", "Closed Lost"):
        if _safe_add_tag("PetCare Opportunity", doc.name, "VIP"):
            actions.append("tagged_vip")
        team = getattr(doc, "sales_team", None)
        leader = frappe.db.get_value("PetCare Sales Team", team, "team_leader") if (team and frappe and hasattr(frappe, "db")) else None
        if leader and leader != owner:
            if _ensure_rule_todo(
                "PetCare Opportunity",
                doc.name,
                leader,
                date.today() + timedelta(days=1),
                f"[Rule A7-5] Cơ hội VIP '{title}' giá trị {amount:,.0f} VND cần Trưởng nhóm hỗ trợ.",
                priority="High",
            ):
                actions.append(f"notified_leader:{leader}")

    actions.extend(evaluate_custom_business_rules("PetCare Opportunity", doc))
    return {"rule": "A7-2..5", "actions": actions}


def on_incoming_communication(doc: Any, method: Optional[str] = None) -> Dict[str, Any]:
    """Rule A7-6: Khách gửi email phản hồi vào Lead/Opportunity -> gắn tag 'Khách đã phản hồi'."""
    if getattr(frappe.flags, "in_import", False) or getattr(frappe.flags, "in_migrate", False):
        return {"skipped": True}
    from petcare_crm.utils.integration_settings import IntegrationConfigService

    if not IntegrationConfigService.get_automation_rule_params().get("enable_rule_a7_6_reply", True):
        return {"skipped": True, "reason": "rule_disabled"}
    if getattr(doc, "sent_or_received", "") != "Received":
        return {"skipped": True, "reason": "not_received"}

    ref_dt = getattr(doc, "reference_doctype", None)
    ref_dn = getattr(doc, "reference_name", None)
    if ref_dt not in ("PetCare Opportunity", "PetCare Lead") or not ref_dn:
        return {"skipped": True, "reason": "irrelevant_doctype"}

    actions: List[str] = []
    if _safe_add_tag(ref_dt, ref_dn, "Khách đã phản hồi"):
        actions.append("tagged_customer_replied")

    if ref_dt == "PetCare Lead" and frappe and hasattr(frappe, "db"):
        cur_status = frappe.db.get_value("PetCare Lead", ref_dn, "status")
        if cur_status == "New":
            frappe.db.set_value("PetCare Lead", ref_dn, "status", "Contacted")
            actions.append("lead_marked_contacted")

    return {"rule": "A7-6", "actions": actions}


def process_stale_and_overdue_opportunities(current_date: Optional[date] = None) -> Dict[str, Any]:
    """
    Rule A7-7 (Time-based):
    1. Cơ hội mở không cập nhật >= stale_opportunity_days ngày -> gắn tag 'Nguội' & tạo ToDo nhắc sales.
    2. Cơ hội mở quá ngày Expected Closing -> tạo ToDo nhắc dời hạn hoặc chốt.
    """
    from petcare_crm.utils.integration_settings import IntegrationConfigService

    if current_date is None:
        current_date = date.today()
    summary = {"stale_tagged": 0, "overdue_todos": 0, "tasks_created": 0, "errors": []}
    auto_params = IntegrationConfigService.get_automation_rule_params()
    if not auto_params.get("enable_rule_a7_7_stale", True):
        summary["skipped"] = True
        return summary
    if not frappe or not hasattr(frappe, "db"):
        return summary

    stale_days = int(auto_params.get("stale_opportunity_days", STALE_OPPORTUNITY_DAYS) or STALE_OPPORTUNITY_DAYS)

    try:
        open_opps = frappe.get_all(
            "PetCare Opportunity",
            filters={"stage": ["not in", ["Closed Won", "Closed Lost"]]},
            fields=["name", "opportunity_title", "sales_person", "modified", "expected_closing"],
            limit_page_length=0,
        )
    except Exception as exc:
        summary["errors"].append(str(exc))
        return summary

    stale_cutoff = current_date - timedelta(days=stale_days)
    for opp in open_opps:
        owner = opp.get("sales_person") or "Administrator"
        title = opp.get("opportunity_title") or opp["name"]

        mod_val = opp.get("modified")
        mod_date = None
        if isinstance(mod_val, datetime):
            mod_date = mod_val.date()
        elif isinstance(mod_val, date):
            mod_date = mod_val
        elif isinstance(mod_val, str) and len(mod_val) >= 10:
            try:
                mod_date = datetime.strptime(mod_val[:10], "%Y-%m-%d").date()
            except ValueError:
                mod_date = None

        if mod_date and mod_date <= stale_cutoff:
            if _safe_add_tag("PetCare Opportunity", opp["name"], "Nguội"):
                summary["stale_tagged"] += 1
            if _ensure_rule_todo(
                "PetCare Opportunity",
                opp["name"],
                owner,
                current_date + timedelta(days=1),
                f"[Rule A7-7a] Cơ hội '{title}' đã nguội (>{stale_days} ngày chưa cập nhật).",
                priority="Medium",
                dedup_prefix="[Rule A7-7a]",
            ):
                summary["tasks_created"] += 1

        exp_val = opp.get("expected_closing")
        exp_date = None
        if isinstance(exp_val, datetime):
            exp_date = exp_val.date()
        elif isinstance(exp_val, date):
            exp_date = exp_val
        elif isinstance(exp_val, str) and len(exp_val) >= 10:
            try:
                exp_date = datetime.strptime(exp_val[:10], "%Y-%m-%d").date()
            except ValueError:
                exp_date = None

        if exp_date and exp_date < current_date:
            if _ensure_rule_todo(
                "PetCare Opportunity",
                opp["name"],
                owner,
                current_date + timedelta(days=1),
                f"[Rule A7-7b] Cơ hội '{title}' đã quá ngày dự kiến chốt ({exp_date}).",
                priority="High",
                dedup_prefix="[Rule A7-7b]",
            ):
                summary["overdue_todos"] += 1
                summary["tasks_created"] += 1

    return summary


def evaluate_custom_business_rules(doctype: str, doc: Any) -> List[str]:
    """Thực thi các Quy tắc Nghiệp vụ Động (Input -> Điều kiện -> Output) do quản trị viên cấu hình trên UI."""
    from petcare_crm.utils.integration_settings import IntegrationConfigService

    rules = IntegrationConfigService.get_custom_business_rules()
    executed: List[str] = []
    if not rules:
        return executed

    for rule in rules:
        if not rule.get("enabled", True):
            continue
        if rule.get("input_doctype") != doctype:
            continue
        field = str(rule.get("cond_field") or "").strip()
        op = str(rule.get("cond_op") or "==").strip()
        target = str(rule.get("cond_value") or "").strip()
        actual = getattr(doc, field, None) if field else None

        matched = False
        try:
            if op == "==":
                matched = str(actual or "").strip().lower() == target.lower()
            elif op == "contains":
                matched = target.lower() in str(actual or "").lower()
            elif op == ">=":
                matched = float(actual or 0) >= float(target or 0)
            elif op == "<":
                matched = float(actual or 0) < float(target or 0)
        except Exception:
            matched = False

        if not matched:
            continue

        rule_id = rule.get("id") or "CR"
        tag_name = str(rule.get("output_tag") or "").strip()
        out_msg = _render_output_template(
            rule.get("output_message") or f"[{rule.get('name', rule_id)}] Xử lý tự động cho {getattr(doc, 'name', '')}",
            {
                "name": getattr(doc, "name", ""),
                "lead_name": getattr(doc, "lead_name", ""),
                "lead_source": getattr(doc, "lead_source", ""),
                "title": getattr(doc, "opportunity_title", getattr(doc, "subject", getattr(doc, "name", ""))),
                "expected_amount": getattr(doc, "expected_amount", 0),
                "priority": getattr(doc, "priority", ""),
            },
            f"[{rule.get('name', rule_id)}] {getattr(doc, 'name', '')}",
        )
        action = str(rule.get("output_action") or "tag_and_todo").strip()
        owner = (
            getattr(doc, "lead_owner", None)
            or getattr(doc, "sales_person", None)
            or getattr(doc, "assigned_to", None)
            or "Administrator"
        )
        if tag_name and action in ("tag_and_todo", "tag_only"):
            _safe_add_tag(doctype, getattr(doc, "name", ""), tag_name)
        if action == "tag_and_todo":
            _ensure_rule_todo(
                doctype,
                getattr(doc, "name", ""),
                owner,
                date.today() + timedelta(days=1),
                f"[{rule_id}] {out_msg}",
                priority="Medium",
                dedup_prefix=f"[{rule_id}]",
            )
        elif action == "telegram_alert":
            IntegrationConfigService.send_telegram_direct(out_msg)

        executed.append(f"custom_rule:{rule_id}")
    return executed


def on_case_after_insert(doc: Any, method: Optional[str] = None) -> Dict[str, Any]:
    """Hook chạy Quy tắc Tùy biến trên PetCare Case khi tạo mới."""
    if getattr(frappe.flags, "in_import", False) or getattr(frappe.flags, "in_migrate", False):
        return {"skipped": True}
    return {"rule": "Case-Custom", "actions": evaluate_custom_business_rules("PetCare Case", doc)}
