# Sources and evidence

Set the API keys you want to use in the project’s ignored `.env` file. Values exported in the server environment take precedence. Restart the desk after changing keys. [AbuseIPDB account](https://www.abuseipdb.com/account/api) · [VirusTotal API key setup](https://docs.virustotal.com/reference/intro/getting-started)

| Source | What the desk shows | What the desk sends |
| --- | --- | --- |
| AbuseIPDB | The provider’s confidence score, report count, distinct reporters and last report date for a 90-day lookup window. **No reports** refers to that window. | Public IPv4 address, the reporting window and a server-side key to the CHECK endpoint. [AbuseIPDB CHECK](https://docs.abuseipdb.com/api/v2#check-endpoint) |
| VirusTotal | Malicious, suspicious, harmless and undetected scanner counts, available scanner timeouts and last analysis time. **Undetected** means a scanner offered no opinion. **No record** means the IP report was absent. | Public IPv4 address and a server-side key to the IP report endpoint. [VirusTotal IP report](https://docs.virustotal.com/reference/ip-info) |
| Spamhaus DROP | Whether the address is in a listed network, the most specific matching range, its listing IDs and the feed date. | A request for the same public IPv4 list. The address is matched locally. [Spamhaus DROP](https://www.spamhaus.org/blocklists/do-not-route-or-peer/) |

VirusTotal says queried addresses may be scanned and added to its community dataset. Its public API has noncommercial and business-use restrictions. Use addresses approved for sharing and review your provider’s terms. [VirusTotal IP report notice](https://docs.virustotal.com/reference/ip-info) · [Public API terms](https://docs.virustotal.com/reference/public-vs-premium-api)

Outbound requests use fixed HTTPS provider endpoints, three-second connection timeouts and five-second read timeouts. Redirects are disabled. Both API keys stay on the server.

## Lookup flow

The [Flask app](../app.py) validates the addresses and passes the batch to the [scheduler](../scheduler.py). The reputation APIs receive the selected addresses. Spamhaus receives a request for the shared list, and the app uses that list to match addresses locally. The dashboard and CSV read the same batch revision.

```mermaid
flowchart TD
    input["Browser"] --> validation["Validate public IPv4"]
    validation --> queue["Batch scheduler"]
    queue --> reputation["AbuseIPDB and VirusTotal"]
    queue --> drop["Local DROP matching"]
    feed["Public DROP list"] --> drop
    reputation --> batch["Batch revision"]
    drop --> batch
    batch --> dashboard["Dashboard"]
    batch --> export["CSV"]
```

## Reading the assessment

| Label | Meaning |
| --- | --- |
| **Corroborated** | AbuseIPDB and VirusTotal both returned timely, usable findings and their signals agree under the desk’s rules. |
| **Limited** | Only one reputation provider returned usable evidence, a finding has a freshness gap, or the two providers’ signals differ. |
| **Insufficient** | Neither reputation provider returned a usable finding. |

The desk treats AbuseIPDB confidence of 50 or higher as a warning. Any malicious or suspicious VirusTotal detection contributes a warning from VirusTotal. Lower-confidence reports and harmless-only scanner opinions can support lower concern. The original values stay visible so the analyst can make the call. A timeout cannot supply a clean result. Spamhaus DROP gives separate network context.

## Observation freshness

AbuseIPDB uses the last report and the lookup’s reporting window. VirusTotal uses the last analysis and a local 30-day cutoff. An observation at the cutoff is timely. Older findings are stale. A missing date is undated, and a date after retrieval is future-dated.

The desk assesses a cached observation at batch start and assesses a new finding at retrieval. The provider’s observation time, retrieval time and approximate age of the cached response are shown separately.

## Reputation cache

AbuseIPDB and VirusTotal findings are held in process-local SQLite memory for an hour by default. Set `CACHE_TTL_SECONDS` to a whole number from 0 through 86400 in `.env`. Zero disables reuse. The cache key includes the address, provider and lookup parameters. Reuse preserves the original retrieval time. Empty responses and failures go through a fresh lookup when requested again.

The provider terms reviewed on 2026-12-20 do not establish a general right to archive or redistribute reports. Use the app within your account permissions. [AbuseIPDB terms](https://www.abuseipdb.com/legal) · [VirusTotal terms](https://www.virustotal.com/gui/terms-of-service)

## Spamhaus DROP

The first valid batch downloads the IPv4 list. Later batches check for an update at least 24 hours after the last attempt, subject to a longer server-requested wait. The ignored `instance/spamhaus-drop.sqlite3` file stores the latest validated feed, its source metadata and the download schedule across restarts. It contains no submitted addresses. [Spamhaus download guidance](https://www.spamhaus.org/faqs/do-not-route-or-peer-drop/)

The dashboard shows list publication and download as separate times. It uses the 26-hour expiry interval from the published conversion example. If the list expires, current membership is unknown. A failed refresh can still use a previously validated list while it is current. **No matching network** means that the address was absent from the current list. [Spamhaus DROP fair use policy](https://www.spamhaus.org/blocklists/drop-fair-use-policy/)
