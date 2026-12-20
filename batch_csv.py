import csv
from dataclasses import asdict
from datetime import UTC, datetime
from io import StringIO
from unicodedata import category

from spamhaus_drop import FEED_URL, NAME

EVIDENCE_COLUMNS = (
    "score", "total_reports", "distinct_reporters", "window_days", "last_reported_at",
    "country_code", "isp", "usage_type", "domain",
    "malicious", "suspicious", "harmless", "undetected", "scanner_timeouts",
    "last_analysis_at", "country", "asn", "as_owner",
)
COLUMNS = (
    "batch_id", "revision", "started_at", "address", "provider", "status",
    "reason", "retrieved_at", "cached", *EVIDENCE_COLUMNS,
    "source_reference", "observed_at", "freshness",
    "drop_cidr", "drop_listing_ids", "drop_published_at", "drop_copyright",
)


def spreadsheet_cell(value):
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat()
    if isinstance(value, str) and value:
        # Some importers strip whitespace or invisible characters before reading a formula.
        start = 0
        while start < len(value) and (value[start].isspace() or category(value[start]) in ("Cc", "Cf")):
            start += 1
        if value.startswith(("\t", "\r", "\n")) or value[start:start + 1] in ("=", "+", "-", "@", "＝", "＋", "－", "＠"):
            return "[text] " + value
    return value


def export_csv(snapshot):
    """Serialize one batch revision in input order, with one row per provider check."""
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=COLUMNS, quoting=csv.QUOTE_ALL)
    writer.writeheader()
    for address, results in snapshot["reports"].items():
        batch_row = {
            "batch_id": str(snapshot["batch_id"]),
            "revision": snapshot["revision"],
            "started_at": snapshot["started"],
            "address": str(address),
        }
        for result in results:
            row = {
                **batch_row,
                "provider": result.provider,
                "status": result.status.name,
                "reason": result.detail,
                "retrieved_at": result.retrieved_at,
                "cached": "yes" if result.cached else "no",
                "source_reference": result.source_reference,
                "observed_at": result.observed_at,
                "freshness": result.freshness(snapshot["started"]),
            }
            if result.evidence is not None:
                row.update(asdict(result.evidence))
            writer.writerow({key: spreadsheet_cell(value) for key, value in row.items()})
        if snapshot.get("drop_results"):
            drop = snapshot["drop_results"][address]
            row = {
                **batch_row,
                "provider": NAME,
                "status": drop.status.name,
                "reason": drop.detail,
                "retrieved_at": drop.retrieved_at,
                "source_reference": FEED_URL,
                "drop_cidr": str(drop.network.cidr) if drop.network else None,
                "drop_listing_ids": ", ".join(drop.network.listing_ids) if drop.network else None,
                "drop_published_at": drop.published_at,
                "drop_copyright": drop.copyright,
            }
            writer.writerow({key: spreadsheet_cell(value) for key, value in row.items()})
    return output.getvalue()
