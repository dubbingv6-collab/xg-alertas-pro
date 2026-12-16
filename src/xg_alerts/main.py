
import logging
import os
import time

from .api import BSDClient
from .monitor import LiveMonitor
from .telegram import TelegramNotifier


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s"
    )

    api_token = os.getenv("BSD_API_TOKEN")
    telegram_token = os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = os.getenv("TELEGRAM_CHAT_ID")

    base_url = os.getenv(
        "BSD_API_BASE_URL",
        "https://api.besoccerdata.com/api/v2/"
    )

    poll_interval = int(os.getenv("POLL_INTERVAL", "10"))
    run_duration = int(os.getenv("RUN_DURATION", "240"))

    client = BSDClient(api_token, base_url)
    notifier = TelegramNotifier(
        telegram_token,
        telegram_chat_id
    )

    monitor = LiveMonitor(
        client,
        poll_interval=poll_interval
    )

    logging.info("xG alarm sistemi başladı.")

    end_time = time.monotonic() + run_duration

    while time.monotonic() < end_time:
        started = time.monotonic()

        alerts = monitor.run_once()

        for alert in alerts:
            if notifier.send(alert):
                logging.info(
                    "Alarm gönderildi: %s",
                    alert["market"]
                )

        elapsed = time.monotonic() - started
        remaining = end_time - time.monotonic()

        if remaining > 0:
            time.sleep(min(
                max(1, poll_interval - elapsed),
                remaining
            ))

    logging.info("İzleme süresi tamamlandı.")


if __name__ == "__main__":
    main()
