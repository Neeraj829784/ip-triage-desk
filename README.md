<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/cover-dark.png">
    <source media="(prefers-color-scheme: light)" srcset="docs/images/cover-light.png">
    <img src="docs/images/cover-light.png" alt="IP Triage Desk" width="1440">
  </picture>
</h1>

**Decide which public IPv4 addresses to investigate first.** IP Triage Desk brings AbuseIPDB reports, VirusTotal scanner results and Spamhaus DROP listings into a local dashboard. Compare up to 25 entries at a time, see where evidence is missing and export the findings as CSV.

[Demos](#demo) · [Screenshots](docs/demo/README.md) · [Run locally](#run-locally) · [Source reference](docs/sources-and-evidence.md) · [Windows access](docs/using-the-desk.md#connect-from-windows)

## Demo

Five addresses produce fifteen checks. Which address would you review first? Watch how the analyst isolates a suspicious scanner verdict on an address with an abuse score of zero.

[![Animated preview of the batch lookup and evidence panels](docs/demo/demo.gif)](https://raw.githubusercontent.com/Neeraj829784/ip-triage-desk/main/docs/demo/main-demo.mp4)

**[Narrated walkthrough (2:52)](https://raw.githubusercontent.com/Neeraj829784/ip-triage-desk/main/docs/demo/main-demo.mp4)** · [Silent overview (0:41)](https://raw.githubusercontent.com/Neeraj829784/ip-triage-desk/main/docs/demo/short-demo.mp4) · [Transcript](docs/demo/transcript.md) · [Architecture](docs/demo/architecture-diagram.png)

The evidence walkthrough starts at **1:27**. Compare the two assessments in the [screenshot gallery](docs/demo/README.md#evidence-quality). The walkthrough shows the **Insufficient** case as a simulation.

## Two IPs, seven detections each

<a href="docs/images/dashboard.png">
  <picture>
    <source media="(max-width: 600px)" srcset="docs/images/batch-results-mobile.png">
    <img src="docs/images/batch-results.png" alt="VirusTotal flags both addresses. AbuseIPDB reports 90 out of 100 for the first and times out for the second.">
  </picture>
</a>

*Simulated findings using reserved documentation addresses. The live form skips these addresses.*

- **192.0.2.1 · Corroborated** — AbuseIPDB reports 90/100 confidence across five reports. VirusTotal records seven malicious detections. Both sources support the warning, and the address also falls within a listed DROP network.
- **192.0.2.250 · Limited** — The same seven detections warrant review. AbuseIPDB timed out, so the analyst has only one reputation finding. The absence of a DROP match says only that the address falls outside the listed networks.

**Evidence quality measures how well the sources support a conclusion.** Two timely findings can also disagree. For example, an AbuseIPDB score of 49/100 falls below the desk’s warning threshold of 50, while seven malicious VirusTotal detections trigger a warning. The desk keeps both values visible and labels the evidence **Limited**. If neither reputation provider returns a usable finding, the label is **Insufficient**.

[See the assessment rules](docs/sources-and-evidence.md#reading-the-assessment) · [Review the test cases](tests/test_evidence_quality.py)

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

## Review a batch

1. **Paste and validate.** Separate entries with commas or newlines. The desk accepts defanged dots (`[.]`) and explains skipped or duplicate entries. The desk rejects batches with more than 25 nonempty entries before lookup.
2. **Check coverage.** Select **Analyze**, then open **Source coverage** as results arrive. A timeout, an exhausted quota and a provider with no record each have a distinct status.
3. **Prioritize follow-up.** Sort by confidence, report count or malicious detections. Expand **Findings for** to compare when the provider observed the activity with when the desk retrieved it.
4. **Export the evidence.** **Download batch CSV** includes every accepted address in input order, one row per source, regardless of table filters. A measured zero appears as `0`. Missing measurements stay blank.

## Under the hood

[Flask](app.py) validates input and passes work to a [scheduler](scheduler.py) with a separate worker per source. The dashboard and [CSV export](batch_csv.py) share the same batch revision. Server-rendered HTML works with manual refresh, and JavaScript adds live progress updates.

The desk caches reputation findings in memory for one hour by default. Restarting clears the batches and reputation cache. A separate SQLite database retains the validated DROP feed and its update schedule without storing submitted IPs.

[Lookup flow](docs/sources-and-evidence.md#lookup-flow) · [Quotas and batch limits](docs/using-the-desk.md#batch-progress-and-limits) · [Troubleshooting](docs/using-the-desk.md#troubleshooting) · [Development records](docs/development/)

### Offline tests

The suite uses mocked providers and isolated caches. No live API keys are needed.

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```
