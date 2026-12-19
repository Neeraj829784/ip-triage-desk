from datetime import UTC, datetime
from os import getenv

from flask import Flask, render_template, request

from abuseipdb import check_address
from demo import DEMO_CASES, demo_lookup
from lookup_result import LookupResult, LookupStatus
from validation import InvalidAddress, validate_address
from verdict import HIGH_SCORE_MINIMUM, MEDIUM_SCORE_MINIMUM, explain_verdict

app = Flask(__name__)


@app.context_processor
def dashboard_options():
    return {
        "demo_cases": DEMO_CASES,
        "medium_score_minimum": MEDIUM_SCORE_MINIMUM,
        "high_score_minimum": HIGH_SCORE_MINIMUM,
    }


@app.get("/")
def index():
    return render_template("index.html")


def render_lookup(result: LookupResult, *, demo_case: str | None = None):
    verdict = explain_verdict(result)
    if result.status == LookupStatus.SKIPPED:
        return render_template("index.html", error=verdict.reason), 400
    return render_template(
        "index.html",
        result=result,
        verdict=verdict,
        checked_at=datetime.now(UTC),
        demo_case=demo_case,
    ), {"Cache-Control": "no-store"}


@app.post("/lookup")
def lookup():
    submitted = request.form.getlist("ip")
    if len(submitted) > 1:
        return render_lookup(LookupResult(None, LookupStatus.SKIPPED, "Enter one IPv4 address at a time."))

    try:
        address = validate_address(submitted[0] if submitted else "")
    except InvalidAddress as error:
        return render_lookup(LookupResult(None, LookupStatus.SKIPPED, str(error)))

    result = check_address(address, getenv("ABUSEIPDB_API_KEY", ""))
    return render_lookup(result)


@app.post("/demo")
def run_demo():
    case = request.form.get("case", "")
    if case not in DEMO_CASES:
        return render_template("index.html", demo_error="Choose an offline demo case."), 400

    return render_lookup(demo_lookup(case), demo_case=case)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
