
import logging
import time

from .availability import check_availability
from .normalizer import normalize_event, normalize_stats
from .alert_engine import AlertEngine


logger = logging.getLogger(__name__)


class LiveMonitor:

    def __init__(
        self,
        client,
        poll_interval=10,
        state_path="data/alert_state.json"
    ):
        self.client = client
        self.poll_interval = max(1, poll_interval)
        self.state_path = state_path
        self.engine = AlertEngine(confirmations=2)

        loaded = self.engine.load_state(self.state_path)

        if loaded:
            logger.info("Önceki alarm hafızası yüklendi.")
        else:
            logger.info("Yeni alarm hafızası oluşturulacak.")
            self.save_state()

    def save_state(self):
        try:
            self.engine.save_state(self.state_path)
        except (OSError, TypeError, ValueError):
            logger.exception("Alarm hafızası kaydedilemedi.")

    def get_live_events(self):
        result = self.client.live_events()

        if isinstance(result, dict):
            events = result.get("data", result)

            if isinstance(events, dict):
                events = events.get("events", [])

            if isinstance(events, list):
                logger.info(
                    "API canlı maç listesi: %s maç bulundu.",
                    len(events)
                )
                return events

        if isinstance(result, list):
            logger.info(
                "API canlı maç listesi: %s maç bulundu.",
                len(result)
            )
            return result

        logger.warning(
            "API canlı maç listesi beklenen formatta değil."
        )
        return []

    def process_event(self, raw_event):
        event = normalize_event(raw_event)

        if event is None:
            logger.warning("Bir maçın verisi okunamadı.")
            return []

        event_id = event["event_id"]

        logger.info(
            "Maç kontrol ediliyor: %s - %s | Durum: %s | Dakika: %s",
            event["home"],
            event["away"],
            event["status"],
            event["minute"]
        )

        if event["status"] not in ("live", "inprogress", "in_progress"):
            logger.info(
                "Maç %s atlandı: canlı durum bilgisi uygun değil.",
                event_id
            )
            return []

        if event["minute"] is None:
            logger.info(
                "Maç %s atlandı: dakika bilgisi yok.",
                event_id
            )
            return []

        try:
            # Maç detayındaki has_xg alanını kontrol et.
            try:
                detail = self.client.event_detail(event_id)

                if isinstance(detail, dict):
                    detail_data = detail.get("data", detail)
                else:
                    detail_data = {}

                has_xg = (
                    detail_data.get("has_xg")
                    if isinstance(detail_data, dict)
                    else None
                )

                logger.info(
                    "Maç %s API has_xg bilgisi: %s",
                    event_id,
                    has_xg
                )

            except Exception:
                logger.warning(
                    "Maç %s detay bilgisi alınamadı.",
                    event_id
                )
                has_xg = None

            availability = check_availability(
                self.client,
                event_id
            )

            logger.info(
                "Maç %s veri uygunluğu: %s | has_xg: %s",
                event_id,
                availability["reason"],
                has_xg
            )

            if not availability["available"]:
                return []

            stats = self.client.event_stats(event_id)

            incidents = None

            try:
                incidents = self.client.event_incidents(event_id)
            except Exception:
                logger.warning(
                    "Maç %s: kırmızı kart bilgisi alınamadı.",
                    event_id
                )

            snapshot = normalize_stats(
                event,
                stats,
                raw_incidents=incidents
            )

            if snapshot is None:
                logger.warning(
                    "Maç %s: istatistikler okunamadı.",
                    event_id
                )
                return []

            if not snapshot.xg_measured:
                logger.info(
                    "Maç %s: ölçülmüş xG henüz mevcut değil.",
                    event_id
                )
                return []

            logger.info(
                "Maç %s xG: Ev sahibi %.2f | Deplasman %.2f",
                event_id,
                snapshot.home_xg,
                snapshot.away_xg
            )

            alerts = self.engine.process(snapshot)

            self.save_state()

            if alerts:
                logger.info(
                    "Maç %s için %s alarm doğrulandı.",
                    event_id,
                    len(alerts)
                )
            else:
                logger.info(
                    "Maç %s: alarm koşulları henüz oluşmadı.",
                    event_id
                )

            return alerts

        except Exception:
            logger.exception(
                "Maç işlenemedi: %s",
                event_id
            )
            return []

    def run_once(self):
        try:
            events = self.get_live_events()
        except Exception:
            logger.exception(
                "Canlı maç listesi alınamadı."
            )
            return []

        alerts = []

        for raw_event in events:
            if not isinstance(raw_event, dict):
                continue

            alerts.extend(
                self.process_event(raw_event)
            )

        return alerts

    def run_forever(self):
        logger.info(
            "Canlı maç izleme başladı. Kontrol aralığı: %s saniye",
            self.poll_interval
        )

        while True:
            started = time.monotonic()
            alerts = self.run_once()

            for alert in alerts:
                logger.info("ALARM: %s", alert)

            elapsed = time.monotonic() - started
            sleep_time = max(
                0,
                self.poll_interval - elapsed
            )

            if sleep_time > 0:
                time.sleep(sleep_time)
