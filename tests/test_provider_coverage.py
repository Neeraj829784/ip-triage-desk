from ipaddress import IPv4Address

from lookup_result import LookupResult, LookupStatus as Status, Provider
from provider_coverage import coverage_counts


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
