
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from .alert_engine import AlertEngine


class AlertEngineTest(unittest.TestCase):

    def setUp(self):
        self.engine = AlertEngine(confirmations=2)
        self.snapshot = SimpleNamespace(event_id="TEST-1")

        self.alert = {
            "market": "FT_OVER_2_5",
            "name": "MS 2.5 Üst",
            "event_id": "TEST-1",
            "home": "Home FC",
            "away": "Away FC",
            "minute": 60,
            "score": "1-0"
        }

    @patch("xg_alerts.alert_engine.evaluate_rules")
    def test_alert_requires_two_confirmations(self, mock_rules):
        mock_rules.return_value = [self.alert]

        first = self.engine.process(self.snapshot)
        second = self.engine.process(self.snapshot)

        self.assertEqual(first, [])
        self.assertEqual(len(second), 1)

    @patch("xg_alerts.alert_engine.evaluate_rules")
    def test_alert_is_sent_only_once(self, mock_rules):
        mock_rules.return_value = [self.alert]

        self.engine.process(self.snapshot)
        self.engine.process(self.snapshot)
        third = self.engine.process(self.snapshot)

        self.assertEqual(third, [])

    @patch("xg_alerts.alert_engine.evaluate_rules")
    def test_counter_resets_when_condition_disappears(self, mock_rules):
        mock_rules.side_effect = [
            [self.alert],
            [],
            [self.alert],
            [self.alert]
        ]

        self.assertEqual(self.engine.process(self.snapshot), [])
        self.assertEqual(self.engine.process(self.snapshot), [])
        self.assertEqual(self.engine.process(self.snapshot), [])

        result = self.engine.process(self.snapshot)

        self.assertEqual(len(result), 1)

    @patch("xg_alerts.alert_engine.evaluate_rules")
    def test_different_markets_are_tracked_separately(self, mock_rules):
        second_alert = dict(self.alert)
        second_alert["market"] = "FT_HOME"

        mock_rules.return_value = [
            self.alert,
            second_alert
        ]

        self.engine.process(self.snapshot)
        result = self.engine.process(self.snapshot)

        self.assertEqual(len(result), 2)

    def test_reset_clears_pending_and_sent(self):
        self.engine.pending[("TEST-1", "FT_HOME")] = 1
        self.engine.sent.add(("TEST-1", "FT_DRAW"))

        self.engine.reset_event("TEST-1")

        self.assertEqual(self.engine.pending, {})
        self.assertEqual(self.engine.sent, set())


if __name__ == "__main__":
    unittest.main()
