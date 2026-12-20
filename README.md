<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/cover-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/images/cover-light.png">
    <img src="docs/images/cover-light.png" alt="IP Triage Desk" width="1440">
  </picture>
</h1>

Compare AbuseIPDB reports, VirusTotal scanner findings, and Spamhaus DROP network listings for up to 25 public IPv4 addresses. Review the findings on your machine and export the batch as CSV.

**[Run locally](#run-locally)** · [Dashboard example](#dashboard-example) · [Windows via Tailscale](docs/using-the-desk.md#connect-from-windows) · [Source reference](docs/sources-and-evidence.md)

## Dashboard example

<a href="docs/images/dashboard.png">
  <picture>
    <source media="(max-width: 600px)" srcset="docs/images/batch-results-mobile.png">
    <img src="docs/images/batch-results.png" alt="Two example IPs showing a corroborated warning and a warning with limited evidence">
  </picture>
</a>

The second IP still shows **7 malicious detections** after AbuseIPDB times out. Its evidence quality is **Limited** because only one reputation provider returned a usable finding. The DROP column shows whether each IP belongs to a listed network.

*The examples use reserved addresses and simulated findings.* [View the full dashboard](docs/images/dashboard.png)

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

The desk uses Flask, server-rendered templates, plain JavaScript, and SQLite. [See how a request moves through the app](docs/sources-and-evidence.md#lookup-flow).

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

The tests use mocked providers and isolated caches.

| Guide | What it covers |
| --- | --- |
| [Using the desk](docs/using-the-desk.md) | Search, filters, CSV export and opening the dashboard from Windows. |
| [Sources and evidence](docs/sources-and-evidence.md) | What each source receives, timestamps, caching and evidence quality. |
| [Development records](docs/development/) | Test results, design decisions and remaining work. |
