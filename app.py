from datetime import UTC, datetime
from os import getenv
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, render_template, request
from waitress import serve

from enrichment import find_evidence
from evidence_cache import EvidenceCache
from lookup_result import Provider
from validation import InvalidAddress, validate_batch

MAX_REQUEST_BYTES = 4096
app = Flask(__name__)
app.extensions["evidence_cache"] = EvidenceCache()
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
    return render_template(
        "index.html",
        providers=Provider,
        configured=providers,
        lookup_enabled=bool(providers),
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

    keys = provider_keys()
    reports = {}
    for address in batch.addresses:
        reports[address] = tuple(
            find_evidence(address, source, key, app.extensions["evidence_cache"])
            for source, key in keys.items()
        )
    return render_desk(reports=reports, notes=batch.notes, checked_at=datetime.now(UTC))


def main():
    load_dotenv(Path(__file__).resolve().with_name(".env"), override=False, interpolate=False)
    ttl = int(getenv("CACHE_TTL_SECONDS", "3600"))
    app.extensions["evidence_cache"] = EvidenceCache(ttl)
    serve(app, host="127.0.0.1", port=5000, max_request_body_size=MAX_REQUEST_BYTES)


if __name__ == "__main__":
    main()
