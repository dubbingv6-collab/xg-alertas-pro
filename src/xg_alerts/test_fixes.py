import os
import tempfile
import unittest
from unittest.mock import patch

from .alert_engine import AlertEngine
from .models import MatchSnapshot
from .report import build_report
from .rules import evaluate_rules
from .tracker import ResultTracker


def snapshot(**changes):
    data = dict(
        event_id="1", home="A", away="B", minute=60, period="2h",
        home_goals=1, away_goals=0, home_xg=0.3, away_xg=0.8,
        home_sot=1, away_sot=4, home_shots=3, away_shots=9,
        xg_measured=True, red_card=False, status="live",
        momentum=[{"m": m, "v": -1} for m in range(46, 61)]
    )
    data.update(changes)
    return MatchSnapshot(**data)


def markets(s):
    return [alert["market"] for alert in evaluate_rules(s)]


ALERT = {"event_id": "1", "market": "FT_HOME", "name": "MS1"}


class Client:
    def __init__(self, status, home, away):
        self.detail = {"status": status, "home_score": home,
                       "away_score": away}

    def event_detail(self, event_id):
        return self.detail


class BttsNoTest(unittest.TestCase):

    def test_scoring_side_is_ignored(self):
        self.assertNotIn("BTTS_NO", markets(snapshot()))

    def test_blank_side_triggers(self):
        s = snapshot(home_goals=0, away_goals=1)
        self.assertIn("BTTS_NO", markets(s))


class OutboxTest(unittest.TestCase):

    @patch("xg_alerts.alert_engine.evaluate_rules", return_value=[ALERT])
    def test_unsent_alert_survives_restart(self, _):
        engine = AlertEngine(confirmations=1)
        engine.process(snapshot())
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "state.json")
            engine.save_state(path)
            restored = AlertEngine()
            self.assertTrue(restored.load_state(path))
        self.assertEqual(restored.due_alerts(), [ALERT])
        restored.mark_sent(ALERT)
        self.assertEqual(restored.due_alerts(), [])

    def test_stale_alert_is_dropped(self):
        engine = AlertEngine()
        engine.outbox[("1", "FT_HOME")] = {"alert": ALERT, "created": 0}
        self.assertEqual(engine.due_alerts(), [])


class TrackerTest(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tracker = ResultTracker(os.path.join(folder.name, "log.json"))

    def test_full_time_result(self):
        self.tracker.record(ALERT)
        self.tracker.settle(Client("finished", 2, 0), [])
        self.assertEqual(self.tracker.rows[0]["result"], "won")
        self.assertIn("%100", build_report(self.tracker.rows))

    def test_running_match_stays_open(self):
        self.tracker.record(ALERT)
        self.tracker.settle(Client("live", 2, 0), [])
        self.assertIsNone(self.tracker.rows[0]["result"])

    def test_half_time_result(self):
        self.tracker.record({**ALERT, "market": "HT_HOME"})
        self.tracker.observe([{
            "id": "1", "status": "inprogress", "period": "HT",
            "home_score": 0, "away_score": 0
        }])
        self.assertEqual(self.tracker.rows[0]["result"], "lost")


if __name__ == "__main__":
    unittest.main()
