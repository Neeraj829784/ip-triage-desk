# Phase 2 · Multi-source batch triage

**Intermediate · v2.0.0 · 30–36 hours**

Start after [Phase 1](phase1%20plan.md) passes its release checks. An analyst can paste up to 25 addresses, see early findings while slower checks finish, compare sources and export the results.

[Next phase](phase3%20plan.md)

## Implementation order

The single-address comparison shipped independently. The batch workflow now reuses its provider panels.

- [x] **2.1 · Extend validation to batches.** Split comma-separated and multiline input, ignore empty separators and enforce a 25-entry limit before lookups. Reject the whole submission if it exceeds the limit. Normalize before deduplication, preserve first-seen order and show which entries were skipped or duplicated. Reuse Phase 1 validation for each entry. On 2026-12-20, offline checks verified two unique addresses per mocked provider from 25 mixed entries and zero calls for 26 entries. Chromium verified skips, copy and keyboard submission at desktop and phone widths.
- [x] **2.2 · Add side-by-side provider results.** One address returns independent AbuseIPDB and [VirusTotal IP report](https://docs.virustotal.com/reference/ip-info) panels. The page preserves the original fields and separates provider observation times from retrieval times in UTC. On 2026-12-20, mocked HTTP checks in Chromium showed both panels and verified that AbuseIPDB's findings stayed visible when VirusTotal returned HTTP 429. A layout review on the same date verified that the provider counts remain above the network details when the panels stack on small screens. The offline suite passed 96 tests. Checks update independently through the scheduler in 2.4. GreyNoise remains optional pending a separate review of free access and terms. A credentialed VirusTotal smoke test is deferred until an approved public IP is chosen for a live lookup.
- [x] **2.3 · Cache usable responses in SQLite.** Key rows by normalized IP, provider and lookup parameters. Store normalized fields with retrieval and expiry times. Start with a configurable one-hour lifetime for usable results. Check provider use and retention terms before persisting live data. Never cache a failed request as evidence. Use isolated databases for automated verification. On 2026-12-20, mocked calls measured two cold, zero warm and one after a single expiry. The [terms review](../README.md#local-cache) led to process-local SQLite in memory. Restart clears cached evidence.
- [x] **2.4 · Schedule bounded lookups.** Run independent providers concurrently with a small worker pool. Share each provider's quota across active batches, reuse in-flight requests and honor retry timing. Return a batch identifier promptly. Let the page poll progress. Stop retrying at a documented limit, preserve partial results and make interruption visible after restart. On 2026-12-20, eight overlapping mocked batches shared one call per provider. A simulated clock verified 25 VirusTotal checks in seven windows and a single retry for short rate limits. Chromium verified partial results, interrupted polling and manual refresh. The offline suite passed 120 tests. [Limits and retention](../README.md#batch-progress-and-limits) apply per process. Restart drops the queue and server snapshots, while open pages keep previously displayed findings.
- [x] **2.5 · Summarize provider coverage.** Explain which sources returned evidence, which returned no record and which are still pending or unavailable. Build the summary from the same provider results shown on screen and in exports. Keep each provider's reported fields and any warning visible when another source is missing. On 2026-12-20, offline tests and Chromium verified distinct outcomes and partial results using mocked providers. The snapshot remains available for export in 2.7.
- [x] **2.6 · Build the results table.** Show totals, progress, normalized address, responding sources and cache age. Add search, provider status filters, sorting by an explicitly selected provider field and expandable findings using the provider panels from 2.2. Keep missing values separate from zero when sorting. Preserve the original order as a stable tie-breaker. On 2026-12-20, Chromium verified sorting with equal values, zero and missing data, filtering, cached age, and polling with an open report. Search, filtering and sorting require JavaScript. The table and expandable reports also work in input order with manual refresh.
- [x] **2.7 · Export the investigation.** Generate CSV from the displayed investigation snapshot. Include provider names, statuses, reasons and timestamps. Quote fields correctly and prevent spreadsheet formula execution in text fields. On 2026-12-20, CSV round-trip tests preserved commas, quotes, line breaks and Unicode. Chromium downloaded partial and final revisions and verified stale-link handling. The download includes all rows in input order. Formula-like text gets a visible prefix. The full offline suite passed 131 tests.
- [x] **2.8 · Validate the release.** Expand the offline suite with mocked provider responses, a controllable clock and a temporary database. Document the provider setup, schema, quota behavior and how to compare findings. On 2026-12-20, all 133 offline tests passed with outbound socket operations blocked and zero attempts observed. Two unique addresses made four cold calls and zero additional warm calls across both mocked sources. The [verification record](phase2-verification.md) includes the schema, browser checks, limitations and a reviewed synthetic screenshot.

## Provider comparison

- Present AbuseIPDB's confidence and reports, VirusTotal's scanner categories and any available GreyNoise classification in separate panels.
- Display measured values with their source and time context. Keep undetected, harmless, no record and unavailable distinct. Preserve a source's warning when another source is pending or fails.
- Summarize what came back and what is missing in plain language. Leave weighting and investigation priority to the analyst.

## Release checks

| Scenario | Acceptance condition |
| --- | --- |
| 25 entries with duplicates, invalid and private IPs | Exactly one lookup per unique public IP per enabled provider on a cold cache |
| 26 entries | Clear validation error and zero outgoing requests |
| VirusTotal rate limit while AbuseIPDB succeeds | Partial evidence visible, no tight retry loop |
| Identical repeat, then one expired source | Zero extra calls, then exactly one refresh for that IP |
| Five malicious detections and AbuseIPDB confidence 41 | Both figures appear in their own source panels with their original units |
| Only undetected results and an unavailable second source | Display undetected results and identify the unavailable source |
| Automated batch check with mocked providers and external networking disabled | Results, sorting, filtering and CSV work with no requests to a real provider |

The batch scheduler respects VirusTotal's [Public API limits](https://docs.virustotal.com/reference/public-vs-premium-api) of four requests per minute and 500 per day with a rolling in-process limit. At four requests per minute, 25 uncached addresses can span seven request windows. The [AbuseIPDB API](https://docs.abuseipdb.com/api/v2) check budget uses a conservative rolling 1,000 requests per day.
