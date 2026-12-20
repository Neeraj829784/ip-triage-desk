from collections import Counter

from lookup_result import LookupStatus, Provider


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
