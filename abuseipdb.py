from dataclasses import dataclass
from datetime import UTC, datetime
from ipaddress import IPv4Address
from ssl import CERT_REQUIRED

from urllib3 import PoolManager, Timeout
from urllib3.exceptions import HTTPError, NewConnectionError, TimeoutError

from lookup_result import LookupResult, LookupStatus, Provider
from quota import PublicQuota

CHECK_URL = "https://api.abuseipdb.com/api/v2/check"
HTTP = PoolManager(cert_reqs=CERT_REQUIRED)
REPORT_WINDOW_DAYS = 90
SOURCE = Provider.ABUSEIPDB
REQUESTS_PER_DAY = 1000
QUOTA = PublicQuota(REQUESTS_PER_DAY)


@dataclass(frozen=True)
class AbuseIPDBEvidence:
    score: int
    total_reports: int
    distinct_reporters: int
    last_reported_at: datetime | None
    country_code: str | None = None
    isp: str | None = None
    usage_type: str | None = None
    domain: str | None = None
    window_days: int = REPORT_WINDOW_DAYS

    @property
    def observed_at(self) -> datetime | None:
        return self.last_reported_at


def check_address(address: IPv4Address, api_key: str) -> LookupResult[AbuseIPDBEvidence]:
    """Fetch and normalize one AbuseIPDB check for a validated address."""
    api_key = api_key.strip()
    if not api_key:
        return LookupResult(
            address, SOURCE, LookupStatus.MISSING_CREDENTIALS,
            "Set ABUSEIPDB_API_KEY in .env or in the server environment and restart the app.",
        )
    if not api_key.isascii() or not api_key.isprintable() or " " in api_key:
        return LookupResult(
            address, SOURCE, LookupStatus.INVALID_CREDENTIALS,
            "Check the format of the configured AbuseIPDB API key.",
        )

    wait = QUOTA.reserve()
    if wait:
        return LookupResult(
            address, SOURCE, LookupStatus.QUOTA_EXHAUSTED,
            f"AbuseIPDB lookup paused. Wait {wait} seconds before trying again.", retry_after=wait,
        )

    try:
        response = HTTP.request(
            "GET",
            CHECK_URL,
            fields={"ipAddress": str(address), "maxAgeInDays": REPORT_WINDOW_DAYS},
            headers={"Accept": "application/json", "Key": api_key},
            timeout=Timeout(connect=3, read=5),
            retries=False,
            redirect=False,
        )
    except HTTPError as error:
        if isinstance(error, TimeoutError) and not isinstance(error, NewConnectionError):
            return LookupResult(address, SOURCE, LookupStatus.TIMEOUT, "The lookup timed out before evidence arrived.")
        return LookupResult(address, SOURCE, LookupStatus.UNAVAILABLE, "Could not complete the AbuseIPDB request.")

    retrieved_at = datetime.now(UTC)
    cooldown = QUOTA.observe(response)
    if response.status in (401, 403):
        return LookupResult(
            address, SOURCE, LookupStatus.INVALID_CREDENTIALS,
            "AbuseIPDB rejected the configured API key or its access.",
            retrieved_at=retrieved_at,
        )
    if response.status == 429:
        return LookupResult(
            address, SOURCE, LookupStatus.QUOTA_EXHAUSTED,
            f"AbuseIPDB reported a rate limit. Wait {cooldown} seconds before trying again.",
            retrieved_at=retrieved_at, retry_after=cooldown,
        )
    if response.status != 200:
        return LookupResult(
            address, SOURCE, LookupStatus.UNAVAILABLE,
            f"AbuseIPDB returned HTTP {response.status} without usable evidence.",
            retrieved_at=retrieved_at,
        )

    try:
        payload = response.json()
    except (ValueError, RecursionError):
        return LookupResult(
            address, SOURCE, LookupStatus.MALFORMED, "AbuseIPDB did not return valid JSON.",
            retrieved_at=retrieved_at,
        )

    try:
        evidence = parse_evidence(payload, address)
    except ValueError as error:
        return LookupResult(address, SOURCE, LookupStatus.MALFORMED, str(error), retrieved_at=retrieved_at)

    if evidence.total_reports == 0:
        return LookupResult(
            address, SOURCE, LookupStatus.NO_RECORD, "No reports in the reporting window.", evidence, retrieved_at,
        )
    return LookupResult(
        address, SOURCE, LookupStatus.USABLE, "Reports are available for review.", evidence, retrieved_at,
    )


def parse_evidence(payload: object, address: IPv4Address) -> AbuseIPDBEvidence:
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
        raise ValueError("AbuseIPDB omitted the check data.")
    data = payload["data"]
    if data.get("ipAddress") != str(address):
        raise ValueError("AbuseIPDB did not return the requested address.")

    score = data.get("abuseConfidenceScore")
    reports = data.get("totalReports")
    reporters = data.get("numDistinctUsers")
    if type(score) is not int or not 0 <= score <= 100:
        raise ValueError("AbuseIPDB did not supply an integer confidence score from 0 to 100.")
    if type(reports) is not int or type(reporters) is not int:
        raise ValueError("AbuseIPDB did not supply integer report and reporter counts.")
    if not 0 <= reporters <= reports or (reports > 0 and reporters == 0):
        raise ValueError("AbuseIPDB returned inconsistent report and reporter counts.")

    reported_at = parse_report_date(data.get("lastReportedAt"))
    if reports > 0 and reported_at is None:
        raise ValueError("AbuseIPDB returned reports without a last report date.")

    return AbuseIPDBEvidence(
        score=score,
        total_reports=reports,
        distinct_reporters=reporters,
        last_reported_at=reported_at,
        country_code=optional_text(data, "countryCode"),
        isp=optional_text(data, "isp"),
        usage_type=optional_text(data, "usageType"),
        domain=optional_text(data, "domain"),
    )


def parse_report_date(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        try:
            reported_at = datetime.fromisoformat(value)
            if reported_at.tzinfo is not None:
                return reported_at.astimezone(UTC)
        except (ValueError, OverflowError):
            pass
    raise ValueError("AbuseIPDB returned an invalid last report date.")


def optional_text(data: dict, field: str) -> str | None:
    value = data.get(field)
    if not isinstance(value, str):
        return None
    return value.strip() or None
