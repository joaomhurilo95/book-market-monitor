"""Polite HTTP requests: one at a time, with a pause between them and retries for temporary failures."""
import logging
import time

import requests

from book_monitor.settings import USER_AGENT

logger = logging.getLogger(__name__)

TEMPORARY_STATUS_CODES = {429, 500, 502, 503, 504}
MAXIMUM_ATTEMPTS = 4


class CollectionError(RuntimeError):
    """The address could not be collected, even after the retries."""


def fetch(address: str, pause_seconds: float, parameters: dict = None, send=requests.get, wait=time.sleep):
    """Returns the response, or raises CollectionError with a readable reason.

    Temporary failures (timeouts, 429, 5xx) are retried, waiting longer each time. Permanent ones,
    such as 404, fail at once. The parameters are never logged: they may contain an API key.
    """
    reason = ""
    for attempt in range(1, MAXIMUM_ATTEMPTS + 1):
        wait(pause_seconds)
        try:
            response = send(address, params=parameters, headers={"User-Agent": USER_AGENT}, timeout=30)
        except (requests.ConnectionError, requests.Timeout) as error:
            reason = type(error).__name__
        else:
            if response.status_code == 200:
                return response
            reason = f"HTTP {response.status_code}"
            if response.status_code not in TEMPORARY_STATUS_CODES:
                raise CollectionError(f"{address}: {reason}")
        logger.warning("%s: %s (attempt %s of %s)", address, reason, attempt, MAXIMUM_ATTEMPTS)
        if attempt < MAXIMUM_ATTEMPTS:
            wait(2 ** attempt)
    raise CollectionError(f"{address}: {reason} after {MAXIMUM_ATTEMPTS} attempts")
