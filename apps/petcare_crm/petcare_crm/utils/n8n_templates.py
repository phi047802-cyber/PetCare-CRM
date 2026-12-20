# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt
"""Canonical n8n workflow templates packaged inside petcare_crm.utils so Docker export always succeeds."""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Tuple


CLOSED_WON_TEMPLATE: Dict[str, Any] = {
    "name": "PetCare CRM - Chuc Mung Chot Don Telegram",
    "nodes": [
        {
            "parameters": {"httpMethod": "POST", "path": "petcare-won", "options": {}},
            "type": "n8n-nodes-base.webhook",
            "typeVersion": 2.3,
            "position": [0, 0],
            "id": "42a1cd93-7ab2-446f-ae7f-ea2ea4fef9e6",
            "name": "Webhook",
            "webhookId": "588d8d5f-c05d-4c13-a35a-314724dcf228",
        },
        {
            "parameters": {
                "chatId": "={{ $json.body.telegram_chat_id || 'YOUR_TELEGRAM_CHAT_ID' }}",
                "text": "={{ $json.body.telegram_message || ('🎉 CHÚC MỪNG CHỐT ĐƠN THÀNH CÔNG!\\n• Mã cơ hội: ' + $json.body.opportunity + '\\n• Khách hàng: ' + $json.body.customer_name + '\\n• Doanh thu: ' + $json.body.expected_amount + ' VNĐ\\n• Phụ trách: ' + $json.body.sales_person) }}",
                "additionalFields": {},
            },
            "type": "n8n-nodes-base.telegram",
            "typeVersion": 1.2,
            "position": [224, 0],
            "id": "07453544-5b4f-4e92-954a-2379fa604d77",
            "name": "Send a text message",
            "webhookId": "1a14f2dd-8266-4c96-97b0-320a2f2bc625",
            "credentials": {
                "telegramApi": {"id": "U3oQgOet1LPCLjmR", "name": "Telegram account"}
            },
        },
        {
            "parameters": {
                "method": "POST",
                "url": "http://frontend:8080/api/method/petcare_crm.api.add_opportunity_log_note",
                "sendHeaders": True,
                "headerParameters": {
                    "parameters": [
                        {
                            "name": "Authorization",
                            "value": "token YOUR_FRAPPE_API_KEY:YOUR_FRAPPE_API_SECRET",
                        }
                    ]
                },
                "sendBody": True,
                "contentType": "form-urlencoded",
                "bodyParameters": {
                    "parameters": [
                        {
                            "name": "opportunity_name",
                            "value": "={{ $('Webhook').item.json.body.opportunity }}",
                        },
                        {
                            "name": "message",
                            "value": "=Đã gửi chúc mừng Telegram: Cơ hội {{ $('Webhook').item.json.body.opportunity }} ({{ $('Webhook').item.json.body.customer_name }} - {{ $('Webhook').item.json.body.expected_amount }} VNĐ)",
                        },
                    ]
                },
                "options": {},
            },
            "type": "n8n-nodes-base.httpRequest",
            "typeVersion": 4.5,
            "position": [448, 0],
            "id": "f99f512b-e65a-4681-b005-03d789fae910",
            "name": "HTTP Request",
        },
    ],
    "pinData": {},
    "connections": {
        "Webhook": {"main": [[{"node": "Send a text message", "type": "main", "index": 0}]]},
        "Send a text message": {"main": [[{"node": "HTTP Request", "type": "main", "index": 0}]]},
    },
    "active": True,
    "settings": {"executionOrder": "v1", "binaryMode": "separate"},
    "versionId": "253f6c0e-2ff7-48ab-b341-6854c9e8170e",
    "meta": {"templateCredsSetupCompleted": True},
    "nodeGroups": [],
    "id": "I671J4glSmlvCHoO",
    "tags": [],
}


WORDPRESS_LEAD_TEMPLATE: Dict[str, Any] = {
    "name": "PetCare CRM - Thong Bao Lead Moi WordPress",
    "nodes": [
        {
            "parameters": {"httpMethod": "POST", "path": "petcare-lead", "options": {}},
            "type": "n8n-nodes-base.webhook",
            "typeVersion": 2.3,
            "position": [0, 0],
            "id": "a1b2c3d4-0001-4000-8000-000000000001",
            "name": "Webhook Lead WordPress",
        },
        {
            "parameters": {
                "chatId": "={{ $json.body.telegram_chat_id || 'YOUR_TELEGRAM_CHAT_ID' }}",
                "text": "={{ $json.body.telegram_message || ('🆕 LEAD MỚI TỪ WEBSITE WORDPRESS!\\n• Mã Lead: ' + $json.body.lead_id + '\\n• Khách hàng: ' + $json.body.lead_name + '\\n• SĐT: ' + $json.body.phone + '\\n• Nguồn: ' + $json.body.lead_source + '\\n• Sales Team: ' + $json.body.sales_team + '\\n• Nhu cầu: ' + $json.body.initial_pet_info) }}",
                "additionalFields": {},
            },
            "type": "n8n-nodes-base.telegram",
            "typeVersion": 1.2,
            "position": [240, 0],
            "id": "a1b2c3d4-0002-4000-8000-000000000002",
            "name": "Telegram Alert Lead",
            "credentials": {
                "telegramApi": {"id": "U3oQgOet1LPCLjmR", "name": "Telegram account"}
            },
        },
    ],
    "pinData": {},
    "connections": {
        "Webhook Lead WordPress": {
            "main": [[{"node": "Telegram Alert Lead", "type": "main", "index": 0}]]
        }
    },
    "active": True,
    "settings": {"executionOrder": "v1", "binaryMode": "separate"},
    "tags": [],
}


def get_embedded_n8n_templates() -> List[Tuple[str, str, Dict[str, Any]]]:
    return [
        ("n8n_petcare_closed_won.json", "n8n_petcare_closed_won_ready.json", copy.deepcopy(CLOSED_WON_TEMPLATE)),
        ("n8n_petcare_wordpress_lead.json", "n8n_petcare_wordpress_lead_ready.json", copy.deepcopy(WORDPRESS_LEAD_TEMPLATE)),
    ]
