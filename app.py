from datetime import UTC, datetime
from os import getenv
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, abort, render_template, request
from waitress import serve

from abuseipdb import check_address
from validation import InvalidAddress, validate_address

MAX_REQUEST_BYTES = 4096
app = Flask(__name__)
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


def render_desk(**context):
    return render_template(
        "index.html",
        lookup_enabled=bool(getenv("ABUSEIPDB_API_KEY", "").strip()),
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
        return render_desk(error="Enter one IPv4 address at a time."), 400

    try:
        address = validate_address(submitted[0] if submitted else "")
    except InvalidAddress as error:
        return render_desk(error=str(error)), 400

    result = check_address(address, getenv("ABUSEIPDB_API_KEY", ""))
    return render_desk(result=result, checked_at=datetime.now(UTC))


def main():
    load_dotenv(Path(__file__).resolve().with_name(".env"), override=False, interpolate=False)
    serve(app, host="127.0.0.1", port=5000, max_request_body_size=MAX_REQUEST_BYTES)


if __name__ == "__main__":
    main()
