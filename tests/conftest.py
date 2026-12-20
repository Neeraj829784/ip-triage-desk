import pytest

import abuseipdb
import virustotal
from app import app
from evidence_cache import EvidenceCache


@pytest.fixture(autouse=True)
def block_real_provider_requests(monkeypatch):
    monkeypatch.delenv("ABUSEIPDB_API_KEY", raising=False)
    monkeypatch.delenv("VIRUSTOTAL_API_KEY", raising=False)

    def unexpected_request(*args, **kwargs):
        pytest.fail("Provider transport must be mocked for automated verification.")

    monkeypatch.setattr(abuseipdb.HTTP, "request", unexpected_request)
    monkeypatch.setattr(virustotal.HTTP, "request", unexpected_request)
    monkeypatch.setattr(virustotal, "QUOTA", virustotal.PublicQuota())
    cache = EvidenceCache()
    monkeypatch.setitem(app.extensions, "evidence_cache", cache)
    yield
    cache.close()
