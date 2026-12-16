
import os
import json

from dotenv import load_dotenv

from .api import BSDClient
from .normalizer import normalize_live_event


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

    print("\nAPI ham yanıtı:")

    print(json.dumps(
        result,
        indent=2,
        ensure_ascii=False
    ))

    if isinstance(result, dict):
        events = result.get("events", [])
    elif isinstance(result, list):
        events = result
    else:
        events = []

    print("\nCanlı maç sayısı:", len(events))

    print("\nNormalize edilmiş maçlar:")

    for raw in events:

        event = normalize_live_event(raw)

        if event is not None:
            print(json.dumps(
                event,
                indent=2,
                ensure_ascii=False
            ))


if __name__ == "__main__":
    main()
