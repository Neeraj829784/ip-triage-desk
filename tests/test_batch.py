from unittest.mock import patch

import pytest
from urllib3 import HTTPResponse

import abuseipdb
import virustotal
from app import app
from desk_client import lookup_page
from validation import validate_batch


@pytest.mark.parametrize("separator", [",", "\n", "\r\n"])
def test_batch_normalizes_before_deduplicating(separator):
    batch = validate_batch(separator.join(["", "8[.]8[.]8[.]8", " ", "1.1.1.1", "8.8.8.8"]))
    assert list(map(str, batch.addresses)) == ["8.8.8.8", "1.1.1.1"]
    assert batch.notes[0].position == 3
    assert batch.notes[0].reason == "Duplicate of entry 1."


@pytest.mark.parametrize("count", [25, 26])
def test_limit_applies_before_skips_and_duplicates(monkeypatch, count):
    monkeypatch.setenv("ABUSEIPDB_API_KEY", "offline")
    monkeypatch.setenv("VIRUSTOTAL_API_KEY", "offline")
    entries = ["8[.]8[.]8[.]8", "10.0.0.1", "<script>bad</script>", "1.1.1.1"] + ["8.8.8.8"] * (count - 4)
    with patch.object(abuseipdb.HTTP, "request", return_value=HTTPResponse(status=503)) as abuse, \
         patch.object(virustotal.HTTP, "request", return_value=HTTPResponse(status=404)) as vt:
        response = lookup_page(app.test_client(), data={"ip": ",\n".join(entries)})
    if count == 26:
        assert response.status_code == 400
        assert "Limit of 25" in response.text
        abuse.assert_not_called()
        vt.assert_not_called()
        return
    assert response.status_code == 200
    assert "Duplicate of entry 1" in response.text and "Entry 25" in response.text
    assert "&lt;script&gt;bad" in response.text and "10.0.0.1" in response.text
    assert response.text.index("<code>8.8.8.8") < response.text.index("<code>1.1.1.1")
    assert [c.kwargs["fields"]["ipAddress"] for c in abuse.call_args_list] == ["8.8.8.8", "1.1.1.1"]
    assert [c.args[1].split("/")[-1] for c in vt.call_args_list] == ["8.8.8.8", "1.1.1.1"]
