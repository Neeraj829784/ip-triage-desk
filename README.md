# IP Triage Desk

IP Triage Desk is a local Flask application for reviewing public IPv4 reputation evidence. Enter one address to see what AbuseIPDB reported. The [Phase 2 plan](docs/phase2%20plan.md) covers side-by-side results from additional providers.

## Run locally on Ubuntu

Use Python 3.12 from the project directory. If creating the virtual environment reports that `ensurepip` is unavailable, install Ubuntu's `python3.12-venv` package first.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if [ ! -e .env ]; then install -m 600 .env.example .env; fi
nano .env
.venv/bin/python app.py
```

In `.env`, paste your key after `ABUSEIPDB_API_KEY=`. Git ignores this file. The app reads it at startup and keeps any value already exported in the server environment. Restart the app after changing the file.

Open [IP Triage Desk](http://127.0.0.1:5000/) in a browser. [Waitress](https://flask.palletsprojects.com/en/stable/deploying/waitress/) serves the app on the machine's IPv4 loopback address. Press Ctrl+C to stop it.

Installing the pinned packages in [requirements.txt](requirements.txt) requires access to a package index. Lookups require the server-side key and a connection to AbuseIPDB.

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

## Check one address

The form accepts ordinary dots and defanged `[.]` separators. Validation runs locally before any provider request. Lookups contact AbuseIPDB and leave the checked address untouched.

**Analyze** sends the normalized public IPv4 address, a 90-day window and the API key over HTTPS to AbuseIPDB's read-only [CHECK endpoint](https://docs.abuseipdb.com/api/v2#check-endpoint). The key is sent in a server-side request header. The lookup uses a 3-second connection timeout and a 5-second read timeout. A request that hits a quota limit shows the wait time when the provider supplies it. The app makes one attempt per submission with no automatic retries or redirects.

The dashboard shows AbuseIPDB's confidence score, report and reporter counts, last report date and available metadata. A result with zero reports shows **No reports** for the selected window. Missing credentials, rejected credentials, quota limits, timeouts and invalid responses have distinct statuses and explanations.

Use Tab to navigate and Enter to submit. A new lookup hides the previous result while the request is pending. **Clear** empties the form and result.

## Troubleshoot

| What you see | What to check |
| --- | --- |
| The browser cannot open the page | Start the app with `.venv/bin/python app.py`. Open `http://127.0.0.1:5000/` on the same machine. |
| The server reports that port 5000 is in use | Run `ss -ltnp 'sport = :5000'` and check whether an earlier IP Triage Desk process is still running. Stop it from its terminal or free the port before restarting. |
| The app reports **AbuseIPDB key required** or **Credentials rejected** | Check the key in `.env` and restart the app. If the key is also exported in the terminal, that value takes precedence. |
| The app reports **Quota exhausted** | Wait for the provider’s reset before submitting again. |
| The result shows **No reports** | The provider answered and returned no reports within the selected window. The score and report count remain separate fields. |

## Developer verification

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

The suite uses synthetic data and mocked provider responses. It covers normalization, rejected input, reported score and counts, credentials, quota exhaustion, timeouts and invalid replies without consuming provider quota. A live smoke test requires configured credentials and an intentional live lookup.

The [Phase 1 plan](docs/phase1%20plan.md) records the checked release scenarios.
