
import unittest

from .models import MatchSnapshot
from .rules import evaluate_rules


class RulesTest(unittest.TestCase):

    def make_snapshot(self, **overrides):
        data = {
            "event_id": "TEST-1",
            "home": "Home FC",
            "away": "Away FC",
            "minute": 35,
            "period": "1h",
            "home_goals": 0,
            "away_goals": 0,
            "home_xg": 0.45,
            "away_xg": 0.30,
            "home_sot": 2,
            "away_sot": 1,
            "home_shots": 5,
            "away_shots": 3,
            "xg_measured": True,
            "red_card": False,
            "first_half_home_xg": 0.45,
            "first_half_away_xg": 0.30,
            "first_half_xg_measured": True,
            "first_half_home_sot": None,
            "first_half_away_sot": None,
            "first_half_home_shots": None,
            "first_half_away_shots": None,
            "momentum": [
                {"m": 31, "v": 5},
                {"m": 32, "v": 6},
                {"m": 33, "v": 7},
                {"m": 34, "v": 8},
                {"m": 35, "v": 9},
            ],
            "xg_per_minute": [
                {
                    "m": 20,
                    "xg_home": 0.1,
                    "xg_away": 0.1,
                    "cum_home": 0.1,
                    "cum_away": 0.1,
                    "estimated": False
                },
                {
                    "m": 35,
                    "xg_home": 0.45,
                    "xg_away": 0.30,
                    "cum_home": 0.45,
                    "cum_away": 0.30,
                    "estimated": False
                }
            ],
            "shotmap": [
                {
                    "home": True,
                    "min": 10,
                    "player_id": 1,
                    "type": "save",
                    "xg": 0.20,
                    "xg_estimated": False
                },
                {
                    "home": True,
                    "min": 20,
                    "player_id": 2,
                    "type": "goal",
                    "xg": 0.30,
                    "xg_estimated": False
                },
                {
                    "home": False,
                    "min": 25,
                    "player_id": 3,
                    "type": "save",
                    "xg": 0.18,
                    "xg_estimated": False
                }
            ],
            "status": "live"
        }

        data.update(overrides)
        return MatchSnapshot(**data)

    def test_missing_xg_does_not_crash(self):
        snapshot = self.make_snapshot(
            home_xg=None,
            xg_measured=False
        )

        alerts = evaluate_rules(snapshot)

        self.assertIsInstance(alerts, list)

    def test_non_live_match_is_ignored(self):
        snapshot = self.make_snapshot(status="finished")

        self.assertEqual(evaluate_rules(snapshot), [])

    def test_missing_minute_is_ignored(self):
        snapshot = self.make_snapshot(minute=None)

        self.assertEqual(evaluate_rules(snapshot), [])

    def test_alerts_have_required_fields(self):
        snapshot = self.make_snapshot()

        for alert in evaluate_rules(snapshot):
            self.assertIn("market", alert)
            self.assertIn("event_id", alert)
            self.assertIn("minute", alert)

    def test_red_card_blocks_under_market(self):
        snapshot = self.make_snapshot(
            minute=40,
            period="2h",
            home_goals=0,
            away_goals=0,
            home_xg=0.20,
            away_xg=0.20,
            xg_measured=True,
            red_card=True,
            first_half_xg_measured=False,
            momentum=[
                {"m": 30, "v": 0},
                {"m": 35, "v": 0},
                {"m": 40, "v": 0}
            ],
            xg_per_minute=[
                {
                    "m": 30,
                    "cum_home": 0.20,
                    "cum_away": 0.20,
                    "estimated": False
                },
                {
                    "m": 40,
                    "cum_home": 0.20,
                    "cum_away": 0.20,
                    "estimated": False
                }
            ]
        )

        alerts = evaluate_rules(snapshot)

        self.assertNotIn(
            "FT_UNDER_2_5",
            [alert["market"] for alert in alerts]
        )


if __name__ == "__main__":
    unittest.main()
