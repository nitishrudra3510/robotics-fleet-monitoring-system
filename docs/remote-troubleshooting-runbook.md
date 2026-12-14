# Remote Troubleshooting Runbook

## Scope and evidence rule

This runbook covers the software-simulated Monday 10:40 AM incident:

- The reported operational impact is robots stopped at the transfer station.
- AMR-07 is reported stuck in an aisle.
- AGVs deliver totes to a software-simulated Omron PLC conveyor.
- Fleet Manager and REST APIs are available.
- MQTT and the backend have separate connection states.

**Observed evidence** means a timestamped API response, dashboard value, database record, log entry, alert, or MQTT status. **A hypothesis** is an explanation that has not yet been confirmed. Do not present a hypothesis as a diagnosis.

## Incident sequence

| Step | Inspect | Why it matters | Healthy result | Example fault result | Next action | Evidence to collect |
|---|---|---|---|---|---|---|
| 1. Confirm impact | Customer timestamp, affected location, number of robots, blocked tote movement | Prevents an assumption about the site-wide effect | Specific robots and transfer stop are confirmed | "All AGVs stopped" but only one station is affected | Narrow scope and set initial status | Timestamp, location, affected IDs, customer description |
| 2. Check fleet | `GET /api/fleet/summary`, `GET /api/robots` | Separates one robot issue from fleet-wide failure | 14 expected robots; status counts are internally consistent | AMR-07 `error`; multiple AGVs offline | Capture affected IDs before changes | Summary JSON, full robot response, refresh timestamp |
| 3. Identify locations | Robot `status`, `current_location`, `current_task`, `updated_at` | Establishes last known state and likely transfer impact | Fresh timestamps and meaningful locations | AMR-07 aisle location; AGV at Transfer Station | Compare task/location history with logs | Per-robot API payload and fleet refresh |
| 4. Investigate AMR-07 | `/api/logs/robots/AMR-07`, `/api/logs?robot_id=AMR-07`, alerts, robot detail | Separates navigation, communication, battery, and task evidence | Navigation logs are not faulted or obstruction is confirmed and traceable | `NAVIGATION_OBSTRUCTION_DETECTED` plus `ERROR` status | Follow the obstruction workflow only; do not force recovery | Incident, logs, alert, task, location, timestamps |
| 5. Check backend | `GET /health`, `GET /api/fleet/summary`, `/docs` | Determines whether REST data is available | `/health` returns `{"status":"healthy"}`; fleet APIs answer | HTTP failure or stale browser data | Check process/network logs; isolate frontend from backend | HTTP status, response body, timestamps |
| 6. Check MQTT separately | `GET /api/mqtt/status` | MQTT disconnection does not prove REST or robot database failure | Broker disabled: `connected:false` and REST remains healthy | Broker enabled but `connected:false` | Check broker process/listeners and credentials | Connection state, host, port, subscriptions, received/published counts |
| 7. Check MQTT freshness | Subscribed topics, `last_message_received`, telemetry timestamps, `/api/robots/{id}` | Confirms whether telemetry is stale or a broker issue | Timestamps are recent and robot record matches accepted message | Old telemetry or no broker subscription | Avoid publishing fake telemetry as proof of real connectivity | Topic, timestamp, status, payload field update |
| 7A. Interpret weak Wi-Fi or keepalive | RSSI evidence, MQTT keepalive timeout, broker logs, message timestamps | Separates radio/keepalive symptoms from REST or robot-state failure | REST is healthy and MQTT status/subscriptions are fresh | Weak RSSI or keepalive timeout correlates with stale messages | Check broker, route, DNS, firewall, RSSI, and keepalive separately | RSSI, broker counters, timestamps, subscription state |
| 8. Inspect PLC/conveyor | `/api/plc/status`, `/api/plc/conveyor`, `/api/plc/faults?active_only=true` | Finds transfer interlocks and safety state | AUTO, healthy, sensor clear, E-stop released, reset not required | SENSOR_FAULT or motor fault; MANUAL; reset latch | Apply only supported fault clearing/reset actions | PLC state, conveyor interlocks, fault history |
| 8A. Confirm PLC_READY and tote state | `plc_ready`, `sensor_tote_present`, conveyor `can_start`/`interlock_reasons`, transfer history | Finds why AGVs wait for the PLC_READY handoff or why conveyor start is blocked | PLC_READY true only when the conveyor is running, tote is absent, and E-stop is clear; start additionally requires every interlock to clear | PLC_READY false when any of those three handshake inputs is false; `can_start=false` may have other causes | Clear only the confirmed condition; never bypass readiness | Fresh PLC/conveyor response and transfer event |
| 9. Review transfers | `/api/plc/transfers?limit=100`, especially AGV-01/AGV-02 | Establishes completed versus rejected transfer events | Recent completed transfers or consistent station readiness | Rejected due stopped conveyor or interlock | Correct the actual safety condition before retesting | Transfer status, reason, AGV, tote, station, timestamps |
| 10. Classify fault | Compare observed robot, MQTT, PLC, log, and transfer evidence | Prevents confirmed and possible causes being conflated | Single confirmed fault with traceable event | AMR obstruction and sensor fault are separate observed facts | Record each confirmed issue; investigate possibilities separately | Evidence packet and investigation notes |
| 11. Recover safely | Clear only the confirmed fault; then reset where required; explicitly start conveyor | Preserves safety interlocks and avoids automatic restart | Backend returns success; reset does not start motor | 409 conflict proves active interlock | Wait for fresh telemetry and keep the conveyor stopped until explicit start | Request, HTTP response, PLC state, logs |
| 12. Verify recovery | Fresh `/health`, robot, PLC/conveyor, logs, incidents, and alert responses | Prevents UI state or stale poll data from being treated as recovery | The affected state is absent or resolved; conveyor remains stopped | Fault cleared but reset latch remains | Complete remaining approved step or keep incident unresolved | Fresh timestamped responses |
| 13. Document and communicate | Incident record, outcome, evidence, affected scope, next action | Gives the customer and engineering teams an auditable handoff | Customer message states known facts and current status | Unsupported ETA or unsupported diagnosis | Use the communication templates below | Timeline, evidence IDs, actions, acknowledgements |

## Confirmed fault versus possible causes

Confirmed only when API or persisted evidence proves it. Examples:

- `SENSOR_FAULT` is confirmed by an active `PLCFault` and `conveyor_sensor_state`/fault health response.
- AMR-07 obstruction is confirmed by the incident, error status, obstruction task, or navigation log.
- MQTT disconnection is confirmed by `/api/mqtt/status` `connected:false`.
- REST failure is confirmed only when backend HTTP requests fail; a connected MQTT client does not prove REST health and vice versa.

Possible causes require investigation. Examples:

- Network delay could explain stale telemetry, but only packet/broker evidence may confirm it.
- A low battery could explain mobility, but the battery threshold and robot record must be checked.
- Stopped conveyor could be due to mode, E-stop, fault, reset latch, sensor, or station readiness; inspect `interlock_reasons`.

## Safe AMR-07 recovery

1. Review the latest AMR-07 status and location.
2. Inspect navigation logs and the active incident.
3. Record an investigation outcome; this never changes robot state.
4. Obtain authorization before changing the simulated robot record or operational area.
5. Clear the real observed obstruction condition and update the robot only through the supported API or an authorized operator action.
6. Remove the obstruction task and confirm status is `online`, `idle`, or `moving`.
7. Call the incident recovery endpoint only after fresh state shows recovery.
8. Do not automatically mark an investigation complete, and do not claim physical recovery.

## Conveyor recovery

1. Capture the active fault and `interlock_reasons`.
2. Clear the fault through `POST /api/plc/faults`.
3. If the reset latch remains, release E-stop if active and call `POST /api/plc/reset`.
4. Verify motor remains `STOPPED`.
5. Check the dashboard and API again.
6. Start the conveyor only with a separate explicit `POST /api/plc/conveyor/start`.
7. Record the result in the incident and logs.

## Evidence packet

Record UTC timestamps, request names, HTTP status, concise response excerpts, screenshot filenames, robot IDs, locations, and actions taken. Never include passwords or MQTT credentials.
