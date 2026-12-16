
import json
import os
import time

from .rules import evaluate_rules


class AlertEngine:

    TERMINAL_STATUSES = {
        "finished",
        "full_time",
        "ft",
        "ended",
        "after_extra_time",
        "after_penalties",
        "cancelled",
        "canceled",
        "abandoned",
        "postponed"
    }

    def __init__(self, confirmations=2):
        self.confirmations = max(1, confirmations)
        self.pending = {}
        self.sent = set()
        self.last_signatures = {}
        # Doğrulanmış ama henüz Telegram'a ulaşmamış alarmlar.
        self.outbox = {}

    def due_alerts(self, max_age=180):
        """Gönderilmeyi bekleyen alarmlar. Bayatlayanlar atılır."""
        now = time.time()

        for key, item in list(self.outbox.items()):
            if now - item["created"] > max_age:
                del self.outbox[key]

        return [item["alert"] for item in self.outbox.values()]

    def mark_sent(self, alert):
        self.outbox.pop(
            (str(alert.get("event_id")), alert.get("market")),
            None
        )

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

        for field in required_fields:
            if not hasattr(snapshot, field):
                return None
            if getattr(snapshot, field) is None:
                return None

        return tuple(
            getattr(snapshot, field, None)
            for field in fields
        )

    def process(self, snapshot):
        event_id = str(getattr(snapshot, "event_id", "") or "")

        if not event_id:
            return []

        status = str(
            getattr(snapshot, "status", "") or ""
        ).strip().lower().replace("-", "_").replace(" ", "_")

        if status in self.TERMINAL_STATUSES:
            self.reset_event(event_id)
            return []

        signature = self.snapshot_signature(snapshot)

        if signature is not None:
            if self.last_signatures.get(event_id) == signature:
                return []

            self.last_signatures[event_id] = signature

        alerts = evaluate_rules(snapshot)

        current_matches = set()

        for alert in alerts:
            market = alert.get("market")
            if market:
                current_matches.add((event_id, market))

        # Artık oluşmayan alarm koşullarının sayaçlarını temizle.
        for key in list(self.pending):
            if key[0] == event_id and key not in current_matches:
                del self.pending[key]

        confirmed = []

        for alert in alerts:
            market = alert.get("market")

            if not market:
                continue

            key = (event_id, market)

            # Daha önce gönderilmiş aynı alarmı tekrar gönderme.
            if key in self.sent:
                continue

            self.pending[key] = self.pending.get(key, 0) + 1

            if self.pending[key] >= self.confirmations:
                confirmed.append(alert)
                self.sent.add(key)
                self.outbox[key] = {
                    "alert": alert,
                    "created": time.time()
                }
                del self.pending[key]

        return confirmed

    def save_state(self, file_path):
        state = {
            "version": 1,
            "outbox": list(self.outbox.values()),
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

            raw_pending = state.get("pending", [])
            raw_sent = state.get("sent", [])
            raw_signatures = state.get("last_signatures", {})

            if not isinstance(raw_pending, list):
                return False

            if not isinstance(raw_sent, list):
                return False

            if not isinstance(raw_signatures, dict):
                return False

            for item in raw_pending:
                if not isinstance(item, dict):
                    continue

                event_id = str(item.get("event_id") or "")
                market = str(item.get("market") or "")

                try:
                    count = int(item.get("count", 0))
                except (TypeError, ValueError):
                    continue

                if event_id and market and count > 0:
                    pending[(event_id, market)] = min(
                        count,
                        self.confirmations - 1
                    )

            for item in raw_sent:
                if not isinstance(item, dict):
                    continue

                event_id = str(item.get("event_id") or "")
                market = str(item.get("market") or "")

                if event_id and market:
                    sent.add((event_id, market))

            for event_id, signature in raw_signatures.items():
                if isinstance(signature, list):
                    signatures[str(event_id)] = tuple(signature)

            self.pending = pending
            self.sent = sent
            self.last_signatures = signatures
            self.outbox = {
                (
                    str(item["alert"]["event_id"]),
                    item["alert"]["market"]
                ): item
                for item in state.get("outbox", [])
            }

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

        self.sent = {
            key for key in self.sent
            if key[0] != event_id
        }

        self.last_signatures.pop(event_id, None)

    def reset(self):
        self.pending.clear()
        self.sent.clear()
        self.last_signatures.clear()
        self.outbox.clear()
