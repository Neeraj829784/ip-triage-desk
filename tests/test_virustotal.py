import json
from ssl import CERT_REQUIRED
from unittest.mock import patch

import pytest
from urllib3 import HTTPResponse
from urllib3.exceptions import ReadTimeoutError

import abuseipdb
import virustotal
import quota as limits
from app import app
from desk_client import lookup_page

MOCK_KEY = "synthetic-virustotal-key"
ADDRESS = "8.8.8.8"


def provider_response(data, *, status=200, headers=None):
    return HTTPResponse(status=status, body=json.dumps(data).encode(), headers=headers)


def ip_report(**overrides):
    return {"data": {"id": ADDRESS, "type": "ip_address", "attributes": {
        "last_analysis_stats": {"malicious": 5, "suspicious": 2, "harmless": 34, "undetected": 17, "timeout": 1},
        "last_analysis_date": 1735689600,
        "country": "ZZ",
        "asn": 64496,
        "as_owner": "<b>Invented owner</b>",
        **overrides,
    }}}


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setenv("VIRUSTOTAL_API_KEY", MOCK_KEY)
    with patch.object(virustotal.HTTP, "request", return_value=provider_response(ip_report())) as request:
        yield request


def test_virustotal_only_uses_real_lookup_form_and_preserves_provider_counts(provider, caplog):
    with app.test_client() as client:
        landing = client.get("/")
        response = lookup_page(client, data={"ip": " 8[.]8[.]8[.]8 "})

    assert landing.status_code == 200
    assert "Analyze sends each unique public address to <strong>VirusTotal</strong>" in landing.text
    assert "VirusTotal may scan queried addresses" in landing.text
    assert 'type="submit" disabled' not in landing.text
    assert response.status_code == 200
    assert "Credentials unavailable" in response.text
    assert "AbuseIPDB confidence score" not in response.text
    for label, count in (("Malicious", 5), ("Suspicious", 2), ("Harmless", 34), ("Undetected", 17), ("Scanner timeouts", 1)):
        assert f"<dt>{label}</dt>" in response.text
        assert f"<dd>{count}</dd>" in response.text
    assert "2025-01-01 00:00 UTC" in response.text
    assert "Retrieved at <time" in response.text
    assert "Undetected means the scanner gave no opinion." in response.text
    assert "&lt;b&gt;Invented owner&lt;/b&gt;" in response.text
    assert MOCK_KEY not in landing.text + response.text + caplog.text

    provider.assert_called_once()
    args, kwargs = provider.call_args
    assert args == ("GET", f"https://www.virustotal.com/api/v3/ip_addresses/{ADDRESS}")
    assert kwargs["headers"] == {"Accept": "application/json", "x-apikey": MOCK_KEY}
    assert kwargs["timeout"].connect_timeout == 3
    assert kwargs["timeout"].read_timeout == 5
    assert kwargs["retries"] is False
    assert kwargs["redirect"] is False
    assert virustotal.HTTP.connection_pool_kw["cert_reqs"] == CERT_REQUIRED


@pytest.mark.parametrize("ip", ["bad input", "10.0.0.1", "203.0.113.5", "224.0.0.1", "2001:db8::1"])
def test_validation_runs_before_virustotal(provider, ip):
    with app.test_client() as client:
        response = lookup_page(client, data={"ip": ip})
    assert response.status_code == 400
    provider.assert_not_called()


@pytest.mark.parametrize(
    ("abuse_status", "vt_status", "shown_finding", "unavailable_finding"),
    [
        (200, 429, "AbuseIPDB confidence score", "<dt>Malicious</dt>"),
        (503, 200, "<dt>Malicious</dt>", "AbuseIPDB confidence score"),
    ],
)
def test_other_provider_evidence_survives_failure(
    provider, monkeypatch, abuse_status, vt_status, shown_finding, unavailable_finding,
):
    monkeypatch.setenv("ABUSEIPDB_API_KEY", "synthetic-abuse-key")
    abuse_response = provider_response({"data": {
        "ipAddress": ADDRESS,
        "abuseConfidenceScore": 41,
        "totalReports": 3,
        "numDistinctUsers": 2,
        "lastReportedAt": "2026-12-18T10:00:00Z",
    }}, status=abuse_status)
    provider.return_value = provider_response(ip_report(), status=vt_status)
    with patch.object(abuseipdb.HTTP, "request", return_value=abuse_response) as abuse:
        with app.test_client() as client:
            landing = client.get("/")
            response = lookup_page(client, data={"ip": ADDRESS})

    assert "<strong>AbuseIPDB and VirusTotal</strong>" in landing.text
    assert response.status_code == 200
    assert shown_finding in response.text
    assert unavailable_finding not in response.text
    assert ("Quota exhausted" if vt_status == 429 else "Provider unavailable") in response.text
    abuse.assert_called_once()
    provider.assert_called_once()


@pytest.mark.parametrize(
    ("status", "expected"),
    [(401, "Credentials rejected"), (403, "Credentials rejected"), (404, "No record"), (302, "Provider unavailable")],
)
def test_virustotal_http_outcomes_are_distinct(provider, caplog, status, expected):
    provider.return_value = provider_response({"error": {"message": MOCK_KEY}}, status=status)
    with app.test_client() as client:
        response = lookup_page(client, data={"ip": ADDRESS})
    assert f"<strong>{expected}</strong>" in response.text
    assert "<dt>Malicious</dt>" not in response.text
    assert MOCK_KEY not in response.text + caplog.text


def test_request_timeout_is_not_a_count_of_zero(provider):
    provider.side_effect = ReadTimeoutError(None, "/ip_addresses", "temporary timeout")
    with app.test_client() as client:
        response = lookup_page(client, data={"ip": ADDRESS})
    assert "<strong>Timeout</strong>" in response.text
    assert "<dt>Scanner timeouts</dt>" not in response.text


@pytest.mark.parametrize(
    ("stats", "display_counts"),
    [(None, False), ({}, False), ({"malicious": 0, "suspicious": 0, "harmless": 0, "undetected": 17}, True)],
)
def test_missing_data_and_undetected_are_not_harmless(provider, stats, display_counts):
    provider.return_value = provider_response(ip_report(last_analysis_stats=stats))
    with app.test_client() as client:
        response = lookup_page(client, data={"ip": ADDRESS})
    assert "<strong>No scanner opinions</strong>" in response.text
    assert ("<dd>17</dd>" in response.text) == display_counts
    assert "<strong>Evidence available</strong>" not in response.text


@pytest.mark.parametrize("payload", [
    {"data": {"id": "8.8.4.4", "type": "ip_address", "attributes": {}}},
    ip_report(last_analysis_stats={"malicious": 0, "suspicious": 0, "harmless": True, "undetected": 1}),
    ip_report(last_analysis_stats={"malicious": 5}),
    ip_report(last_analysis_date=10 ** 30),
])
def test_malformed_reports_never_render_as_evidence(provider, payload):
    provider.return_value = provider_response(payload)
    with app.test_client() as client:
        response = lookup_page(client, data={"ip": ADDRESS})
    assert "<strong>Invalid response</strong>" in response.text
    assert "<dt>Malicious</dt>" not in response.text


def test_virustotal_waits_after_upstream_rate_limit(provider, monkeypatch):
    monkeypatch.setattr(limits, "monotonic", lambda: 100.0)
    provider.return_value = provider_response({}, status=429, headers={"Retry-After": "120"})
    with app.test_client() as client:
        rate_limited = lookup_page(client, data={"ip": ADDRESS})
        repeated = lookup_page(client, data={"ip": ADDRESS})
    assert "Wait at least 120 seconds" in rate_limited.text
    assert "Wait 120 seconds" in repeated.text
    provider.assert_called_once()


def test_local_quota_reserves_no_more_than_four_calls_in_a_minute(provider, monkeypatch):
    app.extensions["scheduler"].cache.ttl = 0
    monkeypatch.setattr(limits, "monotonic", lambda: 100.0)
    with app.test_client() as client:
        for _ in range(4):
            assert "Evidence available" in lookup_page(client, data={"ip": ADDRESS}).text
        assert virustotal.QUOTA.reserve() == 60
    assert provider.call_count == 4


def test_local_quota_tracks_a_rolling_day(monkeypatch):
    now = 0.0
    monkeypatch.setattr(limits, "monotonic", lambda: now)
    quota = limits.PublicQuota(virustotal.REQUESTS_PER_DAY, virustotal.REQUESTS_PER_MINUTE)
    for _ in range(virustotal.REQUESTS_PER_DAY):
        assert quota.reserve() == 0
        now += limits.MINUTE
    assert quota.reserve() == limits.DAY - now
    now = float(limits.DAY)
    assert quota.reserve() == 0
