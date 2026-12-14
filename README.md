# Robotics Fleet Monitoring & Support System

An implemented project for monitoring and supporting a simulated warehouse fleet of autonomous mobile robots (AMRs), automated guided vehicles (AGVs), and connected warehouse equipment.

## Project overview

The system brings fleet status, alerts, and equipment telemetry together in a web-based monitoring experience. The architecture separates the user interface, API, persistence, messaging, and equipment simulations so that each area can evolve independently.

### Implemented technology :-

- **Frontend:** React and Vite
- **Backend:** Python and FastAPI
- **Database:** SQLite with SQLAlchemy
- **Messaging:** MQTT with Eclipse Mosquitto and Paho MQTT
- **Version control:** Git

## Features

- Live fleet dashboard for 12 AMRs and 2 AGVs
- Robot status, location, task, battery, and timestamp views
- Fleet alerts, structured logs, fault history, and transfer history
- MQTT connection/subscription state and validated telemetry ingestion
- Software-simulated PLC modes, E-stop, reset, conveyor, sensor, tote, and transfer interlocks
- AMR obstruction/localization, communication-loss, low-battery, and PLC-fault scenarios
- State-verified troubleshooting incident recovery
- Desktop and mobile responsive React interface

## Prerequisites

- Windows 10/11 with PowerShell
- Python 3.11 or newer
- Node.js 18 or newer with npm
- Docker Desktop only when running the optional local Mosquitto broker

No real robot, PLC, conveyor, customer network, or physical hardware is required to run the software simulation.

### Simulated warehouse

- 12 AMRs, identified as `AMR-01` through `AMR-12`
- 2 AGVs, identified as `AGV-01` and `AGV-02`
- Fleet Manager software
- Omron PLC simulation
- Conveyor transfer stations

## Repository layout

```text
frontend/   React application, user interface components, and client-side services
backend/    FastAPI application, domain modules, integrations, and tests
docs/       Architecture and API documentation
scripts/    Project utility and development scripts
```

### Major directories

- `frontend/src/components/` contains reusable interface areas for the dashboard, robots, alerts, and shared layout.
- `backend/app/api/` is the home for HTTP routes. The `services/`, `models/`, and `schemas/` directories separate application behavior, data entities, and API data shapes.
- `backend/app/mqtt/`, `plc/`, and `simulator/` contain messaging, PLC simulation, and warehouse simulation code.
- `backend/app/database/` contains database configuration and persistence support.
- `backend/tests/` contains backend automated tests using isolated temporary databases.
- `docs/` contains support runbooks, architecture notes, assessment preparation, and escalation documentation.

## Project status

The project includes a React/Vite dashboard, a FastAPI backend, a persistent SQLite robot fleet, deterministic fleet simulation, and optional Paho/Mosquitto messaging. The Omron PLC and conveyor behavior described below is software-simulated.

## Continuous integration

The GitHub Actions workflow in [`.github/workflows/ci.yml`](.github/workflows/ci.yml)
runs backend dependency checks, Python compilation, the full pytest suite,
locked frontend dependency installation, and the production frontend build.

## Development

### Frontend

```powershell
cd frontend
npm ci
npm run dev
```

The frontend runs at `http://localhost:5173`.

The dashboard reads operational data from the FastAPI backend. Its development
default is `http://127.0.0.1:8000`; override it in `frontend/.env.local` with
`VITE_API_BASE_URL` when the backend runs elsewhere. A safe example is provided
in [frontend/.env.example](frontend/.env.example). Restart Vite after changing
the variable. The backend already allows the default Vite origins through CORS.
Fleet, connection, PLC, alert, equipment, transfer, and active incident data
refresh every four seconds. Filtered operational logs also refresh every four
seconds without overlapping requests. PLC controls display the backend's
response and interlocks; a reset does not automatically restart the conveyor.

### Backend

```powershell
cd backend
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

The backend runs at `http://127.0.0.1:8000`. Interactive API documentation is available at `http://127.0.0.1:8000/docs`.

On macOS or Linux, use the platform's virtual-environment activation command:

```sh
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If port `8000` is already occupied, use `--port 8001` and set
`VITE_API_BASE_URL=http://127.0.0.1:8001` in `frontend/.env.local`; restart
Vite after changing the API URL.

The default SQLite database is created at `backend/data/robotics_fleet.db`. Set `ROBOTICS_DATABASE_URL` to use another SQLAlchemy database URL. For example, in PowerShell:

```powershell
$env:ROBOTICS_DATABASE_URL = "sqlite:///C:/data/robotics_fleet.db"
```

The database directory is created automatically. The application creates missing tables at startup without deleting existing data.
The simulator interval defaults to five seconds and can be changed with `ROBOTICS_SIMULATION_INTERVAL_SECONDS`.

Available database API routes:

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/robots` | List robots |
| GET | `/api/robots/{robot_id}` | Get a robot |
| POST | `/api/robots` | Create a robot |
| PUT | `/api/robots/{robot_id}` | Update a robot |
| DELETE | `/api/robots/{robot_id}` | Delete a robot |
| GET | `/api/alerts` | List alerts |
| POST | `/api/alerts` | Create an alert |
| PUT | `/api/alerts/{alert_id}` | Update alert status |
| GET | `/api/equipment` | List equipment |
| POST | `/api/equipment` | Create equipment |
| GET | `/api/fleet/summary` | Get fleet totals and status/battery counts |
| POST | `/api/fleet/initialize` | Add any missing default fleet robots |
| POST | `/api/simulation/start` | Start the simulator |
| POST | `/api/simulation/stop` | Stop the simulator |
| GET | `/api/simulation/status` | Check simulator status |

### Fleet and simulation

The default fleet has **12 AMRs** (`AMR-01`–`AMR-12`) and **2 AGVs** (`AGV-01`, `AGV-02`). Initialize it after starting the backend:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/fleet/initialize
```

Initialization adds missing default robots without resetting their existing status or battery values. To explicitly restore only these 14 fleet records to their initial simulation properties, use `/api/fleet/initialize?reset=true`; unrelated robot records are preserved.

Start and stop the deterministic simulator through the API:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/simulation/start
Invoke-RestMethod -Method Get http://127.0.0.1:8000/api/simulation/status
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/simulation/stop
```

The simulator assigns location-to-location travel tasks, updates locations and timestamps, consumes battery while moving, and recharges robots at low battery. Offline and error robots remain in those states. Named locations such as `Aisle 1`, `Transfer Station`, and `Charging Station` are simulated labels, not physical coordinates. The simulator is stopped by default and is shut down cleanly when the API exits.

The robot list also supports optional filters, for example `/api/robots?robot_type=AMR&status=idle`.

Run backend tests with:

```powershell
cd backend
.\\.venv\\Scripts\\python.exe -m pytest -q
```

The tests use temporary SQLite databases and do not write to the development database.

## MQTT and Mosquitto

The backend uses Paho MQTT to connect asynchronously to Eclipse Mosquitto. MQTT is disabled by default, so the REST API and simulator continue to work without a broker. To enable the local broker integration, copy the example configuration and start Mosquitto:

```powershell
if (-not (Test-Path backend\.env)) { Copy-Item backend\.env.example backend\.env }
docker compose up -d mosquitto
docker compose ps
```

Only copy the example if `backend\.env` does not already exist; do not overwrite
local credentials or configuration.

In `backend\.env`, set `MQTT_ENABLED=true`. The development broker is available at `127.0.0.1:1883`. Start the backend from `backend/` as shown above. Stop Mosquitto with `docker compose down`; named volumes retain broker data and logs across container restarts.

Backend MQTT configuration:

| Variable | Default | Description |
| --- | --- | --- |
| `MQTT_ENABLED` | `false` | Enables the backend MQTT client |
| `MQTT_BROKER_HOST` | `127.0.0.1` | Broker hostname |
| `MQTT_BROKER_PORT` | `1883` | Broker TCP port |
| `MQTT_USERNAME` | empty | Optional broker username |
| `MQTT_PASSWORD` | empty | Optional broker password |
| `MQTT_CLIENT_ID` | `robotics-fleet-api` | MQTT client identifier |

`ROBOTICS_SIMULATION_INTERVAL_SECONDS` controls simulator timing and defaults to `5`. Never commit real MQTT credentials. The example file contains no credentials.

### Secure dashboard sign-in

Authentication is optional for backward-compatible local demos. Enable
backend-managed session login by setting:

```text
ROBOTICS_AUTH_ENABLED=true
ROBOTICS_AUTH_USERNAME=<operator username>
ROBOTICS_AUTH_PASSWORD=<strong password with at least 12 characters>
ROBOTICS_SESSION_TTL_MINUTES=480
ROBOTICS_COOKIE_SECURE=true
ROBOTICS_COOKIE_SAMESITE=none
```

Login creates an opaque HttpOnly session cookie and CSRF token. The frontend
sends the CSRF token for mutation requests. Passwords and session secrets are
not returned or placed in frontend bundles.

There is no repository-provided demo password. Use the operator credentials
configured locally in the ignored `backend/.env`; do not put real credentials
in this README or in frontend environment variables.

For HTTP local development use `ROBOTICS_COOKIE_SECURE=false` and
`ROBOTICS_COOKIE_SAMESITE=lax`. Use secure cookies and `SameSite=none` only
over HTTPS for a cross-origin frontend/backend deployment.

This is application-session authentication for the controlled simulation, not
a replacement for enterprise identity, role management, audit, or password
reset infrastructure.

### Topic structure

| Topic | Direction | Purpose |
| --- | --- | --- |
| `warehouse/robots/{robot_id}/telemetry` | Publish and subscribe | Current robot state |
| `warehouse/robots/{robot_id}/status` | Publish and subscribe | Robot status |
| `warehouse/robots/{robot_id}/commands` | Reserved | Future command messages |
| `warehouse/fleet/events` | Publish | Fleet status-change events |

Telemetry is JSON, for example:

```json
{
  "robot_id": "AMR-01",
  "robot_type": "AMR",
  "status": "moving",
  "battery_level": 84.0,
  "current_location": "Aisle 2",
  "current_task": "Move to: Aisle 3",
  "timestamp": "2026-12-11T16:30:00+00:00"
}
```

Initialize the fleet before publishing inbound telemetry. The backend accepts only known fleet-format robot IDs and supported statuses, updates existing robot records in a separate database session, and ignores missing or null fields. It never creates robots from MQTT messages. The simulator publishes committed database state without waiting for broker acknowledgements; publishing failures do not interrupt simulation.

Check connectivity and message metrics at `GET http://127.0.0.1:8000/api/mqtt/status`. A disconnected broker is reported as `connected: false`; startup remains available and Paho retries connections with a bounded backoff.

### Local development security

The Compose configuration binds port 1883 to loopback and allows anonymous access only for local development. Do not expose this configuration to a network or use it for production. For a secured deployment, set `allow_anonymous false` and configure a Mosquitto password file (for example `/mosquitto/data/password_file`), then set `password_file` in `mosquitto.conf` and configure `MQTT_USERNAME` and `MQTT_PASSWORD` in an uncommitted `backend\.env`. Generate the password interactively with:

```powershell
docker compose exec mosquitto mosquitto_passwd -c /mosquitto/data/password_file robotics-client
```

The default health check uses anonymous access; update it with broker credentials or an authenticated health probe when enabling authentication.

For a local message test, publish a telemetry payload after initializing the fleet:

```powershell
$payload = '{"robot_id":"AMR-01","robot_type":"AMR","status":"moving","battery_level":84,"current_location":"Aisle 2","current_task":"Move to: Aisle 3","timestamp":"2026-12-11T16:30:00+00:00"}'
docker compose exec mosquitto mosquitto_pub -h 127.0.0.1 -t warehouse/robots/AMR-01/telemetry -q 1 -m $payload
Invoke-RestMethod http://127.0.0.1:8000/api/robots/1
Invoke-RestMethod http://127.0.0.1:8000/api/mqtt/status
```

If MQTT remains disconnected, check `docker compose ps`, Mosquitto logs with `docker compose logs mosquitto`, the backend `.env` values, and whether local port 1883 is already in use. The API intentionally remains available when the broker is stopped.

## Omron PLC and conveyor simulation

The backend includes a persistent, deterministic software model of one Omron PLC-controlled transfer conveyor. **This is not a connection to a physical Omron PLC or conveyor.** PLC state, fault history, transfer history, and related alerts are stored in the existing SQLite database. Startup creates the PLC state once and preserves it on later restarts.

The default simulated PLC is connected and `ONLINE`, runs in `AUTO` mode, has a healthy `CLEAR` conveyor sensor, an available transfer station, and a stopped conveyor motor. Start the motor explicitly:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/conveyor/start
```

The conveyor starts only when the PLC is online and healthy, the mode is `AUTO`, the sensor and transfer station are ready, and no emergency stop, critical fault, or manual-reset latch is active. Switching to `MANUAL` or `STOPPED` stops the motor. Changing back to `AUTO` does not restart it.

An emergency stop always stops the motor and latches a manual reset. Release the stop, acknowledge the reset, and then explicitly start the conveyor:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/emergency-stop
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/emergency-stop -ContentType application/json -Body '{"active":false}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/reset
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/conveyor/start
```

Clearing a critical simulated fault also requires `/api/plc/reset`; reset never starts the motor. Deterministic fault injection is available for testing:

```powershell
$fault = @{ fault_code = "PLC_OFFLINE"; active = $true } | ConvertTo-Json
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/faults -ContentType application/json -Body $fault
$clear = @{ fault_code = "PLC_OFFLINE"; active = $false } | ConvertTo-Json
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/faults -ContentType application/json -Body $clear
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/reset
```

Supported fault codes are `PLC_OFFLINE`, `PLC_FAULT`, `CONVEYOR_MOTOR_FAULT`, `SENSOR_FAULT`, and `TRANSFER_STATION_UNAVAILABLE`. Fault history remains after clearing. An unresolved fault has one open PLC alert; clearing the condition resolves that alert without deleting its history.

### PLC and transfer API

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/plc/status` | Read PLC connection, mode, health, safety, and current fault |
| GET | `/api/plc/conveyor` | Read motor/sensor state and conveyor start interlocks |
| POST | `/api/plc/mode` | Set `AUTO`, `MANUAL`, or `STOPPED`, for example `{"mode":"AUTO"}` |
| POST | `/api/plc/conveyor/start` | Start only when all start interlocks are clear |
| POST | `/api/plc/conveyor/stop` | Stop the conveyor |
| POST | `/api/plc/emergency-stop` | Activate with an empty body; use `{"active":false}` to release |
| POST | `/api/plc/reset` | Acknowledge cleared faults; does not restart the conveyor |
| GET | `/api/plc/faults` | Read fault history; add `?active_only=true` for active faults |
| POST | `/api/plc/faults` | Inject or clear a deterministic simulated fault |
| GET | `/api/plc/transfers` | Read transfer history; optional `agv_code` and `limit` filters |
| POST | `/api/plc/transfers` | Request a tote handoff from an AGV at the Transfer Station |

A transfer request example (the default fleet places `AGV-01` at the Transfer Station):

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/transfers `
  -ContentType application/json `
  -Body (@{ agv_code = "AGV-01"; tote_code = "TOTE-0001" } | ConvertTo-Json)
```

The PLC rejects a transfer with HTTP 409 and a reason if the AGV is not at the station, the conveyor is stopped, or an interlock/station condition is unavailable. Rejections are retained in transfer history. When the fleet simulator moves an AGV to the station, it uses the same PLC transfer check; rejected arrivals leave the AGV at its previous location and place it in an error state rather than recording a successful delivery.

### PLC MQTT topics

The PLC reuses the backend's existing MQTT client. It publishes only when PLC, conveyor, fault, or transfer state changes; with MQTT disabled or disconnected, REST and simulation behavior continue without a broker.

| Topic | Payload summary |
| --- | --- |
| `warehouse/plc/status` | `plc_code`, `connected`, `mode`, `health`, motor/sensor state, emergency-stop state, station readiness, reset latch, current fault, timestamp |
| `warehouse/conveyor/status` | Motor and sensor state, station readiness, emergency-stop state, `can_start`, interlock reasons, timestamp |
| `warehouse/plc/events` | State-change event name, PLC code, health/mode, motor state, timestamp, and fault details where applicable |
| `warehouse/conveyor/transfers` | Transfer event name/ID, AGV and tote codes, station, completed/rejected status, reason, timestamp |

Example transfer event:

```json
{
  "event": "transfer_completed",
  "transfer_id": 1,
  "agv_code": "AGV-01",
  "tote_code": "TOTE-0001",
  "station_code": "TRANSFER-01",
  "status": "COMPLETED",
  "accepted": true,
  "reason": null,
  "timestamp": "2026-12-11T18:00:00+00:00"
}
```

Use the existing `/api/mqtt/status` endpoint to check broker connectivity. Start and stop the PLC simulation through the PLC endpoints above; no PLC background loop or physical-device connection is started automatically. Run all backend regression and PLC tests with:

```powershell
cd backend
.\\.venv\\Scripts\\python.exe -m pytest -q
```

## Log monitoring and troubleshooting

The application stores structured operational events in the `robot_logs`
SQLite table and controlled incident state in `troubleshooting_incidents`.
These tables are created incrementally on startup through the existing
SQLAlchemy `create_all` path; existing robot, alert, PLC, transfer, and MQTT
records are not reset. Timestamps are normalized to UTC. Logs contain robot
codes, event details, location, and optional JSON metadata; credential-like
message values and secret-named metadata fields are rejected.

Logs are produced for simulator robot status transitions and low-battery
threshold crossings, validated inbound MQTT telemetry/status messages, PLC
fault activation/recovery, and explicit troubleshooting scenarios. The
dashboard polling cycle does not generate operational events. MQTT message
logs describe accepted messages only and do not persist the received payload.

### Log API

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/logs` | Filter and page through logs |
| GET | `/api/logs/{log_id}` | Read one log entry |
| GET | `/api/logs/summary` | Count events by severity and component |
| GET | `/api/logs/robots/{robot_id}` | Page through events for a robot code |
| POST | `/api/logs` | Ingest a validated simulation/test event |

`GET /api/logs` accepts `robot_id`, `severity` (`DEBUG`, `INFO`, `WARNING`,
`ERROR`, `CRITICAL`), `component` (`navigation`, `battery`, `communication`,
`motor`, `sensor`, `task`, `PLC`, `MQTT`), exact `event_code`, text `search`,
timezone-aware `start_time` / `end_time`, `limit` (1–200), and `offset`.
Results are ordered newest first and returned as `{items,total,limit,offset}`.

Example event ingestion:

```powershell
$event = @{
  robot_id = "AMR-07"
  severity = "WARNING"
  component = "navigation"
  event_code = "NAVIGATION_ROUTE_CHECKED"
  message = "Operator recorded the route clearance check."
  location = "Aisle 3"
  metadata = @{ check = "aisle_clearance"; result = "clear"; robot = "AMR-07" }
  timestamp = [DateTimeOffset]::UtcNow.ToString("o")
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/logs `
  -ContentType application/json -Body $event
Invoke-RestMethod "http://127.0.0.1:8000/api/logs?robot_id=AMR-07&limit=25"
```

### Controlled troubleshooting scenarios

Scenarios are activated only by an explicit API request or dashboard control;
none run during application startup.

| Scenario | Activation | Recovery condition |
| --- | --- | --- |
| AMR-07 aisle obstruction | `POST /api/troubleshooting/scenarios/amr07-obstruction/activate` | AMR-07 must report a non-error status and no longer report the obstruction task |
| Per-robot communication loss | `POST /api/troubleshooting/scenarios/communication-loss/activate` with `{"robot_id":"AMR-07"}` | Explicit recovery of the logical per-robot scenario; MQTT broker and backend health remain independent |
| Low battery | `POST /api/troubleshooting/scenarios/low-battery/activate` with robot, `battery_level`, and optional `threshold` | A later current robot reading must be at or above the configured threshold |
| PLC sensor/motor fault | `POST /api/troubleshooting/scenarios/plc-fault/activate` with `{"fault_code":"SENSOR_FAULT"}` or `CONVEYOR_MOTOR_FAULT` | Clear the fault, acknowledge the required PLC reset, then confirm incident recovery |

Scenario activation returns the incident ID. Review and record investigation
outcomes through `POST /api/troubleshooting/incidents/{incident_id}/investigation`
with `{"outcome":"..."}`. Use
`POST /api/troubleshooting/incidents/{incident_id}/recover` to request recovery;
the backend checks the persisted robot or PLC state first. PLC recovery may
return `recovery_pending` until the existing reset endpoint is used. Recovery
does not set a robot to `ONLINE`/`MOVING` or restart the conveyor.

The AMR-07 obstruction and low-battery scenarios deliberately alter only the
selected simulation record (AMR-07 for obstruction, selected robot for battery)
so the dashboard can inspect an observed state. Communication-loss scenarios
record a simulated per-robot interruption but do not disconnect the shared MQTT
broker or make the REST API unavailable. The dashboard separates recorded
observations and event evidence from suggested investigation checks; suggested
checks are not confirmed diagnoses.

The Log Monitoring area supports robot, severity, component, event-code,
message, date/time, pagination, and JSON detail inspection. Troubleshooting
shows active/recovery-pending incidents, current reported robot state, last
known location, recent related logs, and recorded investigation outcomes.

## Assessment-ready support documentation

### Render deployment preparation

See the [Render deployment guide](docs/render-deployment-guide.md) and
[`render.yaml`](render.yaml) for separate backend/frontend service settings,
persistent SQLite configuration, environment variables, and deployment
limitations. Mutating routes can be protected with backend-managed sessions;
without authentication settings, local-demo API access is unauthenticated.
This setup is for a controlled simulation demo, not a public production system.

- [Remote troubleshooting runbook](docs/remote-troubleshooting-runbook.md)
- [MQTT troubleshooting guide](docs/mqtt-troubleshooting-guide.md)
- [PLC and conveyor troubleshooting](docs/plc-conveyor-troubleshooting.md)
- [Customer communication and escalation](docs/customer-communication-and-escalation.md)
- [Architecture and practical assessment demo guide](docs/architecture-and-demo-guide.md)
- [Assessment preparation guide](docs/assessment-preparation-guide.md)
- [Completed assessment package](assessment/Robotics_Support_Specialist_Assessment.md)
- [Project explained for beginners](assessment/PROJECT_EXPLAINED_FOR_BEGINNERS.md)
- [Interview and project demonstration guide](assessment/INTERVIEW_AND_PROJECT_DEMO_GUIDE.md)

The assessment guides describe the implemented software simulation only. They
do not claim physical robot, real Omron PLC, customer-site, or remote-login
access.
