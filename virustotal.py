from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from ipaddress import IPv4Address
from math import ceil
from ssl import CERT_REQUIRED
from threading import Lock
from time import monotonic

from urllib3 import HTTPResponse, PoolManager, Timeout
from urllib3.exceptions import HTTPError, InvalidHeader, NewConnectionError, TimeoutError
from urllib3.util import Retry

from lookup_result import LookupResult, LookupStatus, Provider

REPORT_ENDPOINT = "https://www.virustotal.com/api/v3/ip_addresses"
HTTP = PoolManager(cert_reqs=CERT_REQUIRED)
SOURCE = Provider.VIRUSTOTAL
REQUESTS_PER_MINUTE = 4
REQUESTS_PER_DAY = 500
MINUTE = 60
DAY = 24 * 60 * MINUTE


class PublicQuota:
    """Reserve each attempt atomically across threads in this process."""

    def __init__(self):
        self.request_times: deque[float] = deque()
        self.resume_at = 0.0
        self.lock = Lock()

    def reserve(self) -> int:
        with self.lock:
            now = monotonic()
            while self.request_times and self.request_times[0] <= now - DAY:
                self.request_times.popleft()

            available_at = self.resume_at
            if len(self.request_times) >= REQUESTS_PER_DAY:
                available_at = max(available_at, self.request_times[0] + DAY)
            if len(self.request_times) >= REQUESTS_PER_MINUTE:
                available_at = max(available_at, self.request_times[-REQUESTS_PER_MINUTE] + MINUTE)

            if available_at > now:
                return ceil(available_at - now)
            self.request_times.append(now)
            return 0

    def pause(self, seconds: int) -> None:
        with self.lock:
            self.resume_at = max(self.resume_at, monotonic() + seconds)


QUOTA = PublicQuota()


@dataclass(frozen=True)
class VirusTotalEvidence:
    malicious: int
    suspicious: int
    harmless: int
    undetected: int
    scanner_timeouts: int | None
    last_analysis_at: datetime | None
    country: str | None
    asn: int | None
    as_owner: str | None


def check_address(address: IPv4Address, api_key: str) -> LookupResult[VirusTotalEvidence]:
    """Fetch one VirusTotal IP report for a validated address."""
    api_key = api_key.strip()
    if not api_key:
        return LookupResult(
            address, SOURCE, LookupStatus.MISSING_CREDENTIALS,
            "Set VIRUSTOTAL_API_KEY in .env or in the server environment and restart the app.",
        )
    if not api_key.isascii() or not api_key.isprintable() or " " in api_key:
        return LookupResult(
            address, SOURCE, LookupStatus.INVALID_CREDENTIALS,
            "Check the format of the configured VirusTotal API key.",
        )

    wait = QUOTA.reserve()
    if wait:
        return LookupResult(
            address, SOURCE, LookupStatus.QUOTA_EXHAUSTED,
            f"VirusTotal lookup paused. Wait {wait} seconds before trying again.",
        )

    try:
        response = HTTP.request(
            "GET",
            f"{REPORT_ENDPOINT}/{address.compressed}",
            headers={"Accept": "application/json", "x-apikey": api_key},
            timeout=Timeout(connect=3, read=5),
            retries=False,
            redirect=False,
        )
    except HTTPError as error:
        if isinstance(error, TimeoutError) and not isinstance(error, NewConnectionError):
            return LookupResult(address, SOURCE, LookupStatus.TIMEOUT, "VirusTotal did not respond in time.")
        return LookupResult(address, SOURCE, LookupStatus.UNAVAILABLE, "Could not complete the VirusTotal request.")

    retrieved_at = datetime.now(UTC)
    if response.status in (401, 403):
        status, detail = LookupStatus.INVALID_CREDENTIALS, "VirusTotal rejected the configured API key or its access."
    elif response.status == 404:
        status, detail = LookupStatus.NO_RECORD, "VirusTotal has no IP report for this address."
    elif response.status == 429:
        try:
            retry_after = Retry().get_retry_after(response)
        except (InvalidHeader, ValueError, OverflowError):
            retry_after = None
        wait = ceil(retry_after) if retry_after and retry_after > 0 else MINUTE
        QUOTA.pause(wait)
        status = LookupStatus.QUOTA_EXHAUSTED
        detail = f"VirusTotal reported a rate limit. Wait at least {wait} seconds and check your account quota."
    elif response.status != 200:
        status = LookupStatus.UNAVAILABLE
        detail = f"VirusTotal returned HTTP {response.status} without usable evidence."
    else:
        return normalize_response(response, address, retrieved_at)
    return LookupResult(address, SOURCE, status, detail, retrieved_at=retrieved_at)


def normalize_response(
    response: HTTPResponse, address: IPv4Address, retrieved_at: datetime,
) -> LookupResult[VirusTotalEvidence]:
    try:
        payload = response.json()
    except (ValueError, RecursionError):
        return LookupResult(
            address, SOURCE, LookupStatus.MALFORMED, "VirusTotal did not return valid JSON.",
            retrieved_at=retrieved_at,
        )

    try:
        evidence = parse_evidence(payload, address)
    except ValueError as error:
        return LookupResult(address, SOURCE, LookupStatus.MALFORMED, str(error), retrieved_at=retrieved_at)

    if evidence is None:
        return LookupResult(
            address, SOURCE, LookupStatus.NO_OPINIONS, "The IP report has no scanner counts.",
            retrieved_at=retrieved_at,
        )
    if not any((evidence.malicious, evidence.suspicious, evidence.harmless)):
        return LookupResult(
            address, SOURCE, LookupStatus.NO_OPINIONS, "The report contains no scanner opinions.",
            evidence, retrieved_at,
        )
    return LookupResult(
        address, SOURCE, LookupStatus.USABLE, "Scanner findings are available.",
        evidence, retrieved_at,
    )


def parse_evidence(payload: object, address: IPv4Address) -> VirusTotalEvidence | None:
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict) or data.get("id") != str(address) or data.get("type") != "ip_address":
        raise ValueError("VirusTotal did not return an IP report for the requested address.")
    attributes = data.get("attributes")
    if not isinstance(attributes, dict):
        raise ValueError("VirusTotal omitted the IP report attributes.")

    stats = attributes.get("last_analysis_stats")
    if stats is None or stats == {}:
        return None
    if not isinstance(stats, dict):
        raise ValueError("VirusTotal returned invalid scanner counts.")
    for category in ("malicious", "suspicious", "harmless", "undetected"):
        count = stats.get(category)
        if type(count) is not int or count < 0:
            raise ValueError("VirusTotal returned missing or invalid scanner counts.")
    timeouts = stats.get("timeout")
    if timeouts is not None and (type(timeouts) is not int or timeouts < 0):
        raise ValueError("VirusTotal returned an invalid scanner timeout count.")

    date = attributes.get("last_analysis_date")
    analyzed_at = None
    if date is not None:
        if type(date) is not int or date < 0:
            raise ValueError("VirusTotal returned an invalid last analysis date.")
        try:
            analyzed_at = datetime.fromtimestamp(date, UTC)
        except (OverflowError, OSError, ValueError):
            raise ValueError("VirusTotal returned an invalid last analysis date.") from None

    country = attributes.get("country")
    asn = attributes.get("asn")
    as_owner = attributes.get("as_owner")
    return VirusTotalEvidence(
        malicious=stats["malicious"],
        suspicious=stats["suspicious"],
        harmless=stats["harmless"],
        undetected=stats["undetected"],
        scanner_timeouts=timeouts,
        last_analysis_at=analyzed_at,
        country=country if isinstance(country, str) and country.strip() else None,
        asn=asn if type(asn) is int and asn >= 0 else None,
        as_owner=as_owner if isinstance(as_owner, str) and as_owner.strip() else None,
    )
