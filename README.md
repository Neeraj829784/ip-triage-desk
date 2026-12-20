# IP Triage Desk

IP Triage Desk is a local Flask application for reviewing public IPv4 reputation evidence. Enter up to 25 addresses to compare AbuseIPDB reports, VirusTotal scanner counts and Spamhaus DROP network listings. Each source keeps its own findings, timestamps and status.

## Run locally on Ubuntu

Use Python 3.12 from the project directory. If creating the virtual environment reports that `ensurepip` is unavailable, install Ubuntu's `python3.12-venv` package first.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if [ ! -e .env ]; then install -m 600 .env.example .env; fi
nano .env
.venv/bin/python app.py
```

Configure either or both providers in the project's `.env`. Paste the AbuseIPDB key after `ABUSEIPDB_API_KEY=`. For VirusTotal, find your key in your Community account and add a line beginning with `VIRUSTOTAL_API_KEY=`. Git ignores this file. The app reads it at startup and keeps any value already exported in the server environment. Restart the app after changing the file. [VirusTotal key setup](https://docs.virustotal.com/reference/intro/getting-started)

Open [IP Triage Desk](http://127.0.0.1:5000/) in a browser. [Waitress](https://flask.palletsprojects.com/en/stable/deploying/waitress/) serves the app on the machine's IPv4 loopback address. Press Ctrl+C to stop it.

Installing the pinned packages in [requirements.txt](requirements.txt) requires access to a package index. AbuseIPDB and VirusTotal lookups require server-side keys. The Spamhaus DROP check is available without either key and needs a connection to download the list when a refresh is due.

### Open it from Windows over SSH

Connect to Ubuntu using your SSH username and Tailscale address. In Windows PowerShell, run the following command with your values.

```powershell
ssh.exe -t -o ExitOnForwardFailure=yes -L 127.0.0.1:8500:127.0.0.1:5000 ubuntu-user@ubuntu-tailscale-address
```

Run the Ubuntu setup and start commands inside that SSH session. Open [IP Triage Desk](http://127.0.0.1:8500/) in the Windows browser and keep PowerShell open while you use it.

## Verify startup

With the app running, open a second terminal and run the following command. Expect HTTP 200 and an HTML heading that reads `IP Triage Desk`.

```bash
curl --fail --include http://127.0.0.1:5000/
```

To confirm the listening address, run `ss -ltnp 'sport = :5000'` and look for `127.0.0.1:5000` in the local address column.

## Check public addresses

Separate entries with commas or new lines. Empty entries are ignored. The app rejects more than 25 nonempty entries before any lookup. Invalid entries and duplicates are listed by position. Valid addresses keep their first-seen order. The form accepts ordinary dots and defanged `[.]` separators. Validation runs locally before any provider request. Analyze sends each normalized address to the providers named on the form when a fresh result is unavailable.

- **AbuseIPDB** receives the address, a 90-day report window and a server-side key header. The dashboard shows the provider's confidence score, report and reporter counts, last report date and available network details. [AbuseIPDB CHECK reference](https://docs.abuseipdb.com/api/v2#check-endpoint)
- **VirusTotal** receives the address and a server-side key header at its IP report endpoint. The dashboard keeps malicious, suspicious, harmless, undetected and available scanner timeout counts separate. It shows the last analysis time when supplied. **Undetected** means the scanner offered no opinion. [VirusTotal IP report](https://docs.virustotal.com/reference/ip-info) · [IP report fields](https://docs.virustotal.com/reference/ip-object)

**VirusTotal privacy and eligibility.** VirusTotal warns that queried addresses can be scanned and included in its community dataset. Use only public addresses approved for sharing. The app only requests the IP report endpoint. VirusTotal's free Public API is subject to noncommercial and business-use restrictions. [VirusTotal IP report notice](https://docs.virustotal.com/reference/ip-info) · [Public API terms and quotas](https://docs.virustotal.com/reference/public-vs-premium-api)

Both HTTPS requests use a 3-second connection timeout and a 5-second read timeout. The app follows no redirects. A missing key or provider failure leaves the other provider's findings visible. Dates are shown in UTC and distinguish provider observations from retrieval time.

The source cards show which API keys are configured and whether the local DROP check is available. A saved key can still be rejected during a lookup. Expand **How to read findings** for the meaning of the API measurements.

Use Tab to navigate, Enter for a new line and Analyze to submit. Ctrl+Enter or Command+Enter also submits with JavaScript. With JavaScript enabled, press `/` outside the input to focus it. The **Lookup guide** explains sharing and evidence gaps. A new lookup hides the previous result while the request is pending. Use **Clear** (×) to empty the form and result. Where clipboard access is available, **Copy IP address** copies the normalized address beside the reports even if you have started entering a different address.

The reports appear side by side on wider screens and stack on phones. Read the lookup status first, then the counts and the observation date. The map on the start page is decorative. The app does not geolocate submitted addresses.

## Batch progress and limits

Analyze redirects to a private local batch link. Keep the server running. Each source has one worker and can continue independently. At most eight batches can be active. Overlapping batches share unfinished AbuseIPDB and VirusTotal lookups for the same address and parameters. DROP reuses one local list across batches. The progress indicator counts finished checks, including failures and cache hits. Provider coverage summarizes the two reputation APIs. The DROP outcome appears beside each address.

The browser checks for changes about once a second. **Refresh progress** works without JavaScript and never submits another batch. After five consecutive connection failures automatic updates pause. Clearing the page or closing a tab leaves submitted work running. Keep batch links private. Links expire 15 minutes after completion or earlier if displaced by newer completed batches. The server keeps up to 32 completed batches in memory and prunes them on access. Restarting interrupts work and clears those links. An open page that receives an interruption notice keeps findings it already displayed. Reloading cannot restore them.

- [VirusTotal Public API](https://docs.virustotal.com/reference/public-vs-premium-api) allows four requests a minute and 500 per day. With no earlier requests, 25 uncached addresses take at least seven request windows, about six minutes of waiting plus any additional provider delay.
- [AbuseIPDB CHECK](https://docs.abuseipdb.com/api/v2) has a standard allowance of 1,000 checks per day. The app observes remaining and reset headers when supplied.
- Local limits use rolling windows shared by all batches in one server process. Restarting resets local counters. Provider account quotas still apply across clients. The app waits for local quota delays up to 60 seconds. It honors provider cooldowns and retries an HTTP 429 once if the requested wait is at most 30 seconds. A missing or invalid retry interval on a 429 triggers a 60-second pause without retrying that request. Timeouts and other failures receive no automatic retry. No new attempt starts after eight minutes in the queue. Already started requests can still finish.

## Compare addresses

The batch overview shows lookup progress and how many addresses have a known source gap. Each address counts once when a reputation lookup yields no usable finding, an observation has a freshness gap, or Spamhaus DROP lacks a current list. Expand **Source coverage** to see pending and completed outcomes across all three sources. The table shows evidence quality for each address, with search, filters, and CSV download close by.

The results table shows the normalized addresses, provider outcomes and the approximate age of each cached finding when the batch started. Search by a complete or partial IPv4 address and filter each provider independently. Use **Sort by** to order by AbuseIPDB confidence, AbuseIPDB reports or VirusTotal malicious counts. Sorts put the largest measurements first, then missing values, and use the original input order for ties. The coverage summary always describes the entire batch.

Expand **Findings for** an address to see its evidence quality alongside the provider panels. Automatic updates preserve the search, filters, sort and open findings. With JavaScript disabled, the table stays in input order and the **Refresh progress** link updates the results.

The assessment counts each provider once. **Insufficient** means neither provider returned a usable finding. **Limited** means only one provider contributed, timing leaves a gap, or the providers’ warning signals differ. **Corroborated** requires two timely findings with consistent signals.

The desk treats an AbuseIPDB confidence score of 50 or higher as a warning and any malicious or suspicious VirusTotal detection as a warning. Lower-confidence abuse reports and harmless-only scanner opinions can support lower concern together. The original reports and scanner counts stay visible so the analyst can weigh them. A timeout, empty response or exhausted quota contributes no evidence.

## Spamhaus DROP

The desk downloads the public IPv4 list from The Spamhaus Project over HTTPS. **Analyze** checks each validated address against that list locally. A **Listed network** result gives the most specific matching range and all listing IDs for that range. **No matching network** means the address was absent from that edition of the list. The separate evidence quality rating uses AbuseIPDB and VirusTotal. [Spamhaus DROP documentation](https://www.spamhaus.org/blocklists/do-not-route-or-peer/)

The first valid batch downloads the list. Later batches reuse it and refresh when at least 24 hours have passed since the last attempt, or later if the server requests a longer wait. The request timing and latest validated public list are stored in the ignored `instance/spamhaus-drop.sqlite3` file and reused after restart. This database holds the list with its published date and copyright, and contains no submitted addresses. [Download guidance and attribution](https://www.spamhaus.org/faqs/do-not-route-or-peer-drop/)

The dashboard shows list publication and download times separately. The desk uses the 26-hour expiry interval in Spamhaus's published conversion example. An expired list yields **Feed expired** and membership remains unknown. A malformed or failed refresh leaves the last validated list available while it is still current. The checkout is private. Review the provider’s terms before using its name or data in public portfolio material. [Spamhaus DROP fair use policy](https://www.spamhaus.org/blocklists/drop-fair-use-policy/)

## Download batch CSV

Choose **Download batch CSV** to save the full displayed batch revision in input order. The file includes one row per normalized address and provider, with status, reason, UTC timestamps, cache flag and available evidence. Filters control the on-screen table. Skipped inputs stay on the page. Blank evidence cells indicate missing values and a recorded zero is exported as `0`.

Download during or after a batch. If results advance before the download starts, follow **Open the latest results** and download again. To keep the original text and types in a spreadsheet, import the file as UTF-8 and set text columns to Text. Formula-like strings receive a visible `[text] ` prefix in the CSV. Keep exports private and review your provider terms before sharing. [OWASP CSV injection guidance](https://owasp.org/www-community/attacks/CSV_Injection)

The CSV includes the same lookup reference, observation time and freshness shown for the reputation APIs. DROP rows carry the matched range and listing IDs when available, plus the list publication time, download time and copyright.

## Observation freshness

Each reputation API panel links to the documentation for the lookup it used. AbuseIPDB dates its evidence by the last report and uses the returned finding’s reporting window (currently 90 days). VirusTotal dates its evidence by the last analysis and uses a local 30-day cutoff. An observation exactly at the cutoff is timely. Older observations are stale. Missing dates are undated, and observations dated after retrieval are future-dated.

Freshness is assessed at batch start for cached results and at retrieval for newly fetched results. The response retrieval time and cache age stay visible separately. A new retrieval can contain an old observation. The existing Phase 2 cache rows already contain the provider times and retrieval time, so the same policy applies without rewriting stored rows.

## Local cache

SQLite keeps usable findings in memory for one hour by default. Set `CACHE_TTL_SECONDS` in `.env` to a whole number from 0 through 86400 and restart. Zero disables reuse. The key combines the normalized address, source and request parameters, including the AbuseIPDB reporting window. A **Cached** label preserves the original UTC retrieval time. No reports, no record, no opinions and errors always require a fresh check. Expired rows are removed on the next cache read. Stopping the server clears the database.

Reviewed on 2026-12-20, [AbuseIPDB terms, section 9](https://www.abuseipdb.com/legal), [VirusTotal terms](https://www.virustotal.com/gui/terms-of-service) and [Public API restrictions](https://docs.virustotal.com/reference/public-vs-premium-api) do not establish a general right to archive or redistribute reports. This local tool keeps results from those two APIs in process memory. The hour is an application freshness choice. Use only within your account permissions and disable caching if required.

## Troubleshoot

| What you see | What to check |
| --- | --- |
| The browser cannot open the page | Start the app with `.venv/bin/python app.py`. Open `http://127.0.0.1:5000/` on the same machine. |
| The server reports that port 5000 is in use | Run `ss -ltnp 'sport = :5000'` and check whether an earlier IP Triage Desk process is still running. Stop it from its terminal or free the port before restarting. |
| The app reports **Provider key required** or **Credentials rejected** | Check the relevant key in `.env` and restart the app. If the key is also exported in the terminal, that value takes precedence. |
| The app reports **Quota exhausted** | Wait for the provider’s reset before submitting again. |
| The result shows **No reports** | The provider answered and returned no reports within the selected window. The score and report count remain separate fields. |
| VirusTotal shows **No record** or **No scanner opinions** | A missing IP report and a returned report without a scanner opinion are separate outcomes. Check the explanation in the VirusTotal panel. |
| Spamhaus DROP shows **Feed expired** | The list’s publication timestamp is outside its validity window. The next eligible batch will check for a new list. |

## Developer verification

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

The suite uses synthetic data, isolated in-memory databases, a controllable clock and mocked provider responses. Run `.venv/bin/python -m pytest -q tests/test_batch.py tests/test_cache.py tests/test_scheduler.py` for the batch, expiry and concurrency scenarios. It covers normalization, rejected input, reported score and counts, credentials, quota exhaustion, timeouts and invalid replies without consuming provider quota. A live smoke test requires configured credentials and an intentional live lookup.

The [Phase 2 verification record](docs/phase2-verification.md) includes the cache schema, measured cold and warm call counts, and a walkthrough with a synthetic screenshot.

The [Phase 1 plan](docs/phase1%20plan.md) and [Phase 2 plan](docs/phase2%20plan.md) record the checked scenarios.
