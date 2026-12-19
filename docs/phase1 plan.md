# Phase 1 · Single IP reputation lookup

**Beginner · v1.0.0 · 21–27 hours at three hours per session**

An analyst can enter one IPv4 address, see why it was accepted or skipped and read the evidence behind a preliminary verdict. A reviewer can run the same workflow offline without an account.

[Next phase](phase2%20plan.md)

## Implementation order

- [x] **1.1 · Establish a runnable local application.** The [setup instructions](../README.md) create a project-local `.venv` and install the pinned Flask version. Git exclusions cover local environments, secrets and generated data. The blank `.env.example` reserves a provider key name. On 2026-12-19, the app started from a fresh Python 3.12.3 environment, served one page with HTTP 200 and listened only on `127.0.0.1:5000` with debug mode off. The loopback binding requires reviewers to run a copy on their own machine.
- [x] **1.2 · Validate one address.** The form normalizes defanged dots and rejects multiple, malformed, IPv6 and non-public inputs before lookup. It reports why the address was skipped. On 2026-12-19, local HTTP and automated checks verified normalization and rejection without opening sockets for skipped submissions. Range checks do not establish whether an address is reachable.
- [x] **1.3 · Build the offline path first.** The separate, labeled demo selector renders four named synthetic cases using the shared lookup result and template. On 2026-12-19, all four rendered in local HTTP checks and in a test process with socket calls blocked by Linux and the provider key unset. The demo exercises result handling without measuring provider behavior.
- [x] **1.4 · Integrate AbuseIPDB.** The read-only [CHECK endpoint](https://docs.abuseipdb.com/api/v2#check-endpoint) receives a validated address and a 90-day window with a server-side key. The result shows the confidence score, report and reporter counts, last report date and available metadata. Mocked checks on 2026-12-19 verified distinct failure states, a single attempt per submission and a synthetic key absent from HTML and server logs. A live smoke test is deferred until an intentional lookup with configured credentials.
- [x] **1.5 · Explain the preliminary verdict.** A pure server-side function returns the verdict, evidence and reason. The result shows the normalized address, provider or synthetic source, reporting window, UTC check time and original provider confidence score. On 2026-12-19, synthetic tests verified the threshold boundaries and the running page distinguished zero with reports from zero without reports. These thresholds are a project choice for triage.
- [x] **1.6 · Finish the analyst view.** The dark dashboard gives the verdict and reason a dedicated area, labels lookup status and evidence quality, and displays all four demo choices. The score scale uses the project thresholds and marks only scores backed by usable reports. The dashboard hides the previous output and locks both submit buttons during a new request. On 2026-12-19, Chromium verified keyboard use, visible focus, 320 and 375 px widths, Clear and a mocked success followed by a timeout. Native form submission works without JavaScript. Loading feedback and the submit lock require JavaScript.
- [x] **1.7 · Verify and document the release.** The [README](../README.md) includes setup, the offline demo, optional credentials, data sent to AbuseIPDB, troubleshooting and a [synthetic screenshot](images/phase-1-demo.png). On 2026-12-19, a clean Python 3.12.3 environment served the app on loopback with debug mode off, rendered all four demo cases in Chromium and passed 79 offline tests. Provider responses in the verification suite were mocked. A credentialed live smoke test remains deferred.

## Preliminary decision rules

The verdict function applies the first matching condition. These thresholds are a project choice for triage. They do not estimate the probability that an address is malicious.

| Condition | Output | Explanation |
| --- | --- | --- |
| Rejected input | Skipped | Show the validation reason |
| Failure, unusable response or no reports in the window | Unknown | State the exact evidence gap |
| Usable score of 60–100 with reports | High | Show score, report count and last report |
| Usable score of 25–59 with reports | Medium | Explain why review is warranted |
| Usable score of 0–24 with reports | Low | Explain the limited reported concern |

An absent score, a value outside 0–100 or inconsistent fields require an explicit data-quality message. A zero score with zero reports must remain Unknown.

## Release checks

| Exercise | Expected observation |
| --- | --- |
| Parse `8[.]8[.]8[.]8` against a mocked provider | One request for `8.8.8.8` |
| Submit `abc`, `127.0.0.1`, `10.0.0.1`, `100.64.0.1` or `224.0.0.1` | Each is skipped before lookup |
| Supply scores 24, 25, 59 and 60 with usable reports | Low, Medium, Medium and High respectively |
| Simulate no reports, HTTP 429 and timeout | Three distinct explanations, each Unknown |
| Switch from a successful result to a failed lookup | No stale score or previous IP remains |
