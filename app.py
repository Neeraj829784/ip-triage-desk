from os import getenv

from flask import Flask, render_template, request

from abuseipdb import check_address
from demo import DEMO_CASES, demo_lookup
from validation import InvalidAddress, validate_address

app = Flask(__name__)


@app.context_processor
def demo_options():
    return {"demo_cases": DEMO_CASES}


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/lookup")
def lookup():
    submitted = request.form.getlist("ip")
    if len(submitted) > 1:
        return render_template("index.html", error="Enter one IPv4 address at a time."), 400

    try:
        address = validate_address(submitted[0] if submitted else "")
    except InvalidAddress as error:
        return render_template("index.html", error=str(error)), 400

    result = check_address(address, getenv("ABUSEIPDB_API_KEY", ""))
    return render_template("index.html", result=result), {"Cache-Control": "no-store"}


@app.post("/demo")
def run_demo():
    case = request.form.get("case", "")
    if case not in DEMO_CASES:
        return render_template("index.html", demo_error="Choose an offline demo case."), 400

    return render_template("index.html", result=demo_lookup(case), demo_case=case)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
