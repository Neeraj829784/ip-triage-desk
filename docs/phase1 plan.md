# Phase 1 · Single IP reputation lookup

**Beginner · v1.0.0 · 21–27 hours at three hours per session**

An analyst can enter one IPv4 address, see why it was accepted or skipped and read what AbuseIPDB reported. The dashboard requires configured credentials to run a lookup.

[Next phase](phase2%20plan.md)

## Implementation order

- [x] **1.1 · Establish a runnable local application.** The [setup instructions](../README.md) create a project-local `.venv` and install the pinned packages. Git exclusions cover local environments, secrets and generated data. The app uses Waitress with Flask debug mode disabled and binds only to loopback. On 2026-12-19, a local Waitress request returned HTTP 200. Remote access uses SSH forwarding to loopback.
- [x] **1.2 · Validate one address.** The form normalizes defanged dots and rejects multiple, malformed, IPv6 and non-public inputs before lookup. It reports why the address was skipped. On 2026-12-19, local HTTP and automated checks verified normalization and rejection without opening sockets for skipped submissions. Range checks do not establish whether an address is reachable.
- [x] **1.3 · Handle unconfigured lookup access.** The dashboard disables Analyze and explains how to configure the key in the ignored `.env` file. Startup loads the project file and gives existing environment variables precedence. On 2026-12-19, a local Waitress check with an isolated `.env` enabled Analyze without exposing the temporary key in HTML or logs. Credential checks made no live provider request.
- [x] **1.4 · Integrate AbuseIPDB.** The read-only [CHECK endpoint](https://docs.abuseipdb.com/api/v2#check-endpoint) receives a validated address and a 90-day window with a server-side key. The result shows the confidence score, report and reporter counts, last report date and available metadata. Mocked checks on 2026-12-19 verified distinct failure states, a single attempt per submission and a synthetic key absent from HTML and server logs. A live smoke test is deferred until an intentional lookup with configured credentials.
- [x] **1.5 · Explain the provider evidence.** The result shows the normalized address, provider, reporting window, UTC check time and original provider score and report counts. On 2026-12-19, mocked lookups confirmed that the reported score and report count stay separate and distinguished zero reports from a timeout.
- [x] **1.6 · Finish the analyst view.** The dashboard shows configured sources before submission and the checked address above the reports. On 2026-12-20, Chromium verified the updated layout from 320 to 1600 px, keyboard navigation, the lookup guide, Clear, copying the reported address and a mocked success followed by a timeout. Native form submission works without JavaScript. The guide, loading feedback and submit lock require JavaScript. Copy also needs clipboard access.
- [x] **1.7 · Verify and document the release.** The [README](../README.md) includes setup, credential configuration, SSH access, data sent to AbuseIPDB and troubleshooting. On 2026-12-19, Waitress served the app on loopback, Chromium checked the lookup workflow and the suite passed 67 offline tests after the configuration update. Verification used mocked provider responses. A credentialed live smoke test remains deferred.

## How to read the evidence

| Condition | Lookup status | What the page shows |
| --- | --- | --- |
| Rejected input | Skipped | Show the validation reason |
| Completed check with reports | Evidence available | Show the provider score, report and reporter counts, last report and metadata when available |
| Completed check with zero reports | No reports | Keep the provider score visible and state that the report window had zero reports |
| Credentials, quota or connection failure | The specific lookup failure | Explain the gap and leave evidence fields empty |
| Invalid response | Invalid response | Explain the data problem and leave evidence fields empty |

## Release checks

| Exercise | Expected observation |
| --- | --- |
| Parse `8[.]8[.]8[.]8` against a mocked provider | One request for `8.8.8.8` |
| Submit `abc`, `127.0.0.1`, `10.0.0.1`, `100.64.0.1` or `224.0.0.1` | Each is skipped before lookup |
| Supply scores 24, 25, 59 and 60 with usable reports | Each original score is visible beside the counts and dates |
| Simulate no reports, HTTP 429 and timeout | Three distinct explanations. Only the completed check displays provider data. |
| Switch from a successful result to a failed lookup | No stale score or previous IP remains |
| Open with no configured API key | Setup instructions are visible and Analyze is disabled |
