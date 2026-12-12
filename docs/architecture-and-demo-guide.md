# Architecture and Assessment Demo Guide

## Assessment gap matrix

| Assessment requirement | Existing implementation | Missing work | Step 11 deliverable |
|---|---|---|---|
| Fleet overview and robot status | React dashboard, robot APIs, 14-record seed/fleet initialization | None for core fleet; ensure demo evidence is clear | Architecture/demo/runbook and screenshot sequence |
| AMR stuck-at-aisle incident | AMR-07 obstruction scenario, incident, logs, alert, location/status evidence | No support-runbook UI requested; documentation gap | Remote runbook and assessment demo |
| AMR localization incident | AMR-07 localization scenario, incident, log, alert, and verified recovery | None after final implementation | Assessment and localization runbook coverage |
| Robot logs | UTC SQLite `robot_logs`, indexed filters, detail/summary, dashboard panel | None after Step 10 | Operational-reference docs and API matrix |
| MQTT troubleshooting | Optional Paho/Mosquitto client, status API, topic schemas, payload validation | No real broker is claimed | Dedicated MQTT guide and separation of REST/MQTT |
| PLC/conveyor | Persistent software PLC, AUTO/MANUAL/STOPPED modes, E-stop, faults, reset, transfer model | None; preserve physical-hardware boundary | PLC/conveyor guide and demo sequence |
| Alerts and history | Alert APIs, PLC fault history, transfer history | No gap identified | Runbook/evidence packet |
| Linux/network support | Project dependencies and local HTTP/MQTT endpoints | No in-app need; assessors need practical reference | Linux/Windows diagnostics guide |
| Customer support | Existing incident/outcome workflow | No written communication/escalation templates | Customer communication and escalation guide |
| Assessment readiness | Implemented dashboard and APIs | A formal architecture/runbook/demo package | This guide and README links |

## Updated architecture

```mermaid
flowchart LR
    A[React + Vite Dashboard] -->|HTTP JSON| B[FastAPI Application]
    B -->|SQLAlchemy| C[(SQLite Database)]
    D[Robot Fleet Simulator] -->|persisted state| C
    D -->|robot state events| E[Paho MQTT Client]
    E -->|optional| F[Eclipse Mosquitto Broker]
    F -->|telemetry/status| E
    E -->|validated updates| C
    B --> G[PLC Simulation]
    G -->|PLC/conveyor state and alerts| C
    G -->|PLC/conveyor events| E
    C -->|logs, alerts, robots, incidents, faults, transfers| B
    B -->|REST responses| A
```

The browser never directly simulates MQTT or PLC telemetry. It calls FastAPI; backend services update or read SQLite and MQTT.

## Data flows

### Simulator to dashboard

1. The deterministic simulator updates robot database fields.
2. The simulator records relevant state-transition logs.
3. It publishes committed robot state only if the Paho client is connected.
4. The dashboard polls FastAPI for robots and fleet summary.
5. SQLite remains the source of persisted robot state.

### MQTT telemetry

1. An MQTT client publishes to `warehouse/robots/{robot_id}/telemetry` or `/status`.
2. Paho validates the topic and Pydantic payload.
3. Existing robot records are updated; unknown IDs and mismatched types are rejected.
4. The backend writes an accepted MQTT log and commits the robot update.
5. The dashboard receives the update only on the next backend API refresh.

### PLC/conveyor

1. The PLC route calls `PLCService`.
2. `PLCService` validates persisted state and safety interlocks.
3. State changes, fault history, alerts, and transfers are committed to SQLite.
4. MQTT status/event topics are published if broker-connected.
5. The dashboard updates through `/api/plc/status`, `/api/plc/conveyor`, `/api/plc/faults`, and `/api/plc/transfers`.

### Logs and troubleshooting

1. A simulator transition, accepted MQTT message, PLC fault action, or scenario action creates a structured `RobotLog`.
2. The log API validates filters and pagination.
3. Scenario activation creates or reuses an incident and related operational alert.
4. Investigation and recovery endpoints record outcomes and require scenario-specific state verification.
5. Fronted panels poll or refresh API responses.

## API endpoint reference

### Health

| Method | Route | Purpose |
|---|---|---|
| GET | `/` | Running API identity |
| GET | `/health` | Backend health |
| GET | `/docs` | Interactive Swagger UI |

### Fleet and robots

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/robots` | List robots; optional robot type/status filters |
| GET | `/api/robots/{robot_id}` | Numeric robot ID |
| POST | `/api/robots` | Create robot |
| PUT | `/api/robots/{robot_id}` | Update robot |
| DELETE | `/api/robots/{robot_id}` | Delete robot |
| GET | `/api/fleet/summary` | Fleet totals and status/battery summary |
| POST | `/api/fleet/initialize` | Initialize missing default robots; optional `reset=true` |
| POST/GET | `/api/simulation/start`, `/api/simulation/status`, `/api/simulation/stop` | Simulator lifecycle |

### Alerts and equipment

| Method | Route | Purpose |
|---|---|---|
| GET/POST | `/api/alerts` | List or create alerts |
| PUT | `/api/alerts/{alert_id}` | Update status |
| GET/POST | `/api/equipment` | List or register equipment |

### MQTT

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/mqtt/status` | Broker client, subscription, timestamp, and counter state |

### PLC and conveyor

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/plc/status` | PLC, mode, health, safety, and reset state |
| GET | `/api/plc/conveyor` | Motor/sensor/transfer state and interlock reasons |
| POST | `/api/plc/mode` | Set `AUTO`, `MANUAL`, or `STOPPED` |
| POST | `/api/plc/conveyor/start` | Explicitly start if interlocks clear |
| POST | `/api/plc/conveyor/stop` | Explicitly stop |
| POST | `/api/plc/emergency-stop` | Activate/release E-stop |
| POST | `/api/plc/reset` | Acknowledge reset without restarting conveyor |
| GET/POST | `/api/plc/faults` | List, inject, or clear simulated faults |
| GET/POST | `/api/plc/transfers` | Read or request transfer history |

### Logs

| Method | Route | Purpose |
|---|---|---|
| GET | `/api/logs` | Filtered, paginated log search |
| GET | `/api/logs/{log_id}` | Log detail |
| GET | `/api/logs/summary` | Severity/component totals |
| GET | `/api/logs/robots/{robot_id}` | Robot-specific logs |
| POST | `/api/logs` | Validated simulation/test ingestion |

### Troubleshooting

| Method | Route | Purpose |
|---|---|---|
| POST | `/api/troubleshooting/scenarios/amr07-obstruction/activate` | Simulate AMR-07 obstruction |
| POST | `/api/troubleshooting/scenarios/communication-loss/activate` | Simulate selected-robot logical communication loss |
| POST | `/api/troubleshooting/scenarios/low-battery/activate` | Simulate selected robot low battery |
| POST | `/api/troubleshooting/scenarios/plc-fault/activate` | Simulate sensor or conveyor motor fault |
| GET | `/api/troubleshooting/incidents` | Active incident listing |
| POST | `/api/troubleshooting/incidents/{incident_id}/investigation` | Record investigation outcome |
| POST | `/api/troubleshooting/incidents/{incident_id}/recover` | State-verified recovery |

## Local setup

### Backend

```powershell
cd backend
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Optional isolated database:

```powershell
$env:ROBOTICS_DATABASE_URL = "sqlite:///C:/temp/robotics-step11.db"
$env:MQTT_ENABLED = "false"
python -m uvicorn app.main:app --reload
```

Initialize and inspect:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/fleet/initialize
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/api/robots
```

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. The frontend defaults to `http://127.0.0.1:8000`. Override with `VITE_API_BASE_URL` only in `frontend/.env.local` and restart Vite.

### Mosquitto

```powershell
docker compose up -d mosquitto
docker compose ps
```

Set `MQTT_ENABLED=true` in `backend/.env` only when the local broker is available. Do not commit credentials.

## Practical assessment demo

Use an isolated database and do not activate live scenarios against the development database.

1. **Fleet overview:** Show 14 robots and the backend/MQTT status distinction.
2. **AMR-07 incident:** Activate the obstruction scenario through the Troubleshooting panel.
3. **Log evidence:** Show navigation error, location, related alert, and incident history.
4. **MQTT status:** Demonstrate MQTT disabled/disconnected with REST still available.
5. **PLC fault:** Activate `SENSOR_FAULT`; show active fault and conveyor interlocks.
6. **Rejected start:** Click Start Conveyor; show the backend 409 and UI error.
7. **Fault clearing/reset:** Clear fault, reset PLC, verify motor remains STOPPED.
8. **Recovery:** Confirm AMR-07 recovery only after its state is recovered; confirm incident resolution and fresh logs.
9. **Customer update:** Read the initial/update/recovery templates and identify evidence versus hypotheses.
10. **Escalation:** Identify whether the evidence belongs with robotics, controls/PLC, network/MQTT, backend, or vendor support.

Use real dashboard clicks and real API responses. Do not manipulate the DOM or claim broker, PLC, or robot hardware connections.

## Suggested screenshots or recording sequence

- Desktop fleet summary and 14 robot rows
- AMR-07 status, location, task, and log detail
- Active incident and linked alert
- Header showing backend online and MQTT disconnected
- PLC status/active fault/conveyor interlocks
- Start rejection HTTP 409 in the UI
- Fault clear/reset response with motor STOPPED
- Fresh API and resolved incident
- Mobile dashboard and log/troubleshooting sections
- Architecture Mermaid source or rendered diagram

## Known limitations

- No physical robot or Omron PLC is connected.
- AMR-07, low-battery, communication-loss, PLC, conveyor, and transfer scenarios are software simulations.
- Communication-loss is per-robot logical state and does not disconnect the shared MQTT broker.
- MQTT is optional and disabled by default.
- Reset never restarts the conveyor.
- Investigation records do not force robot recovery.
- The simulator is not a warehouse safety controller.
- A connected broker or REST health does not prove the other subsystem is healthy.

## Documentation set

- [Remote troubleshooting runbook](remote-troubleshooting-runbook.md)
- [Linux and networking diagnostics](linux-networking-diagnostics.md)
- [MQTT troubleshooting](mqtt-troubleshooting-guide.md)
- [PLC and conveyor troubleshooting](plc-conveyor-troubleshooting.md)
- [Customer communication and escalation](customer-communication-and-escalation.md)
