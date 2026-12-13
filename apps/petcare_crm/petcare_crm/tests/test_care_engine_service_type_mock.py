"""
Kiểm thử hồi quy (13/12/2026): bộ máy chăm sóc không nhận ra phiếu dịch vụ thật.

Phiếu Service Visit lưu service_type bằng tên dịch vụ trong danh mục (vd. "Grooming Toàn Diện"),
trong khi bộ quét chăm sóc chạy theo nhóm ("Grooming", "Spa", "Nail Care", "Vaccination").
Bản cũ lọc service_type bằng so khớp chính xác nên không thấy lượt ghé nào → 0 DUE_SOON / AT_RISK.
"""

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

from petcare_crm.utils import frappe_adapters  # noqa: E402
from petcare_crm.utils.care_pattern_service import CarePatternService  # noqa: E402

TODAY = date(2026, 12, 13)


def _row(name, service_type, days_ago, pet="PET-BO"):
    return {
        "name": name, "pet": pet, "customer": "CUS-AN", "service_type": service_type,
        "visit_date": str(TODAY - timedelta(days=days_ago)),
        "original_price": 350000, "final_price": 350000, "membership": None,
    }


class TestServiceTypeMatching(unittest.TestCase):
    def test_catalog_names_match_their_group(self):
        m = frappe_adapters.service_type_matches
        self.assertTrue(m("Grooming Toàn Diện", "Grooming"))
        self.assertTrue(m("Grooming", "Grooming"))
        self.assertTrue(m("Spa & Tắm Thảo Dược", "Spa"))
        self.assertTrue(m("Vệ sinh tai & cắt móng cơ bản", "Nail Care"))
        self.assertTrue(m("Tư vấn & nhắc tiêm phòng 5-7 bệnh", "Vaccination"))

    def test_other_groups_do_not_match(self):
        m = frappe_adapters.service_type_matches
        self.assertFalse(m("Spa & Tắm Thảo Dược", "Grooming"))
        self.assertFalse(m("Grooming Toàn Diện", "Spa"))
        self.assertFalse(m("Lưu trú tiêu chuẩn (1 ngày đêm)", "Grooming"))
        self.assertFalse(m(None, "Grooming"))
        self.assertFalse(m("Grooming Toàn Diện", None))


class TestCareEngineSeesRealVisits(unittest.TestCase):
    def setUp(self):
        mock_frappe.db.get_list.reset_mock()
        # Bé Bơ: chu kỳ 30 ngày, lần cuối cách đây 27 ngày (giống seed_demo_data) + 1 lượt Spa không liên quan
        mock_frappe.db.get_list.return_value = [
            _row("SV-1", "Grooming Toàn Diện", 87),
            _row("SV-2", "Grooming Toàn Diện", 57),
            _row("SV-X", "Spa & Tắm Thảo Dược", 40),
            _row("SV-3", "Grooming Toàn Diện", 27),
        ]

    def test_db_query_no_longer_filters_exact_service_type(self):
        frappe_adapters.get_service_visits_for_pet("PET-BO", "Grooming")
        filters = mock_frappe.db.get_list.call_args.kwargs["filters"]
        self.assertNotIn("service_type", filters)
        self.assertEqual(filters.get("status"), "Completed")

    def test_only_visits_of_the_group_are_returned(self):
        visits = frappe_adapters.get_service_visits_for_pet("PET-BO", "Grooming")
        self.assertEqual([v.name for v in visits], ["SV-1", "SV-2", "SV-3"])
        self.assertTrue(all(v.service_type == "Grooming" for v in visits))

    def test_bo_is_detected_due_soon(self):
        visits = frappe_adapters.get_service_visits_for_pet("PET-BO", "Grooming")
        interval = CarePatternService.calculate_average_interval(
            pet="PET-BO", service_type="Grooming", visits=visits)
        self.assertFalse(interval.get("insufficient_data"))
        due = CarePatternService.detect_due_soon(
            pet="PET-BO", service_type="Grooming", visits=visits, current_date=TODAY)
        self.assertTrue(due.get("is_due_soon"), due)

    def test_without_service_type_returns_all_visits(self):
        visits = frappe_adapters.get_service_visits_for_pet("PET-BO")
        self.assertEqual(len(visits), 4)


if __name__ == "__main__":
    unittest.main()
