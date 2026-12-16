
import logging
import requests


logger = logging.getLogger(__name__)


class TelegramNotifier:

    def __init__(self, bot_token, chat_id, timeout=15):
        if not bot_token:
            raise ValueError("TELEGRAM_BOT_TOKEN bulunamadı.")

        if not chat_id:
            raise ValueError("TELEGRAM_CHAT_ID bulunamadı.")

        self.url = (
            f"https://api.telegram.org/bot{bot_token}/sendMessage"
        )
        self.chat_id = chat_id
        self.timeout = timeout
        self.session = requests.Session()

    def format_message(self, alert):
        return (
            "⚽ xG ALARMI\n\n"
            f"🏟 {alert['home']} - {alert['away']}\n"
            f"📊 Piyasa: {alert['name']}\n"
            f"⏱ Dakika: {alert['minute']}\n"
            f"🔢 Skor: {alert['score']}\n\n"
            "📌 Kural koşulları iki kontrolde doğrulandı.\n"
            "⚠️ İstatistiksel sinyal; bahis garantisi değildir."
        )

    def send(self, alert):
        message = self.format_message(alert)

        payload = {
            "chat_id": self.chat_id,
            "text": message
        }

        try:
            response = self.session.post(
                self.url,
                json=payload,
                timeout=self.timeout
            )
            response.raise_for_status()

            result = response.json()

            if not result.get("ok"):
                logger.error("Telegram API mesajı kabul etmedi: %s", result)
                return False

            return True

        except (requests.RequestException, ValueError):
            logger.exception("Telegram mesajı gönderilemedi.")
            return False

    def send_many(self, alerts):
        results = []

        for alert in alerts:
            results.append(self.send(alert))

        return results
