
import time
import requests


class BSDClient:

    def __init__(self, token, base_url, timeout=15):

        if not token:
            raise ValueError("BSD_API_TOKEN bulunamadı.")

        self.base = base_url.rstrip("/") + "/"
        self.timeout = timeout

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Token {token}",
            "Accept": "application/json"
        })

    def get(self, path, params=None, attempts=3):

        url = self.base + path.lstrip("/")
        last_error = None

        for attempt in range(attempts):
            try:
                response = self.session.get(
                    url,
                    params=params,
                    timeout=self.timeout
                )

                response.raise_for_status()
                return response.json()

            except (requests.RequestException, ValueError) as exc:
                last_error = exc

                if attempt + 1 < attempts:
                    time.sleep(min(2 ** attempt, 5))

        raise RuntimeError(
            f"API isteği başarısız: {path}: {last_error}"
        )

    def events(self, **filters):
        return self.get(
            "events/",
            params=filters or None
        )

    def live_events(self, **filters):
        return self.get(
            "events/live/",
            params=filters or None
        )

    def event_detail(self, event_id):
        return self.get(f"events/{event_id}/")

    def event_stats(self, event_id):
        return self.get(f"events/{event_id}/stats/")

    def event_availability(self, event_id):
        return self.get(f"events/{event_id}/availability/")

    def event_incidents(self, event_id):
        return self.get(f"events/{event_id}/incidents/")

    def event_lineups(self, event_id):
        return self.get(f"events/{event_id}/lineups/")

    def event_commentary(self, event_id):
        return self.get(f"events/{event_id}/commentary/")
