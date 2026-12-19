import socket
from unittest.mock import patch

import pytest

from app import app


@pytest.mark.parametrize(
    ("case", "address", "status", "score", "reports"),
    [
        ("low-score", "192.0.2.10", "Evidence available", 0, "2"),
        ("strong-warning", "198.51.100.20", "Evidence available", 92, "18"),
        ("no-reports", "203.0.113.30", "No reports", 0, "0"),
        ("timeout", "203.0.113.40", "Timeout", None, None),
    ],
)
def test_demo_cases_use_synthetic_evidence_offline(monkeypatch, case, address, status, score, reports):
    monkeypatch.delenv("ABUSEIPDB_API_KEY", raising=False)
    with app.test_client() as client, patch.object(socket, "socket") as outbound_socket:
        response = client.post("/demo", data={"case": case, "ip": "8.8.8.8"})

    assert response.status_code == 200
    assert "Offline demo · Synthetic evidence" in response.text
    assert f"<code>{address}</code>" in response.text
    assert f"<strong>{status}</strong>" in response.text
    assert "AbuseIPDB fixture" in response.text
    assert 'Checked at <time datetime="' in response.text
    assert 'class="scale-marker"' not in response.text
    assert "8.8.8.8" not in response.text
    if score is None:
        assert "AbuseIPDB confidence score" not in response.text
        assert "<dt>Reports</dt>" not in response.text
    else:
        assert f"<dd>{score} / 100</dd>" in response.text
        assert f"<dd>{reports}</dd>" in response.text
    outbound_socket.assert_not_called()


@pytest.mark.parametrize("case", ["", "192.0.2.10", "invented-case"])
def test_demo_requires_a_named_case(case):
    with app.test_client() as client:
        response = client.post("/demo", data={"case": case})

    assert response.status_code == 400
    assert "Choose an offline demo case." in response.text
    assert "Lookup result" not in response.text
