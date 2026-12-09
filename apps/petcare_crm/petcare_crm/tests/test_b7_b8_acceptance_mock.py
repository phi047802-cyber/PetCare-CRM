"""
Kiểm thử hồi quy cho các lỗi tìm thấy khi nghiệm thu B7/B8 trên Frappe v15 thật (09/12/2026).

1. Service Visit: trạng thái phải được đặt ở before_submit/before_cancel (on_submit chạy sau khi ghi DB).
2. KPI dịch vụ: loại phiếu đã hủy (docstatus = 2).
3. KPI pipeline: chỉ tính cơ hội đang mở; Won/Lost tách riêng; win rate.
4. Bộ lọc Sales Team được truyền xuống truy vấn Lead và Opportunity.
5. Bộ quét chăm sóc quét toàn bộ thú cưng (không bị cắt ở 20 bản ghi mặc định).
6. Mẫu in, dashboard và Sales Team có đủ file chuẩn để Frappe đồng bộ khi migrate.
"""

import json
import os
import sys
import unittest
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
mock_frappe.throw = lambda msg, *a, **k: (_ for _ in ()).throw(Exception(msg))


class _Doc:
    def __init__(self, *args, **kwargs):
        for k, v in kwargs.items():
            setattr(self, k, v)


mock_doc_module = MagicMock()
mock_doc_module.Document = _Doc
sys.modules.setdefault("frappe.model", MagicMock())
sys.modules["frappe.model.document"] = mock_doc_module

MODULE_DIR = os.path.join(APP_ROOT, "petcare_crm", "petcare_crm")


class TestServiceVisitStatusHooks(unittest.TestCase):
    def _cls(self):
        import importlib
        mod = importlib.import_module("petcare_crm.petcare_crm.doctype.service_visit.service_visit")
        return mod.ServiceVisit

    def test_before_submit_sets_completed(self):
        cls = self._cls()
        self.assertTrue(hasattr(cls, "before_submit"), "Trạng thái phải đặt trong before_submit")
        sv = cls.__new__(cls)
        sv.status = "Draft"
        sv.before_submit()
        self.assertEqual(sv.status, "Completed")

    def test_before_cancel_sets_cancelled(self):
        cls = self._cls()
        self.assertTrue(hasattr(cls, "before_cancel"), "Trạng thái hủy phải đặt trong before_cancel")
        sv = cls.__new__(cls)
        sv.status = "Completed"
        sv.before_cancel()
        self.assertEqual(sv.status, "Cancelled")


class TestKpiDefinitions(unittest.TestCase):
    def setUp(self):
        from petcare_crm.utils.analytics_service import AnalyticsService
        self.svc = AnalyticsService
        mock_frappe.db.get_list.reset_mock()
        mock_frappe.db.get_list.return_value = []

    def test_service_visit_query_excludes_cancelled(self):
        self.svc.get_service_visit_metrics("2026-11-01", "2026-11-30")
        filters = mock_frappe.db.get_list.call_args.kwargs["filters"]
        self.assertEqual(filters.get("docstatus"), ["!=", 2])

    def test_pipeline_counts_only_open_and_reports_win_rate(self):
        opps = [
            {"stage": "Proposal", "expected_amount": 10_000_000, "probability": 50},
            {"stage": "Closed Won", "expected_amount": 7_000_000, "probability": 100},
            {"stage": "Closed Won", "expected_amount": 3_000_000, "probability": 100},
            {"stage": "Closed Lost", "expected_amount": 9_000_000, "probability": 0},
        ]
        m = self.svc.get_sales_pipeline_metrics(opportunities_store=opps)
        self.assertEqual(m["total_pipeline_amount"], 10_000_000)
        self.assertEqual(m["total_weighted_amount"], 5_000_000)
        self.assertEqual(m["open_opportunities"], 1)
        self.assertEqual(m["won_count"], 2)
        self.assertEqual(m["won_amount"], 10_000_000)
        self.assertEqual(m["win_rate_pct"], 66.7)

    def test_sales_team_filter_reaches_queries(self):
        self.svc.get_lead_conversion_metrics(sales_team="Team Grooming")
        self.assertEqual(mock_frappe.db.get_list.call_args.kwargs["filters"].get("sales_team"), "Team Grooming")
        self.svc.get_sales_pipeline_metrics(sales_team="Team Grooming")
        self.assertEqual(mock_frappe.db.get_list.call_args.kwargs["filters"].get("sales_team"), "Team Grooming")


class TestBatchQueriesAreUnbounded(unittest.TestCase):
    def test_care_engine_and_adapters_use_limit_zero(self):
        files = [
            "utils/frappe_recommendation_engine.py",
            "utils/frappe_adapters.py",
            "utils/workflow_automation.py",
        ]
        import re
        for rel in files:
            with open(os.path.join(APP_ROOT, "petcare_crm", rel), encoding="utf-8") as fh:
                src = fh.read()
            for m in re.finditer(r"frappe\.db\.get_list\(", src):
                i, depth = m.end(), 1
                while depth:
                    depth += {"(": 1, ")": -1}.get(src[i], 0)
                    i += 1
                call = src[m.start():i]
                self.assertIn("limit_page_length=0", call, f"{rel}: truy vấn hàng loạt bị giới hạn 20 dòng mặc định:\n{call}")


class TestB8Artifacts(unittest.TestCase):
    def _json(self, *parts):
        with open(os.path.join(MODULE_DIR, *parts), encoding="utf-8") as fh:
            return json.load(fh)

    def test_print_format_has_logo_table_and_total(self):
        pf = self._json("print_format", "sao_ke_the_hoi_vien", "sao_ke_the_hoi_vien.json")
        self.assertEqual(pf["doc_type"], "Customer Membership")
        self.assertEqual(pf["standard"], "Yes")
        html = pf["html"]
        self.assertIn("<img", html)
        self.assertIn("pc-tbl", html)
        self.assertGreaterEqual(html.count("pc-total"), 2)

    def test_dashboard_has_four_or_more_kpis(self):
        dash = self._json("petcare_crm_dashboard", "petcare_crm", "petcare_crm.json")
        self.assertGreaterEqual(len(dash["cards"]) + len(dash["charts"]), 4)
        for link in dash["charts"]:
            slugs = os.listdir(os.path.join(MODULE_DIR, "dashboard_chart"))
            names = [self._json("dashboard_chart", s, f"{s}.json")["name"] for s in slugs if not s.startswith("__")]
            self.assertIn(link["chart"], names)

    def test_sales_team_links_on_lead_and_opportunity(self):
        for dt in ("petcare_lead", "petcare_opportunity"):
            meta = self._json("doctype", dt, f"{dt}.json")
            field = [f for f in meta["fields"] if f["fieldname"] == "sales_team"]
            self.assertTrue(field and field[0]["options"] == "PetCare Sales Team", dt)


if __name__ == "__main__":
    unittest.main()
