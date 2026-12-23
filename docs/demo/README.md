# IP Triage Desk in action

[![IP Triage Desk walkthrough](thumbnail.jpg)](https://raw.githubusercontent.com/Neeraj829784/ip-triage-desk/main/docs/demo/main-demo.mp4)

[Full demo with narration (2:52)](main-demo.mp4) · [Silent overview (0:41)](short-demo.mp4) · [Transcript](transcript.md) · [On-screen summaries (SRT)](main-demo.srt)

The screenshots show recorded examples. Provider results can change. Select an image for the full-size view.

## Evidence quality

| Corroborated | Limited |
| --- | --- |
| [![Recent findings agree for 8.8.8.8](images/evidence-quality.png)](images/evidence-quality.png) | [![One suspicious verdict alongside a zero abuse score for 9.9.9.9](images/evidence-quality-limited.png)](images/evidence-quality-limited.png) |
| Both sources agree in this snapshot. | A single suspicious verdict warrants a closer look. |

At **1:43** the demo simulates a third case. When neither reputation provider returns usable evidence, the desk labels the result **Insufficient**.

## Run a lookup

| Preview | Preview |
| --- | --- |
| **Dashboard**<br>[![Dashboard](images/dashboard-home.png)](images/dashboard-home.png) | **Lookup guide**<br>[![Lookup guide](images/lookup-guide.png)](images/lookup-guide.png) |
| **Skipped entries and reasons**<br>[![Skipped entries and reasons](images/input-validation.png)](images/input-validation.png) | **Single address**<br>[![Single address](images/single-ip-result.png)](images/single-ip-result.png) |
| **Five addresses and fifteen checks**<br>[![Five addresses and fifteen checks](images/batch-results.png)](images/batch-results.png) | **Source coverage**<br>[![Source coverage](images/source-coverage.png)](images/source-coverage.png) |

## Inspect the findings

| Preview | Preview |
| --- | --- |
| **AbuseIPDB reports and confidence**<br>[![AbuseIPDB reports and confidence](images/abuseipdb-panel.png)](images/abuseipdb-panel.png) | **VirusTotal verdicts**<br>[![VirusTotal verdicts](images/virustotal-panel.png)](images/virustotal-panel.png) |
| **Spamhaus DROP network check**<br>[![Spamhaus DROP network check](images/spamhaus-panel.png)](images/spamhaus-panel.png) | **Filter to one address**<br>[![Filter to one address](images/filtered-results.png)](images/filtered-results.png) |

## Export and verify

| Preview | Preview |
| --- | --- |
| **CSV with blank cells and measured zeros**<br>[![CSV with blank cells and measured zeros](images/csv-export.png)](images/csv-export.png) | **Mobile dashboard**<br>[![Mobile dashboard](images/mobile-view.png)](images/mobile-view.png) |
| **Automated test results**<br>[![Automated test results](images/test-results.png)](images/test-results.png) | [Read the test instructions](../../README.md#offline-tests) |

## Architecture

![How the dashboard queries providers, caches results and assesses evidence](architecture-diagram.png)

[Back to the project](../../README.md)
