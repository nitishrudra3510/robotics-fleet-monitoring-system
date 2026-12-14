# PLC and Conveyor Troubleshooting

## Simulation boundary

The project implements an in-process software model of an Omron PLC and transfer conveyor. It does not connect to physical PLC hardware, field I/O, a real Omron controller, or real conveyor equipment. The state is persisted in SQLite and exposed through REST and MQTT status topics.

## Operating modes

| State | Meaning | Start behavior |
|---|---|---|
| `AUTO` | Normal external-control mode | Start is possible only when every interlock is clear |
| `MANUAL` | Manual operating mode | Conveyor motor is stopped; `AUTO` is required to start |
| `STOPPED` | PLC operating-state stop | Conveyor motor is stopped |

Changing mode to `MANUAL` or `STOPPED` stops the motor. Changing back to `AUTO` does not restart it.

## PLC health and connection

`GET /api/plc/status` provides `connected`, `mode`, `health`, motor/sensor state, E-stop state, reset latch, station readiness, and current fault.

The expected healthy baseline is:

- `connected: true`
- `health: ONLINE`
- `mode: AUTO`
- `conveyor_motor_state: STOPPED` or `RUNNING` only after explicit successful start
- `conveyor_sensor_state: CLEAR`
- `emergency_stop_active: false`
- `transfer_station_ready: true`
- `manual_reset_required: false`

An active offline/critical fault stops or prevents conveyor operation as the corresponding model requires.

## Emergency stop

Activate with:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/emergency-stop
```

Activation stops the motor, sets `manual_reset_required`, and records E-stop fault/alert state. Release with:

```powershell
$body = @{ active = $false } | ConvertTo-Json
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/emergency-stop -ContentType application/json -Body $body
```

Release requires reset acknowledgment. Reset does not restart the conveyor:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/reset
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/conveyor/start
```

## Fault activation and clearing

Supported deterministic fault codes:

- `PLC_OFFLINE`
- `PLC_FAULT`
- `CONVEYOR_MOTOR_FAULT`
- `SENSOR_FAULT`
- `TRANSFER_STATION_UNAVAILABLE`

Activate or clear:

```powershell
$body = @{ fault_code = "SENSOR_FAULT"; active = $true } | ConvertTo-Json
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/faults -ContentType application/json -Body $body

$body = @{ fault_code = "SENSOR_FAULT"; active = $false } | ConvertTo-Json
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/faults -ContentType application/json -Body $body
```

The fault history endpoint remains available:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/api/plc/faults?active_only=true"
```

Fault clearing is not always complete recovery. Clearing a critical fault leaves/reset requires the reset latch until acknowledged. Fault history remains while active open-alert state is resolved.

## Conveyor start and stop

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/conveyor/start
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/conveyor/stop
Invoke-RestMethod http://127.0.0.1:8000/api/plc/conveyor
```

Start requires:

- PLC connected
- mode `AUTO`
- health `ONLINE`
- E-stop released
- reset latch clear
- sensor healthy
- no tote detected by the simulated sensor
- transfer station ready
- no active critical fault

The conveyor endpoint returns `can_start` and `interlock_reasons`. A backend 409 means one or more interlocks rejected start. Never claim success before the API response and fresh state agree.

## AGV transfer workflow

Request a transfer:

```powershell
$body = @{
  agv_code = "AGV-01"
  tote_code = "TOTE-0001"
} | ConvertTo-Json
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/plc/transfers -ContentType application/json -Body $body
```

An accepted transfer requires the AGV to be at `Transfer Station`, not offline/error, and all PLC, conveyor, sensor, reset, station, and motor conditions to be clear. A rejection is HTTP 409 and is also persisted as transfer history.

The simulator uses the same `simulate_agv_arrival` logic. If the transfer is rejected, the fleet simulator leaves the AGV at its previous location and places it in error according to the existing implementation.

## State distinction

- **Fault cleared:** the active fault record was cleared and the corresponding open alert may be resolved.
- **PLC reset acknowledged:** the reset latch was cleared by `/api/plc/reset`.
- **Conveyor ready:** `can_start=true` and no interlock reasons remain.
- **Conveyor running:** conveyor `motor_state` is `RUNNING`, confirmed by a fresh response.

## PLC_READY and tote-present conditions

The assessment's `PLC_READY` handshake is exactly:

```text
PLC_READY := Conv2_Running AND NOT Conv2_TotePresent AND NOT EStop_Active
```

In the API, `plc_ready` is derived only from those three modeled inputs. A stopped conveyor therefore reports `plc_ready=false` even when it is safe to start. Conveyor start permission is a separate `can_start` result guarded by the complete safety interlock list above. Never use `plc_ready` as a substitute for those start interlocks.

For the supplied monitor values (`Conv2_Running=TRUE`, `Conv2_TotePresent=TRUE`, `EStop_Active=FALSE`), the expression evaluates to `FALSE`. A tote present at Conveyor 2 is itself an operational block and prevents `PLC_READY` even though Conveyor 2 is running. If Conveyor 3 is stopped, the tote may not have an available downstream movement path: the tote can remain at Conveyor 2 and keep the presence sensor true. This is a handoff relationship, not proof that the stopped Conveyor 3 caused the tote to arrive; verify both monitor values and the transfer history before naming the cause.

The assessment calls the location `TRANSFER_2`; the simulator displays it as `Transfer Station` and records station code `TRANSFER-01`. These are labels for the same modeled handoff, not evidence of physical station connectivity.

PLC_READY timeout in an assessed AGV scenario is a diagnostic hypothesis until current controller/PLC state, transfer timeout, and transfer history confirm the missing ready condition.

Reset never starts the conveyor. No recovery process automatically changes a stopped conveyor to running.

## MQTT PLC topics

- `warehouse/plc/status`
- `warehouse/conveyor/status`
- `warehouse/plc/events`
- `warehouse/conveyor/transfers`

The MQTT publication layer is separate from REST state. MQTT disconnection does not cancel PLC safety checks or clear the persistent PLC model.

## NO/NC contacts and E-stop explanation

This project models state, not physical I/O wiring:

- A normally-open (NO) contact closes when the physical signal is active and is open in the normal state.
- A normally-closed (NC) E-stop chain opens when an emergency stop is triggered, removing the safe-operate path.
- E-stop systems are safety-rated circuits; a software flag or dashboard button is not a substitute for physical safety validation.
- This project simulates the E-stop latch and requires manual reset after release. It never claims to implement a certified safety PLC or real hard-wired E-stop.
