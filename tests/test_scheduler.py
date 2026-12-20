import json
from threading import Event
from time import monotonic, sleep
from unittest.mock import patch

import pytest
from urllib3 import HTTPResponse

import abuseipdb
import quota
import virustotal
from app import app
from desk_client import lookup_page
from evidence_cache import EvidenceCache
from scheduler import MAX_ACTIVE, QUEUE_SECONDS, SNAPSHOT_SECONDS, Scheduler


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ABUSEIPDB_API_KEY", "offline-abuse")
    monkeypatch.setenv("VIRUSTOTAL_API_KEY", "offline-vt")
    return app.test_client()


def wait_until(condition):
    end = monotonic() + 3
    while monotonic() < end:
        if condition():
            return
        sleep(.01)
    pytest.fail("Timed out waiting for the offline worker")


def abuse_report(*args, fields, **kwargs):
    data = {"ipAddress": fields["ipAddress"], "abuseConfidenceScore": 41, "totalReports": 3,
            "numDistinctUsers": 2, "lastReportedAt": "2026-12-18T10:00:00Z"}
    return HTTPResponse(status=200, body=json.dumps({"data": data}).encode())


def test_bounded_concurrent_progress_and_reuse(client, monkeypatch):
    gate = Event()
    started = Event()

    def delayed(*args, **kwargs):
        started.set()
        gate.wait(5)
        return HTTPResponse(status=404)

    with patch.object(virustotal.HTTP, "request", side_effect=delayed) as vt, \
         patch.object(abuseipdb.HTTP, "request", side_effect=abuse_report) as abuse:
        try:
            response = client.post("/lookup", data={"ip": "8.8.8.8"})
            assert response.status_code == 303 and "8.8.8.8" not in response.location
            assert started.wait(2)
            url = response.location + "?progress=1"
            wait_until(lambda: "41 / 100" in client.get(url).text)
            partial = client.get(url)
            assert 'data-finished="no"' in partial.text and "1 of 2" in partial.text
            assert "Pending" in partial.text and "<dt>Malicious" not in partial.text
            assert partial.headers["Cache-Control"] == "no-store"
            unchanged = client.get(url + "&since=2")
            assert unchanged.status_code == 204 and not unchanged.data
            links = [client.post("/lookup", data={"ip": "8[.]8[.]8[.]8"}).location
                     for _ in range(MAX_ACTIVE - 1)]
            assert len(set(links)) == MAX_ACTIVE - 1
            assert client.post("/lookup", data={"ip": "1.1.1.1"}).status_code == 503
        finally:
            gate.set()
        wait_until(lambda: 'data-finished="yes"' in client.get(url).text)
        assert all("No record" in client.get(link).text for link in links)
        assert vt.call_count == abuse.call_count == 1

        # A new scheduler must not resume old checks or spend quota on a GET.
        fresh = Scheduler(EvidenceCache())
        monkeypatch.setitem(app.extensions, "scheduler", fresh)
        gone = client.get(response.location)
        assert gone.status_code == client.get(url).status_code == 410
        assert "Batch interrupted or expired" in gone.text
        assert vt.call_count == abuse.call_count == 1
        fresh.close()


@pytest.fixture
def clock(monkeypatch):
    scheduler = app.extensions["scheduler"]
    now = [0]
    waits = []

    def advance(seconds):
        waits.append(seconds)
        now[0] += seconds
        return False

    monkeypatch.setattr(quota, "monotonic", lambda: now[0])
    monkeypatch.setattr(scheduler, "clock", lambda: now[0])
    monkeypatch.setattr(scheduler.stopping, "wait", advance)
    return now, waits


def test_25_cold_addresses_respect_seven_windows(client, clock):
    now, waits = clock
    times = []

    def record(*args, **kwargs):
        times.append(now[0])
        return HTTPResponse(status=404)

    entries = [f"8.8.8.{i}" for i in range(1, 26)]
    with patch.object(virustotal.HTTP, "request", side_effect=record), \
         patch.object(abuseipdb.HTTP, "request", side_effect=abuse_report) as abuse:
        page = lookup_page(client, data={"ip": ",".join(entries)})
    assert "50 of 50 checks finished" in page.text
    assert abuse.call_count == len(times) == 25
    assert times == [i // 4 * 60 for i in range(25)]
    assert waits == [60] * 6


@pytest.mark.parametrize("provider", [abuseipdb, virustotal])
def test_retry_once_with_shared_pause_and_no_tight_loop(client, clock, provider, monkeypatch):
    now, waits = clock
    other = "ABUSEIPDB" if provider == virustotal else "VIRUSTOTAL"
    monkeypatch.delenv(other + "_API_KEY")
    times = []

    def limited(*args, **kwargs):
        times.append(now[0])
        return HTTPResponse(status=429, headers={"Retry-After": "7"})

    with patch.object(provider.HTTP, "request", side_effect=limited):
        page = lookup_page(client, data={"ip": "8.8.8.8"})
        assert "Quota exhausted" in page.text
        assert times == [0, 7]
        lookup_page(client, data={"ip": "1.1.1.1"})
        assert times == [0, 7, 14, 21]
        assert waits == [7, 7, 7]


def test_daily_limit_and_upstream_reset(clock, monkeypatch):
    now, waits = clock
    limit = quota.PublicQuota(2)
    assert limit.reserve() == 0
    monkeypatch.setattr(quota, "time", lambda: 100)
    limit.observe(HTTPResponse(status=200, headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "220"}))
    assert limit.reserve() == 120
    now[0] = 120
    assert limit.reserve() == 0
    assert limit.reserve() == quota.DAY - 120
    now[0] = quota.DAY
    assert limit.reserve() == 0


def test_expiration_and_worker_failure(client, clock):
    now, _ = clock
    with patch.object(virustotal.HTTP, "request", side_effect=RuntimeError("sensitive")), \
         patch.object(abuseipdb.HTTP, "request", side_effect=abuse_report):
        response = lookup_page(client, data={"ip": "8.8.8.8"})
        assert "sensitive" not in response.text
        assert "Provider unavailable" in response.text and "41 / 100" in response.text
        now[0] += SNAPSHOT_SECONDS
        assert client.get(response.request.path).status_code == 410


def test_queued_work_expires_before_another_call(client, clock, monkeypatch):
    now, _ = clock
    monkeypatch.delenv("ABUSEIPDB_API_KEY")

    def slow(*args, **kwargs):
        now[0] += QUEUE_SECONDS
        return HTTPResponse(status=404)

    with patch.object(virustotal.HTTP, "request", side_effect=slow) as vt:
        page = lookup_page(client, data={"ip": "8.8.8.8,1.1.1.1"})
    assert "queue time limit reached" in page.text
    assert vt.call_count == 1


def test_short_retry_can_recover_without_repeating_other_provider(client, clock):
    _, waits = clock
    responses = [HTTPResponse(status=429, headers={"Retry-After": "3"}), HTTPResponse(status=404)]
    with patch.object(virustotal.HTTP, "request", side_effect=responses) as vt, \
         patch.object(abuseipdb.HTTP, "request", side_effect=abuse_report) as abuse:
        page = lookup_page(client, data={"ip": "8.8.8.8"})
    assert waits == [3]
    assert vt.call_count == 2 and abuse.call_count == 1
    assert "No record" in page.text and "41 / 100" in page.text
    assert 'data-status="QUOTA_EXHAUSTED"' not in page.text


def test_minute_wait_does_not_hold_other_worker_or_delay_cache_hits(client, monkeypatch):
    gate = Event()
    scheduler = app.extensions["scheduler"]
    for _ in range(4):
        assert virustotal.QUOTA.reserve() == 0

    def delay(seconds):
        assert 0 < seconds <= 60
        gate.wait(5)
        return True

    monkeypatch.setattr(scheduler.stopping, "wait", delay)
    with patch.object(abuseipdb.HTTP, "request", side_effect=abuse_report) as abuse:
        try:
            first = client.post("/lookup", data={"ip": "8.8.8.8"})
            wait_until(lambda: "Waiting for quota" in client.get(first.location).text)
            wait_until(lambda: "41 / 100" in client.get(first.location).text)
            second = client.post("/lookup", data={"ip": "8.8.8.8,1.1.1.1"})
            wait_until(lambda: client.get(second.location).text.count("41 / 100") == 2)
            assert "Cached</strong>" in client.get(second.location).text
            assert abuse.call_count == 2
        finally:
            gate.set()
