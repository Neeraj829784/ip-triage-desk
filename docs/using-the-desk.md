# Using IP Triage Desk

## Look up addresses

Paste up to 25 public IPv4 addresses, separated by commas or new lines. The form also accepts defanged dots (`[.]`). It ignores empty entries, shows skipped entries and duplicates by position, and keeps valid addresses in their original order. A submission with more than 25 nonempty entries is rejected before any lookup.

**Analyze** can send each unique address to the configured providers named on the form. Use addresses approved for sharing. The [source reference](sources-and-evidence.md) explains what goes to each provider.

Use **Lookup guide** for input examples and key setup. Press Ctrl+Enter or Command+Enter to submit from the text area, or press `/` to focus it. **Clear** returns to the empty form. Closing the tab or clearing the page leaves submitted work running.

## Compare addresses

The batch overview shows how many addresses were accepted, how many source checks have finished, and how many addresses have a known evidence gap. Each address counts once toward gaps. Pending checks appear in progress and coverage. Open **Source coverage** for the breakdown by source.

The results table shows the IP, evidence quality, each source’s status, and its available summary counts. Search by full or partial IP, filter the reputation APIs by status, or sort by AbuseIPDB confidence, report count, or VirusTotal malicious count. Sorting keeps equal values in input order and puts missing values last.

Open **Findings for** to see the provider panels and UTC timestamps. On phones, **DROP** is listed under each IP. The copy control copies the IP from the open result. Search, filtering, sorting and open panels stay in place as results arrive. Without JavaScript, findings open in input order and **Refresh progress** retrieves the latest results.

## Download CSV

**Download batch CSV** exports the displayed batch revision in input order, with one row per IP and source. It includes all validated addresses, source status and available measurements and dates. Table filters affect the screen. A measured zero exports as `0`, and missing evidence leaves a blank cell.

If the batch advances before the download begins, select **Open the latest results** and try again. When importing to a spreadsheet, use UTF-8 and set text columns to Text. Formula-like values carry a visible `[text] ` prefix. Keep exports private and follow provider terms when sharing. [Spreadsheet injection guidance](https://owasp.org/www-community/attacks/CSV_Injection)

## Batch progress and limits

Up to eight batches can run at once. Each source has its own worker. Overlapping batches can share an unfinished reputation lookup for the same IP, source and parameters. The browser checks for updates about once per second and pauses after five connection failures. **Refresh progress** reconnects to the same batch.

Completed batches stay available for up to 15 minutes, subject to a 32-batch limit. Restarting the app clears batches and interrupts active work. An open page can still show findings it already received until you reload it.

### Provider quotas

| Provider | Published limit used by the desk |
| --- | --- |
| VirusTotal Public API | Four requests per minute and 500 per day. A cold 25-address batch spans at least seven request windows when the quota is otherwise unused. [VirusTotal quotas](https://docs.virustotal.com/reference/public-vs-premium-api) |
| AbuseIPDB CHECK | 1,000 checks per day at the standard allowance. The desk observes quota headers when available. [AbuseIPDB API](https://docs.abuseipdb.com/api/v2) |

The desk shares quota counters across batches in one process and resets them on restart. Provider account limits apply across clients. It waits for local quota delays up to 60 seconds and retries a rate-limited request once if the provider asks it to wait at most 30 seconds. Other failures return directly. A queued lookup stops starting new attempts after eight minutes.

## Connect from Windows

Start the app on Ubuntu. If both computers are on Tailscale and you can SSH to Ubuntu, run this from Windows PowerShell with your Ubuntu username and Tailscale address.

```powershell
ssh.exe -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8500:127.0.0.1:5000 ubuntu-user@ubuntu-tailscale-address
```

Keep PowerShell open and visit [http://127.0.0.1:8500](http://127.0.0.1:8500/) in Chrome. The app listens on Ubuntu’s loopback address and SSH carries the traffic between the two computers.

## Troubleshooting

| What you see | What to check |
| --- | --- |
| Python reports that `ensurepip` is unavailable | Install Ubuntu’s `python3.12-venv` package, then create the virtual environment. |
| The page does not open | Start `.venv/bin/python app.py` on Ubuntu. Run `curl --fail http://127.0.0.1:5000/` there to confirm the app serves the page. |
| Port 5000 is already in use | Run `ss -ltnp 'sport = :5000'` on Ubuntu to find the listener. |
| Windows Chrome cannot connect | Check that PowerShell is still running the tunnel and that its command completed SSH sign-in. |
| A source rejects its credentials | Check the relevant API key in `.env` and restart. An exported environment value takes precedence over the file. |
| A source runs out of quota | Check the provider’s reset time before submitting another lookup. |
| Spamhaus shows **Feed expired** | The current list is outside its validity window. The next eligible batch will look for a fresh copy. |
