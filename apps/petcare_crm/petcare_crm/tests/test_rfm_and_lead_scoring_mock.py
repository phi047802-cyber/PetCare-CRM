"""
Suite 21: Kiểm thử Đề xuất B10 — Predictive Lead Scoring & Phân khúc khách hàng RFM.
"""

import json
import os
import sys
import unittest
from datetime import date, timedelta
from types import SimpleNamespace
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
mock_frappe._dict = lambda d=None: type("_Dict", (dict,), {"__getattr__": dict.get})(d or {})

from petcare_crm.utils import rfm_and_lead_scoring as b10
from petcare_crm.petcare_crm.report.petcare_rfm_and_lead_scoring import petcare_rfm_and_lead_scoring as b10_rep


class TestRfmAndLeadScoring(unittest.TestCase):
    def setUp(self):
        mock_frappe.db = MagicMock()
        mock_frappe.get_all = MagicMock(return_value=[])

    def test_lead_scoring_hot_warm_cold(self):
        hot = b10.score_lead_record({
            "name": "L-HOT",
            "lead_name": "Chị Linh",
            "lead_source": "Referral",
            "phone": "0901234567",
            "email": "linh@petcare.example.com",
            "initial_pet_info": "Chó Poodle 3kg cần gói Spa tháng",
            "status": "Qualified",
            "priority": "High",
        }, has_reply_tag=True)
        self.assertGreaterEqual(hot["score"], 70)
        self.assertTrue(hot["tier"].startswith("Hot"))

        cold = b10.score_lead_record({
            "name": "L-COLD",
            "lead_name": "Khách ẩn danh",
            "lead_source": "Facebook Ads",
            "phone": "",
            "email": "",
            "initial_pet_info": "",
            "status": "New",
            "priority": "Low",
        })
        self.assertLess(cold["score"], 45)
        self.assertTrue(cold["tier"].startswith("Cold"))

    def test_rfm_segmentation_from_visits(self):
        today = date.today()
        mock_frappe.db.sql.return_value = [
            SimpleNamespace(
                customer="C-CHAMP",
                customer_name="Chị Mai",
                last_visit_date=str(today - timedelta(days=5)),
                visit_count=6,
                total_spent=4_500_000.0,
            ),
            SimpleNamespace(
                customer="C-RISK",
                customer_name="Anh Hùng",
                last_visit_date=str(today - timedelta(days=75)),
                visit_count=3,
                total_spent=1_200_000.0,
            ),
            SimpleNamespace(
                customer="C-NEW",
                customer_name="Bạn Vy",
                last_visit_date=str(today - timedelta(days=3)),
                visit_count=1,
                total_spent=350_000.0,
            ),
        ]
        rows = b10.compute_rfm_segments(today)
        segs = {r["customer"]: r["segment"] for r in rows}
        self.assertEqual(segs["C-CHAMP"], "Champions")
        self.assertEqual(segs["C-RISK"], "At-Risk (Cần giữ chân)")
        self.assertEqual(segs["C-NEW"], "New / Potential")

    def test_report_executes_both_modes(self):
        mock_frappe.db.sql.return_value = []
        cols_rfm, rows_rfm, _, chart_rfm, _ = b10_rep.execute({"mode": "Phân khúc khách hàng (RFM)"})
        self.assertEqual(chart_rfm["type"], "bar")
        self.assertTrue(any(c["fieldname"] == "rfm_code" for c in cols_rfm))

        mock_frappe.get_all.return_value = [
            {"name": "L-1", "lead_name": "A", "lead_source": "Website WordPress", "phone": "0901112223", "email": "a@example.com", "initial_pet_info": "Mèo 4kg tắm spa", "status": "Contacted", "priority": "High", "_user_tags": ""}
        ]
        cols_ls, rows_ls, _, chart_ls, _ = b10_rep.execute({"mode": "Chấm điểm Lead (Lead Scoring)"})
        self.assertEqual(len(rows_ls), 1)
        self.assertTrue(any(c["fieldname"] == "score" for c in cols_ls))


if __name__ == "__main__":
    unittest.main()
