
import unittest

from xg_alerts.normalizer import normalize_stats


class NormalizerTest(unittest.TestCase):

    def setUp(self):
        self.event = {
            "event_id": "123",
            "home": "Home",
            "away": "Away",
            "minute": 35,
            "period": "1h",
            "status": "live",
            "home_goals": 0,
            "away_goals": 0
        }

        self.stats = {
            "data": {
                "stats": {
                    "home": {
                        "xg": {
                            "actual": 0.8,
                            "estimated": False
                        }
                    },
                    "away": {
                        "xg": {
                            "actual": 0.4,
                            "estimated": False
                        }
                    },
                    "first_half": {
                        "home": {
                            "xg": {
                                "actual": 0.8,
                                "estimated": False
                            }
                        },
                        "away": {
                            "xg": {
                                "actual": 0.4,
                                "estimated": False
                            }
                        }
                    }
                },
                "shotmap": []
            }
        }

    def test_measured_xg_is_normalized(self):
        snapshot = normalize_stats(self.event, self.stats)

        self.assertTrue(snapshot.xg_measured)
        self.assertEqual(snapshot.home_xg, 0.8)
        self.assertEqual(snapshot.away_xg, 0.4)

    def test_missing_incidents_means_unknown_red_card(self):
        snapshot = normalize_stats(self.event, self.stats)

        self.assertIsNone(snapshot.red_card)

    def test_empty_incidents_means_no_red_card(self):
        incidents = {
            "data": {
                "incidents": []
            }
        }

        snapshot = normalize_stats(
            self.event,
            self.stats,
            raw_incidents=incidents
        )

        self.assertIs(snapshot.red_card, False)

    def test_red_card_is_detected(self):
        incidents = {
            "data": {
                "incidents": [
                    {"type": "red_card"}
                ]
            }
        }

        snapshot = normalize_stats(
            self.event,
            self.stats,
            raw_incidents=incidents
        )

        self.assertIs(snapshot.red_card, True)

    def test_estimated_xg_is_not_accepted(self):
        stats = {
            "data": {
                "stats": {
                    "home": {
                        "xg": {
                            "actual": 1.2,
                            "estimated": True
                        }
                    },
                    "away": {
                        "xg": {
                            "actual": 0.5,
                            "estimated": False
                        }
                    }
                }
            }
        }

        snapshot = normalize_stats(self.event, stats)

        self.assertFalse(snapshot.xg_measured)
        self.assertIsNone(snapshot.home_xg)


if __name__ == "__main__":
    unittest.main()
