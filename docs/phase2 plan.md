# Phase 2 · Multi-source batch triage

**Intermediate · v2.0.0 · 30–36 hours**

Start after [Phase 1](phase1%20plan.md) passes its release checks. An analyst can paste up to 25 addresses, see early findings while slower checks finish, compare sources and export the results.

[Next phase](phase3%20plan.md)

## Implementation order

- [ ] **2.1 · Extend validation to batches.** Split comma-separated and multiline input, ignore empty separators and enforce a 25-entry limit before lookups. Reject the whole submission if it exceeds the limit. Normalize before deduplication, preserve first-seen order and show which entries were skipped or duplicated. Reuse Phase 1 validation for each entry.
- [ ] **2.2 · Add a common provider result.** Adapt AbuseIPDB and add [VirusTotal IP reports](https://docs.virustotal.com/reference/ip-object). Preserve each provider's status, normalized fields, observation time when available and retrieval time in UTC. Keep malicious, suspicious, harmless and undetected counts distinct. Add [GreyNoise Community](https://docs.greynoise.io/docs/using-the-greynoise-community-api) only when free access permits. The two core providers must work independently.
- [ ] **2.3 · Cache usable responses in SQLite.** Key rows by normalized IP, provider and lookup parameters. Store normalized fields with retrieval and expiry times. Start with a configurable one-hour lifetime for usable results. Check provider use and retention terms before persisting live data. Never cache a failed request as evidence. Store demo records separately. A repeat lookup should request only missing or expired sources.
- [ ] **2.4 · Schedule bounded lookups.** Run independent providers concurrently with a small worker pool. Share each provider's quota across active batches, reuse in-flight requests and honor retry timing. Return a batch identifier promptly. Let the page poll progress. Stop retrying at a documented limit, preserve partial results and make interruption visible after restart.
- [ ] **2.5 · Implement transparent scoring.** Use one deterministic function for all views. Apply the provisional policy below and expose every contribution. Test boundary values, missing observations and provider disagreements before changing the weights.
- [ ] **2.6 · Build the results table.** Show totals, progress, normalized address, provisional or final risk, responding sources and cache age. Add search, risk filtering, sorting and expandable reasons. Display pending, unavailable, no record and failed states separately. Preserve the original order as a stable tie-breaker.
- [ ] **2.7 · Export the investigation.** Generate CSV from the displayed investigation snapshot. Include statuses, reasons, timestamps and a demo indicator. Quote fields correctly and prevent spreadsheet formula execution in text fields. Verify a round trip with commas, quotes and line breaks.
- [ ] **2.8 · Validate the release.** Expand the offline suite with mocked provider responses, a controllable clock and a temporary database. Document the provider setup, schema, quota behavior and scoring policy. Add a batch screenshot and compare cold and warm request counts.

## Proposed scoring policy

Use the Phase 1 score only in that release. In Phase 2, calculate a separate project score from usable evidence.

| Signal | Proposed points |
| --- | ---: |
| VirusTotal malicious results, 1–4 or 5 and above | 20 or 40, mutually exclusive |
| VirusTotal suspicious results | 2 per result, capped at 10 |
| AbuseIPDB confidence with reports | Half the provider value, rounded down |
| GreyNoise malicious classification | 15 |
| GreyNoise recognized service | Context flag pending Phase 3 conflict testing |

Clamp the sum to 0–100 and show the raw contributions. High starts at 60, Medium at 25. Below 25, require usable evidence from both core sources for Low. Otherwise show Unknown and preserve any warning in the details. With no usable evidence, suppress the numeric total entirely. Pending checks must be marked provisional.

Do not subtract points for a familiar service without testing how that affects strong adverse evidence. Record this decision and review it in Phase 3. Avoid points based only on location or hosting type.

## Release checks

| Scenario | Acceptance condition |
| --- | --- |
| 25 entries with duplicates, invalid and private IPs | Exactly one lookup per unique public IP per enabled provider on a cold cache |
| 26 entries | Clear validation error and zero outgoing requests |
| VirusTotal rate limit while AbuseIPDB succeeds | Partial evidence visible, no tight retry loop |
| Identical repeat, then one expired source | Zero extra calls, then exactly one refresh for that IP |
| Five malicious detections and AbuseIPDB confidence 41 | 40 + 20 = 60, High |
| Only undetected results and an unavailable second source | Unknown with the missing evidence identified |
| Offline batch with external networking disabled | Results, sorting, filtering and CSV still work |

Check current quotas during integration. At [four VirusTotal requests per minute](https://docs.virustotal.com/reference/public-vs-premium-api), 25 uncached addresses can span seven request windows. Simulate the wait with a test clock.
