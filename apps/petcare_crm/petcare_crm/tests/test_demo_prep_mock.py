"""Kiểm thử script chuẩn bị máy demo: chỉ đánh dấu phiếu seed, không đụng dữ liệu cá nhân."""

import os
import sys
import unittest
from unittest.mock import MagicMock

APP_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)
if "frappe" not in sys.modules:
    sys.modules["frappe"] = MagicMock()

from petcare_crm.demo_prep import SAMPLE_NOTE, select_seed_visits_to_mark  # noqa: E402

BASE = {"owner": "Administrator", "status": "Completed", "docstatus": 0,
        "payment_status": "Unpaid", "final_price": 350000, "visit_date": "2026-11-16", "notes": ""}


def v(name, **kw):
    d = dict(BASE, name=name)
    d.update(kw)
    return d


class TestSelectSeedVisits(unittest.TestCase):
    CUT = "2026-12-18"

    def pick(self, rows, keep=()):
        return [r["name"] for r in select_seed_visits_to_mark(rows, keep, self.CUT)]

    def test_marks_old_unpaid_seed(self):
        self.assertEqual(self.pick([v("SV-1")]), ["SV-1"])

    def test_keeps_designated_debt(self):
        self.assertEqual(self.pick([v("SV-1"), v("SV-20")], keep=["SV-20"]), ["SV-1"])

    def test_never_touches_student_personal_data(self):
        self.assertEqual(self.pick([v("SV-34", owner="24520198@gm.uit.edu.vn")]), [])

    def test_skips_today_cancelled_zero_and_paid(self):
        rows = [v("A", visit_date=self.CUT), v("B", status="Cancelled"), v("C", docstatus=2),
                v("D", final_price=0), v("E", payment_status="Paid"), v("F", status="In Progress")]
        self.assertEqual(self.pick(rows), [])

    def test_idempotent_when_note_already_present(self):
        self.assertEqual(self.pick([v("SV-1", notes=f"abc\n{SAMPLE_NOTE}")]), [])


class TestN8nWorkflowMatchesPayload(unittest.TestCase):
    """Workflow n8n chỉ được đọc những khoá mà Frappe thực sự gửi (_dispatch_won_webhook)."""

    def test_keys_exist_in_payload(self):
        import json, re
        repo = os.path.abspath(os.path.join(APP_ROOT, "..", ".."))
        wf = open(os.path.join(repo, "n8n", "n8n_petcare_closed_won.json"), encoding="utf-8").read()
        used = set(re.findall(r"body\.([a-z_]+)", wf))
        src = open(os.path.join(APP_ROOT, "petcare_crm", "utils", "crm_automation_rules.py"), encoding="utf-8").read()
        fn_src = src[src.index("def _dispatch_won_webhook"):src.index("def _dispatch_lead_webhook")]
        block = fn_src[fn_src.index("payload = {"):fn_src.index("}", fn_src.index("payload = {"))]
        sent = set(re.findall(r'"([a-z_]+)":', block)) | set(re.findall(r'payload\["([a-z_]+)"\]\s*=', fn_src))
        self.assertTrue(used, "workflow phải đọc dữ liệu từ webhook")
        self.assertEqual(used - sent, set())
        self.assertIn("add_opportunity_log_note", wf)


if __name__ == "__main__":
    unittest.main()
