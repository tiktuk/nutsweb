"""Minimal Healthchecks.io client.

Healthchecks.io watches a periodic job: the job pings a per-check URL after each
run, and Healthchecks alerts when a ping does not arrive in time (or when a
failure ping arrives).

The ping URL is configured with the HEALTHCHECKS_PING_URL environment variable.
If it is empty, pinging is disabled, so local development is unaffected.

Ping semantics:
    ping()            success
    ping("start")     job started (lets Healthchecks measure duration)
    ping("fail")      job failed
    body=...          optional diagnostic text shown in the Healthchecks UI
"""

import logging
from urllib.request import Request, urlopen

from django.conf import settings

logger = logging.getLogger(__name__)


def ping(suffix: str = "", body: str | None = None, timeout: int = 5) -> bool:
    """Send a ping to Healthchecks.io.

    Never raises: a monitoring failure must not fail the job it monitors.
    Returns True if Healthchecks acknowledged the ping with 200 OK.
    """
    base_url = getattr(settings, "HEALTHCHECKS_PING_URL", "")
    if not base_url:
        return False

    url = base_url.rstrip("/")
    if suffix:
        url = f"{url}/{suffix}"

    data = body.encode("utf-8") if body else None
    request = Request(url, data=data, method="POST" if data else "GET")

    try:
        with urlopen(request, timeout=timeout) as response:
            return response.status == 200
    except Exception as exc:  # noqa: BLE001 - monitoring must never break the job
        logger.warning("Healthchecks ping to %s failed: %s", url, exc)
        return False
