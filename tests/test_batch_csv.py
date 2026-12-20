import csv
from datetime import UTC, datetime
from io import StringIO
from ipaddress import IPv4Address
from uuid import uuid4

import pytest

from abuseipdb import AbuseIPDBEvidence
from app import app
from batch_csv import spreadsheet_cell
from lookup_result import LookupResult, LookupStatus, Provider


@pytest.mark.parametrize("value", [
    "=1+1", "+1", "-1", "@text", " \t=1+1", "\u200b＋1", "\rtext", "\ntext", "\ttext",
])
def test_formula_like_text_has_a_literal_prefix(value):
    assert spreadsheet_cell(value) == "[text] " + value


def test_download_uses_the_displayed_revision_and_preserves_csv_fields(monkeypatch):
    address = IPv4Address("192.0.2.1")
    stamp = datetime(2026, 12, 20, tzinfo=UTC)
    batch_id = uuid4()
    evidence = AbuseIPDBEvidence(0, 0, 0, None, isp='Provider, "North"\r\n第二行', domain=' =1+1')
    abuse = LookupResult(
        address, Provider.ABUSEIPDB, LookupStatus.NO_RECORD, "No reports.", evidence, stamp, cached=True,
    )
    vt = LookupResult(address, Provider.VIRUSTOTAL, LookupStatus.PENDING, "Queued.")
    snapshot = dict(batch_id=batch_id, revision=2, started=stamp, reports={address: (abuse, vt)})
    monkeypatch.setattr(app.extensions["scheduler"], "snapshot", lambda key: snapshot if key == batch_id else None)
    client = app.test_client()
    path = f"/batches/{batch_id}/export.csv"

    response = client.get(path, query_string={"revision": 2})
    assert response.status_code == 200
    assert response.mimetype == "text/csv"
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Content-Disposition"] == 'attachment; filename="ip-triage-batch.csv"'
    abuse_row, vt_row = list(csv.DictReader(StringIO(response.text, newline="")))
    assert abuse_row["address"] == vt_row["address"] == str(address)
    assert abuse_row["provider"] == "AbuseIPDB" and vt_row["provider"] == "VirusTotal"
    assert abuse_row["isp"] == evidence.isp and abuse_row["domain"] == "[text]  =1+1"
    assert abuse_row["score"] == abuse_row["total_reports"] == "0"
    assert abuse_row["status"] == "NO_RECORD" and abuse_row["reason"] == "No reports."
    assert abuse_row["cached"] == "yes" and abuse_row["retrieved_at"] == stamp.isoformat()
    assert abuse_row["source_reference"] == "https://docs.abuseipdb.com/api/v2#check-endpoint"
    assert abuse_row["observed_at"] == "" and abuse_row["freshness"] == "No usable observation"
    assert vt_row["status"] == "PENDING" and vt_row["reason"] == "Queued."
    assert vt_row["malicious"] == vt_row["score"] == vt_row["retrieved_at"] == ""
    assert vt_row["started_at"] == stamp.isoformat()

    snapshot["revision"] = 4
    stale = client.get(path, query_string={"revision": 2})
    assert stale.status_code == 409 and "Open the latest results" in stale.text
    assert "Content-Disposition" not in stale.headers
    assert client.get(f"/batches/{uuid4()}/export.csv?revision=2").status_code == 410
