from datetime import UTC, datetime, timedelta
from ipaddress import IPv4Address

import pytest

from abuseipdb import AbuseIPDBEvidence
from evidence_cache import EvidenceCache
from lookup_result import Freshness, LookupResult, LookupStatus, Provider
from virustotal import VirusTotalEvidence

ADDRESS = IPv4Address("192.0.2.1")
CHECKED = datetime(2026, 12, 20, 12, tzinfo=UTC)
TICK = timedelta(microseconds=1)


@pytest.mark.parametrize("provider,days", [(Provider.ABUSEIPDB, 90), (Provider.VIRUSTOTAL, 30)])
@pytest.mark.parametrize("offset,expected", [
    (-TICK, Freshness.TIMELY), (timedelta(0), Freshness.TIMELY), (TICK, Freshness.STALE),
])
def test_freshness_cutoff(provider, days, offset, expected):
    observed_at = CHECKED - timedelta(days=days) - offset
    if provider == Provider.ABUSEIPDB:
        evidence = AbuseIPDBEvidence(90, 5, 2, observed_at)
    else:
        evidence = VirusTotalEvidence(7, 0, 15, 30, None, observed_at, None, None, None)
    result = LookupResult(ADDRESS, provider, LookupStatus.USABLE, "", evidence, CHECKED)
    assert result.observed_at == observed_at
    assert result.freshness(CHECKED - timedelta(seconds=3)) == expected


@pytest.mark.parametrize("observed_at,expected", [
    (None, Freshness.UNDATED),
    (CHECKED + TICK, Freshness.FUTURE),
])
def test_undated_or_future_observations(observed_at, expected):
    evidence = VirusTotalEvidence(7, 0, 15, 30, None, observed_at, None, None, None)
    result = LookupResult(ADDRESS, Provider.VIRUSTOTAL, LookupStatus.USABLE, "", evidence, CHECKED)
    assert result.freshness(CHECKED + timedelta(seconds=2)) == expected


def test_phase2_cache_row_keeps_provider_fields_and_retrieval_time():
    checked = CHECKED.timestamp()
    observed_at = CHECKED - timedelta(days=90)
    cache = EvidenceCache(clock=lambda: checked + 30)
    try:
        # A Phase 2 row has the provider payload and cache times, without provenance columns.
        cache.db.execute(
            "INSERT INTO evidence VALUES (?, ?, ?, ?, ?, ?)",
            (str(ADDRESS), Provider.ABUSEIPDB, "check:v2:maxAgeInDays=90", checked, checked + 3600,
             '{"score": 90, "total_reports": 5, "distinct_reporters": 2, '
             f'"last_reported_at": "{observed_at.isoformat()}", "window_days": 90}}'),
        )
        result = cache.get(ADDRESS, Provider.ABUSEIPDB, "check:v2:maxAgeInDays=90")
        assert result is not None
        assert result.cached and result.retrieved_at == CHECKED
        assert result.observed_at == observed_at and result.evidence.total_reports == 5
        assert result.source_reference == "https://docs.abuseipdb.com/api/v2#check-endpoint"
        assert result.freshness(CHECKED) == Freshness.TIMELY
        assert result.freshness(CHECKED + timedelta(seconds=30)) == Freshness.STALE
    finally:
        cache.close()
