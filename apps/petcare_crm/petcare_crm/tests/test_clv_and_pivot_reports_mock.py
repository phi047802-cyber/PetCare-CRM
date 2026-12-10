"""
Suite 19: Kiểm thử Báo cáo CLV (mục B3) & Báo cáo Pivot 2 chiều Sales Team × Tháng (mục A5/B4).
"""

import json
import os
import sys
import unittest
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
mock_frappe._dict = lambda d=None: SimpleNamespace(**(d or {})) if False else type("_Dict", (dict,), {"__getattr__": dict.get})(d or {})
mock_frappe.throw = lambda msg, *a, **k: (_ for _ in ()).throw(Exception(msg))

from petcare_crm.petcare_crm.report.petcare_customer_lifetime_value import petcare_customer_lifetime_value as clv_rep
from petcare_crm.petcare_crm.report.petcare_sales_team_pivot import petcare_sales_team_pivot as pivot_rep


class TestClvAndPivotReports(unittest.TestCase):
    def setUp(self):
        mock_frappe.db = MagicMock()
        mock_frappe.get_all = MagicMock(return_value=[])

    def test_clv_report_formula_and_segmentation(self):
        mock_frappe.db.sql.return_value = [
            SimpleNamespace(customer="C-VIP", customer_name="Chị Hoa", visit_count=6, total_spent=6_000_000.0),
            SimpleNamespace(customer="C-LOW", customer_name="Anh Nam", visit_count=1, total_spent=300_000.0),
        ]
        cols, data, msg, chart, summary = clv_rep.execute({
            "from_date": "2026-06-01",
            "to_date": "2026-11-30",
            "margin_pct": 60.0,
            "retention_months": 12,
        })
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["customer"], "C-VIP")
        self.assertGreater(data[0]["clv_value"], 5_000_000.0)
        self.assertTrue(data[0]["clv_tier"].startswith("VIP"))
        self.assertIn("Phổ thông", data[1]["clv_tier"])
        self.assertEqual(chart["type"], "bar")
        self.assertEqual(summary[0]["value"], 2)

    def test_sales_team_pivot_2d_matrix(self):
        mock_frappe.db.sql.return_value = [
            SimpleNamespace(sales_team="Team A", expected_closing="2026-10-15", stage="Closed Won", expected_amount=2_000_000.0),
            SimpleNamespace(sales_team="Team A", expected_closing="2026-11-20", stage="Proposal", expected_amount=3_000_000.0),
            SimpleNamespace(sales_team="Team B", expected_closing="2026-10-05", stage="Closed Lost", expected_amount=1_000_000.0),
        ]
        mock_frappe.get_all.return_value = [
            {"name": "Team A", "target_amount": 10_000_000.0},
            {"name": "Team B", "target_amount": 5_000_000.0},
        ]
        cols, data, msg, chart, summary = pivot_rep.execute({"metric": "Doanh số dự kiến (VND)"})
        fieldnames = [c["fieldname"] for c in cols]
        self.assertIn("m_2026_10", fieldnames)
        self.assertIn("m_2026_11", fieldnames)
        row_a = next(r for r in data if r["sales_team"] == "Team A")
        self.assertEqual(row_a["m_2026_10"], 2_000_000.0)
        self.assertEqual(row_a["m_2026_11"], 3_000_000.0)
        self.assertEqual(row_a["row_total"], 5_000_000.0)
        self.assertEqual(row_a["win_rate_pct"], 100.0)
        self.assertEqual(chart["type"], "line")

    def test_report_metadata_files_valid(self):
        rep_dir = os.path.join(APP_ROOT, "petcare_crm", "petcare_crm", "report")
        for slug, name in [
            ("petcare_customer_lifetime_value", "PetCare Customer Lifetime Value"),
            ("petcare_sales_team_pivot", "PetCare Sales Team Pivot"),
        ]:
            meta_path = os.path.join(rep_dir, slug, f"{slug}.json")
            self.assertTrue(os.path.exists(meta_path))
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
            self.assertEqual(meta["name"], name)
            self.assertEqual(meta["report_type"], "Script Report")


if __name__ == "__main__":
    unittest.main()
