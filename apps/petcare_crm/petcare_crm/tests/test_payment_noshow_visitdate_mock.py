"""
Kiểm thử đợt 1 (14/12/2026):
1. Phiếu 0đ hoàn tất tự "Đã thanh toán"; thu tiền tại quầy cộng dồn đúng.
2. Lịch hẹn quá 2 tiếng chưa check-in chuyển No-Show và có ToDo gọi lại.
3. Ngày phục vụ là ngày khách đến/hoàn tất, không phải ngày hẹn.
"""

import os
import re
import sys
import unittest
from datetime import date, datetime, time, timedelta
from unittest.mock import MagicMock, patch

APP_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)
if "frappe" not in sys.modules:
    sys.modules["frappe"] = MagicMock()

from petcare_crm.utils import appointment_no_show as ns  # noqa: E402
from petcare_crm.utils.visit_payment import (  # noqa: E402
    apply_counter_payment, normalize_payment, remaining_amount,
)

PKG = os.path.join(APP_ROOT, "petcare_crm")


class TestNormalizePayment(unittest.TestCase):
    def test_zero_price_completed_becomes_paid(self):
        self.assertEqual(normalize_payment("Completed", 0, "Unpaid", 0), {"payment_status": "Paid", "paid_amount": 0.0})

    def test_zero_price_in_progress_untouched(self):
        self.assertEqual(normalize_payment("In Progress", 0, "Unpaid", 0), {})

    def test_paid_with_zero_paid_amount_fixed(self):
        self.assertEqual(normalize_payment("Completed", 350000, "Paid", 0), {"paid_amount": 350000.0})

    def test_normal_unpaid_and_refunded_untouched(self):
        self.assertEqual(normalize_payment("Completed", 350000, "Unpaid", 0), {})
        self.assertEqual(normalize_payment("Completed", 0, "Refunded", 0), {})


class TestCounterPayment(unittest.TestCase):
    def test_full_payment(self):
        self.assertEqual(apply_counter_payment(350000, 0, 350000), (350000.0, "Paid"))

    def test_partial_then_rest(self):
        paid, st = apply_counter_payment(350000, 0, 100000)
        self.assertEqual((paid, st), (100000.0, "Partially Paid"))
        self.assertEqual(remaining_amount(350000, paid), 250000.0)
        self.assertEqual(apply_counter_payment(350000, paid, 250000), (350000.0, "Paid"))

    def test_remaining_never_negative(self):
        self.assertEqual(remaining_amount(100, 500), 0.0)


class TestNoShowRule(unittest.TestCase):
    NOW = datetime(2026, 12, 14, 21, 30)

    def test_yesterday_morning_is_overdue(self):
        self.assertTrue(ns.is_overdue("2026-12-13", "09:00:00", self.NOW, 2))

    def test_within_grace_not_overdue(self):
        self.assertFalse(ns.is_overdue("2026-12-14", "20:00:00", self.NOW, 2))  # hạn 22:00
        self.assertTrue(ns.is_overdue("2026-12-14", "19:00:00", self.NOW, 2))   # hạn 21:00

    def test_frappe_timedelta_time_and_missing_time(self):
        self.assertTrue(ns.is_overdue(date(2026, 12, 13), timedelta(hours=17, minutes=30), self.NOW, 2))
        # không có giờ: tính từ cuối ngày hẹn
        self.assertFalse(ns.is_overdue("2026-12-14", None, self.NOW, 2))
        self.assertTrue(ns.is_overdue("2026-12-13", None, self.NOW, 2))

    def test_marks_and_creates_todo(self):
        fake = MagicMock()
        fake.get_all.return_value = [
            {"name": "APT-1", "customer": "C1", "pet": "P1", "service_type": "Spa",
             "appointment_date": "2026-12-13", "appointment_time": "09:00:00", "assigned_staff": None},
            {"name": "APT-2", "customer": "C2", "pet": "P2", "service_type": "Grooming",
             "appointment_date": "2026-12-14", "appointment_time": "21:00:00", "assigned_staff": None},
        ]
        fake.db.get_value.return_value = "Nguyễn Văn An"
        with patch.object(ns, "frappe", fake), \
             patch("petcare_crm.utils.workflow_automation.TaskManager.ensure_todo", return_value=(None, "CREATED")) as todo:
            res = ns.mark_overdue_no_shows(now=self.NOW, grace_hours=2)
        self.assertEqual(res["appointments"], ["APT-1"])
        self.assertEqual(res["tasks_created"], 1)
        fake.db.set_value.assert_called_once_with("PetCare Appointment", "APT-1", "status", "No-Show")
        self.assertIn("Gọi lại", todo.call_args.kwargs["description"])


class TestVisitDateIsActualDate(unittest.TestCase):
    def test_check_in_uses_today(self):
        src = open(os.path.join(PKG, "petcare_crm", "doctype", "petcare_appointment", "petcare_appointment.py"), encoding="utf-8").read()
        self.assertIn('"visit_date": frappe.utils.nowdate()', src)
        self.assertNotIn('"visit_date": self.appointment_date', src)

    def test_complete_uses_today(self):
        src = open(os.path.join(PKG, "api.py"), encoding="utf-8").read()
        body = src[src.index("def complete_appointment_service"):src.index("def record_service_visit_payment")]
        self.assertIn("visit_date=frappe.utils.nowdate()", body)
        self.assertNotIn("appt.appointment_date", body)

    def test_hourly_job_runs_no_show(self):
        src = open(os.path.join(PKG, "tasks.py"), encoding="utf-8").read()
        self.assertRegex(src, re.compile(r"def hourly_workflow_check.*mark_overdue_no_shows", re.S))


if __name__ == "__main__":
    unittest.main()
