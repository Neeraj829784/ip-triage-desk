# Evidence assessment

The [batch workflow](batch-lookups.md) displays findings from several sources. This record covers how the desk explains observation age, agreement and evidence gaps. The unchecked entries record further work on investigation history and review.

## Implementation order

- [x] **3.1 · Preserve the evidence behind each decision.** Provider results expose a fixed lookup reference, the provider observation time, retrieval time and freshness. The dashboard and CSV use the same [policy](../sources-and-evidence.md#observation-freshness). Existing cache rows already store the inputs, so no schema rewrite is required. On 2026-12-20, 142 offline tests passed, including both cutoffs and an existing cache row. Chromium verified separate timestamps, freshness labels and CSV with mocked responses at 320 and 1280 px. This check used no live provider requests.
- [x] **3.2 · Describe evidence quality.** The per-address assessment explains usable coverage, freshness and agreement beside the original provider findings. It counts distinct providers and updates with each batch revision. The [comparison rules](../using-the-desk.md#compare-addresses) document how warnings and lower-concern findings contribute. On 2026-12-20, 157 offline tests passed. Chromium verified a corroborated warning, a timeout with a visible warning, and limited quality from stale and undated observations using mocked providers.
- [ ] **3.3 · Detect meaningful conflicts.** Flag credible opposing observations, such as reports of abuse for a recognized service. Distinguish silence, outdated reports and explicit conflicting classifications. Show both findings with dates and keep the original provider measurements visible.
- [ ] **3.4 · Help the analyst prioritize the batch.** Provide an expandable evidence breakdown and one investigation step tied to the specific evidence gap or conflict. Let the analyst record a review priority and sort by that choice, with input order as the stable tie-breaker. Preserve strong warnings during outages.
- [ ] **3.5 · Save investigation snapshots.** Persist a local ID, UTC time, normalized inputs, source outcomes, evidence policy version, evidence quality, analyst-assigned priority and notes. Save related records transactionally. Keep notes editable without rewriting the original findings. Make rechecks new snapshots. Document retention and deletion controls.
- [ ] **3.6 · Export consistent reports.** Generate a PDF using ReportLab and extend CSV output. Include the investigation ID, date, priority, source evidence, conflicts, limitations and notes. Render both from the saved snapshot. Verify long notes, special characters, page breaks and source failures.
- [ ] **3.7 · Review application security.** Diagram boundaries between browser, Flask, SQLite and providers. Check server-side validation, HTML escaping, parameterized SQL, fixed provider hosts, timeouts, batch limits, state-changing form protection, secret handling, log redaction and spreadsheet-safe exports. Document specific controls and residual risks in a threat model.
- [ ] **3.8 · Evaluate the evidence rules.** Freeze expected outcomes for the scenarios below before tuning. Replay cases with one provider removed, record changed evidence summaries and explain how an analyst could respond. Add a regression test for each corrected error. Pin the evidence policy version used in the report.
- [ ] **3.9 · Measure performance and automate checks.** Record environment, batch size, repetitions, simulated delays, request counts, first-result time, total latency and cache hits. Compare identical cold and warm batches. Run offline tests and a Python security scan in GitHub Actions within the free allowance. Keep live credentials out of CI.
- [ ] **3.10 · Prepare the release.** Verify fresh setup and the lookup workflow with approved credentials and addresses. Update the README, approved screenshots, architecture diagram, API reference, evidence methodology and verification results. Write two case studies covering conflict and incomplete evidence. Record a short walkthrough.

## Source expansion

- [x] **3.11 · Add Spamhaus DROP network context.** The dashboard and CSV report local matches against the public IPv4 list, including the matched range, listing IDs, timestamps and attribution. The [source guide](../sources-and-evidence.md#spamhaus-drop) documents reuse across batches and restarts. On 2026-12-20, 172 offline tests passed. Chromium checked pending-to-final updates, keyboard focus and CSV with synthetic feed records at 320 and 1280 px. A live feed download parsed 1,763 listings across 1,762 prefixes. Its publication timestamp was outside the 26-hour validity window, so it supplied no current match evidence. No submitted IP was sent to Spamhaus.

## Initial evidence policy

1. Keep each source's observations, reporting window and lookup status visible.
2. Describe coverage as **Insufficient** when no usable evidence exists, **Limited** when only one source contributes or key evidence is stale, undated or conflicting, and **Corroborated** when at least two distinct sources provide timely, consistent evidence.
3. Explain the finding with specific observations. For a conflict, identify the source and date that warrant verification. For an outage, identify the incomplete lookup and preserve the other findings.
4. Let the analyst choose and explain their review priority based on these findings.

## Dashboard presentation

- [x] **3.12 · Make the batch easier to scan.** The [batch overview](../using-the-desk.md#compare-addresses) shows progress and counts each address with a known gap once. The table shows evidence quality, scanner warnings and provider statuses beside each address, with search and CSV close by. On 2026-12-20, 173 offline tests passed. Chromium verified polling, keyboard focus, filtering, sorting, CSV and details without JavaScript using mocked sources. Axe reported zero violations at 320, 390, 768 and 1280 px.

## Verification case set

Use a mixed batch of synthetic fixtures in isolated automated verification. The expected outcomes are acceptance criteria for these cases.

| Case | Evidence | Expected result |
| --- | --- | --- |
| Corroborated warning | Seven malicious detections and recent abuse confidence 90 | Show both source findings, mark the warning Corroborated |
| Conflicting intelligence | Same warning plus recognized service context | Preserve both findings and their dates, flag the conflict, show Limited coverage |
| Provider outage | Five malicious detections and a timeout | Keep the detections visible, identify the timed-out source, show Limited coverage |
| Sparse evidence | No reports and no scanner opinion | Identify both gaps and show Insufficient coverage |
| Outdated observation | Fresh retrieval of old abuse reports with no corroboration | Show report age separately from retrieval time and show Limited coverage |
| Low concern | Timely harmless findings and a small number of recent low-confidence reports | Present the differing fields side by side and explain what agrees or remains uncertain |
| Quota exhaustion | Both core sources rate limited | Show each quota outcome and available retry guidance |

## Release evidence

- Open a saved investigation after changing a fixture. Verify the recorded evidence, analyst priority and exported report remain reproducible. Compare the new investigation beside it.
- Show one case in which removing a source changes priority and another in which the warning survives. Explain the difference.
- Report fixture agreement separately from live performance. Calculate false-positive rates only with an independently labeled evaluation set, documented sample selection and denominators.
- Review public-facing material for private IPs, provider redistribution restrictions, secrets and unsupported claims. Confirm offline verification passes from a clean checkout without API keys.
