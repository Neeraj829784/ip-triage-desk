import pytest

import abuseipdb
import spamhaus_drop
import virustotal
from app import app
from evidence_cache import EvidenceCache
from quota import PublicQuota
from scheduler import Scheduler


@pytest.fixture(autouse=True)
def block_real_provider_requests(monkeypatch):
    monkeypatch.delenv("ABUSEIPDB_API_KEY", raising=False)
    monkeypatch.delenv("VIRUSTOTAL_API_KEY", raising=False)

    def unexpected_request(*args, **kwargs):
        pytest.fail("Provider transport must be mocked for automated verification.")

    monkeypatch.setattr(abuseipdb.HTTP, "request", unexpected_request)
    monkeypatch.setattr(virustotal.HTTP, "request", unexpected_request)
    monkeypatch.setattr(spamhaus_drop.HTTP, "request", unexpected_request)
    monkeypatch.setattr(virustotal, "QUOTA", PublicQuota(virustotal.REQUESTS_PER_DAY, virustotal.REQUESTS_PER_MINUTE))
    monkeypatch.setattr(abuseipdb, "QUOTA", PublicQuota(abuseipdb.REQUESTS_PER_DAY))
    scheduler = Scheduler(EvidenceCache())
    monkeypatch.setitem(app.extensions, "scheduler", scheduler)
    yield
    scheduler.close()
