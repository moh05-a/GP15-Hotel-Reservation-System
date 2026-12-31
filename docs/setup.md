# Start v0.10.0 · GP15

## Start on Windows in VS Code

Use Python 3.12, Node 22.12+ or Node 24 with npm, and Git for the patch route. Open the application root, then open a PowerShell terminal. The Python launcher can be replaced with `python` if that runs Python 3.12. The commands use the environment interpreter directly so activation and policy changes are unnecessary.

```powershell
py -3.12 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements.txt
& $python -m src.backend.main --demo
Push-Location src/frontend
npm.cmd ci
npm.cmd run build
Pop-Location
& $python -m pytest -q
& $python -m uvicorn src.backend.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000/**. Stop with Ctrl+C. On later starts only the last command is needed, using the same configuration and interpreter. Rebuild the UI before restarting if you change it. For development, start the API as above and in a second terminal run `cd src/frontend` and `npm.cmd run dev`. Use the local Vite URL. Its proxy sends `/api` requests to port 8000. Avoid mixing localhost and 127.0.0.1 within a session.

On macOS or Linux from the application root use the following commands.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m src.backend.main --demo
(cd src/frontend && npm ci && npm run build)
.venv/bin/python -m pytest -q
.venv/bin/python -m uvicorn src.backend.main:app --host 127.0.0.1 --port 8000
```

A missing home page usually means the API was started before the build. Confirm the working directory and rebuild, restart and check `/api/health`. An empty catalog means the demo seed may have been omitted. Run initialization again against the same file. If a port is busy, stop the earlier server or change the Uvicorn port and use its built-in UI.


Demo users are manager, desk and house. Synthetic passwords are Demo-manager-15, Demo-desk-15 and Demo-house-15 respectively. For the front desk, run `python -m src.backend.demo` instead of `src.backend.main --demo`. It adds the same records plus ready rooms and synthetic bookings around today, and skips bookings if any exist. Check-in opens at 14:00. Use a fresh database path per stage. Only existing screens are registered. The configuration variables are illustrated in `config/demo.env.example`. Defaults assume a local, single-host training demo. Leave the app bound to loopback. Never use real personal information.

## Decisions awaiting approval

SQLite serializes writers. Sessions last eight hours. Five failed checks and 30 hold or debit attempts per operation and client IP per minute are the provisional thresholds. Local HTTP uses HttpOnly SameSite Strict cookies and a CSRF header. Secure cookies are enabled for HTTPS by setting HOTEL_SECURE to 1. Inventory uses active InService rooms. All nights use the same current condition until dated blocks are agreed. Limit stays to 365 nights. Contact uses name, email and a 7–15-digit phone. Verify identity in person before linking a returning guest or issuing a new code.

Hold quotes use the current rate for every night. Store amounts as integer fils. On confirmation preserve the rate for later date changes. Simulate full accommodation payment, including a zero-value approval for free stays. Tax is `HOTEL_TAX_PERCENT` (0–100, provisional 16) and is added on the folio, not to the booking payment. These are isolated implementation choices. The original approved scopes and UML relationships remain intact. History stores before and after room fields as JSON. Extra fingerprints and version fields protect retries and stale updates. See the integration guide in the delivery package for details.
