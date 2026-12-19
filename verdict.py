from dataclasses import dataclass
from enum import StrEnum

from lookup_result import Evidence, LookupResult, LookupStatus

MEDIUM_SCORE_MINIMUM = 25
HIGH_SCORE_MINIMUM = 60


class Risk(StrEnum):
    SKIPPED = "Skipped"
    UNKNOWN = "Unknown"
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


@dataclass(frozen=True)
class Verdict:
    risk: Risk
    reason: str
    evidence: Evidence | None


def explain_verdict(result: LookupResult) -> Verdict:
    """Apply the Phase 1 thresholds to a normalized lookup result."""
    evidence = result.evidence
    if result.status == LookupStatus.SKIPPED:
        return Verdict(Risk.SKIPPED, result.detail, None)
    if result.status != LookupStatus.USABLE:
        return Verdict(Risk.UNKNOWN, result.detail, evidence)
    if evidence is None or not 0 <= evidence.score <= 100 or evidence.total_reports <= 0:
        return Verdict(Risk.UNKNOWN, "The score or report count is unusable.", None)

    if evidence.score >= HIGH_SCORE_MINIMUM:
        return Verdict(Risk.HIGH, "The provider score meets the threshold for priority review.", evidence)
    if evidence.score >= MEDIUM_SCORE_MINIMUM:
        return Verdict(Risk.MEDIUM, "The provider score warrants review at medium priority.", evidence)
    return Verdict(Risk.LOW, "The reports in this window carry a low provider score.", evidence)
