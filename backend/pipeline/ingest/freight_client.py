"""HTTP client for the partner billing API (D-39): /v1/freight_invoices and /v1/carriers.

- X-API-Key from PARTNER_API_KEY; base URL from PARTNER_API_URL.
- 429: wait for Retry-After, then retry. 503 (and 502/504, timeouts, dropped connections):
  exponential backoff with jitter. Attempts are capped per request.
- The first page of a cursor walk is slow, so it gets a longer timeout.
"""

import logging
import random
import time
from collections.abc import Callable, Iterator

import httpx

log = logging.getLogger("kestrel.freight")

FIRST_PAGE_TIMEOUT = 30.0
PAGE_TIMEOUT = 10.0
MAX_ATTEMPTS = 8
BACKOFF_BASE = 0.5
BACKOFF_CAP = 8.0
RETRY_AFTER_CAP = 30.0


class FreightError(Exception):
    pass


class FreightAuthError(FreightError):
    """The partner API rejected the key (401/403): retrying will not help."""


class FreightUnavailable(FreightError):
    """Still failing after the capped number of attempts."""


class FreightClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        *,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        jitter: Callable[[float, float], float] = random.uniform,
        max_attempts: int = MAX_ATTEMPTS,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.http = client or httpx.Client()
        self.sleep = sleep
        self.jitter = jitter
        self.max_attempts = max_attempts
        self.requests = 0  # every HTTP attempt, retries included
        self.retries = {"429": 0, "5xx": 0, "network": 0}
        self.waited = 0.0  # seconds spent in Retry-After waits and backoff

    def _wait(self, seconds: float, kind: str, path: str = "", reason: str = "") -> None:
        # path and reason only: never the URL's query, the headers or the key
        log.info("retry %s reason=%r wait_s=%.1f", path, reason, seconds)
        self.retries[kind] += 1
        self.waited += seconds
        self.sleep(seconds)

    def _get(self, path: str, params: dict, timeout: float) -> dict:
        last = "no attempt made"
        for attempt in range(self.max_attempts):
            self.requests += 1
            try:
                r = self.http.get(
                    f"{self.base_url}{path}",
                    params=params,
                    headers={"X-API-Key": self.api_key},
                    timeout=timeout,
                )
            except (httpx.TimeoutException, httpx.TransportError) as e:
                last = f"{type(e).__name__}"
                self._wait(self._backoff(attempt), "network", path, last)
                continue
            if r.status_code == 200:
                return r.json()
            if r.status_code in (401, 403):
                raise FreightAuthError("the partner API rejected PARTNER_API_KEY")
            if r.status_code == 429:
                last = "429 rate limited"
                self._wait(self._retry_after(r), "429", path, last)
                continue
            if r.status_code in (502, 503, 504):
                last = f"{r.status_code} unavailable"
                self._wait(self._backoff(attempt), "5xx", path, last)
                continue
            raise FreightError(f"{path} returned {r.status_code}: {r.text[:200]}")
        raise FreightUnavailable(
            f"{path} still failing after {self.max_attempts} attempts ({last})"
        )

    def _retry_after(self, r: httpx.Response) -> float:
        try:
            wait = float(r.headers.get("Retry-After", "1"))
        except ValueError:
            wait = 1.0
        return min(max(wait, 0.0), RETRY_AFTER_CAP)

    def _backoff(self, attempt: int) -> float:
        return min(BACKOFF_CAP, BACKOFF_BASE * 2**attempt) + self.jitter(0, BACKOFF_BASE)

    def carriers(self) -> list[dict]:
        return self._get("/v1/carriers", {}, PAGE_TIMEOUT)["data"]

    def pages(self, cursor: str | None = None) -> Iterator[tuple[list[dict], str | None]]:
        """(invoices, next_cursor) per page, from `cursor` (None = the start) to the end."""
        while True:
            params = {"limit": 200, **({"cursor": cursor} if cursor else {})}
            timeout = PAGE_TIMEOUT if cursor else FIRST_PAGE_TIMEOUT
            page = self._get("/v1/freight_invoices", params, timeout)
            cursor = page.get("next_cursor")
            yield page["data"], cursor
            if not cursor:
                return
