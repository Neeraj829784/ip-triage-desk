from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address

import pytest

from abuseipdb import AbuseIPDBEvidence
from evidence_quality import Quality, assess_evidence
from lookup_result import Freshness, LookupResult, LookupStatus as Status, Provider
from virustotal import VirusTotalEvidence

ADDRESS = IPv4Address("192.0.2.1")
STARTED = datetime(2026, 12, 20, tzinfo=UTC)
RECENT = STARTED - timedelta(days=1)
ABUSE = Provider.ABUSEIPDB
VT = Provider.VIRUSTOTAL


def abuse(score=90, observed=RECENT):
    return LookupResult(
        ADDRESS, ABUSE, Status.USABLE, "", AbuseIPDBEvidence(score, 3, 2, observed), STARTED,
    )


def scanners(malicious=7, suspicious=0, observed=RECENT):
    evidence = VirusTotalEvidence(malicious, suspicious, 35, 22, None, observed, None, None, None)
    return LookupResult(ADDRESS, VT, Status.USABLE, "", evidence, STARTED)


@pytest.mark.parametrize("score,malicious,suspicious,expected,explanation", [
    (90, 7, 0, Quality.CORROBORATED, "Both providers support a warning"),
    (50, 0, 1, Quality.CORROBORATED, "Both providers support a warning"),
    (49, 0, 0, Quality.CORROBORATED, "Both signals support lower concern"),
    (90, 0, 0, Quality.LIMITED, "Only one provider meets the desk’s warning rule"),
    (49, 7, 0, Quality.LIMITED, "Only one provider meets the desk’s warning rule"),
])
def test_timely_agreement_and_disagreement(score, malicious, suspicious, expected, explanation):
    assessment = assess_evidence((abuse(score), scanners(malicious, suspicious)), STARTED)
    assert assessment.rating == expected
    assert assessment.usable_sources == assessment.expected_sources == 2
    assert explanation in assessment.agreement


@pytest.mark.parametrize("status", [Status.PENDING, Status.NO_RECORD, Status.NO_OPINIONS, Status.TIMEOUT,
                                   Status.QUOTA_EXHAUSTED, Status.MISSING_CREDENTIALS])
def test_missing_outcomes_cannot_corroborate_scanner_detections(status):
    warning = scanners(malicious=5)
    missing = LookupResult(ADDRESS, ABUSE, status, "")
    assessment = assess_evidence((warning, missing, warning), STARTED)
    assert assessment.rating == Quality.LIMITED
    assert assessment.usable_sources == 1
    assert assessment.freshness == {VT: Freshness.TIMELY}
    assert warning.evidence.malicious == 5


def test_sparse_responses_with_provider_fields_leave_coverage_insufficient():
    no_reports = LookupResult(ADDRESS, ABUSE, Status.NO_RECORD, "", AbuseIPDBEvidence(0, 0, 0, None))
    no_opinions = LookupResult(
        ADDRESS, VT, Status.NO_OPINIONS, "",
        VirusTotalEvidence(0, 0, 0, 12, 3, RECENT, None, None, None),
    )
    assessment = assess_evidence((no_reports, no_opinions), STARTED)
    assert assessment.rating == Quality.INSUFFICIENT and assessment.usable_sources == 0
    assert assessment.freshness == {}


@pytest.mark.parametrize("observed,gap", [
    (STARTED - timedelta(days=31), Freshness.STALE),
    (None, Freshness.UNDATED),
    (STARTED + timedelta(seconds=1), Freshness.FUTURE),
])
def test_freshness_gap_limits_agreeing_findings_without_changing_source_count(observed, gap):
    assessment = assess_evidence((abuse(), scanners(observed=observed)), STARTED)
    assert assessment.rating == Quality.LIMITED and assessment.usable_sources == 2
    assert assessment.freshness == {ABUSE: Freshness.TIMELY, VT: gap}
