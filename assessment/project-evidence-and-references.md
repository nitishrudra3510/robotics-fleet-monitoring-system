# Project Evidence and References

## Verified implementation

- 14-fleet initialization: 12 AMRs and 2 AGVs
- AMR-07 localization and communication-loss scenarios
- Low-battery scenario
- MQTT status and payload validation
- PLC_READY exact expression
- Conveyor start interlocks
- Tote-present blocking
- E-stop activation/release and manual reset
- Transfer rejection and history
- State-verified incident recovery
- Desktop/mobile responsive dashboard

## Key source files

| Evidence | Path |
|---|---|
| Fleet composition | `backend/app/simulator/config.py` |
| PLC expression and reset | `backend/app/plc/service.py` |
| AMR-07 localization scenario | `backend/app/api/routes/troubleshooting.py` |
| PLC API tests | `backend/tests/test_plc.py` |
| Fleet tests | `backend/tests/test_fleet_simulation.py` |
| Troubleshooting tests | `backend/tests/test_logs.py` |
| PLC dashboard | `frontend/src/components/dashboard/PLCPanel.jsx` |
| Troubleshooting dashboard | `frontend/src/components/dashboard/TroubleshootingPanel.jsx` |
| Simulation disclaimer | `frontend/src/App.jsx` |

## Key documentation

- `docs/assessment-preparation-guide.md`
- `docs/remote-troubleshooting-runbook.md`
- `docs/linux-networking-diagnostics.md`
- `docs/mqtt-troubleshooting-guide.md`
- `docs/plc-conveyor-troubleshooting.md`
- `docs/customer-communication-and-escalation.md`
- `docs/architecture-and-demo-guide.md`

## Verification commands

```powershell
cd backend
.\\.venv\\Scripts\\python.exe -m pytest -q
.\\.venv\\Scripts\\python.exe -m compileall -q app tests
.\\.venv\\Scripts\\python.exe -m pip check

cd ..\frontend
npm.cmd run build
```

Use temporary SQLite databases for scenario demonstrations. Never run reset or recovery demonstrations against the user's development database as if they were real operations.
