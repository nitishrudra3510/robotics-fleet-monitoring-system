# Architecture and Assessment Demo Guide

## Assignment traceability

| Requirement | Implemented behavior | Evidence and explanation |
|---|---|---|
| Fleet overview | Dashboard and APIs provide 12 AMRs and 2 AGVs | Fleet panel and `/api/fleet/summary` |
| AMR-07 incidents | Separate obstruction, localization, communication-loss, and low-battery scenarios | Troubleshooting panel, incident details, logs, and alerts |
| MQTT | Optional Paho/Mosquitto connection, validated topics, status API | MQTT guide; broker and physical robot connectivity are not implied |
| PLC/conveyor | Software model enforces faults, E-stop, reset, tote, and transfer interlocks | PLC guide and API; conveyor restart requires explicit operator action |
| PLC_READY handshake | `Conv2_Running AND NOT Conv2_TotePresent AND NOT EStop_Active` | PLC panel shows the handshake separately from conveyor start interlocks |
| AGV transfer | Transfer requests are accepted or rejected against current modeled state | Transfer history and transfer-station status |
| Logs and escalation | Timestamped evidence, troubleshooting steps, customer templates, and escalation guidance | Assessment preparation and customer communication guides |
| Networking fundamentals | Linux/network command references and SSH/firewall diagnostic sequence | Linux/networking guide and assessment preparation guide |

This is a software simulation. The repository does not include evidence of physical robot, PLC, customer-network, or site testing.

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
5. Frontend panels poll or refresh API responses.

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
$env:ROBOTICS_DATABASE_URL = "sqlite:///C:/temp/robotics-assessment.db"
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

### Stage the two-AGV assignment scenario

A fresh fleet puts both AGVs at `Transfer Station` with `Waiting for PLC_READY` tasks. To reproduce the assignment's shared `PLC_READY` wait, point the backend at the temporary assessment database described above and initialize the fleet. Do not initialize or alter the development database while presenting the staged state. Keep simulation stopped while presenting this state.

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/fleet/initialize
$robots = Invoke-RestMethod http://127.0.0.1:8000/api/robots
foreach ($agv in $robots | Where-Object { $_.robot_type -eq "AGV" }) {
  $body = @{
    robot_code = $agv.robot_code
    robot_type = $agv.robot_type
    status = $agv.status
    battery_level = $agv.battery_level
    ip_address = $agv.ip_address
    current_location = "Transfer Station"
    current_task = "Waiting for PLC_READY"
  } | ConvertTo-Json
  Invoke-RestMethod -Method Put `
    -Uri "http://127.0.0.1:8000/api/robots/$($agv.id)" `
    -ContentType application/json -Body $body
}
```

With the PLC in its default stopped state, `PLC_READY` is false and both staged AGVs remain waiting at the transfer station, even while simulation ticks run. Once the conveyor is explicitly started and `PLC_READY` is true, the simulator passes each waiting AGV through the existing transfer checks; it records no completed transfer while the handshake is false. The assignment's `TRANSFER_2`, dashboard's `Transfer Station`, and API station code `TRANSFER-01` are simulator labels for the same handoff.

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
- [MQTT troubleshooting](mqtt-troubleshooting-guide.md)
- [PLC and conveyor troubleshooting](plc-conveyor-troubleshooting.md)
- [Customer communication and escalation](customer-communication-and-escalation.md)
