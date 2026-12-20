"""Short-lived normalized findings for the current local server process."""

import json
import sqlite3
from dataclasses import asdict
from datetime import UTC, datetime
from ipaddress import IPv4Address
from threading import Lock
from time import time

from abuseipdb import AbuseIPDBEvidence
from lookup_result import LookupResult, LookupStatus, Provider
from virustotal import VirusTotalEvidence


class EvidenceCache:
    """Serialize access to one private SQLite database shared by local workers."""

    def __init__(self, ttl: int = 3600, clock=time):
        if not 0 <= ttl <= 86400:
            raise ValueError("CACHE_TTL_SECONDS must be between 0 and 86400.")
        self.ttl = ttl
        self.clock = clock
        self.lock = Lock()
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.execute("""
            CREATE TABLE evidence (
                address TEXT, provider TEXT, parameters TEXT,
                retrieved REAL NOT NULL, expires REAL NOT NULL, fields TEXT NOT NULL,
                PRIMARY KEY (address, provider, parameters)
            )
        """)

    def get(self, address: IPv4Address, provider: Provider, parameters: str) -> LookupResult | None:
        if not self.ttl:
            return None
        now = self.clock()
        with self.lock, self.db:
            self.db.execute("DELETE FROM evidence WHERE expires <= ?", (now,))
            row = self.db.execute("""
                SELECT retrieved, fields FROM evidence
                WHERE address = ? AND provider = ? AND parameters = ? AND retrieved <= ?
            """, (str(address), provider, parameters, now)).fetchone()
        if row is None:
            return None

        retrieved, fields = row
        values = json.loads(fields)
        if provider == Provider.ABUSEIPDB:
            date_field, model = "last_reported_at", AbuseIPDBEvidence
        else:
            date_field, model = "last_analysis_at", VirusTotalEvidence
        if values[date_field]:
            values[date_field] = datetime.fromisoformat(values[date_field])
        return LookupResult(
            address, provider, LookupStatus.USABLE, "Cached finding.", model(**values),
            datetime.fromtimestamp(retrieved, UTC), cached=True,
        )

    def put(self, result: LookupResult, parameters: str) -> None:
        if not self.ttl or result.status != LookupStatus.USABLE:
            return
        if result.evidence is None or result.retrieved_at is None or result.cached:
            return
        retrieved = result.retrieved_at.timestamp()
        fields = json.dumps(asdict(result.evidence), default=datetime.isoformat)
        with self.lock, self.db:
            self.db.execute("""
                INSERT OR REPLACE INTO evidence VALUES (?, ?, ?, ?, ?, ?)
            """, (str(result.address), result.provider, parameters, retrieved, retrieved + self.ttl, fields))

    def close(self):
        with self.lock:
            self.db.close()
