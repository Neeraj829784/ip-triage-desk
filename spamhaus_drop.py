"""Fetch the public IPv4 DROP feed and match validated addresses locally."""

import json
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from ipaddress import IPv4Address, IPv4Network
from pathlib import Path
from ssl import CERT_REQUIRED
from time import time

from urllib3 import PoolManager, Timeout
from urllib3.exceptions import HTTPError, InvalidHeader, NewConnectionError, TimeoutError
from urllib3.util import Retry

NAME = "Spamhaus DROP"
FEED_URL = "https://www.spamhaus.org/drop/drop_v4.json"
REFRESH_SECONDS = 86400
MAX_FEED_AGE = 93600  # The expiry interval in Spamhaus's DROP conversion example.
MAX_BYTES = 2 * 1024 * 1024
HTTP = PoolManager(cert_reqs=CERT_REQUIRED)


class DropStatus(StrEnum):
    PENDING = "Pending"
    LISTED = "Listed network"
    NO_MATCH = "No matching network"
    STALE = "Feed expired"
    MALFORMED = "Invalid feed"
    UNAVAILABLE = "Feed unavailable"
    TIMEOUT = "Feed download timed out"
    RATE_LIMITED = "Feed download rate limited"


@dataclass(frozen=True)
class DropNetwork:
    cidr: IPv4Network
    listing_ids: tuple[str, ...]


@dataclass(frozen=True)
class DropList:
    published_at: datetime
    copyright: str
    networks: tuple[DropNetwork, ...]


@dataclass(frozen=True)
class DropResult:
    status: DropStatus
    detail: str
    published_at: datetime | None = None
    retrieved_at: datetime | None = None
    copyright: str | None = None
    network: DropNetwork | None = None


PENDING = DropResult(DropStatus.PENDING, "Waiting for the local DROP feed check.")
UNAVAILABLE = DropResult(DropStatus.UNAVAILABLE, "The desk could not load the DROP feed.")


def parse_feed(payload: bytes) -> DropList:
    """Validate all records before using the list to determine a miss."""
    networks = {}
    metadata = None
    for line in payload.splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if not isinstance(row, dict) or metadata is not None:
            raise ValueError("Invalid DROP record order.")
        if row.get("type") == "metadata":
            metadata = row
            continue
        cidr, listing = row.get("cidr"), row.get("sblid")
        if not isinstance(cidr, str) or "/" not in cidr or not isinstance(listing, str) or not listing.strip():
            raise ValueError("Invalid DROP network record.")
        network = IPv4Network(cidr)
        if network.prefixlen == 0:
            raise ValueError("Invalid DROP network.")
        networks.setdefault(network, []).append(listing)
    if not metadata or not networks or type(metadata.get("records")) is not int:
        raise ValueError("Missing DROP records or metadata.")
    stamp, notice = metadata.get("timestamp"), metadata.get("copyright")
    if metadata["records"] != sum(map(len, networks.values())) or type(stamp) is not int or stamp < 0:
        raise ValueError("Invalid DROP feed metadata.")
    if not isinstance(notice, str) or not notice.strip():
        raise ValueError("Missing DROP feed attribution.")
    published = datetime.fromtimestamp(stamp, UTC)
    ordered = sorted(networks, key=lambda network: network.prefixlen, reverse=True)
    entries = tuple(DropNetwork(network, tuple(dict.fromkeys(networks[network]))) for network in ordered)
    return DropList(published, notice, entries)


def download_feed() -> tuple[DropStatus | None, bytes | None, float]:
    """Download the same bounded HTTPS resource for every batch."""
    try:
        response = HTTP.request(
            "GET", FEED_URL, headers={"Accept-Encoding": "identity"},
            timeout=Timeout(connect=3, read=5), retries=False, redirect=False, preload_content=False,
        )
        try:
            if response.status == 200:
                payload = response.read(MAX_BYTES + 1, decode_content=False)
                if len(payload) <= MAX_BYTES:
                    return None, payload, 0
                return DropStatus.MALFORMED, None, 0
            wait = 0
            if response.status in (429, 503):
                try:
                    wait = Retry(retry_after_max=10**12).get_retry_after(response) or 0
                except (InvalidHeader, ValueError, OverflowError):
                    pass
            status = DropStatus.RATE_LIMITED if response.status == 429 else DropStatus.UNAVAILABLE
            return status, None, wait
        finally:
            response.close()
            response.release_conn()
    except HTTPError as error:
        if isinstance(error, TimeoutError) and not isinstance(error, NewConnectionError):
            return DropStatus.TIMEOUT, None, 0
        return DropStatus.UNAVAILABLE, None, 0


class DropFeed:
    """Keep the latest feed and daily request reservation across restarts."""

    def __init__(self, path: Path, clock=time):
        self.path = path
        self.clock = clock

    def check(self, addresses: tuple[IPv4Address, ...]) -> dict[IPv4Address, DropResult]:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS drop_feed (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    next_attempt REAL NOT NULL DEFAULT 0,
                    failure TEXT, retrieved REAL, payload BLOB
                )
            """)
            now = self.clock()
            with db:
                db.execute("INSERT OR IGNORE INTO drop_feed (id) VALUES (1)")
                claimed = db.execute("""
                    UPDATE drop_feed SET next_attempt = ? WHERE id = 1 AND next_attempt <= ?
                """, (now + REFRESH_SECONDS, now)).rowcount
            if claimed:
                self._refresh(db)
            failure, retrieved, payload = db.execute(
                "SELECT failure, retrieved, payload FROM drop_feed WHERE id = 1"
            ).fetchone()
        if payload is None:
            status = DropStatus(failure) if failure else DropStatus.UNAVAILABLE
            result = DropResult(status, "The desk has no validated DROP list to check.")
            return dict.fromkeys(addresses, result)
        feed = parse_feed(payload)
        retrieved_at = datetime.fromtimestamp(retrieved, UTC)
        now = self.clock()
        if now >= feed.published_at.timestamp() + MAX_FEED_AGE or now < feed.published_at.timestamp():
            detail = "The feed timestamp is outside its validity window. Current membership is unknown."
            if failure:
                detail += f" Latest refresh: {failure.lower()}."
            result = DropResult(DropStatus.STALE, detail, feed.published_at, retrieved_at, feed.copyright)
            return dict.fromkeys(addresses, result)
        results = {}
        for address in addresses:
            match = next((entry for entry in feed.networks if address in entry.cidr), None)
            status = DropStatus.LISTED if match else DropStatus.NO_MATCH
            detail = (
                "Spamhaus listed the network containing this address."
                if match else "This feed contains no matching network. Other reputation findings still apply."
            )
            if failure:
                detail += f" Latest refresh: {failure.lower()}. The stored list is still within its validity window."
            results[address] = DropResult(status, detail, feed.published_at, retrieved_at, feed.copyright, match)
        return results

    def _refresh(self, db: sqlite3.Connection) -> None:
        status, payload, wait = download_feed()
        now = self.clock()
        if payload is not None:
            try:
                feed = parse_feed(payload)
                if feed.published_at.timestamp() > now:
                    raise ValueError("Future-dated DROP list.")
            except (ValueError, OverflowError, OSError, RecursionError):
                status, payload = DropStatus.MALFORMED, None
        with db:
            if payload is not None:
                db.execute("""
                    UPDATE drop_feed SET failure = NULL, retrieved = ?, payload = ?
                    WHERE id = 1
                """, (now, payload))
            else:
                db.execute("""
                    UPDATE drop_feed SET failure = ?, next_attempt = max(next_attempt, ?)
                    WHERE id = 1
                """, (status, now + wait))
