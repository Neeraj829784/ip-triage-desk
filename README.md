# IP Triage Desk

IP Triage Desk is a local Flask project for prioritizing public IPv4 addresses for investigation. The current build validates one address and runs synthetic lookup cases without credentials. Live reputation lookups will come later.

## Run locally on Ubuntu

Use Python 3.12 from the project directory. If creating the virtual environment reports that `ensurepip` is unavailable, install Ubuntu's `python3.12-venv` package first.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
```

Open [IP Triage Desk](http://127.0.0.1:5000/) in a browser. The startup output should show `Debug mode: off` and `Running on http://127.0.0.1:5000`. The Flask development server listens only on this machine's IPv4 loopback address. Press Ctrl+C to stop it.

The setup pins Flask in [requirements.txt](requirements.txt). Installing packages requires access to a package index. After installation, this page works offline. The blank [.env.example](.env.example) reserves a name for a future provider key. You can run this version without creating an `.env` file.

## Verify startup

With the app running, open a second terminal and run the following command. Expect HTTP 200 and an HTML heading that reads `IP Triage Desk`.

```bash
curl --fail --include http://127.0.0.1:5000/
```

To confirm the listening address, run `ss -ltnp 'sport = :5000'` and look for `127.0.0.1:5000` in the local address column.

## Validate one address

Submit `8[.]8[.]8[.]8` to see the normalized address `8.8.8.8`. Try `10[.]0[.]0[.]5` to see why a private address is skipped. Validation checks the address format and known ranges without attempting to contact the address or a provider.

## Try the offline demo

Choose a case under **Offline demo** and select **Run demo**. Compare **Low score with reports** and **No reports**. Both show zero as the provider score, and only the first has reports. **Strong warning** shows an example with a high provider score. **Timeout** shows a failed lookup without a score or report count.

Demo cases use fixed synthetic evidence and reserved documentation addresses. Running a case sends no provider request. Pasting a documentation address into the address form still skips it.

## Run the offline tests

```bash
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest
```

See the [Phase 1 plan](docs/phase1%20plan.md) for the remaining single-IP lookup work.
