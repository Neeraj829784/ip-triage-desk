# IP Triage Desk

IP Triage Desk is a local Flask application for reviewing public IPv4 reputation evidence. Enter up to 25 addresses to compare AbuseIPDB reports with VirusTotal scanner counts. Each provider keeps its own findings, timestamps and lookup status.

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

Installing the pinned packages in [requirements.txt](requirements.txt) requires access to a package index. Lookups require a server-side key and a connection to the configured provider.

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

Both HTTPS requests use a 3-second connection timeout and a 5-second read timeout. The app makes at most one request per provider per submission and follows no redirects. A missing key or provider failure leaves the other provider's findings visible. Dates are shown in UTC and distinguish provider observations from retrieval time.

VirusTotal checks use a local rolling limit of four attempts per minute and 500 every 24 hours. The limit applies across requests in the running process and resets at restart. A provider rate-limit response pauses VirusTotal lookups using its retry interval when available, or one minute otherwise. The provider enforces its account quota across all clients.

The source cards show which keys are configured. A saved key can still be rejected during a lookup. Expand **How to read findings** for the meaning of each source’s measurements.

Use Tab to navigate, Enter for a new line and Analyze to submit. Ctrl+Enter or Command+Enter also submits with JavaScript. With JavaScript enabled, press `/` outside the input to focus it. The **Lookup guide** explains sharing and evidence gaps. A new lookup hides the previous result while the request is pending. Use **Clear** (×) to empty the form and result. Where clipboard access is available, **Copy IP address** copies the normalized address beside the reports even if you have started entering a different address.

The reports appear side by side on wider screens and stack on phones. Read the lookup status first, then the counts and the observation date. The map on the start page is decorative. The app does not geolocate submitted addresses.

## Local cache

SQLite keeps usable findings in memory for one hour by default. Set `CACHE_TTL_SECONDS` in `.env` to a whole number from 0 through 86400 and restart. Zero disables reuse. The key combines the normalized address, source and request parameters, including the AbuseIPDB reporting window. A **Cached** label preserves the original UTC retrieval time. No reports, no record, no opinions and errors always require a fresh check. Expired rows are removed on the next cache read. Stopping the server clears the database.

Reviewed on 2026-12-20, [AbuseIPDB terms, section 9](https://www.abuseipdb.com/legal), [VirusTotal terms](https://www.virustotal.com/gui/terms-of-service) and [Public API restrictions](https://docs.virustotal.com/reference/public-vs-premium-api) do not establish a general right to archive or redistribute reports. This local tool keeps normalized fields in process memory and writes no provider results to disk. The hour is an application freshness choice. Use only within your account permissions and disable caching if required.

## Troubleshoot

| What you see | What to check |
| --- | --- |
| The browser cannot open the page | Start the app with `.venv/bin/python app.py`. Open `http://127.0.0.1:5000/` on the same machine. |
| The server reports that port 5000 is in use | Run `ss -ltnp 'sport = :5000'` and check whether an earlier IP Triage Desk process is still running. Stop it from its terminal or free the port before restarting. |
| The app reports **Provider key required** or **Credentials rejected** | Check the relevant key in `.env` and restart the app. If the key is also exported in the terminal, that value takes precedence. |
| The app reports **Quota exhausted** | Wait for the provider’s reset before submitting again. |
| The result shows **No reports** | The provider answered and returned no reports within the selected window. The score and report count remain separate fields. |
| VirusTotal shows **No record** or **No scanner opinions** | A missing IP report and a returned report without a scanner opinion are separate outcomes. Check the explanation in the VirusTotal panel. |

## Developer verification

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

The suite uses synthetic data and mocked provider responses. It covers normalization, rejected input, reported score and counts, credentials, quota exhaustion, timeouts and invalid replies without consuming provider quota. A live smoke test requires configured credentials and an intentional live lookup.

The [Phase 1 plan](docs/phase1%20plan.md) and [Phase 2 plan](docs/phase2%20plan.md) record the checked scenarios.
