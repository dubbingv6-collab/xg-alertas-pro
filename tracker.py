"""Gönderilen alarmları kaydeder ve maç bitince sonuçlandırır."""

import json
import logging
import os
import time

from .normalizer import normalize_event, unwrap

logger = logging.getLogger(__name__)

FINISHED = {"finished", "full_time", "ft", "ended"}
# Uzatma skorları 90 dakika bahsini yanıltacağı için sayılmaz.
VOID = {
    "after_extra_time", "after_penalties",
    "cancelled", "canceled", "abandoned", "postponed"
}
HALF_TIME = {"ht", "halftime", "half_time"}
FIRST_HALF = {"1h", "first_half", "1", "first"}

FULL_TIME_MARKETS = {
    "BTTS_YES": lambda h, a: h > 0 and a > 0,
    "BTTS_NO": lambda h, a: h == 0 or a == 0,
    "FT_HOME": lambda h, a: h > a,
    "FT_DRAW": lambda h, a: h == a,
    "FT_AWAY": lambda h, a: h < a,
    "FT_OVER_2_5": lambda h, a: h + a >= 3,
    "FT_UNDER_2_5": lambda h, a: h + a <= 2,
}
HALF_TIME_MARKETS = {
    "HT_OVER_0_5": lambda h, a: h + a >= 1,
    "HT_OVER_1_5": lambda h, a: h + a >= 2,
    "HT_HOME": lambda h, a: h > a,
    "HT_DRAW": lambda h, a: h == a,
    "HT_AWAY": lambda h, a: h < a,
}


def _key(value):
    return str(value or "").strip().lower().replace("-", "_").replace(" ", "_")


class ResultTracker:

    def __init__(self, path="data/alert_log.json", check_interval=120,
                 give_up_after=2 * 86400):
        self.path = path
        self.check_interval = check_interval
        self.give_up_after = give_up_after
        self.next_check = {}
        self.rows = load_rows(path)

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            with open(self.path + ".tmp", "w", encoding="utf-8") as file:
                json.dump(self.rows, file, ensure_ascii=False, indent=1)
            os.replace(self.path + ".tmp", self.path)
        except OSError:
            logger.exception("Alarm kaydı yazılamadı.")

    def record(self, alert):
        self.rows.append({
            **alert,
            "sent_at": time.time(),
            "ht_score": None,
            "final_score": None,
            "result": None
        })
        self.save()

    def open_rows(self):
        return [row for row in self.rows if row["result"] is None]

    def observe(self, raw_events):
        """Canlı listeden ilk yarı sonuçlarını yakalar."""
        events = {}
        for raw in raw_events:
            event = normalize_event(raw)
            if event:
                events[event["event_id"]] = event

        changed = False
        for row in self.open_rows():
            rule = HALF_TIME_MARKETS.get(row["market"])
            event = events.get(str(row["event_id"]))
            if not rule or not event:
                continue

            h, a = event["home_goals"], event["away_goals"]
            if h is None or a is None:
                continue

            period = _key(event["period"])
            if period in HALF_TIME or _key(event["status"]) in HALF_TIME:
                row["ht_score"] = f"{h}-{a}"
                row["result"] = "won" if rule(h, a) else "lost"
                changed = True
            # Üst bahsi devre bitmeden de kazanılmış olabilir.
            elif (period in FIRST_HALF
                  and row["market"].startswith("HT_OVER")
                  and rule(h, a)):
                row["result"] = "won"
                changed = True

        if changed:
            self.save()

    def settle(self, client, raw_events):
        """Canlı listeden çıkan maçların son skorunu sorgular."""
        live = set()
        for raw in raw_events:
            event = normalize_event(raw)
            if event and _key(event["status"]) not in FINISHED | VOID:
                live.add(event["event_id"])

        waiting = {}
        for row in self.open_rows():
            waiting.setdefault(str(row["event_id"]), []).append(row)

        changed = False
        for event_id, rows in waiting.items():
            if time.time() - rows[0]["sent_at"] > self.give_up_after:
                for row in rows:
                    row["result"] = "unknown"
                changed = True
                continue

            if event_id in live:
                continue

            if time.monotonic() < self.next_check.get(event_id, 0):
                continue
            self.next_check[event_id] = time.monotonic() + self.check_interval

            try:
                detail = unwrap(client.event_detail(event_id))
                event = normalize_event({"id": event_id, **detail})
            except Exception:
                logger.warning("Maç %s sonucu alınamadı.", event_id)
                continue

            status = _key(event["status"])
            h, a = event["home_goals"], event["away_goals"]

            if status not in FINISHED | VOID:
                continue

            for row in rows:
                rule = FULL_TIME_MARKETS.get(row["market"])
                # İlk yarı skoru yakalanamadıysa tahmin yürütülmez.
                if status in VOID or not rule or h is None or a is None:
                    row["result"] = "unknown"
                else:
                    row["final_score"] = f"{h}-{a}"
                    row["result"] = "won" if rule(h, a) else "lost"
            changed = True

        if changed:
            self.save()


def load_rows(path):
    try:
        with open(path, encoding="utf-8") as file:
            rows = json.load(file)
        return rows if isinstance(rows, list) else []
    except (OSError, ValueError):
        return []
