"""Shared limits for each provider in the single local server process."""

from collections import deque
from math import ceil
from threading import Lock
from time import monotonic, time

from urllib3.exceptions import InvalidHeader
from urllib3.util import Retry

MINUTE = 60
DAY = 24 * 60 * MINUTE


class PublicQuota:
    def __init__(self, per_day: int, per_minute: int | None = None):
        self.per_day = per_day
        self.per_minute = per_minute
        self.request_times: deque[float] = deque()
        self.resume_at = 0.0
        self.lock = Lock()

    def reserve(self) -> int:
        """Reserve one outbound request or return the minimum wait in seconds."""
        with self.lock:
            now = monotonic()
            while self.request_times and self.request_times[0] <= now - DAY:
                self.request_times.popleft()

            available_at = self.resume_at
            if len(self.request_times) >= self.per_day:
                available_at = max(available_at, self.request_times[0] + DAY)
            if self.per_minute and len(self.request_times) >= self.per_minute:
                available_at = max(available_at, self.request_times[-self.per_minute] + MINUTE)
            if available_at > now:
                return ceil(available_at - now)
            self.request_times.append(now)
            return 0

    def observe(self, response) -> int:
        """Share upstream cooldowns, including the last allowed AbuseIPDB response."""
        wait = 0
        if response.status in (429, 503):
            try:
                retry_after = Retry().get_retry_after(response)
            except (InvalidHeader, ValueError, OverflowError):
                retry_after = None
            if retry_after and retry_after > 0:
                wait = ceil(retry_after)
            elif response.status == 429:
                wait = MINUTE
        if response.headers.get("X-RateLimit-Remaining") == "0":
            reset = response.headers.get("X-RateLimit-Reset", "")
            if reset.isascii() and reset.isdecimal() and len(reset) <= 12:
                wait = max(wait, ceil(int(reset) - time()))
        if wait:
            with self.lock:
                self.resume_at = max(self.resume_at, monotonic() + min(wait, 10**12))
        return wait
