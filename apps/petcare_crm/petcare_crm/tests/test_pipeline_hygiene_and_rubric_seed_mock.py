"""
Suite 20: Kiểm thử Pipeline Hygiene (A9) & Gói nạp dữ liệu chuẩn học vụ (A1, A2, A4).
"""

import json
import os
import sys
import unittest
from datetime import date, timedelta
from unittest.mock import MagicMock

APP_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)

if "frappe" in sys.modules:
    mock_frappe = sys.modules["frappe"]
else:
    mock_frappe = MagicMock()
    sys.modules["frappe"] = mock_frappe

mock_frappe._ = lambda x: x

from petcare_crm.utils import pipeline_hygiene as hygiene
from petcare_crm.patches.v1_0 import seed_academic_rubric_pack as rubric_pack


class TestPipelineHygieneAndRubricSeed(unittest.TestCase):
    def setUp(self):
        mock_frappe.db = MagicMock()
        mock_frappe.get_all = MagicMock(return_value=[])

    def test_clean_pipeline_passes_all_a9_checks(self):
        today = date(2026, 12, 9)

        def fake_get_all(doctype, **kwargs):
            if doctype == "PetCare Opportunity":
                return [
                    {
                        "name": "OPP-OPEN-1",
                        "opportunity_title": "Cơ hội mở chuẩn",
                        "customer": "CUST-1",
                        "stage": "Proposal",
                        "expected_amount": 3_000_000,
                        "expected_closing": str(today + timedelta(days=5)),
                        "sales_person": "sales1@example.com",
                        "sales_team": "Team A",
                        "lost_reason": None,
                    },
                    {
                        "name": "OPP-WON-1",
                        "opportunity_title": "Cơ hội thắng",
                        "customer": "CUST-1",
                        "stage": "Closed Won",
                        "expected_amount": 4_000_000,
                        "expected_closing": str(today - timedelta(days=2)),
                        "sales_person": "sales1@example.com",
                        "sales_team": "Team A",
                        "lost_reason": None,
                    },
                    {
                        "name": "OPP-LOST-1",
                        "opportunity_title": "Cơ hội thua",
                        "customer": "CUST-2",
                        "stage": "Closed Lost",
                        "expected_amount": 1_000_000,
                        "expected_closing": str(today - timedelta(days=5)),
                        "sales_person": "sales1@example.com",
                        "sales_team": "Team A",
                        "lost_reason": "Price Too High",
                    },
                ]
            if doctype == "PetCare Lead":
                return [{"name": "LEAD-1"}]
            if doctype == "ToDo":
                return [
                    {
                        "name": "TD-1",
                        "reference_type": "PetCare Opportunity",
                        "reference_name": "OPP-OPEN-1",
                        "date": str(today + timedelta(days=1)),
                    }
                ]
            if doctype == "Service Visit":
                return ["CUST-1"]
            return []

        mock_frappe.get_all.side_effect = fake_get_all
        res = hygiene.audit_pipeline_hygiene(today)
        self.assertTrue(res["overall_passed"])
        self.assertEqual(res["a9a_next_activity_pct"], 100.0)
        self.assertEqual(res["a9b_overdue_gt_7d_count"], 0)
        self.assertEqual(res["a9c_missing_fields_count"], 0)
        self.assertEqual(res["a9d_closed_issues_count"], 0)

    def test_dirty_pipeline_flags_a9_violations(self):
        today = date(2026, 12, 9)

        def fake_get_all(doctype, **kwargs):
            if doctype == "PetCare Opportunity":
                return [
                    {
                        "name": "OPP-DIRTY",
                        "opportunity_title": "Cơ hội lỗi",
                        "customer": "CUST-3",
                        "stage": "Prospecting",
                        "expected_amount": 0,
                        "expected_closing": str(today - timedelta(days=3)),
                        "sales_person": "",
                        "sales_team": "",
                        "lost_reason": None,
                    },
                    {
                        "name": "OPP-LOST-NOREASON",
                        "opportunity_title": "Thua thiếu lý do",
                        "customer": "CUST-4",
                        "stage": "Closed Lost",
                        "expected_amount": 500_000,
                        "expected_closing": str(today - timedelta(days=1)),
                        "sales_person": "sales1",
                        "sales_team": "Team A",
                        "lost_reason": "",
                    },
                ]
            if doctype == "PetCare Lead":
                return [{"name": "LEAD-OLD"}]
            if doctype == "ToDo":
                return [
                    {
                        "name": "TD-OLD",
                        "reference_type": "PetCare Lead",
                        "reference_name": "LEAD-OLD",
                        "date": str(today - timedelta(days=12)),
                    }
                ]
            return []

        mock_frappe.get_all.side_effect = fake_get_all
        res = hygiene.audit_pipeline_hygiene(today)
        self.assertFalse(res["overall_passed"])
        self.assertFalse(res["a9a_passed"])
        self.assertFalse(res["a9b_passed"])
        self.assertFalse(res["a9c_passed"])
        self.assertFalse(res["a9d_passed"])

    def test_rubric_seed_quotas_meet_de_bai_nhom(self):
        self.assertGreaterEqual(len(rubric_pack.RUBRIC_DEPARTMENTS), 3)
        self.assertGreaterEqual(len(rubric_pack.RUBRIC_SALES_TEAMS), 2)
        self.assertGreaterEqual(len(rubric_pack.RUBRIC_TAGS), 5)
        self.assertGreaterEqual(rubric_pack.TARGET_MIN_CONTACTS, 30)
        self.assertGreaterEqual(rubric_pack.TARGET_MIN_LEADS + rubric_pack.TARGET_MIN_OPPS, 50)
        self.assertGreaterEqual(rubric_pack.TARGET_MIN_WON_OPPS, 10)
        self.assertGreaterEqual(rubric_pack.TARGET_MIN_LOST_OPPS, 5)
        meta_path = os.path.join(
            APP_ROOT,
            "petcare_crm",
            "petcare_crm",
            "report",
            "petcare_pipeline_hygiene",
            "petcare_pipeline_hygiene.json",
        )
        with open(meta_path, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["name"], "PetCare Pipeline Hygiene")

        svc_meta = os.path.join(APP_ROOT, "petcare_crm", "petcare_crm", "doctype", "petcare_service", "petcare_service.json")
        with open(svc_meta, encoding="utf-8") as f:
            svc_fields = {fld["fieldname"]: fld for fld in json.load(f)["fields"]}
        valid_categories = set((svc_fields["category"].get("options") or "").splitlines())
        for _, _, cat, *_ in rubric_pack.EXTRA_SERVICES:
            self.assertIn(cat, valid_categories)


if __name__ == "__main__":
    unittest.main()
