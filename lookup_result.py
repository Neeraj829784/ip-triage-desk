from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from ipaddress import IPv4Address

class Provider(StrEnum):
    ABUSEIPDB = "AbuseIPDB"
    VIRUSTOTAL = "VirusTotal"


class LookupStatus(StrEnum):
    PENDING = "Pending"
    WAITING = "Waiting for quota"
    USABLE = "Evidence available"
    NO_RECORD = "No record"
    NO_OPINIONS = "No scanner opinions"
    TIMEOUT = "Timeout"
    MISSING_CREDENTIALS = "Credentials unavailable"
    INVALID_CREDENTIALS = "Credentials rejected"
    QUOTA_EXHAUSTED = "Quota exhausted"
    MALFORMED = "Invalid response"
    UNAVAILABLE = "Provider unavailable"


@dataclass(frozen=True)
class LookupResult[Evidence]:
    """A provider's outcome for one validated address."""

    address: IPv4Address
    provider: Provider
    status: LookupStatus
    detail: str
    evidence: Evidence | None = None
    retrieved_at: datetime | None = None
    cached: bool = False
    retry_after: int = 0
