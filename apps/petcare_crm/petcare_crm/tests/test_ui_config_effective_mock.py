# Copyright (c) 2026, PetCare CRM Team and contributors
# For license information, please see license.txt

"""Suite 28: Tham số trên UI phải có tác dụng thật, có giới hạn hợp lệ và có lưu vết."""

import json
import os
import sys
import types
import unittest
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

APP_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)

if "frappe" not in sys.modules:
    mock_frappe = MagicMock()
    mock_frappe.__path__ = []
    mock_frappe._ = lambda x: x
    mock_frappe.session = SimpleNamespace(user="Administrator")
    mock_frappe.conf = {}
    mock_frappe.PermissionError = type("PermissionError", (Exception,), {})
    mock_frappe.ValidationError = type("ValidationError", (Exception,), {})
    mock_frappe.throw = lambda msg, exc=Exception, **kw: (_ for _ in ()).throw(exc(msg))
    def _whitelist(*a, **kw):
        return a[0] if len(a) == 1 and callable(a[0]) else (lambda fn: fn)
    mock_frappe.whitelist = _whitelist
    sys.modules["frappe"] = mock_frappe
    utils_mod = types.ModuleType("frappe.utils")
    utils_mod.now_datetime = lambda: "2026-12-20 10:00:00"
    utils_mod.nowdate = lambda: "2026-12-20"
    utils_mod.getdate = lambda d: d
    sys.modules["frappe.utils"] = utils_mod
    mock_frappe.utils = utils_mod

import frappe  # noqa: E402
from petcare_crm.utils import frappe_recommendation_engine as engine  # noqa: E402
from petcare_crm.utils.integration_settings import RULE_LIMITS, validate_rule_limits  # noqa: E402

DOCTYPE_JSON = os.path.join(
    APP_ROOT, "petcare_crm", "petcare_crm", "doctype",
    "petcare_integration_settings", "petcare_integration_settings.json",
)


class TestDedupWindowFromUI(unittest.TestCase):
    def test_01_dedup_window_reads_ui_value(self):
        with patch("petcare_crm.utils.config.get_dynamic_rule_params", return_value={"care_dedup_window_days": 7}):
            self.assertEqual(engine.get_dedup_window_days(), 7)

    def test_02_dedup_window_falls_back_when_ui_empty(self):
        with patch("petcare_crm.utils.config.get_dynamic_rule_params", return_value={}):
            self.assertEqual(engine.get_dedup_window_days(), engine.DEDUP_WINDOW)

    def test_03_dismissed_check_uses_window_cutoff(self):
        with patch.object(frappe.db, "exists", return_value=True) as ex:
            self.assertTrue(engine._was_dismissed_recently("PET-1", "Grooming", date(2026, 12, 20), 7))
        filters = ex.call_args[0][1]
        self.assertEqual(filters["status"], "DISMISSED")
        self.assertEqual(filters["modified"], [">=", "2026-12-13"])

    def test_04_recently_dismissed_blocks_new_recommendation(self):
        with patch.object(engine, "get_service_visits_for_pet", return_value=[]), \
             patch.object(engine.CarePatternService, "calculate_average_interval", return_value={}), \
             patch.object(engine.CarePatternService, "detect_due_soon",
                          return_value={"is_due_soon": True, "days_until_due": 2, "predicted_date": "2026-12-22"}), \
             patch.object(engine.CarePatternService, "detect_at_risk", return_value={"is_at_risk": False}), \
             patch.object(engine, "get_active_membership_object", return_value=None), \
             patch.object(engine, "_find_active_recommendation", return_value=None), \
             patch.object(engine, "_was_dismissed_recently", return_value=True), \
             patch.object(frappe, "get_doc") as get_doc:
            result = engine.generate_and_save_recommendation(
                "PET-1", "CUS-1", "Grooming", current_date=date(2026, 12, 20), return_meta=True
            )
        self.assertEqual(result, (None, "NONE", None))
        get_doc.assert_not_called()


class TestRuleLimits(unittest.TestCase):
    def test_05_valid_defaults_pass(self):
        values = {"grooming_at_risk_ratio": 1.3, "no_show_grace_hours": 2,
                  "lead_hot_score_threshold": 70, "lead_warm_score_threshold": 45}
        self.assertEqual(validate_rule_limits(values), [])

    def test_06_ratio_not_above_one_rejected(self):
        for bad in (0.5, 1.0):
            errors = validate_rule_limits({"grooming_at_risk_ratio": bad})
            self.assertEqual(len(errors), 1, bad)

    def test_07_out_of_range_and_non_numeric_rejected(self):
        errors = validate_rule_limits({"no_show_grace_hours": 500, "care_dedup_window_days": "abc"})
        self.assertEqual(len(errors), 2)

    def test_08_warm_must_be_below_hot(self):
        errors = validate_rule_limits({"lead_hot_score_threshold": 50, "lead_warm_score_threshold": 60})
        self.assertTrue(any("Warm" in e for e in errors))

    def test_09_empty_fields_skipped(self):
        self.assertEqual(validate_rule_limits({k: None for k in RULE_LIMITS}), [])

    def test_10_every_limit_field_exists_in_doctype_and_track_changes_on(self):
        with open(DOCTYPE_JSON, encoding="utf-8") as fh:
            meta = json.load(fh)
        fieldnames = {f["fieldname"] for f in meta["fields"]}
        self.assertEqual(set(RULE_LIMITS) - fieldnames, set())
        self.assertEqual(meta.get("track_changes"), 1)


class TestZeroMeansDefault(unittest.TestCase):
    def test_12_zero_values_are_treated_as_default_not_rejected(self):
        self.assertEqual(validate_rule_limits({k: 0 for k in RULE_LIMITS}), [])

    def test_13_defaults_are_inside_limits(self):
        from petcare_crm.utils.integration_settings import BUSINESS_RULE_DEFAULTS
        self.assertEqual(validate_rule_limits(BUSINESS_RULE_DEFAULTS), [])
        self.assertEqual(set(BUSINESS_RULE_DEFAULTS) - set(RULE_LIMITS), set())


class TestNoShowMessageUsesUIValue(unittest.TestCase):
    def test_11_result_reports_effective_grace_hours(self):
        from petcare_crm.utils import appointment_no_show as ns
        with patch.object(frappe, "get_all", return_value=[]):
            res = ns.mark_overdue_no_shows(now=SimpleNamespace(date=lambda: date(2026, 12, 20)), grace_hours=3)
        self.assertEqual(res["grace_hours"], 3)


if __name__ == "__main__":
    unittest.main()
