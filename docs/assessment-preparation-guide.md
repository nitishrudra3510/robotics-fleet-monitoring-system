# Assessment Preparation Guide

This guide prepares the candidate for the supplied Robotics Support Specialist assessment. It does not create candidate experience, a hand-drawn photograph, a recording, or assessment answers.

The candidate must write original answers and disclose AI assistance using `[AI]`, describing what was asked and what was kept, changed, or rejected.

## Fundamentals reference

| Task | Command or concept |
|---|---|
| Last 50 log lines | `tail -n 50 /var/log/robot.log` |
| Follow a log live | `tail -f /var/log/robot.log` |
| Show IP addresses/interfaces | `ip addr` |
| Check free disk space | `df -h` |
| `/24` subnet | 24 network bits leave 8 host bits: 254 usable IPv4 host addresses |
| SSH failure | Check the SSH service/listener, TCP port 22, firewall policy, route, account, key, and access permissions |
| Ping versus SSH | Ping tests ICMP reachability; SSH uses TCP port 22 and additionally requires a listener and authorized authentication |
| MQTT keepalive | Maximum communication interval before the broker considers the client disconnected or probes the connection |
| QoS 0 | At-most-once delivery; no delivery acknowledgement |
| QoS 1 | At-least-once delivery with acknowledgement; duplicates are possible |
| NO contact | Normally open: open in the normal state and closed when active |
| NC contact | Normally closed: closed in the normal state and open when active |
| NC E-stop | A broken safety circuit or loss of power can enter the safe state |

These commands inspect a host or network. They do not prove that this project accessed a physical robot, PLC, customer network, or real SSH session.

## AMR-07 log investigation

1. Confirm fleet summary and AMR-07's current status/location/task.
2. Filter logs with `GET /api/logs/robots/AMR-07` or `robot_id=AMR-07`.
3. Separate navigation, localization, communication, battery, task, and MQTT events.
4. Match the incident start timestamp with the latest robot update and alert.
5. Distinguish a localization estimate/lost-position condition from a physical aisle obstruction.
6. Record observed evidence, then label route or clearance recommendations as hypotheses.
7. Confirm recovery only after AMR-07 reports an allowed status and the obstruction/localization task is removed.

Do not claim the robot is moving or online merely because an investigation outcome is recorded.

## AMR-07 localization versus obstruction

The project provides separate simulated scenarios:

- `/api/troubleshooting/scenarios/amr07-obstruction/activate`
- `/api/troubleshooting/scenarios/amr07-localization/activate`

An obstruction scenario creates a navigation obstruction task. A localization scenario creates a position-uncertainty task. Both require observed safe state before incident recovery.

## AMR-07 timeline structure

Keep three observations in separate evidence timelines:

1. **MQTT communication interruptions and reconnection**
   - Record broker status, MQTT keepalive, RSSI, message timestamps, reconnection evidence, and REST availability.
   - MQTT state does not prove robot position or battery state; they are separate observations.

2. **Localization failure and paused state**
   - Record robot ID, timestamp, last known location, task ID, localization score if available, status, LiDAR/map evidence, and environment changes.
   - Distinguish a localization estimate failure from a confirmed aisle obstruction.

3. **Battery reaching a low level**
   - Record the battery reading and timestamp.
   - Check charging or route implications separately from localization and communication.

The original assignment log sheet is not present in this repository. Transcribe the actual timestamps and battery percentage from the supplied source before presenting the timeline; do not infer or invent them.

| Event | Timestamp from supplied log | Evidence to record |
|---|---|---|
| MQTT keepalive interruption/reconnection | `[transcribe source timestamp(s)]` | RSSI `-79 dBm`, keepalive, broker/message timestamps, REST availability |
| Localization failure and pause | `[transcribe source timestamp]` | Last location, task/status, localization score `0.41` against `0.55`, `38%` LiDAR beams outside map |
| Low battery | `[transcribe source timestamp]` | Battery `18%`, charging state/history |

### Interpretation prompts

- `RSSI -79 dBm` is weak enough to be concerning, but RSSI alone does not prove MQTT packet loss.
- Newly moved pallets can occlude or alter LiDAR returns compared with the stored map.
- A second realistic cause is a changed environment, such as a moved rack/reflector or temporary equipment, producing scan-to-map mismatch.
- If both AGVs wait for `PLC_READY`, investigate the shared PLC/conveyor handoff before assuming two independent robot failures.
- Handle the localization/paused-in-aisle risk first because the robot's position and safe clearance are uncertain. Keep people out of the aisle and transfer zone; separately assess whether low battery needs an approved charging/recovery response. MQTT interruption is an important communication symptom, but weak RSSI alone does not prove a physical robot fault. An active E-stop or PLC safety uncertainty takes immediate priority under site procedure.

## AGV PLC_READY timeout reasoning

Reason in this order:

1. Check PLC connection and health.
2. Check mode: it must be `AUTO`.
3. Check E-stop and manual reset latch.
4. Check sensor health and tote-present state.
5. Check transfer station readiness.
6. Check active critical faults.
7. Check conveyor motor state.
8. Review transfer history to distinguish completed from rejected requests.

`plc_ready=false` means at least one input in the assignment handshake is false: the modeled conveyor is stopped, a tote is present, or E-stop is active. Other safety/start blockers are reported separately by conveyor `can_start` and `interlock_reasons`. This does not prove PLC hardware failure. Match the timeout with timestamps and fresh `PLC_READY`, conveyor, and transfer responses.

## PLC_READY Boolean example

The assessment formula is:

```text
PLC_READY := Conv2_Running AND NOT Conv2_TotePresent AND NOT EStop_Active
```

With the supplied values:

- `Conv2_Running = TRUE`
- `Conv2_TotePresent = TRUE`
- `EStop_Active = FALSE`

Work through it as:

```text
TRUE
AND NOT TRUE = FALSE
AND NOT FALSE = TRUE
TRUE AND FALSE AND TRUE = FALSE
```

Therefore `PLC_READY = FALSE`.

For the handoff, the tote-present input is the local Conveyor 2 blockage. Conveyor 3's stopped state is downstream evidence that may prevent the tote from clearing, but it does not by itself prove which motor, sensor, or PLC condition stopped first. Establish the event order from PLC, conveyor, fault, and transfer timestamps.

Investigate the tote-present signal in this safe order:

1. Confirm the area is safe; follow site lockout/tagout and authorization requirements before any physical inspection.
2. Have an authorized technician verify the tote position and sensor indication, then compare the indication with the PLC input. Do not bypass or force the input.
3. Check why downstream Conveyor 3 is stopped and whether it is preventing the tote from clearing; verify the handoff and sensor state before any approved reset. Reset does not restart the conveyor; starting it later is a separate explicit action.

Do not bypass the interlock, force `PLC_READY` true, reach into moving equipment, or restart after a reset without a separate explicit action.

## NO/NC contacts and E-stop

Explain NO and NC concepts as electrical-state examples, not as a claim about this project's wiring:

- NO: opens with no active condition and closes when activated.
- NC: closes with no active condition and opens on the protective action.
- E-stop NC chains remove safe-operate paths when opened.
- Reset after E-stop does not imply the machine may restart automatically.

This project simulates E-stop, reset latch, fault, and motor states. It does not implement a certified safety-rated circuit.

## SSH and firewall diagnosis

Use a staged path:

1. Confirm DNS resolution.
2. Confirm route and ping as reachability evidence.
3. Confirm port 22/listener with `ssh` or `Test-NetConnection`.
4. Verify firewall/VPN and customer IT policy.
5. Test authentication separately from reachability.
6. Capture journal/log evidence where authorized.

Use `nc -zv` for TCP listener checks on Linux. An SSH timeout is not enough to conclude that authentication, the account, or the host is faulty.

### Remote-access command interpretation

- `ping 192.168.50.104` checks basic IP reachability. It does not prove SSH or application availability.
- `nc -zv 192.168.50.104 22` checks whether TCP port 22 is reachable. A timeout can indicate filtering, no listener, or a route problem.
- `traceroute 192.168.50.104` shows observed hops. It may stop at filtering or ICMP suppression.
- Ping can succeed while SSH fails because ICMP and TCP port 22 are separate policies.
- Port 22 may fail if the host SSH service is stopped, the firewall blocks the source/destination, or an access rule is missing.
- If a firewall specifically blocks TCP 22, ping may still succeed; `nc` commonly times out or is rejected, while traceroute may stop at the filtering hop or show `*` for filtered/suppressed responses. These results suggest filtering but do not prove which firewall rule is responsible.

Short IT access request:

> Please verify the approved network path from Fleet Manager `192.168.50.10` to AMR-04 `192.168.50.104` and whether TCP port `22` is allowed for the authorized support window. If policy permits, please confirm the specific firewall rule or approved access method. We will not request credentials or ask that security controls be disabled.

## AMR-07 evidence packet

Collect:

- UTC incident and latest robot timestamps
- Robot status, location, task, battery
- Recent navigation/localization/MQTT logs
- Linked alert and incident ID
- MQTT status and broker timestamp
- Backend `/health`
- Actions taken and HTTP responses
- Fresh post-recovery status

No credentials or private keys belong in the packet.

## Fleet Manager to PLC message flow

Explain only the implemented software flow:

1. Fleet Manager React UI calls FastAPI.
2. FastAPI reads SQLite and calls the PLC/conveyor service.
3. The service checks AUTO mode, health, sensor/tote, E-stop, reset, critical faults, and station readiness.
4. It commits PLC/fault/transfer state to SQLite.
5. It publishes PLC/conveyor topics through Paho only if MQTT is connected.
6. The UI refreshes REST state and never represents MQTT as connected from REST health alone.

For a real transfer, the AGV must be at the Transfer Station and conveyor must be running/ready under the applicable safety logic. A rejected transfer remains in history and cannot be presented as delivered.

## Shift lead communication

Provide:

- affected IDs and timestamps,
- confirmed impact,
- evidence already collected,
- current safe restriction,
- next diagnostic or approved action,
- owner,
- next update commitment.

Label hypotheses clearly.

### 11:15 shift-lead update

```text
11:15 shift update — AMR-07 has a localization failure and is paused; the log
also records separate MQTT keepalive interruptions at RSSI -79 dBm and low
battery 18%. Both AGVs are waiting at TRANSFER_2: Conv2 is
running, the tote sensor is present, and E-stop is clear, so PLC_READY is FALSE.
Keep the aisle and transfer point restricted. Do not reset or restart equipment.
Check AMR-07's localization/LiDAR-map evidence and have an authorized technician
verify the tote sensor and why Conveyor 3 is stopped. Next update: 11:45 UTC,
after the checks (confirm shift-lead availability).
```

This example is under 120 words. The low-battery value is `18%` from the supplied scenario. Use `11:45 UTC` only if the shift lead confirms that update commitment.

## Customer IT communication

For SSH/firewall requests, ask for:

- authorized source/destination
- DNS and route evidence
- TCP listener and SSH port
- VPN/firewall/NAT policy
- authentication method
- remote-access window

Do not request passwords or private keys through chat or logs.

For the AMR-04 scenario, identify destination `192.168.50.104`, TCP port `22`, and the approved source `192.168.50.10`; ask IT to verify the narrow rule rather than disable a firewall.

## Issue log structure

Use these separate fields:

| Field | Required content |
|---|---|
| Observed symptom | What the user or logs reported, with UTC timestamps |
| Evidence | Fleet, robot, MQTT, battery, log, PLC, and transfer evidence |
| Evidence-supported likely cause | A clearly labeled working hypothesis |
| Actions actually performed | Commands, UI actions, API calls, approvals, and results |
| Recommended preventive action | A proposed action requiring normal engineering/site approval |
| Safety restriction | What must remain stopped or restricted |
| Next update | Owner and a supported specific time |

## Tuesday escalation packet

Before Tuesday escalation, collect:

- Robot ID
- UTC timestamp
- Robot location
- Task ID
- Localization score or confidence, if available
- LiDAR/map evidence
- Recent environment or pallet changes
- Battery percentage and charging history
- MQTT/RSSI evidence
- Software version
- Relevant robot, incident, and MQTT logs
- PLC status, fault history, transfer history, and `PLC_READY` evidence

Escalate through the support lead first, then the appropriate engineering team according to the support process. Keep the customer informed. Request an authorized site visit if remote evidence cannot establish a safe cause or recovery, or if physical inspection is required.

### Tuesday escalation message (under 100 words)

> Support lead, Tuesday [time UTC]: AMR-07 has recurring localization uncertainty (score 0.41 below 0.55, 38% LiDAR beams outside the map), separate MQTT keepalive interruptions (simulated RSSI -79 dBm), and low battery 18%. Evidence includes UTC logs, task/location, LiDAR/map evidence, software version, MQTT status and battery/charging history. Both AGVs wait at TRANSFER_2 with PLC_READY false (Conv2 running, tote present, E-stop clear); Conveyor 3 is stopped. Keep the aisle and transfer restricted. Route first to robotics/localization, then network/MQTT and controls as evidence requires. Request an authorized onsite visit if remote evidence cannot establish safe recovery.

This is a prepared example, not a record of a real customer escalation. Replace bracketed details and send through the approved support channel.

## Sketch reference

Create a physical hand-drawn sketch yourself. Suggested elements:

- React/Fleet Manager
- FastAPI
- SQLite
- MQTT broker
- Fleet simulator and AMR/AGVs
- Transfer station
- PLC_READY and conveyor sensor
- E-stop and reset latch
- Evidence and escalation arrows

Use this hand-drawn flow for the supplied assessment:

```text
AGV
 |
 v
Transfer station / Conveyor 2 -> PLC
                                  |
                                  v
                     PLC_READY status interface
                                  ^
                                  |
Fleet Manager <--- MQTT ---> AMRs/AGVs
```

Label the sketch with:

- `AGV` waiting at `TRANSFER_2`
- `PLC_READY`
- Conveyor 2
- Tote-present sensor
- E-stop input
- Conveyor 3 stopped
- MQTT link between the AGV/Fleet Manager
- Fleet Manager to PLC status interface

Mark the sketch as a software simulation. Do not present this guide or a generated diagram as your personal hand-drawn photograph.

## Recording checklist

The assessment's recording is candidate work. For the project's demo:

1. Introduce the software simulation boundary.
2. Show the 14-robot fleet.
3. Explain backend versus MQTT status.
4. Activate AMR-07 obstruction or localization.
5. Show incident, logs, and linked alert.
6. Inspect weak Wi-Fi/communication evidence separately.
7. Activate or inspect a PLC sensor fault.
8. Attempt conveyor start and show HTTP 409/interlocks.
9. Clear fault, reset, and confirm motor remains stopped.
10. Start separately only if safe.
11. Confirm AMR recovery from fresh state.
12. Explain a customer update and escalation evidence packet.
13. Keep no real hardware, real customer, or submitted-assessment claim.

Prepare to answer:

1. Why AMR-07 and the AGV problems were prioritized.
2. How `PLC_READY` was calculated.
3. Which answer the candidate is least sure about and what evidence or check would resolve it.

Immediate risk should be explained through the safety facts, not by guessing: if a localization or aisle stop is uncertain, keep the aisle restricted; if tote/Conveyor 2/Conveyor 3/ E-stop state is uncertain, keep transfer equipment restricted until the area and control conditions are verified.

## `[AI]` disclosure reminder

If AI assistance is used in an assessment answer, include `[AI]` and explicitly identify:

- what was asked,
- what was kept,
- what was changed,
- what was rejected.

The assessment-preparation guide, customer communication examples, and the project's generated architecture/support explanations are AI-assisted preparation material. Review each section, mark AI-assisted material with `[AI]` in the submitted work, and truthfully explain what you kept, changed, or rejected. This guide is not an original candidate answer or evidence of submitted work.

## Real experience answer — candidate to complete

Complete this section yourself with a genuine example from your college project, internship, or job. Do not invent a hardware incident or claim real PLC, robot, or field experience.

Structure the answer as:

1. What were you building?
2. What failed?
3. What did you initially suspect?
4. What evidence did you inspect?
5. What was the actual cause?
6. What did you change and learn?

For this project, an honest software-only example could describe building and troubleshooting the React dashboard, FastAPI API, isolated SQLite database, MQTT state, or PLC interlocks. State only work actually performed and distinguish the project simulator from physical hardware.
