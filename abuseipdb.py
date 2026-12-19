from datetime import UTC, datetime
from ipaddress import IPv4Address
from ssl import CERT_REQUIRED

from urllib3 import PoolManager, Timeout
from urllib3.exceptions import HTTPError, NewConnectionError, TimeoutError

from lookup_result import REPORT_WINDOW_DAYS, Evidence, LookupResult, LookupStatus

CHECK_URL = "https://api.abuseipdb.com/api/v2/check"
HTTP = PoolManager(cert_reqs=CERT_REQUIRED)


def check_address(address: IPv4Address, api_key: str) -> LookupResult:
    """Fetch and normalize one AbuseIPDB check for a validated address."""
    api_key = api_key.strip()
    if not api_key:
        return LookupResult(
            address, LookupStatus.MISSING_CREDENTIALS,
            "Set ABUSEIPDB_API_KEY in the server environment to run live checks.",
        )
    if not api_key.isascii() or not api_key.isprintable() or " " in api_key:
        return LookupResult(
            address, LookupStatus.INVALID_CREDENTIALS,
            "Check the format of the configured AbuseIPDB API key.",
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
            return LookupResult(address, LookupStatus.TIMEOUT, "The lookup timed out before evidence arrived.")
        return LookupResult(address, LookupStatus.UNAVAILABLE, "Could not complete the AbuseIPDB request.")

    if response.status in (401, 403):
        return LookupResult(
            address, LookupStatus.INVALID_CREDENTIALS,
            "AbuseIPDB rejected the configured API key or its access.",
        )
    if response.status == 429:
        retry_after = response.headers.get("Retry-After", "")
        detail = "AbuseIPDB reported a rate limit. Wait for the quota to reset before trying again."
        if retry_after.isascii() and retry_after.isdecimal() and len(retry_after) <= 10:
            detail = f"AbuseIPDB reported a rate limit. Wait {int(retry_after)} seconds before trying again."
        return LookupResult(address, LookupStatus.QUOTA_EXHAUSTED, detail)
    if response.status != 200:
        return LookupResult(
            address, LookupStatus.UNAVAILABLE,
            f"AbuseIPDB returned HTTP {response.status} without usable evidence.",
        )

    try:
        payload = response.json()
    except (ValueError, RecursionError):
        return LookupResult(address, LookupStatus.MALFORMED, "AbuseIPDB did not return valid JSON.")

    try:
        evidence = parse_evidence(payload, address)
    except ValueError as error:
        return LookupResult(address, LookupStatus.MALFORMED, str(error))

    return LookupResult.from_evidence(address, evidence)


def parse_evidence(payload: object, address: IPv4Address) -> Evidence:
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
    if not 0 <= reporters <= reports or (reports > 0 and reporters == 0) or (reports == 0 and score > 0):
        raise ValueError("AbuseIPDB returned inconsistent confidence, report or reporter counts.")

    reported_at = parse_report_date(data.get("lastReportedAt"))
    if reports > 0 and reported_at is None:
        raise ValueError("AbuseIPDB returned reports without a last report date.")

    return Evidence(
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
