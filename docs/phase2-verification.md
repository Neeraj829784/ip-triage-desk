# Phase 2 verification

Verified on 2026-12-20 using Ubuntu 24.04, Python 3.12.3, Waitress and headless Chromium. The automated suite and browser exercised synthetic or mocked provider responses. A credentialed lookup remains outside this verification.

## Run and check locally

Follow the project setup and configure either or both provider keys in the server's `.env`. The README explains quota handling, account restrictions, SSH access and retention. [Setup and provider configuration](../README.md#run-locally-on-ubuntu) · [Batch limits](../README.md#batch-progress-and-limits)

Run the following from the project directory after installing the development requirements.

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q -s tests/test_phase2.py
```

The full suite passed 133 tests with a Python audit hook blocking outbound socket operations and asserting zero attempts. The named release tests exercise the batch page and CSV endpoint using a fresh in-memory SQLite database, a fixed clock and mocked transports. Chromium ran against a separate loopback Waitress process with mocked transports and external page requests blocked. Sorting, combined filters, expandable findings and CSV download passed, with no axe violations at 320 and 1280 pixels.

## Provider call counts

The cold and warm runs used the same two unique addresses, both providers, identical request parameters and usable findings. The submission also contained a defanged duplicate and a private address. Each export contained four rows.

| Run | New AbuseIPDB calls | New VirusTotal calls | Total new calls |
| --- | ---: | ---: | ---: |
| Cold, empty cache | 2 | 2 | 4 |
| Warm, same input before expiry | 0 | 0 | 0 |

A separate controlled-clock test advanced to one provider’s exact expiry and observed one additional call to that provider. The scheduler test simulated 25 VirusTotal requests over seven quota windows. These are transport-call counts and a simulated schedule. Live latency and provider accuracy require separate measurements. [Release scenario](../tests/test_phase2.py) · [Expiry test](../tests/test_cache.py) · [Scheduler tests](../tests/test_scheduler.py)

## Cache and export schema

| Data | Fields and retention |
| --- | --- |
| SQLite `evidence` cache | Composite key `(address, provider, parameters)`. The parameters include the AbuseIPDB report window or the VirusTotal endpoint version. `retrieved` and `expires` are UTC epoch seconds, and `fields` is JSON containing normalized provider evidence. Each entry expires after one hour by default. The database lives in memory for the current server process. |
| Batch snapshot | One provider outcome per normalized address, with the batch ID, revision, UTC start time, progress and skipped input records. Completed snapshots stay in process memory for up to 15 minutes, subject to the retention limit. |
| CSV | One row per normalized address and provider in input order. Rows carry the batch ID, revision, UTC timestamps, provider status code, reason, cache flag and source-specific fields. Empty evidence stays blank and measured zeroes export as zero. |

[SQLite schema](../evidence_cache.py) · [Batch snapshot](../scheduler.py) · [CSV columns](../batch_csv.py)

## Walkthrough

![Synthetic IP Triage Desk batch showing provider coverage, address filters and detailed evidence cards](images/phase2-batch.png)

The screenshot uses reserved documentation addresses and fabricated findings. The isolated browser fixture admitted those addresses for the capture. The normal application rejects them before contacting providers.

1. For **192.0.2.42**, read the AbuseIPDB confidence of 41 alongside the three reports and 90-day window. VirusTotal reported five malicious classifications and 38 harmless classifications. These measurements answer different questions. Look at the report and analysis dates before deciding how to follow up.
2. For **192.0.2.13**, VirusTotal returned only undetected classifications and AbuseIPDB was unavailable. The analyst has no scanner opinion and no corroborating source. For **192.0.2.25**, VirusTotal hit its quota and AbuseIPDB’s reports remain available to review.
3. Filter the table by the VirusTotal status or sort by its malicious count. Open an address to see the underlying fields. Download the CSV to preserve the full displayed batch revision, including gaps. [Dashboard instructions](../README.md#compare-addresses)
