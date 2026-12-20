from ipaddress import IPv4Address

import abuseipdb
import virustotal
from evidence_cache import EvidenceCache
from lookup_result import LookupResult, Provider


def lookup_parameters(provider: Provider) -> str:
    if provider == Provider.ABUSEIPDB:
        return f"check:v2:maxAgeInDays={abuseipdb.REPORT_WINDOW_DAYS}"
    return "ip_addresses:v3"


def find_evidence(address: IPv4Address, provider: Provider, key: str, cache: EvidenceCache) -> LookupResult:
    """Only reuse a finding when this source is still configured."""
    parameters = lookup_parameters(provider)
    if key and (stored := cache.get(address, provider, parameters)):
        return stored
    check = abuseipdb.check_address if provider == Provider.ABUSEIPDB else virustotal.check_address
    result = check(address, key)
    cache.put(result, parameters)
    return result
