
import logging
import os
import time

from .api import BSDClient
from .monitor import LiveMonitor
from .telegram import TelegramNotifier
from .tracker import ResultTracker


logger = logging.getLogger(__name__)


def get_int_env(name, default, minimum=1):
    value = os.getenv(name, str(default))

    try:
        return max(minimum, int(value))
    except (ValueError, TypeError):
        logger.warning(
            "%s geçersiz. Varsayılan değer kullanılacak: %s",
            name,
            default
        )
        return max(minimum, default)


def main():
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s | %(levelname)s | %(message)s"
    )

    api_token = os.getenv("BSD_API_TOKEN")
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")

    base_url = os.getenv(
        "BSD_API_BASE_URL",
        "https://sports.bzzoiro.com/api/v2/"
    )

    poll_interval = get_int_env("POLL_INTERVAL", 10)
    run_duration = get_int_env("RUN_DURATION", 240)
    xg_retry_interval = get_int_env("XG_RETRY_INTERVAL", 120)

    try:
        client = BSDClient(api_token, base_url)

        notifier = TelegramNotifier(
            telegram_token,
            telegram_chat_id
        )

    except ValueError:
        logger.exception(
            "Gerekli yapılandırma eksik veya hatalı."
        )
        return

    # Telegram testi yalnızca elle başlatılan çalıştırmada gönderilir.
    if os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch":
        logger.info("Telegram bağlantı testi başlatılıyor.")

        if notifier.send_test():
            logger.info("Telegram test mesajı başarıyla gönderildi.")
        else:
            logger.error("Telegram test mesajı gönderilemedi.")

    monitor = LiveMonitor(
        client,
        poll_interval=poll_interval,
        xg_retry_interval=xg_retry_interval
    )

    tracker = ResultTracker()

    logger.info(
        "xG alarm sistemi başladı. "
        "Canlı maç kontrolü: %s saniye | "
        "xG tekrar kontrolü: %s saniye | "
        "Çalışma süresi: %s saniye",
        poll_interval,
        xg_retry_interval,
        run_duration
    )

    end_time = time.monotonic() + run_duration

    try:
        while time.monotonic() < end_time:
            started = time.monotonic()

            monitor.run_once()
            alerts = monitor.engine.due_alerts()

            for alert in alerts:
                try:
                    if notifier.send(alert):
                        monitor.engine.mark_sent(alert)
                        monitor.save_state()
                        tracker.record(alert)
                        logger.info(
                            "Alarm gönderildi: %s",
                            alert.get(
                                "market",
                                alert.get("name", "Bilinmiyor")
                            )
                        )
                    else:
                        logger.error(
                            "Alarm gönderilemedi: %s",
                            alert.get("market", "Bilinmiyor")
                        )

                except Exception:
                    logger.exception(
                        "Alarm gönderilirken beklenmeyen hata oluştu."
                    )

            tracker.observe(monitor.last_events)
            tracker.settle(client, monitor.last_events)

            elapsed = time.monotonic() - started
            remaining = end_time - time.monotonic()

            sleep_time = min(
                max(0, poll_interval - elapsed),
                max(0, remaining)
            )

            if sleep_time > 0:
                time.sleep(sleep_time)

    except KeyboardInterrupt:
        logger.info("İzleme kullanıcı tarafından durduruldu.")

    finally:
        client.session.close()
        notifier.session.close()

    logger.info("İzleme süresi tamamlandı.")


if __name__ == "__main__":
    main()
