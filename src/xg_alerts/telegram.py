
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
        self.timeout = max(1, float(timeout))
        self.session = requests.Session()

    def _send_text(self, message):
        try:
            payload = {
                "chat_id": self.chat_id,
                "text": message
            }

            response = self.session.post(
                self.url,
                json=payload,
                timeout=self.timeout
            )

            response.raise_for_status()
            result = response.json()

            if not isinstance(result, dict):
                logger.error("Telegram API geçersiz yanıt döndürdü.")
                return False

            if result.get("ok") is not True:
                logger.error(
                    "Telegram mesajı kabul edilmedi: %s",
                    result.get("description", "Bilinmeyen hata")
                )
                return False

            logger.info("Telegram mesajı başarıyla gönderildi.")
            return True

        except (requests.RequestException, ValueError, TypeError):
            logger.exception("Telegram mesajı gönderilemedi.")
            return False

    def send_test(self):
        return self._send_text(
            "✅ xG ALERTS TEST\n\n"
            "Telegram bağlantısı başarılı.\n"
            "Sistem mesaj gönderebiliyor."
        )

    def format_message(self, alert):
        message = (
            "⚽ xG ALARMI\n\n"
            f"🏟 {alert.get('home', 'Bilinmiyor')} - "
            f"{alert.get('away', 'Bilinmiyor')}\n"
            f"📊 Piyasa: {alert.get('name', 'Bilinmiyor')}\n"
            f"⏱ Dakika: {alert.get('minute', '-')}\n"
            f"🔢 Skor: {alert.get('score', '-')}\n\n"
            "📌 Kural koşulları iki farklı veri kontrolünde doğrulandı.\n"
            "⚠️ İstatistiksel sinyal; bahis garantisi değildir."
        )

        if len(message) > 4000:
            message = message[:3990] + "..."

        return message

    def send(self, alert):
        return self._send_text(self.format_message(alert))

    def send_many(self, alerts):
        return [self.send(alert) for alert in alerts]
