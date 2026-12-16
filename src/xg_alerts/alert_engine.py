
from .rules import evaluate_rules


class AlertEngine:

    def __init__(self, confirmations=2):
        self.confirmations = max(1, confirmations)
        self.pending = {}
        self.sent = set()
        self.last_signatures = {}

    def snapshot_signature(self, snapshot):
        return (
            snapshot.minute,
            snapshot.period,
            snapshot.home_goals,
            snapshot.away_goals,
            snapshot.home_xg,
            snapshot.away_xg,
            snapshot.home_sot,
            snapshot.away_sot,
            snapshot.home_shots,
            snapshot.away_shots,
            snapshot.red_card
        )

    def process(self, snapshot):
        event_id = str(snapshot.event_id)
        signature = self.snapshot_signature(snapshot)

        # Aynı veri tekrar geldiyse onay sayısını artırma.
        if self.last_signatures.get(event_id) == signature:
            return []

        self.last_signatures[event_id] = signature

        alerts = evaluate_rules(snapshot)

        current_matches = {
            (event_id, alert["market"])
            for alert in alerts
        }

        # Koşulu kaybolan bekleyen alarmları sıfırla.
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
