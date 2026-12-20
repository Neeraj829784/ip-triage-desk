from datetime import UTC, datetime
from ipaddress import IPv4Address
from unittest.mock import patch

import pytest

import abuseipdb
import virustotal
from app import app
from desk_client import lookup_page
from enrichment import find_evidence
from evidence_cache import EvidenceCache
from lookup_result import LookupResult, LookupStatus, Provider

IP = IPv4Address("8.8.8.8")
ABUSE = Provider.ABUSEIPDB
VT = Provider.VIRUSTOTAL


def finding(source, now):
    observed = datetime.fromtimestamp(5, UTC)
    if source == ABUSE:
        evidence = abuseipdb.AbuseIPDBEvidence(41, 3, 2, observed)
    else:
        evidence = virustotal.VirusTotalEvidence(5, 1, 20, 7, None, observed, "ZZ", 64496, "Network")
    return LookupResult(IP, source, LookupStatus.USABLE, "", evidence, datetime.fromtimestamp(now, UTC))


def test_repeat_refreshes_only_expired_provider_and_keeps_dates(monkeypatch):
    now = 110
    cache = app.extensions["scheduler"].cache
    cache.clock = lambda: now

    class BatchTime(datetime):
        @classmethod
        def now(cls, tz):
            return cls.fromtimestamp(now, tz)

    monkeypatch.setattr("scheduler.datetime", BatchTime)
    monkeypatch.setenv("ABUSEIPDB_API_KEY", "private-abuse")
    monkeypatch.setenv("VIRUSTOTAL_API_KEY", "private-vt")
    with patch.object(abuseipdb, "check_address", side_effect=[finding(ABUSE, 100), finding(ABUSE, 3700)]) as abuse, \
         patch.object(virustotal, "check_address", return_value=finding(VT, 110)) as vt:
        client = app.test_client()
        cold = lookup_page(client, data={"ip": "8[.]8[.]8[.]8"})
        assert "Cached</strong>" not in cold.text and abuse.call_count == vt.call_count == 1
        now = 3699
        warm = lookup_page(client, data={"ip": str(IP)})
        assert warm.text.count("Cached</strong>") == 2 and abuse.call_count == vt.call_count == 1
        assert "Cached · 59 min old" in warm.text
        assert "1970-01-01 00:01:40 UTC" in warm.text
        assert "1970-01-01 00:01:50 UTC" in warm.text
        assert "1970-01-01 00:00 UTC" in warm.text
        now = 3700
        partial = lookup_page(client, data={"ip": str(IP)})
        assert partial.text.count("Cached</strong>") == 1
        assert abuse.call_count == 2 and vt.call_count == 1
        assert "private-" not in "".join(cache.db.iterdump())


@pytest.mark.parametrize("status", [s for s in LookupStatus if s != LookupStatus.USABLE])
def test_never_reuse_unusable_outcomes(status):
    cache = app.extensions["scheduler"].cache
    cache.put(LookupResult(IP, ABUSE, status, "", finding(ABUSE, 100).evidence, datetime.now(UTC)), "p")
    assert cache.get(IP, ABUSE, "p") is None


def test_key_parameters_isolation_and_disabled_cache():
    cache = app.extensions["scheduler"].cache
    cache.clock = lambda: 100
    cache.put(finding(ABUSE, 100), "check:v2:maxAgeInDays=90")
    assert cache.get(IP, ABUSE, "check:v2:maxAgeInDays=30") is None
    assert cache.get(IPv4Address("1.1.1.1"), ABUSE, "check:v2:maxAgeInDays=90") is None
    assert find_evidence(IP, ABUSE, "", cache).status == LookupStatus.MISSING_CREDENTIALS
    assert find_evidence(IP, ABUSE, "configured", cache).cached
    disabled = EvidenceCache(ttl=0)
    disabled.put(finding(VT, 100), "p")
    assert disabled.db.execute("SELECT count(*) FROM evidence").fetchone() == (0,)
    disabled.close()
