
import json
import os

from .rules import evaluate_rules


class AlertEngine:

    def __init__(self, confirmations=2):
        self.confirmations = max(1, confirmations)
        self.pending = {}
        self.sent = set()
        self.last_signatures = {}

    def snapshot_signature(self, snapshot):
        fields = (
            "minute",
            "period",
            "home_goals",
            "away_goals",
            "home_xg",
            "away_xg",
            "home_sot",
            "away_sot",
            "home_shots",
            "away_shots",
            "red_card"
        )

        required_fields = fields[:-1]

        if any(
            not hasattr(snapshot, field)
            or getattr(snapshot, field) is None
            for field in required_fields
        ):
            return None

        values = [
            getattr(snapshot, field, None)
            for field in fields
        ]

        return tuple(values)

    def process(self, snapshot):
        event_id = str(getattr(snapshot, "event_id", ""))

        if not event_id:
            return []

        signature = self.snapshot_signature(snapshot)

        if signature is not None:
            if self.last_signatures.get(event_id) == signature:
                return []

            self.last_signatures[event_id] = signature

        alerts = evaluate_rules(snapshot)

        current_matches = {
            (event_id, alert["market"])
            for alert in alerts
        }

        for key in list(self.pending):
            if key[0] == event_id and key not in current_matches:
                del self.pending[key]

        confirmed = []

        for alert in alerts:
            key = (event_id, alert["market"])

            if key in self.sent:
                continue

            self.pending[key] = self.pending.get(key, 0) + 1

            if self.pending[key] >= self.confirmations:
                confirmed.append(alert)
                self.sent.add(key)
                del self.pending[key]

        return confirmed

    def save_state(self, file_path):
        state = {
            "version": 1,
            "pending": [
                {
                    "event_id": event_id,
                    "market": market,
                    "count": count
                }
                for (event_id, market), count in self.pending.items()
            ],
            "sent": [
                {
                    "event_id": event_id,
                    "market": market
                }
                for event_id, market in self.sent
            ],
            "last_signatures": {
                event_id: list(signature)
                for event_id, signature in self.last_signatures.items()
            }
        }

        directory = os.path.dirname(file_path)

        if directory:
            os.makedirs(directory, exist_ok=True)

        temporary_path = file_path + ".tmp"

        with open(temporary_path, "w", encoding="utf-8") as file:
            json.dump(state, file, ensure_ascii=False)

        os.replace(temporary_path, file_path)

    def load_state(self, file_path):
        if not os.path.exists(file_path):
            return False

        try:
            with open(file_path, "r", encoding="utf-8") as file:
                state = json.load(file)

            if not isinstance(state, dict):
                return False

            if state.get("version") != 1:
                return False

            pending = {}
            sent = set()
            signatures = {}

            for item in state.get("pending", []):
                event_id = str(item["event_id"])
                market = str(item["market"])
                count = int(item["count"])

                if count > 0:
                    pending[(event_id, market)] = min(
                        count,
                        self.confirmations - 1
                    )

            for item in state.get("sent", []):
                sent.add((
                    str(item["event_id"]),
                    str(item["market"])
                ))

            for event_id, signature in state.get(
                "last_signatures", {}
            ).items():
                if isinstance(signature, list):
                    signatures[str(event_id)] = tuple(signature)

            self.pending = pending
            self.sent = sent
            self.last_signatures = signatures

            return True

        except (
            OSError,
            ValueError,
            TypeError,
            KeyError
        ):
            return False

    def reset_event(self, event_id):
        event_id = str(event_id)

        for key in list(self.pending):
            if key[0] == event_id:
                del self.pending[key]

        for key in list(self.sent):
            if key[0] == event_id:
                self.sent.remove(key)

        self.last_signatures.pop(event_id, None)

    def reset(self):
        self.pending.clear()
        self.sent.clear()
        self.last_signatures.clear()
