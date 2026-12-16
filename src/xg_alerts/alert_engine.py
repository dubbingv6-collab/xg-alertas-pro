
from .rules import evaluate_rules


class AlertEngine:

    def __init__(self, confirmations=2):
        self.confirmations = confirmations
        self.pending = {}
        self.sent = set()

    def process(self, snapshot):
        alerts = evaluate_rules(snapshot)

        current_matches = {
            (snapshot.event_id, alert["market"])
            for alert in alerts
        }

        # Artık koşulu sağlamayan bekleyen alarmları sıfırla.
        for key in list(self.pending):
            if key[0] == snapshot.event_id and key not in current_matches:
                del self.pending[key]

        confirmed = []

        for alert in alerts:
            key = (snapshot.event_id, alert["market"])

            # Aynı maç/piyasa için daha önce alarm gönderildiyse atla.
            if key in self.sent:
                continue

            self.pending[key] = self.pending.get(key, 0) + 1

            if self.pending[key] >= self.confirmations:
                confirmed.append(alert)
                self.sent.add(key)
                del self.pending[key]

        return confirmed

    def reset_event(self, event_id):
        for key in list(self.pending):
            if key[0] == str(event_id):
                del self.pending[key]

        for key in list(self.sent):
            if key[0] == str(event_id):
                self.sent.remove(key)

    def reset(self):
        self.pending.clear()
        self.sent.clear()
