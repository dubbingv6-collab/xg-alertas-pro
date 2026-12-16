
import time
from urllib.parse import quote

import requests


class BSDClient:

    def __init__(self, token, base_url, timeout=15):

        if not token:
            raise ValueError("BSD_API_TOKEN bulunamadı.")

        if not base_url:
            raise ValueError("BSD_API_BASE_URL bulunamadı.")

        self.base = base_url.rstrip("/") + "/"
        self.timeout = max(1, float(timeout))

        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Token {token}",
            "Accept": "application/json"
        })

    def get(self, path, params=None, attempts=3):

        attempts = max(1, int(attempts))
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

                try:
                    return response.json()
                except ValueError as exc:
                    raise RuntimeError(
                        f"API geçersiz JSON döndürdü: {path}"
                    ) from exc

            except requests.RequestException as exc:
                last_error = exc

                status_code = (
                    exc.response.status_code
                    if exc.response is not None
                    else None
                )

                retryable = (
                    status_code is None
                    or status_code == 429
                    or status_code >= 500
                )

                if not retryable:
                    break

                if attempt + 1 < attempts:
                    time.sleep(min(2 ** attempt, 5))

            except RuntimeError:
                raise

        raise RuntimeError(
            f"API isteği başarısız: {path}: {last_error}"
        )

    @staticmethod
    def safe_event_id(event_id):
        if event_id is None:
            raise ValueError("event_id boş olamaz.")

        return quote(str(event_id), safe="")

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
        event_id = self.safe_event_id(event_id)
        return self.get(f"events/{event_id}/")

    def event_stats(self, event_id):
        event_id = self.safe_event_id(event_id)
        return self.get(f"events/{event_id}/stats/")

    def event_availability(self, event_id):
        event_id = self.safe_event_id(event_id)
        return self.get(f"events/{event_id}/availability/")

    def event_incidents(self, event_id):
        event_id = self.safe_event_id(event_id)
        return self.get(f"events/{event_id}/incidents/")

    def event_lineups(self, event_id):
        event_id = self.safe_event_id(event_id)
        return self.get(f"events/{event_id}/lineups/")

    def event_commentary(self, event_id):
        event_id = self.safe_event_id(event_id)
        return self.get(f"events/{event_id}/commentary/")
