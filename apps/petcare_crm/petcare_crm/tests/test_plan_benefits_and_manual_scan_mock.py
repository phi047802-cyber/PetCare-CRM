"""
Kiểm thử (14/12/2026) cho 2 điểm demo nhóm:
1. Thẻ hội viên tự lấy quyền lợi và ngày hết hạn từ gói (trước đây phải gõ tay).
2. Nút "Quét chăm sóc ngay" dùng đúng bộ máy của job hằng ngày và tóm tắt kết quả.
"""

import os
import sys
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

APP_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)

if "frappe" not in sys.modules:
    sys.modules["frappe"] = MagicMock()

from petcare_crm.utils.plan_benefits import benefits_from_plan, end_date_from_plan  # noqa: E402
from petcare_crm.utils import manual_care_scan  # noqa: E402

SILVER = [
    {"benefit_type": "Grooming", "total_quantity": 1, "discount_type": "FREE", "discount_value": 0},
    {"benefit_type": "Spa", "total_quantity": 3, "discount_type": "PERCENTAGE", "discount_value": 10.0},
]


class TestBenefitsFromPlan(unittest.TestCase):
    def test_silver_plan_copied_unused(self):
        rows = benefits_from_plan(SILVER)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0], {"benefit_type": "Grooming", "total_quantity": 1, "used_quantity": 0,
                                   "remaining_quantity": 1, "discount_type": "FREE", "discount_value": 0.0})
        self.assertEqual(rows[1]["discount_type"], "PERCENTAGE")
        self.assertEqual(rows[1]["discount_value"], 10.0)
        self.assertEqual(rows[1]["remaining_quantity"], 3)

    def test_accepts_child_doc_objects(self):
        rows = benefits_from_plan([SimpleNamespace(benefit_type="Spa", total_quantity=2,
                                                   discount_type=None, discount_value=None)])
        self.assertEqual(rows[0]["discount_type"], "FREE")
        self.assertEqual(rows[0]["discount_value"], 0.0)
        self.assertEqual(rows[0]["total_quantity"], 2)

    def test_empty_plan_and_blank_rows(self):
        self.assertEqual(benefits_from_plan([]), [])
        self.assertEqual(benefits_from_plan(None), [])
        self.assertEqual(benefits_from_plan([{"benefit_type": None, "total_quantity": 5}]), [])


class TestEndDateFromPlan(unittest.TestCase):
    def test_three_months(self):
        self.assertEqual(end_date_from_plan("2026-12-14", 3), date(2027, 3, 14))

    def test_month_end_clamped(self):
        self.assertEqual(end_date_from_plan(date(2027, 1, 31), 1), date(2027, 2, 28))
        self.assertEqual(end_date_from_plan(date(2028, 1, 31), 1), date(2028, 2, 29))

    def test_year_rollover(self):
        self.assertEqual(end_date_from_plan(date(2026, 12, 14), 12), date(2027, 12, 14))

    def test_no_duration_or_start(self):
        self.assertIsNone(end_date_from_plan("2026-12-14", 0))
        self.assertIsNone(end_date_from_plan("2026-12-14", None))
        self.assertIsNone(end_date_from_plan(None, 3))


class TestManualCareScan(unittest.TestCase):
    CARE = {"pets_scanned": 25, "due_soon_created": 2, "at_risk_created": 1,
            "recs_updated": 4, "tasks_created": 3, "errors": []}
    RENEW = {"recs_created": 1, "tasks_created": 1, "errors": []}

    def test_summary_counts_and_message(self):
        res = manual_care_scan.summarize_care_scan(self.CARE, self.RENEW)
        self.assertTrue(res["success"])
        self.assertFalse(res["has_errors"])
        self.assertEqual(res["tasks_created"], 4)
        self.assertEqual(res["renewal_created"], 1)
        self.assertIn("25 thú cưng", res["message"])
        self.assertIn("2 Sắp đến hạn", res["message"])
        self.assertIn("1 Nguy cơ rời bỏ", res["message"])

    def test_errors_surface(self):
        res = manual_care_scan.summarize_care_scan(dict(self.CARE, errors=["x"]), self.RENEW)
        self.assertTrue(res["success"])
        self.assertTrue(res["has_errors"])
        self.assertIn("1 lỗi", res["message"])

    def test_uses_same_engines_as_daily_job(self):
        care_cls, renew_cls = MagicMock(), MagicMock()
        care_cls.run_care_scan.return_value = self.CARE
        renew_cls.process_expiring_memberships.return_value = self.RENEW
        fake_module = SimpleNamespace(CareEngineAutomation=care_cls, MembershipRenewalAutomation=renew_cls)
        with patch.dict(sys.modules, {"petcare_crm.utils.workflow_automation": fake_module}):
            res = manual_care_scan.run_care_scan_now(date(2026, 12, 14))
        care_cls.run_care_scan.assert_called_once_with(date(2026, 12, 14))
        renew_cls.process_expiring_memberships.assert_called_once_with(date(2026, 12, 14))
        self.assertEqual(res["due_soon_created"], 2)


if __name__ == "__main__":
    unittest.main()
