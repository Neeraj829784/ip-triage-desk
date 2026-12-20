"""Release scenarios through the batch and CSV endpoints with synthetic replies."""

import csv
import json
from datetime import UTC, datetime
from io import StringIO
from urllib.parse import urlsplit
from uuid import UUID

from urllib3 import HTTPResponse

import abuseipdb
import virustotal
from app import app
from desk_client import lookup_page


def report(payload):
    return HTTPResponse(status=200, body=json.dumps({"data": payload}).encode())


def scanner_report(address, *, malicious=5, harmless=13):
    return report({
        "id": address, "type": "ip_address",
        "attributes": {
            "last_analysis_date": 1797725000,
            "last_analysis_stats": {
                "malicious": malicious, "suspicious": 0, "harmless": harmless, "undetected": 17,
            },
        },
    })


def download(client, page):
    batch_id = page.request.path.rsplit("/", 1)[-1]
    snapshot = app.extensions["scheduler"].snapshot(UUID(batch_id))
    response = client.get(f"{page.request.path}/export.csv", query_string={"revision": snapshot["revision"]})
    assert response.status_code == 200
    return list(csv.DictReader(StringIO(response.text, newline="")))


def test_cold_and_warm_batch_through_csv(monkeypatch):
    stamp = datetime(2026, 12, 20, 4, 0, tzinfo=UTC)
    calls = {"AbuseIPDB": [], "VirusTotal": []}

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz):
            return stamp.astimezone(tz)

    def abuse_transport(method, url, *, fields, **kwargs):
        address = fields["ipAddress"]
        calls["AbuseIPDB"].append(address)
        return report({
            "ipAddress": address, "abuseConfidenceScore": 41,
            "totalReports": 3, "numDistinctUsers": 2, "lastReportedAt": "2026-12-18T10:00:00Z",
        })

    def vt_transport(method, url, **kwargs):
        address = urlsplit(url).path.rsplit("/", 1)[-1]
        calls["VirusTotal"].append(address)
        return scanner_report(address)

    monkeypatch.setenv("ABUSEIPDB_API_KEY", "synthetic")
    monkeypatch.setenv("VIRUSTOTAL_API_KEY", "synthetic")
    for provider, transport in [(abuseipdb, abuse_transport), (virustotal, vt_transport)]:
        monkeypatch.setattr(provider, "datetime", FixedClock)
        monkeypatch.setattr(provider.HTTP, "request", transport)
    monkeypatch.setattr(app.extensions["scheduler"].cache, "clock", lambda: stamp.timestamp())

    addresses = ["8.8.8.8", "9.9.9.9"]
    expected_calls = {source: addresses for source in calls}
    client = app.test_client()
    data = {"ip": "8[.]8[.]8[.]8, 10.0.0.1\n9.9.9.9,8.8.8.8"}
    for cached in (False, True):
        page = lookup_page(client, data=data)
        assert "4 of 4 checks finished" in page.text
        assert "Skipped entries" in page.text and "Duplicate of entry 1" in page.text
        assert calls == expected_calls
        rows = download(client, page)
        assert [(row["address"], row["provider"]) for row in rows] == [
            (address, source) for address in addresses for source in calls
        ]
        for abuse, vt in zip(rows[::2], rows[1::2]):
            assert abuse["score"] == "41" and abuse["malicious"] == ""
            assert vt["malicious"] == "5" and vt["score"] == ""
        assert {row["cached"] for row in rows} == {"yes" if cached else "no"}
        assert {row["retrieved_at"] for row in rows} == {stamp.isoformat()}
        print(f"{'warm' if cached else 'cold'} cumulative transport calls: "
              f"AbuseIPDB={len(calls['AbuseIPDB'])}, VirusTotal={len(calls['VirusTotal'])}")


def test_undetected_with_unavailable_source_remains_distinct_in_page_and_csv(monkeypatch):
    monkeypatch.setenv("ABUSEIPDB_API_KEY", "synthetic")
    monkeypatch.setenv("VIRUSTOTAL_API_KEY", "synthetic")
    monkeypatch.setattr(abuseipdb.HTTP, "request", lambda *args, **kwargs: HTTPResponse(status=503))
    monkeypatch.setattr(virustotal.HTTP, "request", lambda *args, **kwargs: scanner_report(
        "8.8.8.8", malicious=0, harmless=0,
    ))
    client = app.test_client()
    page = lookup_page(client, data={"ip": "8.8.8.8"})
    assert 'data-status="UNAVAILABLE"' in page.text
    assert 'data-status="NO_OPINIONS"' in page.text
    assert "Undetected means the scanner gave no opinion." in page.text
    abuse, vt = download(client, page)
    assert abuse["status"] == "UNAVAILABLE" and abuse["total_reports"] == ""
    assert vt["status"] == "NO_OPINIONS" and vt["undetected"] == "17" and vt["harmless"] == "0"
