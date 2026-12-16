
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

        values = [
            getattr(snapshot, field, None)
            for field in fields
        ]

        # Eksik veri varsa imza kontrolünü devre dışı bırak.
        if any(value is None for value in values):
            return None

        return tuple(values)

    def process(self, snapshot):
        event_id = str(getattr(snapshot, "event_id", ""))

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
