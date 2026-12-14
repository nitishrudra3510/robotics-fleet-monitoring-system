# Project Explained for Beginners

This guide explains the Robotics Fleet Monitoring and Support System as it is implemented. It is a software simulation. It does not represent testing of physical robots, a real Omron PLC, a real Mosquitto customer deployment, or a customer network.

## What the project does

The system presents one Fleet Manager view for:

- 12 AMRs (Autonomous Mobile Robots)
- 2 AGVs (Automated Guided Vehicles)
- Robot status, battery, location and task
- MQTT communication state
- A software-simulated conveyor and PLC
- Faults, alerts, transfer history and logs
- Controlled troubleshooting scenarios

The backend is FastAPI. The browser is React and Vite. SQLite stores state. Paho MQTT can optionally publish and receive messages. Mosquitto is an optional local broker.

## Important terms

### AMR

An Autonomous Mobile Robot moves around the simulated warehouse. It can have a status such as `idle`, `moving`, `charging`, `offline`, or `error`. AMR-07 is used for the localization-loss exercise.

### AGV

An Automated Guided Vehicle transports totes in the simulation. AGV-01 and AGV-02 both start at the transfer station and can wait for the PLC readiness handoff.

### Fleet Manager

The Fleet Manager is the React dashboard. It does not move real motors or control real robots. It asks FastAPI for robot, MQTT, PLC, alert and log information and provides operator controls for the simulation.

### MQTT

MQTT is a publish/subscribe messaging protocol. The project has topics such as:

- `warehouse/robots/{robot_id}/telemetry`
- `warehouse/robots/{robot_id}/status`
- `warehouse/fleet/events`
- `warehouse/plc/status`
- `warehouse/conveyor/status`

MQTT is disabled by default. `/api/mqtt/status` is the authority for the backend Paho connection. It does not prove that every robot is currently moving or that a customer broker is healthy.

### Omron PLC

The project models one Omron-style PLC in software. Its state is not a physical PLC connection. The model tracks mode, health, sensor state, tote presence, emergency stop, reset latch, faults and conveyor motor state.

### PLC_READY

The exact assessed handshake is:

```text
PLC_READY := Conv2_Running AND NOT Conv2_TotePresent AND NOT EStop_Active
```

It is separate from complete conveyor start permission. The API exposes `plc_ready` for the handshake and `can_start` plus `interlock_reasons` for full start safety.

### Conveyor 2 and Conveyor 3

Conveyor 2 is the transfer conveyor in the assessment scenario. A tote-present sensor reports whether a tote is blocking it. Conveyor 3 is downstream and may prevent the tote from clearing, but the stopped state alone does not prove which event caused which.

## How the components communicate

```text
React dashboard
      |
      | HTTP JSON
      v
FastAPI
      |
      +--> SQLite database
      +--> Fleet simulator
      +--> PLC/conveyor service
      +--> Optional Paho MQTT client
                  |
                  v
          Optional Mosquitto broker
```

The dashboard polls FastAPI every four seconds. FastAPI commits state to SQLite and publishes MQTT events if Paho is connected.

## Start the project

### Backend

From the repository root:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Backend: `http://127.0.0.1:8000`  
Swagger: `http://127.0.0.1:8000/docs`

### Frontend

Open a second PowerShell window:

```powershell
cd frontend
npm ci
npm.cmd run dev
```

Frontend: `http://127.0.0.1:5173`

The frontend development API default is `http://127.0.0.1:8000`.

### Optional Mosquitto

```powershell
docker compose up -d mosquitto
docker compose ps
```

Set `MQTT_ENABLED=true` in `backend/.env` only if the local broker is running. MQTT is not required for REST, simulator or PLC behavior.

## Initialize the 14 robots

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/fleet/initialize
Invoke-RestMethod http://127.0.0.1:8000/api/fleet/summary
Invoke-RestMethod http://127.0.0.1:8000/api/robots
```

Expected values:

- `total_robots`: 14
- `amr_count`: 12
- `agv_count`: 2
- AMR-07: `Aisle 3`
- AGV-01 and AGV-02: `Transfer Station`

## Dashboard features

### Overview

Shows total robots, AMR/AGV counts, active/idle/error counts, average battery and registered equipment.

### Fleet table

Shows code, type, status, battery, location, task and last update. Use it to verify AMR-07 or AGV state.

### PLC and conveyor panel

Shows PLC connection, health, mode, motor, sensor, tote, E-stop, reset latch, transfer station and PLC_READY.

The `Start conveyor` button uses `conveyor.can_start`, not only `plc_ready`.

### Alerts and history

Shows open/resolved alerts, fault history and transfer history.

### Troubleshooting panel

Activates explicit software scenarios:

- AMR-07 obstruction
- AMR-07 localization
- Communication loss
- Low battery
- PLC sensor or motor fault

It also records investigation outcomes and verifies recovery from current state.

### Log monitoring

Filters by robot, severity, component, event code, message text and UTC time range.

## Reproduce the AMR-07 incident

Use an isolated database for demonstrations:

```powershell
$env:ROBOTICS_DATABASE_URL = "sqlite:///C:/temp/robotics-assessment.db"
$env:MQTT_ENABLED = "false"
cd backend
python -m uvicorn app.main:app --reload
```

Initialize and activate:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/fleet/initialize
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/troubleshooting/scenarios/amr07-localization/activate
Invoke-RestMethod "http://127.0.0.1:8000/api/robots/7"
Invoke-RestMethod "http://127.0.0.1:8000/api/logs/robots/AMR-07"
```

The localization incident shows:

- Score `0.41`
- Threshold `0.55`
- `38%` LiDAR beams outside the map

It is a software scenario. It does not prove a real LiDAR failure.

## Reproduce communication evidence

```powershell
$body = @{
  robot_id = "AMR-07"
  rssi_dbm = -79
  keepalive_seconds = 60
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  http://127.0.0.1:8000/api/troubleshooting/scenarios/communication-loss/activate `
  -ContentType application/json -Body $body

Invoke-RestMethod http://127.0.0.1:8000/api/mqtt/status
```

This changes per-robot simulated evidence only. It does not disconnect MQTT or make the REST API unavailable.

## Reproduce low battery

```powershell
$body = @{
  robot_id = "AMR-07"
  battery_level = 18
  threshold = 20
} | ConvertTo-Json

Invoke-RestMethod -Method Post `
  http://127.0.0.1:8000/api/troubleshooting/scenarios/low-battery/activate `
  -ContentType application/json -Body $body
```

Recovery requires a fresh battery reading at or above the threshold.

## Reproduce PLC and tote blocking

The exact PLC_READY calculation is:

```text
PLC_READY := Conv2_Running AND NOT Conv2_TotePresent AND NOT EStop_Active
```

With running true, tote present true and E-stop false, PLC_READY is false.

Set tote presence only through an isolated test or direct test setup; the normal UI does not expose a tote-presence button.

Fault and recovery through the API:

```powershell
$fault = @{ fault_code = "SENSOR_FAULT"; active = $true } | ConvertTo-Json
Invoke-RestMethod -Method Post `
  http://127.0.0.1:8000/api/plc/faults `
  -ContentType application/json -Body $fault

Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/conveyor/start

$clear = @{ fault_code = "SENSOR_FAULT"; active = $false } | ConvertTo-Json
Invoke-RestMethod -Method Post `
  http://127.0.0.1:8000/api/plc/faults `
  -ContentType application/json -Body $clear

Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/reset
Invoke-RestMethod http://127.0.0.1:8000/api/plc/conveyor
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/conveyor/start
```

The reset leaves the motor stopped. Explicit start is separate.

## E-stop and recovery

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/emergency-stop
Invoke-RestMethod -Method Post `
  http://127.0.0.1:8000/api/plc/emergency-stop `
  -ContentType application/json -Body '{"active":false}'
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/reset
Invoke-RestMethod http://127.0.0.1:8000/api/plc/conveyor
```

The motor remains stopped after release/reset. Start it only after all interlocks clear.

## Troubleshoot safely

1. Confirm the impact and affected IDs.
2. Check `/health` and `/api/fleet/summary`.
3. Separate backend, robot, MQTT and PLC evidence.
4. Check AMR-07 status/location/task/log/alert.
5. Check MQTT status and timestamps separately.
6. Check localization, LiDAR and battery evidence separately.
7. Check PLC mode, health, motor, tote, E-stop, reset and faults.
8. Review transfer history.
9. Do not force readiness or bypass interlocks.
10. Record the investigation outcome and verify recovery from fresh state.

## Interview explanation

Use this structure:

1. **Project:** React/FastAPI fleet monitoring and support simulation.
2. **Data:** SQLite stores robot, alert, log, PLC and transfer state.
3. **Communication:** REST is the dashboard API; optional MQTT handles messaging.
4. **AMR-07:** localization, communication and battery are three separate issues.
5. **AGVs:** both share a transfer-station PLC_READY handoff.
6. **Safety:** faults and E-stop stop or prevent conveyor operation; reset does not restart.
7. **Verification:** the current backend suite covers fleet, MQTT, PLC, authentication, CSRF, expiry and recovery behavior.
8. **Boundary:** no physical hardware or customer network was tested.

## Useful API endpoints

| Purpose | Endpoint |
|---|---|
| Health | `GET /health` |
| Swagger | `GET /docs` |
| Robots | `GET /api/robots` |
| Fleet summary | `GET /api/fleet/summary` |
| MQTT status | `GET /api/mqtt/status` |
| PLC status | `GET /api/plc/status` |
| Conveyor status | `GET /api/plc/conveyor` |
| Fault history | `GET /api/plc/faults` |
| Transfers | `GET /api/plc/transfers` |
| Logs | `GET /api/logs` |
| Incidents | `GET /api/troubleshooting/incidents` |

