# Phase 3 · Evidence-based investigations

**Advanced · v3.0.0 · 39–48 hours**

Start after [Phase 2](phase2%20plan.md) passes its release checks. The analyst should be able to defend which address deserves attention first, show what changed the verdict and reproduce that decision later.

## Implementation order

- [ ] **3.1 · Preserve the evidence behind each decision.** Extend the normalized result with provenance, a safe source reference, the provider's observation time when known, retrieval time and freshness status. Keep the time of a report distinct from the age of the cached response. Document a freshness policy for each source and test the exact cutoffs. Preserve existing Phase 2 data during schema migration.
- [ ] **3.2 · Assess evidence separately from risk.** Evaluate usable coverage, freshness and agreement with the rules below. Display the contributing facts and gaps next to the score. Preserve the actual source count. Multiple scanner detections from a single provider still represent one provider.
- [ ] **3.3 · Detect meaningful conflicts.** Flag credible opposing observations, such as reports of abuse for a recognized service. Distinguish silence, outdated reports and explicit conflicting classifications. Show both findings with dates. Test the proposed service discount against the case set before adopting any deduction. Document the decision.
- [ ] **3.4 · Prioritize the batch.** Sort by the review policy below. Provide an expandable evidence breakdown and one investigation step tied to the specific reason. Show decisions as analyst guidance. Preserve strong warnings during outages. Verify the same inputs produce the same ordered results.
- [ ] **3.5 · Save investigation snapshots.** Persist a local ID, UTC time, normalized inputs, source outcomes, rule version, score breakdown, confidence, priority and analyst notes. Save related records transactionally. Keep notes editable without rewriting the original findings. Make rechecks new snapshots. Document retention, deletion and how a reviewer can clear demo history.
- [ ] **3.6 · Export consistent reports.** Generate a PDF using ReportLab and extend CSV output. Include the investigation ID, demo label, date, priority, source evidence, conflicts, limitations and notes. Render both from the saved snapshot. Verify long notes, special characters, page breaks and source failures.
- [ ] **3.7 · Review application security.** Diagram boundaries between browser, Flask, SQLite and providers. Check server-side validation, HTML escaping, parameterized SQL, fixed provider hosts, timeouts, batch limits, state-changing form protection, secret handling, log redaction and spreadsheet-safe exports. Document specific controls and residual risks in a threat model.
- [ ] **3.8 · Evaluate the decision rules.** Freeze expected outcomes for the scenarios below before tuning. Replay cases with one provider removed, record changed decisions and explain surprising outcomes. Add a regression test for each corrected error. Pin the decision policy version used in the report.
- [ ] **3.9 · Measure performance and automate checks.** Record environment, batch size, repetitions, simulated delays, request counts, first-result time, total latency and cache hits. Compare identical cold and warm batches. Run offline tests and a Python security scan in GitHub Actions within the free allowance. Keep live credentials out of CI.
- [ ] **3.10 · Prepare the release.** Verify fresh setup and the offline demo. Update the README, screenshots, architecture diagram, API reference, scoring methodology, test results and benchmark report. Write two case studies covering conflict and incomplete evidence. Record a short walkthrough.

## Initial decision policy

1. Calculate risk from usable observations using the versioned scoring rules. Preserve the breakdown even when the final label is withheld.
2. Assign **Insufficient** when no usable evidence exists. Assign **Limited** when only one source contributes, key evidence is stale or undated, or sources conflict. Assign **High** evidence confidence only when at least two distinct sources provide timely, consistent evidence. These categories describe support for the decision.
3. Assign **P1** to corroborated High risk, **P2** to Medium risk or strong warnings with limited support, and **P3** to well-supported Low risk. Route unassessable results to **Review required**. Keep a visible conflict flag on urgent cases. Sort within a priority by score, then original input order.
4. Explain the decision with specific observations. For a conflict, identify the source and date that warrant verification. For an outage, identify the incomplete lookup and preserve the other findings.

## Offline verification case set

Use named synthetic fixtures in a single mixed batch. The expected outcomes are acceptance criteria for these examples.

| Case | Evidence | Expected result |
| --- | --- | --- |
| Corroborated warning | Seven malicious detections and recent abuse confidence 90 | 85 points, High risk, High evidence confidence, P1 |
| Conflicting intelligence | Same warning plus recognized service context | Preserve warning, show conflict, Limited, P2 |
| Provider outage | Five malicious detections and a timeout | 40 points, Medium, Limited, P2 |
| Sparse evidence | No reports and no scanner opinion | Unknown, Insufficient, Review required |
| Outdated observation | Fresh retrieval of old abuse reports with no corroboration | Show age, limit confidence, withhold Low |
| Low concern | Timely harmless findings and a small number of recent low-confidence reports, score below 25 | Low, High evidence confidence, P3 |
| Quota exhaustion | Both core sources rate limited | Unknown with retry guidance, no fabricated zero |

## Release evidence

- Open a saved investigation after changing a fixture. Verify the original verdict, source details and exported report remain reproducible. Compare the new investigation beside it.
- Show one case in which removing a source changes priority and another in which the warning survives. Explain the difference.
- Report fixture agreement separately from live performance. Calculate false-positive rates only with an independently labeled evaluation set, documented sample selection and denominators.
- Review public-facing material for private IPs, provider redistribution restrictions, secrets and unsupported claims. Confirm the demo runs from a clean checkout without API keys.
