# IP Triage Desk

IP Triage Desk is a local Flask project for prioritizing public IPv4 addresses for investigation. The current build validates one address, runs synthetic cases without credentials, and shows evidence from an optional live AbuseIPDB lookup.

## Run locally on Ubuntu

Use Python 3.12 from the project directory. If creating the virtual environment reports that `ensurepip` is unavailable, install Ubuntu's `python3.12-venv` package first.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Open [IP Triage Desk](http://127.0.0.1:5000/) in a browser. The startup output should show `Debug mode: off` and `Running on http://127.0.0.1:5000`. The Flask development server listens only on this machine's IPv4 loopback address. Press Ctrl+C to stop it.

Installing the pinned packages in [requirements.txt](requirements.txt) requires access to a package index. After installation the app and demo work offline without credentials.

## Verify startup

With the app running, open a second terminal and run the following command. Expect HTTP 200 and an HTML heading that reads `IP Triage Desk`.

```bash
curl --fail --include http://127.0.0.1:5000/
```

To confirm the listening address, run `ss -ltnp 'sport = :5000'` and look for `127.0.0.1:5000` in the local address column.

## Check one address

The form accepts ordinary dots and defanged `[.]` separators. Try `10[.]0[.]0[.]5` to see why a private address is skipped. Inputs are validated locally. Live checks contact AbuseIPDB only and never contact the IP being checked.

### Optional live setup

Create an AbuseIPDB API key and enter it in the terminal when prompted. This keeps the value out of the command history. The server reads only the exported variable shown in [.env.example](.env.example).

```bash
read -r -s -p 'AbuseIPDB API key: ' ABUSEIPDB_API_KEY
printf '\n'
export ABUSEIPDB_API_KEY
.venv/bin/python app.py
```

**Analyze** sends the normalized public IPv4 address, a 90-day window and the API key over HTTPS to AbuseIPDB's read-only [CHECK endpoint](https://docs.abuseipdb.com/api/v2#check-endpoint). The key is sent in a server-side request header. The lookup uses a 3-second connection timeout and a 5-second read timeout. A request that hits a quota limit shows the wait time when the provider supplies it. The app makes one attempt per submission with no automatic retries or redirects.

A response with zero reports means the provider supplied no reports for the window. Missing credentials, rejected credentials, quota limits, timeouts and invalid responses each produce **Unknown** with a specific explanation. With usable reports, scores of 0–24, 25–59 and 60–100 produce **Low**, **Medium** and **High** respectively. These are project triage thresholds. The page also shows the original AbuseIPDB confidence score so you can trace the verdict.

## Try the offline demo

Choose a case under **Offline demo** and select **Run demo**. Compare **Low score with reports** and **No reports**. Both show zero as the provider score, and only the first has reports. **Strong warning** shows an example with a high provider score. **Timeout** shows a failed lookup without a score or report count.

Demo cases use fixed synthetic evidence and reserved documentation addresses. Running a case sends no provider request. Pasting a documentation address into the address form still skips it.

Both forms work with a keyboard. A new submission hides the previous result while it waits for the server. **Clear** returns to a fresh page with empty controls and no result.

## Run the offline tests

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

See the [Phase 1 plan](docs/phase1%20plan.md) for the remaining single-IP lookup work.
