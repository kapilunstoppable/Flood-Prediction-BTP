import unittest
from datetime import datetime

import numpy as np

from src.flood_risk import Thresholds, classify_level, first_threshold_crossing
from src.model_evaluation import threshold_event_metrics


class ReleaseChecks(unittest.TestCase):
    def test_nonfinite_levels_do_not_create_alerts(self):
        limits = Thresholds(84.54, 85.54, verified_for_station=True)
        for value in (np.nan, np.inf, -np.inf):
            self.assertEqual(classify_level(value, limits)["category"], "UNCONFIGURED")
            self.assertIsNone(first_threshold_crossing([(datetime(2026, 1, 1), value)], limits))

    def test_inverted_thresholds_cannot_produce_normal_category(self):
        limits = Thresholds(86, 85, verified_for_station=True)
        self.assertEqual(classify_level(82, limits)["category"], "UNCONFIGURED")
        self.assertIsNone(first_threshold_crossing([(datetime(2026, 1, 1), 87)], limits))

    def test_f1_is_zero_when_all_exceedances_are_missed(self):
        scores = threshold_event_metrics([86, 82], [82, 82], 85.54, "danger")
        self.assertEqual(scores["danger_f1"], 0)

    def test_f1_is_undefined_when_there_are_no_positive_cases(self):
        scores = threshold_event_metrics([82], [82], 85.54, "danger")
        self.assertIsNone(scores["danger_f1"])
