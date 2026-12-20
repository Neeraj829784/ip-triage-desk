# IP Triage Desk

A local dashboard for deciding which public IPv4 addresses deserve a closer look. Paste up to 25 addresses, compare the findings from three sources, and export the batch as CSV.

[Run locally](#run-locally) · [Read the results](#read-the-results) · [Windows via Tailscale](docs/using-the-desk.md#connect-from-windows) · [Source reference](docs/sources-and-evidence.md)

![IP Triage Desk showing two addresses, source outcomes, batch progress and a timeout beside scanner findings](docs/images/dashboard.png)

*The screenshot uses reserved example addresses and simulated provider responses.*

## Read the results

| Source | What you’ll see |
| --- | --- |
| **AbuseIPDB** | Abuse reports, distinct reporters, the confidence score and the last report date. |
| **VirusTotal** | Scanner classifications and the last analysis date, when available. |
| **Spamhaus DROP** | Whether the address belongs to a listed IPv4 network. The desk checks against a downloaded list on your machine. |

If AbuseIPDB times out while VirusTotal shows seven malicious detections, the row keeps all seven detections visible and marks the available reputation evidence as **Limited**. Open **Findings for** to see the original counts and dates. The [user guide](docs/using-the-desk.md) covers search, filters, and exports.

## Run locally

Use Python 3.12 on Ubuntu and create the virtual environment from the checkout.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if [ ! -e .env ]; then install -m 600 .env.example .env; fi
```

To enable the reputation APIs, set `ABUSEIPDB_API_KEY`, `VIRUSTOTAL_API_KEY`, or both in `.env`. Spamhaus DROP works without a key. See the [provider setup and data reference](docs/sources-and-evidence.md).

```bash
.venv/bin/python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000/) and submit a public IPv4 address you’re comfortable sharing with the providers named on the form. To open the desk on Windows, use the [SSH tunnel instructions](docs/using-the-desk.md#connect-from-windows).

## Development

The desk uses Flask, server-rendered templates, plain JavaScript, and SQLite. [The application](app.py) handles HTTP, [the scheduler](scheduler.py) coordinates lookups, and [the assessment service](evidence_quality.py) explains where the evidence agrees or has gaps.

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

The test suite uses mocked providers and isolated caches. [Development records](docs/development/) track verification and planned work.
