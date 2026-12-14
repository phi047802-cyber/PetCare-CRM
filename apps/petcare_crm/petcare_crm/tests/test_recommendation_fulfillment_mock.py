"""
Kiểm thử (14/12/2026): đề xuất chăm sóc tự đóng khi khách đã quay lại dùng dịch vụ.
Tình huống gốc: Bơ grooming ngày 14/12 (SV-2026-00037) nhưng REC-2026-00001 "sắp đến chu kỳ
Grooming" vẫn NEW sau lượt quét.
"""

import os
import sys
import unittest
from datetime import date
from unittest.mock import MagicMock, patch

APP_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)

if "frappe" not in sys.modules:
    sys.modules["frappe"] = MagicMock()

from petcare_crm.utils import recommendation_fulfillment as rf  # noqa: E402
from petcare_crm.utils import manual_care_scan  # noqa: E402

REC_BO = {"name": "REC-2026-00001", "pet": "PET-2026-00011", "service_type": "Grooming",
          "recommendation_type": "DUE_SOON", "recommendation_date": "2026-12-14", "status": "NEW"}


class TestIsFulfilled(unittest.TestCase):
    def test_catalog_name_matches_group(self):
        self.assertTrue(rf.is_fulfilled_by_visit(REC_BO, "Grooming Toàn Diện", "2026-12-14"))

    def test_other_service_does_not_close(self):
        self.assertFalse(rf.is_fulfilled_by_visit(REC_BO, "Spa & Tắm Thảo Dược", "2026-12-14"))

    def test_visit_before_recommendation_does_not_close(self):
        self.assertFalse(rf.is_fulfilled_by_visit(REC_BO, "Grooming Toàn Diện", "2026-11-16"))

    def test_renewal_never_closed_by_visit(self):
        rec = dict(REC_BO, recommendation_type="RENEWAL", service_type="Membership Renewal")
        self.assertFalse(rf.is_fulfilled_by_visit(rec, "Membership Renewal", "2026-12-20"))

    def test_closed_or_dismissed_rec_left_alone(self):
        self.assertFalse(rf.is_fulfilled_by_visit(dict(REC_BO, status="DISMISSED"), "Grooming", "2026-12-20"))

    def test_at_risk_closed_and_falls_back_to_creation(self):
        rec = dict(REC_BO, recommendation_type="AT_RISK", recommendation_date=None, creation="2026-12-01 09:00:00")
        self.assertTrue(rf.is_fulfilled_by_visit(rec, "Grooming", date(2026, 12, 5)))
        self.assertFalse(rf.is_fulfilled_by_visit(rec, "Grooming", date(2026, 11, 30)))

    def test_missing_visit_date_does_not_close(self):
        self.assertFalse(rf.is_fulfilled_by_visit(REC_BO, "Grooming", None))

    def test_note_marks_auto_close(self):
        note = rf.fulfillment_note("Grooming Toàn Diện", "2026-12-14", "SV-2026-00037")
        self.assertTrue(note.startswith(rf.AUTO_CLOSE_MARK))
        self.assertIn("14-12-2026", note)
        self.assertIn("SV-2026-00037", note)


class TestCloseForVisit(unittest.TestCase):
    def test_closes_matching_rec_and_open_todos(self):
        fake = MagicMock()
        fake.get_all.side_effect = [
            [REC_BO, dict(REC_BO, name="REC-X", service_type="Spa")],  # đề xuất đang mở của Bơ
            ["TODO-1"],                                                # ToDo mở của REC_BO
        ]
        with patch.object(rf, "frappe", fake):
            closed = rf.close_fulfilled_for_visit("PET-2026-00011", "Grooming Toàn Diện", "2026-12-14", "SV-2026-00037")
        self.assertEqual(closed, ["REC-2026-00001"])
        fake.db.set_value.assert_any_call("Care Recommendation", "REC-2026-00001", "status", "CONVERTED")
        fake.db.set_value.assert_any_call("ToDo", "TODO-1", "status", "Closed")

    def test_no_pet_is_noop(self):
        self.assertEqual(rf.close_fulfilled_for_visit(None, "Grooming", "2026-12-14", "SV"), [])


class TestScanMessageCountsClosed(unittest.TestCase):
    def test_message_mentions_auto_closed(self):
        r = manual_care_scan.summarize_care_scan({"pets_scanned": 18, "recs_closed": 1}, {})
        self.assertEqual(r["recs_closed"], 1)
        self.assertIn("1 đề xuất tự đóng", r["message"])


if __name__ == "__main__":
    unittest.main()
