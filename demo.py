from datetime import datetime, UTC
from ipaddress import IPv4Address

from lookup_result import Evidence, LookupResult, LookupStatus


DEMO_CASES = {
    "low-score": "Zero score with reports",
    "strong-warning": "Reports from multiple users",
    "no-reports": "No reports",
    "timeout": "Timeout",
}


def demo_lookup(case: str) -> LookupResult:
    """Return a synthetic result for a named case using a documentation address."""
    if case == "low-score":
        address = IPv4Address("192.0.2.10")
        evidence = Evidence(0, 2, 1, datetime(2026, 12, 10, 9, tzinfo=UTC))
    elif case == "strong-warning":
        address = IPv4Address("198.51.100.20")
        evidence = Evidence(92, 18, 5, datetime(2026, 12, 18, 15, tzinfo=UTC))
    elif case == "no-reports":
        address = IPv4Address("203.0.113.30")
        evidence = Evidence(0, 0, 0, None)
    elif case == "timeout":
        return LookupResult(
            IPv4Address("203.0.113.40"),
            LookupStatus.TIMEOUT,
            "The simulated lookup timed out before evidence arrived.",
        )
    else:
        raise KeyError(case)

    return LookupResult.from_evidence(address, evidence)
