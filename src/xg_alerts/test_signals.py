
import unittest

from xg_alerts.models import MatchSnapshot
from xg_alerts.signals import xg_increase, momentum_value


class SignalsTest(unittest.TestCase):

    def setUp(self):
        self.snapshot = MatchSnapshot(
            event_id="123",
            home="Home",
            away="Away",
            minute=30,
            period="2h",
            home_goals=0,
            away_goals=0,
            home_xg=0.8,
            away_xg=0.5,
            home_sot=3,
            away_sot=2,
            home_shots=7,
            away_shots=6,
            xg_measured=True
        )

    def test_xg_increase_uses_last_15_minutes(self):
        self.snapshot.xg_per_minute = [
            {
                "m": 10,
                "cum_home": 0.20,
                "cum_away": 0.10,
                "estimated": False
            },
            {
                "m": 15,
                "cum_home": 0.30,
                "cum_away": 0.10,
                "estimated": False
            },
            {
                "m": 20,
                "cum_home": 0.50,
                "cum_away": 0.15,
                "estimated": False
            },
            {
                "m": 30,
                "cum_home": 0.80,
                "cum_away": 0.50,
                "estimated": False
            }
        ]

        result = xg_increase(self.snapshot, 15)

        self.assertAlmostEqual(result, 0.90)

    def test_xg_increase_returns_none_without_start_data(self):
        self.snapshot.xg_per_minute = [
            {
                "m": 25,
                "cum_home": 0.50,
                "cum_away": 0.20,
                "estimated": False
            },
            {
                "m": 30,
                "cum_home": 0.70,
                "cum_away": 0.30,
                "estimated": False
            }
        ]

        self.assertIsNone(xg_increase(self.snapshot, 15))

    def test_estimated_rows_are_ignored(self):
        self.snapshot.xg_per_minute = [
            {
                "m": 10,
                "cum_home": 0.20,
                "cum_away": 0.10,
                "estimated": False
            },
            {
                "m": 20,
                "cum_home": 0.50,
                "cum_away": 0.20,
                "estimated": True
            },
            {
                "m": 30,
                "cum_home": 0.80,
                "cum_away": 0.40,
                "estimated": False
            }
        ]

        self.assertIsNone(xg_increase(self.snapshot, 15))

    def test_home_momentum(self):
        self.snapshot.momentum = [
            {"m": 27, "v": 5},
            {"m": 28, "v": 3},
            {"m": 29, "v": -1},
            {"m": 30, "v": 2}
        ]

        self.assertEqual(
            momentum_value(self.snapshot, "home", 5),
            9
        )

    def test_away_momentum(self):
        self.snapshot.momentum = [
            {"m": 27, "v": 5},
            {"m": 28, "v": 3},
            {"m": 29, "v": -1},
            {"m": 30, "v": 2}
        ]

        self.assertEqual(
            momentum_value(self.snapshot, "away", 5),
            -9
        )


if __name__ == "__main__":
    unittest.main()
