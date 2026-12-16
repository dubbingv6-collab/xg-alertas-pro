
import logging
import os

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

    poll_interval = int(
        os.getenv("POLL_INTERVAL", "10")
    )

    client = BSDClient(
        token=api_token,
        base_url=base_url
    )

    notifier = TelegramNotifier(
        bot_token=telegram_token,
        chat_id=telegram_chat_id
    )

    monitor = LiveMonitor(
        client=client,
        poll_interval=poll_interval
    )

    logging.info("xG alarm sistemi başlatılıyor.")

    while True:
        alerts = monitor.run_once()

        if alerts:
            results = notifier.send_many(alerts)

            for alert, success in zip(alerts, results):
                if success:
                    logging.info(
                        "Telegram alarmı gönderildi: %s | %s",
                        alert["home"],
                        alert["market"]
                    )
                else:
                    logging.error(
                        "Telegram alarmı gönderilemedi: %s",
                        alert["market"]
                    )

        import time
        time.sleep(poll_interval)


if __name__ == "__main__":
    main()
