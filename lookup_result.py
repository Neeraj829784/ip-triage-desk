from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from ipaddress import IPv4Address

REPORT_WINDOW_DAYS = 90


class LookupStatus(StrEnum):
    SKIPPED = "Skipped"
    USABLE = "Evidence available"
    NO_RECORD = "No reports"
    TIMEOUT = "Timeout"
    MISSING_CREDENTIALS = "Credentials unavailable"
    INVALID_CREDENTIALS = "Credentials rejected"
    QUOTA_EXHAUSTED = "Quota exhausted"
    MALFORMED = "Invalid response"
    UNAVAILABLE = "Provider unavailable"


@dataclass(frozen=True)
class Evidence:
    score: int
    total_reports: int
    distinct_reporters: int
    last_reported_at: datetime | None
    country_code: str | None = None
    isp: str | None = None
    usage_type: str | None = None
    domain: str | None = None


@dataclass(frozen=True)
class LookupResult:
    address: IPv4Address | None
    status: LookupStatus
    detail: str
    evidence: Evidence | None = None
    window_days: int = REPORT_WINDOW_DAYS

    @classmethod
    def from_evidence(cls, address: IPv4Address, evidence: Evidence) -> "LookupResult":
        """Describe whether a completed lookup supplied reports in the window."""
        if evidence.total_reports == 0:
            return cls(address, LookupStatus.NO_RECORD, "No reports in the reporting window.", evidence)
        return cls(address, LookupStatus.USABLE, "Reports are available for review.", evidence)
