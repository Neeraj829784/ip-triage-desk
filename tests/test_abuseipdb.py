import json
from ssl import CERT_REQUIRED
from unittest.mock import patch

import pytest
from urllib3 import HTTPResponse
from urllib3.exceptions import ConnectTimeoutError, NewConnectionError, ReadTimeoutError

from abuseipdb import HTTP
from app import app

MOCK_KEY = "synthetic-key-for-tests"


@pytest.fixture
def provider(monkeypatch):
    monkeypatch.setenv("ABUSEIPDB_API_KEY", MOCK_KEY)
    with patch.object(HTTP, "request", side_effect=AssertionError("Unexpected provider request")) as request:
        yield request


def mock_response(provider, status=200, *, data=None, body=None, headers=None):
    if body is None:
        body = json.dumps({"data": data}).encode()
    provider.side_effect = None
    provider.return_value = HTTPResponse(body=body, status=status, headers=headers)


def evidence(**overrides):
    return {
        "ipAddress": "8.8.8.8",
        "abuseConfidenceScore": 0,
        "totalReports": 2,
        "numDistinctUsers": 1,
        "lastReportedAt": "2026-12-18T15:00:00+05:30",
        **overrides,
    }


def test_defanged_lookup_sends_normalized_address_and_renders_evidence(provider, caplog):
    mock_response(
        provider,
        data=evidence(countryCode="ZZ", isp="<b>Example ISP</b>", usageType="Example network", domain="example.test"),
    )
    with app.test_client() as client:
        response = client.post("/lookup", data={"ip": " 8[.]8[.]8[.]8 "})

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert "Evidence available" in response.text
    assert "<code>8.8.8.8</code>" in response.text
    assert "<span>Reporting window</span> <strong>90 days</strong>" in response.text
    assert "0 / 100" in response.text
    assert "<dd>2</dd>" in response.text
    assert "<dd>1</dd>" in response.text
    assert "2026-12-18 09:30 UTC" in response.text
    assert "<dd>ZZ</dd>" in response.text
    assert "&lt;b&gt;Example ISP&lt;/b&gt;" in response.text
    assert "<dd>Example network</dd>" in response.text
    assert "<dd>example.test</dd>" in response.text
    assert "Synthetic evidence" not in response.text
    assert MOCK_KEY not in response.text
    assert MOCK_KEY not in caplog.text
    provider.assert_called_once()
    args, kwargs = provider.call_args
    assert args == ("GET", "https://api.abuseipdb.com/api/v2/check")
    assert kwargs["fields"] == {"ipAddress": "8.8.8.8", "maxAgeInDays": 90}
    assert kwargs["headers"] == {"Accept": "application/json", "Key": MOCK_KEY}
    assert kwargs["timeout"].connect_timeout == 3
    assert kwargs["timeout"].read_timeout == 5
    assert kwargs["retries"] is False
    assert kwargs["redirect"] is False
    assert HTTP.connection_pool_kw["cert_reqs"] == CERT_REQUIRED


@pytest.mark.parametrize("raw", ["abc", "10[.]0[.]0[.]5", "127.0.0.1", "100.64.0.1", "224.0.0.1", "192.0.2.10"])
def test_skipped_addresses_never_call_provider_with_a_key(provider, raw):
    with app.test_client() as client:
        response = client.post("/lookup", data={"ip": raw})

    assert response.status_code == 400
    assert "Skipped" in response.text
    provider.assert_not_called()


def test_demo_never_calls_live_provider_with_a_key(provider):
    with app.test_client() as client:
        response = client.post("/demo", data={"case": "low-score"})

    assert "Offline demo · Synthetic evidence" in response.text
    provider.assert_not_called()


def test_missing_credentials_do_not_call_provider(provider, monkeypatch):
    monkeypatch.delenv("ABUSEIPDB_API_KEY")
    with app.test_client() as client:
        response = client.post("/lookup", data={"ip": "8.8.8.8"})

    assert "Credentials unavailable" in response.text
    assert "AbuseIPDB confidence score" not in response.text
    provider.assert_not_called()


def test_empty_record_preserves_zero_reports_and_absent_metadata(provider):
    mock_response(provider, data=evidence(totalReports=0, numDistinctUsers=0, lastReportedAt=None))
    with app.test_client() as client:
        response = client.post("/lookup", data={"ip": "8.8.8.8"})

    assert "<strong>No reports</strong>" in response.text
    assert "<strong>Unknown</strong>" in response.text
    assert "0 / 100" in response.text
    assert "Evidence available" not in response.text
    assert "<dt>ISP</dt>" not in response.text


@pytest.mark.parametrize(("score", "risk"), [(24, "Low"), (25, "Medium"), (59, "Medium"), (60, "High")])
def test_release_thresholds_in_rendered_lookup(provider, score, risk):
    mock_response(provider, data=evidence(abuseConfidenceScore=score))
    with app.test_client() as client:
        response = client.post("/lookup", data={"ip": "8.8.8.8"})

    assert response.status_code == 200
    assert f'<span class="risk risk-{risk.lower()}"><strong>{risk}</strong></span>' in response.text
    assert f"<dd>{score} / 100</dd>" in response.text


@pytest.mark.parametrize(
    ("status", "headers", "message"),
    [
        (401, {}, "Credentials rejected"),
        (403, {}, "Credentials rejected"),
        (429, {}, "Quota exhausted"),
        (429, {"Retry-After": "120"}, "Wait 120 seconds"),
        (302, {"Location": "https://example.test/"}, "Provider unavailable"),
        (500, {}, "Provider unavailable"),
    ],
)
def test_http_failure_details_are_distinct_and_do_not_echo_body(provider, caplog, status, headers, message):
    mock_response(provider, status, headers=headers, body=MOCK_KEY.encode())
    with app.test_client() as client:
        response = client.post("/lookup", data={"ip": "8.8.8.8"})

    assert message in response.text
    assert "<strong>Unknown</strong>" in response.text
    assert "AbuseIPDB confidence score" not in response.text
    assert MOCK_KEY not in response.text
    assert MOCK_KEY not in caplog.text
    provider.assert_called_once()


@pytest.mark.parametrize(
    ("failure", "status"),
    [
        (ConnectTimeoutError(MOCK_KEY), "Timeout"),
        (ReadTimeoutError(None, "/check", MOCK_KEY), "Timeout"),
        (NewConnectionError(None, MOCK_KEY), "Provider unavailable"),
    ],
)
def test_failed_lookup_after_success_shows_no_stale_evidence(provider, caplog, failure, status):
    mock_response(provider, data=evidence())
    with app.test_client() as client:
        success = client.post("/lookup", data={"ip": "8.8.8.8"})
        provider.side_effect = failure
        failure_response = client.post("/lookup", data={"ip": "1.1.1.1"})

    assert "<strong>Evidence available</strong>" in success.text
    assert f"<strong>{status}</strong>" in failure_response.text
    assert "<strong>Unknown</strong>" in failure_response.text
    assert "AbuseIPDB confidence score" not in failure_response.text
    assert "8.8.8.8" not in failure_response.text
    assert MOCK_KEY not in failure_response.text
    assert MOCK_KEY not in caplog.text


@pytest.mark.parametrize(
    ("data", "body", "message"),
    [
        (None, b"<html>", "did not return valid JSON"),
        (None, b"null", "omitted the check data"),
        ({}, None, "did not return the requested address"),
        (evidence(ipAddress="1.1.1.1"), None, "did not return the requested address"),
        (evidence(abuseConfidenceScore=None), None, "integer confidence score"),
        (evidence(abuseConfidenceScore=101), None, "integer confidence score"),
        (evidence(abuseConfidenceScore=True), None, "integer confidence score"),
        (evidence(totalReports="2"), None, "integer report and reporter counts"),
        (evidence(numDistinctUsers=3), None, "inconsistent"),
        (evidence(totalReports=0, numDistinctUsers=0, abuseConfidenceScore=30), None, "inconsistent"),
        (evidence(lastReportedAt=None), None, "without a last report date"),
        (evidence(lastReportedAt="yesterday"), None, "invalid last report date"),
    ],
)
def test_invalid_provider_data_is_never_shown_as_evidence(provider, data, body, message):
    mock_response(provider, data=data, body=body)
    with app.test_client() as client:
        response = client.post("/lookup", data={"ip": "8.8.8.8"})

    assert "<strong>Invalid response</strong>" in response.text
    assert message in response.text
    assert "AbuseIPDB confidence score" not in response.text
