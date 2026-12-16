
import os
import json
from dotenv import load_dotenv
from .api import BSDClient


def main():
    load_dotenv()

    token = os.getenv("BSD_API_TOKEN")
    base_url = os.getenv(
        "BSD_API_BASE",
        "https://sports.bzzoiro.com/api/v2"
    )

    client = BSDClient(token, base_url)

    print("BSD API bağlantısı deneniyor...")

    result = client.live_events()

    print("Bağlantı başarılı!")
    print("API yanıtının tamamı:")

    print(json.dumps(
        result,
        indent=2,
        ensure_ascii=False
    ))


if __name__ == "__main__":
    main()
    
