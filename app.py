from collections import Counter
from os import getenv
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, Response, abort, redirect, render_template, request, url_for
from waitress import serve

from batch_csv import export_csv
from evidence_cache import EvidenceCache
from evidence_quality import assess_evidence
from lookup_result import LookupStatus, Provider
from provider_coverage import addresses_with_gaps, coverage_counts
from scheduler import QueueFull, Scheduler
from spamhaus_drop import DropFeed
from validation import InvalidAddress, validate_batch

MAX_REQUEST_BYTES = 4096
app = Flask(__name__)


def create_scheduler(ttl: int = 3600) -> Scheduler:
    return Scheduler(EvidenceCache(ttl), drop_feed=DropFeed(Path(app.instance_path) / "spamhaus-drop.sqlite3"))


app.extensions["scheduler"] = create_scheduler()
app.config.update(
    TRUSTED_HOSTS=["127.0.0.1", "localhost"],
    MAX_CONTENT_LENGTH=MAX_REQUEST_BYTES,
    DEBUG=False,
)


@app.after_request
def protect_response(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    if response.mimetype == "text/html":
        response.headers["Cache-Control"] = "no-store"
    return response


def provider_keys():
    return {
        Provider.ABUSEIPDB: getenv("ABUSEIPDB_API_KEY", "").strip(),
        Provider.VIRUSTOTAL: getenv("VIRUSTOTAL_API_KEY", "").strip(),
    }


def render_desk(**context):
    providers = [provider for provider, key in provider_keys().items() if key]
    drop_enabled = app.extensions["scheduler"].drop_feed is not None
    return render_template(
        "index.html",
        providers=Provider,
        configured=providers,
        lookup_enabled=bool(providers) or drop_enabled,
        drop_enabled=drop_enabled,
        destination=" and ".join(providers),
        virustotal_enabled=Provider.VIRUSTOTAL in providers,
        **context,
    )


@app.get("/")
def index():
    return render_desk()


@app.post("/lookup")
def lookup():
    # An unrelated browser origin must not be able to spend the provider quota.
    origin = request.headers.get("Origin")
    fetch_site = request.headers.get("Sec-Fetch-Site")
    if (origin is not None and origin != request.host_url.rstrip("/")) or (
        fetch_site not in (None, "same-origin", "none")
    ):
        abort(403)

    submitted = request.form.getlist("ip")
    if len(submitted) > 1:
        return render_desk(error="Submit a single address field."), 400

    try:
        batch = validate_batch(submitted[0] if submitted else "")
    except InvalidAddress as error:
        return render_desk(error=str(error)), 400

    if not batch.addresses:
        return render_desk(error="No public IPv4 addresses to check.", notes=batch.notes), 400

    try:
        batch_id = app.extensions["scheduler"].submit(batch, provider_keys())
    except QueueFull:
        return render_desk(error="The batch queue is full. Wait for a lookup to finish."), 503
    return redirect(url_for("batch_report", batch_id=batch_id), code=303)


@app.get("/batches/<uuid:batch_id>")
def batch_report(batch_id):
    snapshot = app.extensions["scheduler"].snapshot(batch_id)
    if snapshot is None:
        return render_desk(interrupted=True), 410
    polling = "progress" in request.args
    if polling and request.args.get("since", type=int) == snapshot["revision"]:
        return "", 204
    snapshot["coverage"] = coverage_counts(snapshot["reports"])
    snapshot["evidence_quality"] = {
        address: assess_evidence(results, snapshot["started"])
        for address, results in snapshot["reports"].items()
    }
    drop_results = snapshot.get("drop_results")
    snapshot["drop_coverage"] = Counter(result.status for result in drop_results.values()) if drop_results else {}
    snapshot["gap_count"] = addresses_with_gaps(snapshot["reports"], snapshot["evidence_quality"], drop_results)
    snapshot["statuses"] = LookupStatus
    if polling:
        return render_template("reports.html", **snapshot)
    return render_desk(**snapshot)


@app.get("/batches/<uuid:batch_id>/export.csv")
def batch_export(batch_id):
    snapshot = app.extensions["scheduler"].snapshot(batch_id)
    if snapshot is None:
        return render_desk(interrupted=True), 410
    if request.args.get("revision", type=int) != snapshot["revision"]:
        return render_desk(export_batch=batch_id), 409
    return Response(
        export_csv(snapshot),
        content_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="ip-triage-batch.csv"',
            "Cache-Control": "no-store",
        },
    )


def main():
    load_dotenv(Path(__file__).resolve().with_name(".env"), override=False, interpolate=False)
    ttl = int(getenv("CACHE_TTL_SECONDS", "3600"))
    app.extensions["scheduler"].close()
    scheduler = create_scheduler(ttl)
    app.extensions["scheduler"] = scheduler
    try:
        serve(app, host="127.0.0.1", port=5000, max_request_body_size=MAX_REQUEST_BYTES)
    finally:
        scheduler.close()


if __name__ == "__main__":
    main()
