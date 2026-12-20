from collections import Counter

from lookup_result import Freshness, LookupStatus, Provider
from spamhaus_drop import DropStatus


def coverage_counts(reports):
    """Count each source's outcomes from the same snapshot as the details."""
    counts = {source: Counter() for source in Provider}
    for results in reports.values():
        for result in results:
            counts[result.provider][result.status] += 1
    return {
        source: {status: outcomes[status] for status in LookupStatus if outcomes[status]}
        for source, outcomes in counts.items()
    }


def addresses_with_gaps(reports, assessments, drop_results):
    """Count addresses with known gaps, once each within the displayed revision."""
    drop_gaps = {DropStatus.STALE, DropStatus.MALFORMED, DropStatus.TIMEOUT,
                 DropStatus.UNAVAILABLE, DropStatus.RATE_LIMITED}
    pending = {LookupStatus.PENDING, LookupStatus.WAITING}
    return sum(
        any(result.status not in pending and assessments[address].freshness.get(result.provider) != Freshness.TIMELY
            for result in results)
        or (drop_results is not None and drop_results[address].status in drop_gaps)
        for address, results in reports.items()
    )
