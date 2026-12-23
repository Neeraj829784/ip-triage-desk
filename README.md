<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/cover-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/images/cover-light.png">
    <img src="docs/images/cover-light.png" alt="IP Triage Desk" width="1440">
  </picture>
</h1>

**Five IPs in one alert. Fifteen checks. Which address deserves a closer look?**

IP Triage Desk brings AbuseIPDB reports, VirusTotal scanner verdicts and Spamhaus DROP network matches into one local dashboard. Compare up to **25 public IPv4 addresses** per batch, see where sources disagree and export the evidence behind your decision.

<p align="center">
  <a href="https://raw.githubusercontent.com/Neeraj829784/ip-triage-desk/main/docs/demo/main-demo.mp4"><strong>Narrated demo · 2:52</strong></a> &nbsp; · &nbsp;
  <a href="https://raw.githubusercontent.com/Neeraj829784/ip-triage-desk/main/docs/demo/short-demo.mp4"><strong>Silent overview · 0:41</strong></a>
</p>

<p align="center">
  <a href="https://raw.githubusercontent.com/Neeraj829784/ip-triage-desk/main/docs/demo/main-demo.mp4">
    <img src="docs/demo/demo.gif" width="720" alt="A batch lookup progresses from pasted addresses to individual reputation findings">
  </a>
</p>

<p align="center">
  <a href="#run-locally">Run locally</a> ·
  <a href="docs/demo/README.md">All 15 screenshots</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="docs/sources-and-evidence.md">Evidence rules</a>
</p>

## When the sources disagree

At **1:27** in the walkthrough, two addresses have the same AbuseIPDB confidence score of **0/100**. Only one draws a suspicious verdict from a VirusTotal scanner. That difference gives the analyst a reason to look closer.

[![Limited evidence for 9.9.9.9 with a zero abuse score and one suspicious scanner verdict](docs/demo/images/evidence-quality-limited.png)](docs/demo/images/evidence-quality-limited.png)

| Evidence quality | What the analyst sees | What to check next |
| --- | --- | --- |
| **[Corroborated](docs/demo/images/evidence-quality.png)** | Both reputation sources have timely findings and agree. | Check whether the shared signal supports concern or lowers it. |
| **[Limited](docs/demo/images/evidence-quality-limited.png)** | The sources disagree, one is missing or freshness is uncertain. | Inspect the individual verdicts, dates and provider status. |
| **Insufficient** | Neither reputation source returned usable evidence. | Check coverage and gather more evidence before deciding. |

The screenshots capture a point in time. The demo simulates the **Insufficient** case at **1:43**. Spamhaus DROP supplies separate network context. A missing DROP match alone cannot establish that an address is safe.

[How the desk weighs findings](docs/sources-and-evidence.md#reading-the-assessment) · [Simulated provider timeout](docs/images/dashboard.png) · [Assessment tests](tests/test_evidence_quality.py)

## From alert to CSV

| 1 · Validate the input | 2 · Track the batch |
| --- | --- |
| [![Skipped entries with individual reasons](docs/demo/images/input-validation.png)](docs/demo/images/input-validation.png) | [![Five addresses with all fifteen checks complete](docs/demo/images/batch-results.png)](docs/demo/images/batch-results.png) |
| Paste addresses separated by commas or newlines. The desk restores defanged dots (`[.]`) and explains each skipped entry. | Select **Analyze** to follow progress. Open [Source coverage](docs/demo/images/source-coverage.png) to distinguish timeouts, exhausted quotas and missing records. |
| **3 · Investigate a result** | **4 · Export the evidence** |
| [![Filter showing one address out of five](docs/demo/images/filtered-results.png)](docs/demo/images/filtered-results.png) | [![CSV preview distinguishing blank cells from measured zeros](docs/demo/images/csv-export.png)](docs/demo/images/csv-export.png) |
| Filter the batch, expand a finding and compare the provider’s observation time with the retrieval time. | **Download batch CSV** includes every accepted address in input order, even when filtered. Each source gets a row. Missing measurements stay blank and measured zeros remain `0`. |

[Mobile view](docs/demo/images/mobile-view.png) · [Lookup guide](docs/using-the-desk.md) · [Batch limits and quotas](docs/using-the-desk.md#batch-progress-and-limits)

## Run locally

From the repository root on Ubuntu with Python 3.12, create a virtual environment and install the runtime dependencies.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if [ ! -e .env ]; then install -m 600 .env.example .env; fi
```

Choose which sources to enable. Add API keys to the local `.env` file and restart the desk after changes. With no keys, you can still check DROP membership.

| Source | Setup | What leaves your machine |
| --- | --- | --- |
| AbuseIPDB | `ABUSEIPDB_API_KEY` | Each queried IP and a 90-day reporting window |
| VirusTotal | `VIRUSTOTAL_API_KEY` | Each queried IP |
| Spamhaus DROP | No key required | A request for the shared IPv4 list. The desk matches IPs locally. |

> [!IMPORTANT]
> Only submit addresses approved for sharing with the configured providers. Review the [data handling notes and provider terms](docs/sources-and-evidence.md) before your first lookup. The desk performs passive checks and never connects to the submitted IPs.

```bash
.venv/bin/python app.py
```

Open **[127.0.0.1:5000](http://127.0.0.1:5000/)**. The server listens on loopback. For access from a Windows machine, follow the [SSH tunnel guide](docs/using-the-desk.md#connect-from-windows).

## Architecture

[![Dashboard and scheduler connect to reputation providers, a local DROP check and SQLite cache, then share the results with the dashboard and CSV export](docs/demo/architecture-diagram.png)](docs/demo/architecture-diagram.png)

- **Independent checks.** The [Flask app](app.py) validates input and hands each batch to a [scheduler](scheduler.py) with a worker per source. JavaScript updates progress as checks finish. Manual refresh works too.
- **Traceable results.** The dashboard and [CSV export](batch_csv.py) read the same batch revision. Cached findings retain their original retrieval time.
- **Local storage.** Reputation findings stay in memory for one hour by default. Restarting clears them and the batches. A separate SQLite database retains the validated DROP feed and its update schedule without storing submitted addresses.

[Lookup flow](docs/sources-and-evidence.md#lookup-flow) · [Troubleshooting](docs/using-the-desk.md#troubleshooting) · [Development records](docs/development/)

### Offline tests

[The recorded test run](docs/demo/images/test-results.png) shows **173 passing tests**. The suite uses mocked providers and isolated caches. No live API keys are needed.

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```
