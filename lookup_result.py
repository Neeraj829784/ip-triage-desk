from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from ipaddress import IPv4Address

class Provider(StrEnum):
    ABUSEIPDB = "AbuseIPDB"
    VIRUSTOTAL = "VirusTotal"


SOURCE_REFERENCES = {
    Provider.ABUSEIPDB: "https://docs.abuseipdb.com/api/v2#check-endpoint",
    Provider.VIRUSTOTAL: "https://docs.virustotal.com/reference/ip-info",
}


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


class Freshness(StrEnum):
    TIMELY = "Timely"
    STALE = "Stale"
    UNDATED = "Undated"
    FUTURE = "Future-dated"
    NOT_APPLICABLE = "No usable observation"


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

    @property
    def source_reference(self) -> str:
        return SOURCE_REFERENCES[self.provider]

    @property
    def observed_at(self) -> datetime | None:
        return getattr(self.evidence, "observed_at", None)

    def freshness(self, batch_started: datetime) -> Freshness:
        """Assess observation age at the check, using stable batch timestamps."""
        if self.status != LookupStatus.USABLE or self.evidence is None:
            return Freshness.NOT_APPLICABLE
        observed_at = self.observed_at
        if observed_at is None:
            return Freshness.UNDATED
        if observed_at > (self.retrieved_at or batch_started):
            return Freshness.FUTURE
        cutoff_days = self.evidence.window_days if self.provider == Provider.ABUSEIPDB else 30
        assessed_at = max(batch_started, self.retrieved_at or batch_started)
        if assessed_at - observed_at > timedelta(days=cutoff_days):
            return Freshness.STALE
        return Freshness.TIMELY
