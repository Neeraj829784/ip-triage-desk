from ipaddress import IPv4Address

from evidence_quality import EvidenceQuality, Quality
from lookup_result import Freshness, LookupResult, LookupStatus as Status, Provider
from provider_coverage import addresses_with_gaps, coverage_counts
from spamhaus_drop import DropResult, DropStatus


def test_coverage_keeps_empty_pending_and_failed_outcomes_distinct():
    reports = {}
    pairs = [
        (Status.USABLE, Status.TIMEOUT),
        (Status.NO_RECORD, Status.NO_OPINIONS),
        (Status.USABLE, Status.WAITING),
        (Status.PENDING, Status.NO_RECORD),
    ]
    for number, statuses in enumerate(pairs, 1):
        address = IPv4Address(f"192.0.2.{number}")
        reports[address] = tuple(
            LookupResult(address, provider, status, "") for provider, status in zip(Provider, statuses)
        )
    counts = coverage_counts(reports)
    assert counts[Provider.ABUSEIPDB] == {Status.USABLE: 2, Status.NO_RECORD: 1, Status.PENDING: 1}
    assert counts[Provider.VIRUSTOTAL] == {
        Status.TIMEOUT: 1, Status.NO_OPINIONS: 1, Status.WAITING: 1, Status.NO_RECORD: 1,
    }


def test_gap_count_is_per_address_and_does_not_treat_pending_or_drop_misses_as_gaps():
    abuse, vt = Provider
    cases = [
        (Status.PENDING, Status.WAITING, {}, DropStatus.PENDING, False),
        (Status.USABLE, Status.USABLE, {abuse: Freshness.TIMELY, vt: Freshness.TIMELY}, DropStatus.NO_MATCH, False),
        (Status.USABLE, Status.USABLE, {abuse: Freshness.STALE, vt: Freshness.TIMELY}, DropStatus.LISTED, True),
        (Status.TIMEOUT, Status.NO_OPINIONS, {}, DropStatus.STALE, True),
        (Status.USABLE, Status.USABLE, {abuse: Freshness.TIMELY, vt: Freshness.TIMELY}, DropStatus.TIMEOUT, True),
    ]
    reports, assessments, drops = {}, {}, {}
    for number, (abuse_status, vt_status, freshness, drop_status, expected_gap) in enumerate(cases, 1):
        address = IPv4Address(f"192.0.2.{number}")
        reports[address] = (
            LookupResult(address, abuse, abuse_status, ""),
            LookupResult(address, vt, vt_status, ""),
        )
        assessments[address] = EvidenceQuality(Quality.LIMITED, len(freshness), 2, freshness, "")
        drops[address] = DropResult(drop_status, "")
        assert addresses_with_gaps({address: reports[address]}, assessments, drops) == int(expected_gap)
    assert addresses_with_gaps(reports, assessments, drops) == 3
    assert addresses_with_gaps(reports, assessments, None) == 2
