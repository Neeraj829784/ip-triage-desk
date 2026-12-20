import csv
import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO, StringIO
from ipaddress import IPv4Address
from threading import Event
from uuid import UUID

import pytest
from urllib3 import HTTPResponse
from urllib3.exceptions import ReadTimeoutError

import spamhaus_drop as drop
import validation
from app import app
from desk_client import lookup_page

LISTED = IPv4Address("192.0.2.4")
UNLISTED = IPv4Address("198.51.100.7")
NOW = 1797724800


def feed_bytes(published=NOW, **metadata):
    records = [
        {"cidr": "192.0.2.0/24", "sblid": "SBL1"},
        {"cidr": "192.0.2.0/25", "sblid": "SBL2"},
        {"cidr": "192.0.2.0/25", "sblid": "SBL3"},
        {"type": "metadata", "timestamp": published, "records": 3, "copyright": "Synthetic attribution"},
    ]
    records[-1].update(metadata)
    return "\n".join(json.dumps(record) for record in records).encode()


def response(payload=None, *, status=200, headers=None):
    return HTTPResponse(body=BytesIO(payload or b""), status=status, headers=headers, preload_content=False)


def test_reuse_and_daily_limit_survive_restart(tmp_path, monkeypatch):
    now = NOW
    requests = []

    def request(method, url, **kwargs):
        requests.append((method, url, kwargs))
        return response(feed_bytes(now))

    monkeypatch.setattr(drop.HTTP, "request", request)
    path = tmp_path / "drop.db"
    original = drop.DropFeed(path, clock=lambda: now)
    results = original.check((LISTED, UNLISTED))
    assert results[LISTED].status == drop.DropStatus.LISTED
    assert str(results[LISTED].network.cidr) == "192.0.2.0/25"
    assert results[LISTED].network.listing_ids == ("SBL2", "SBL3")
    assert results[UNLISTED].status == drop.DropStatus.NO_MATCH
    assert "Other reputation findings still apply" in results[UNLISTED].detail
    now += drop.REFRESH_SECONDS - 1
    restarted = drop.DropFeed(path, clock=lambda: now)
    assert restarted.check((LISTED, UNLISTED)) == results
    assert len(requests) == 1
    now += 1
    assert restarted.check((LISTED,))[LISTED].published_at.timestamp() == now
    assert len(requests) == 2
    for method, url, kwargs in requests:
        assert (method, url) == ("GET", drop.FEED_URL)
        assert kwargs["redirect"] is False and kwargs["retries"] is False
        assert kwargs["timeout"].connect_timeout == 3 and kwargs["timeout"].read_timeout == 5
        assert "fields" not in kwargs


def test_expired_feed_with_failed_refresh_preserves_attribution_without_a_membership_claim(tmp_path, monkeypatch):
    now = NOW
    replies = iter([response(feed_bytes()), response(b"invalid")])
    monkeypatch.setattr(drop.HTTP, "request", lambda *args, **kwargs: next(replies))
    source = drop.DropFeed(tmp_path / "drop.db", clock=lambda: now)
    assert source.check((LISTED,))[LISTED].status == drop.DropStatus.LISTED
    now += drop.MAX_FEED_AGE - 1
    result = source.check((LISTED,))[LISTED]
    assert result.status == drop.DropStatus.LISTED and "invalid feed" in result.detail
    now += 1
    result = source.check((LISTED,))[LISTED]
    assert result.status == drop.DropStatus.STALE and result.network is None
    assert result.published_at.timestamp() == NOW and result.retrieved_at.timestamp() == NOW
    assert result.copyright == "Synthetic attribution"


@pytest.mark.parametrize("payload", [
    b"invalid", b"{}", feed_bytes(records=5), feed_bytes(copyright=""),
    feed_bytes(NOW + 1), feed_bytes() + b'\n{"cidr": "192.0.2.0/24"}',
    feed_bytes().replace(b"192.0.2.0", b"2001:db8::"), b" " * (drop.MAX_BYTES + 1),
])
def test_invalid_feed_is_never_treated_as_a_miss(tmp_path, monkeypatch, payload):
    monkeypatch.setattr(drop.HTTP, "request", lambda *args, **kwargs: response(payload))
    source = drop.DropFeed(tmp_path / "drop.db", clock=lambda: NOW)
    assert source.check((UNLISTED,))[UNLISTED].status == drop.DropStatus.MALFORMED


@pytest.mark.parametrize("http_status,expected", [
    (429, drop.DropStatus.RATE_LIMITED), (503, drop.DropStatus.UNAVAILABLE),
    (302, drop.DropStatus.UNAVAILABLE),
])
def test_failure_and_long_retry_after_survive_restart(tmp_path, monkeypatch, http_status, expected):
    now = NOW
    path = tmp_path / "drop.db"
    calls = []

    def request(*args, **kwargs):
        calls.append(args)
        return response(status=http_status, headers={"Retry-After": "100000"})

    monkeypatch.setattr(drop.HTTP, "request", request)
    assert drop.DropFeed(path, clock=lambda: now).check((LISTED,))[LISTED].status == expected
    now += drop.REFRESH_SECONDS
    if http_status in (429, 503):
        assert drop.DropFeed(path, clock=lambda: now).check((LISTED,))[LISTED].status == expected
        assert len(calls) == 1


def test_timeout_is_distinct(tmp_path, monkeypatch):
    def request(*args, **kwargs):
        raise ReadTimeoutError(None, drop.FEED_URL, "Synthetic timeout.")

    monkeypatch.setattr(drop.HTTP, "request", request)
    assert drop.DropFeed(tmp_path / "drop.db", clock=lambda: NOW).check((LISTED,))[LISTED].status == drop.DropStatus.TIMEOUT


def test_drop_only_batch_polls_and_exports_the_same_findings(tmp_path, monkeypatch):
    scheduler = app.extensions["scheduler"]
    scheduler.drop_feed = drop.DropFeed(tmp_path / "drop.db", clock=lambda: NOW)
    scheduler.drop_worker = ThreadPoolExecutor(max_workers=1)
    original = validation.validate_address
    monkeypatch.setattr(validation, "validate_address", lambda raw: {
        str(LISTED): LISTED, str(UNLISTED): UNLISTED,
    }.get(raw.strip()) or original(raw))
    requested = Event()
    release = Event()
    calls = []

    def request(*args, **kwargs):
        calls.append(args)
        requested.set()
        assert release.wait(2)
        return response(feed_bytes())

    monkeypatch.setattr(drop.HTTP, "request", request)
    client = app.test_client()
    assert "Spamhaus DROP checks run locally" in client.get("/").text
    assert client.post("/lookup", data={"ip": "127.0.0.1"}).status_code == 400
    assert not calls
    try:
        redirect = client.post("/lookup", data={"ip": f"{LISTED},{UNLISTED}"})
        assert redirect.status_code == 303 and requested.wait(2)
        batch_id = UUID(redirect.location.rsplit("/", 1)[-1])
        snapshot = scheduler.snapshot(batch_id)
        assert not snapshot["finished"] and snapshot["total"] == 2 and snapshot["revision"] == 0
        assert "Waiting for the local DROP feed check" in client.get(redirect.location).text
    finally:
        release.set()
    page = lookup_page(client, data={"ip": f"{LISTED},{UNLISTED}"})
    report = client.get(redirect.location, query_string={"progress": 1, "since": 0})
    assert "Listed network" in report.text and "No matching network" in report.text
    assert "Insufficient" in report.text and "SBL2" in report.text
    assert "Synthetic attribution" in page.text
    snap = scheduler.snapshot(batch_id)
    assert snap["revision"] == 4 and snap["finished"] and len(calls) == 1
    csv_response = client.get(f"{redirect.location}/export.csv?revision=4")
    rows = [row for row in csv.DictReader(StringIO(csv_response.text)) if row["provider"] == drop.NAME]
    assert [row["status"] for row in rows] == ["LISTED", "NO_MATCH"]
    assert rows[0]["drop_cidr"] == "192.0.2.0/25" and rows[0]["drop_listing_ids"] == "SBL2, SBL3"
    assert rows[0]["drop_copyright"] == "Synthetic attribution"
    assert rows[0]["drop_published_at"] == snap["drop_results"][LISTED].published_at.isoformat()
    assert rows[0]["source_reference"] == drop.FEED_URL
    assert rows[1]["drop_cidr"] == ""
