# IP Triage Desk

IP Triage Desk is a local Flask project for prioritizing public IPv4 addresses for investigation. The current build serves a starter page without credentials. IP validation and reputation lookups will come later.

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

See the [Phase 1 plan](docs/phase1%20plan.md) for the remaining single-IP lookup work.
