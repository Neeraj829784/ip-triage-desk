"""Describe the support behind an address assessment using normalized findings."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from lookup_result import Freshness, LookupResult, LookupStatus, Provider

ABUSE_WARNING_SCORE = 50


class Quality(StrEnum):
    INSUFFICIENT = "Insufficient"
    LIMITED = "Limited"
    CORROBORATED = "Corroborated"


@dataclass(frozen=True)
class EvidenceQuality:
    rating: Quality
    usable_sources: int
    expected_sources: int
    freshness: dict[Provider, Freshness]
    agreement: str


def assess_evidence(results: tuple[LookupResult, ...], started: datetime) -> EvidenceQuality:
    """Count providers with usable findings and compare the signals they support."""
    usable = {
        result.provider: result for result in results
        if result.status == LookupStatus.USABLE and result.evidence is not None
    }
    freshness = {provider: result.freshness(started) for provider, result in usable.items()}
    count = len(usable)
    if count == 0:
        rating = Quality.INSUFFICIENT
        agreement = "No provider returned a usable finding."
    elif count == 1:
        rating = Quality.LIMITED
        agreement = "Only one provider can contribute a finding to this assessment."
    else:
        agrees, agreement = compare_signals(usable)
        timely = all(value == Freshness.TIMELY for value in freshness.values())
        rating = Quality.CORROBORATED if agrees and timely else Quality.LIMITED
    return EvidenceQuality(rating, count, len(Provider), freshness, agreement)


def compare_signals(usable: dict[Provider, LookupResult]) -> tuple[bool, str]:
    abuse = usable[Provider.ABUSEIPDB].evidence
    scanners = usable[Provider.VIRUSTOTAL].evidence
    abuse_warning = abuse.score >= ABUSE_WARNING_SCORE
    scanner_warning = bool(scanners.malicious or scanners.suspicious)
    abuse_signal = f"AbuseIPDB confidence is {abuse.score}/100 from {abuse.total_reports} reports."
    scanner_signal = (
        f"VirusTotal has {scanners.malicious} malicious and "
        f"{scanners.suspicious} suspicious detections."
        if scanner_warning else f"VirusTotal has {scanners.harmless} harmless opinions and no warning detections."
    )
    if abuse_warning and scanner_warning:
        comparison = "Both providers support a warning."
    elif abuse_warning or scanner_warning:
        comparison = "Only one provider meets the desk’s warning rule."
    else:
        comparison = "Both signals support lower concern. The abuse reports still warrant review in context."
    return abuse_warning == scanner_warning, f"{abuse_signal} {scanner_signal} {comparison}"
