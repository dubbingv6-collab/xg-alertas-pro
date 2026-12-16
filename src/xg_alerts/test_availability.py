
import os

from dotenv import load_dotenv

from .api import BSDClient
from .availability import check_availability


def main():

    load_dotenv()

    token = os.getenv("BSD_API_TOKEN")

    base_url = os.getenv(
        "BSD_API_BASE",
        "https://sports.bzzoiro.com/api/v2"
    )

    event_id = os.getenv("TEST_EVENT_ID")

    if not event_id:
        print("TEST_EVENT_ID tanımlanmamış.")
        print("Canlı bir maç ID'si gerekiyor.")
        return

    client = BSDClient(token, base_url)

    print("Availability kontrolü başlıyor...")

    result = check_availability(
        client,
        event_id
    )

    print("\nSonuç:")
    print(result)


if __name__ == "__main__":
    main()
