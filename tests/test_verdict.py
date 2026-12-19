from datetime import UTC, datetime
from ipaddress import IPv4Address

import pytest

from lookup_result import Evidence, LookupResult, LookupStatus
from verdict import Risk, explain_verdict

ADDRESS = IPv4Address("192.0.2.10")
REPORTED_AT = datetime(2026, 12, 18, tzinfo=UTC)


@pytest.mark.parametrize(
    ("score", "expected"),
    [(0, Risk.LOW), (24, Risk.LOW), (25, Risk.MEDIUM), (59, Risk.MEDIUM), (60, Risk.HIGH), (100, Risk.HIGH)],
)
def test_usable_scores_match_inclusive_thresholds(score, expected):
    evidence = Evidence(score, 2, 1, REPORTED_AT)
    verdict = explain_verdict(LookupResult.from_evidence(ADDRESS, evidence))

    assert verdict.risk == expected
    assert verdict.evidence == evidence
    assert verdict.reason


def test_zero_without_reports_is_unknown():
    evidence = Evidence(0, 0, 0, None)
    verdict = explain_verdict(LookupResult.from_evidence(ADDRESS, evidence))

    assert verdict.risk == Risk.UNKNOWN
    assert verdict.evidence == evidence
    assert verdict.reason == "No reports in the reporting window."


@pytest.mark.parametrize(
    "status",
    [
        LookupStatus.TIMEOUT,
        LookupStatus.MISSING_CREDENTIALS,
        LookupStatus.INVALID_CREDENTIALS,
        LookupStatus.QUOTA_EXHAUSTED,
        LookupStatus.MALFORMED,
        LookupStatus.UNAVAILABLE,
    ],
)
def test_provider_failures_preserve_reason_and_withhold_risk(status):
    verdict = explain_verdict(LookupResult(ADDRESS, status, "Specific failure reason."))

    assert verdict.risk == Risk.UNKNOWN
    assert verdict.evidence is None
    assert verdict.reason == "Specific failure reason."


def test_skipped_input_preserves_validation_reason():
    verdict = explain_verdict(LookupResult(None, LookupStatus.SKIPPED, "Use a public IPv4 address."))

    assert verdict.risk == Risk.SKIPPED
    assert verdict.evidence is None
    assert verdict.reason == "Use a public IPv4 address."
