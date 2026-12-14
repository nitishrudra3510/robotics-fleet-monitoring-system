# Robotics Support Specialist Assessment

**Candidate:** Nitish Kumar

**Purpose:** This document answers the supplied beginner-level Robotics Support Specialist scenario using only verified project behavior and clearly identified software-simulation evidence. It does not claim real robot, PLC, customer-network, or field testing.

## Assignment information

- Recipient: `hr@aurm.in`
- `[AI]` disclosure is required. A truthful disclosure is included at the end.
- This package is an assessment draft, not evidence of a Google Doc share or submission.

---

# Part 1: Fundamentals

## 1. Linux log commands

```bash
tail -n 50 /var/log/robot.log
tail -f /var/log/robot.log
```

`tail -n 50` provides a timestamped snapshot of the latest 50 lines. `tail -f` follows newly appended lines. Both require authorized access and do not prove the meaning or authenticity of individual fields.

## 2. IP and disk commands

```bash
ip addr
df -h
df -i
```

`ip addr` shows interface addresses and link state. `df -h` shows filesystem capacity. `df -i` checks inode exhaustion, which can cause service or log failures.

## 3. CIDR /24

An IPv4 `/24` has 24 network bits and 8 host bits. It has 256 addresses: 254 usable host addresses after the network and broadcast addresses.

## 4. Ping versus SSH

`ping 192.168.50.104` tests ICMP reachability only. SSH tests an authenticated TCP connection to port 22 and requires a listener and accepted account/key or credential. Ping success does not prove port 22 is reachable. Ping failure does not prove SSH is unavailable if ICMP is blocked.

## 5. MQTT keepalive and QoS

- **Keepalive:** the maximum broker-client inactivity period before MQTT probes or considers the connection lost.
- **QoS 0:** at-most-once; no delivery acknowledgement.
- **QoS 1:** at-least-once; acknowledgement is used and duplicate deliveries are possible.

The project Paho client is configured with a 60-second keepalive and QoS 1.

## 6. NO/NC and fail-safe E-stop

- **NO:** normally open; it closes when the active condition occurs.
- **NC:** normally closed; it opens when the protective condition occurs.
- A fail-safe E-stop should use a safety-rated normally closed chain so loss of continuity or power removes the safe-operate path.
- The project models E-stop, reset, and motor states. It does not implement a certified safety PLC or physical safety circuit.

---

# Part 2: AMR-07 and AGV incident analysis

## AMR-07 separate issues

The incident contains three separate observations:

1. **MQTT communication interruptions:** missed keepalives and reconnection activity are transport evidence. RSSI `-79 dBm` is weak and concerning, but it does not prove packet loss or a robot hardware fault.
2. **Localization failure:** the recorded localization score is `0.41`, below the `0.55` threshold. The system reports `38%` of LiDAR beams outside the map. The robot is paused and must remain safely restricted until position and route are confirmed.
3. **Low battery:** the battery reading is `18%`, below the example warning threshold of `20%`. Charging and route implications are separate from localization and transport.

MQTT, localization, and battery evidence must be correlated by UTC timestamp. One does not explain the other without a timestamped relationship.

## Timeline

No original PDF timestamps or source log values are available in the local workspace. The table below preserves the known values and leaves only source-derived times for transcription.

| Time | Evidence | Interpretation |
|---|---|---|
| `[source time]` | Missed MQTT keepalive/reconnection evidence, RSSI `-79 dBm` | Transport concern; verify broker timestamps and REST freshness |
| `[source time]` | Localization score `0.41` below `0.55`; `38%` LiDAR beams outside map | Localization estimate is uncertain; no physical root cause is inferred |
| `[source time]` | Battery `18%` | Low-battery caution; charging and route decision are separate |

The project should also correlate the latest AMR-07 status, location, task, alert, and log timestamp.

## Possible LiDAR/map mismatch causes

1. **Moved pallets:** pallets changed from their last mapped position, occluding or reflecting LiDAR beams and altering the observed scan.
2. **Changed environment or temporary equipment:** a moved rack, reflector, fixture, or other temporary obstacle can create a second scan pattern that no longer matches the stored map.

Both are hypotheses until localization evidence and environmental observations confirm them.

## Which issue first

Handle the localization uncertainty/paused aisle state first if the robot's position and route safety are uncertain. Keep people out of the aisle and stop or restrict movement. Then separate the low-battery charging decision and MQTT transport investigation. An active E-stop or uncertain transfer safety takes immediate safety priority under site procedures.

## Both AGVs wait for PLC_READY

Both AGVs are waiting because they share the transfer-station PLC/conveyor handoff. One independent robot issue should not be assumed; the shared signal and equipment state must be checked:

1. PLC connection and health
2. Conveyor 2 running state
3. Conveyor 2 tote sensor
4. E-stop
5. Conveyor 3 state and transfer history

Both are waiting for the same readiness handshake, not for a separate AGV-specific software fault.

---

# Part 3: PLC and conveyor logic

## Exact expression

```text
PLC_READY := Conv2_Running AND NOT Conv2_TotePresent AND NOT EStop_Active
```

## Supplied monitor values

| Input | Value |
|---|---|
| `Conv2_Running` | TRUE |
| `Conv2_TotePresent` | TRUE |
| `EStop_Active` | FALSE |

Calculation:

```text
TRUE AND NOT TRUE AND NOT FALSE
TRUE AND FALSE AND TRUE
FALSE
```

Therefore **PLC_READY = FALSE**.

## Conv2/Conv3/tote relationship

A tote can be present on running Conveyor 2 while Conveyor 3 is stopped. If Conveyor 3 is not moving, it may not provide a downstream path for the tote to clear Conveyor 2, so the tote sensor may remain true. However, stopped Conveyor 3 alone does not prove why the tote arrived or which state stopped first. Check timestamps and the PLC, conveyor, tote, fault, and transfer records before assigning a root cause.

## Safe ordered technician checks

1. Keep the aisle and transfer area restricted. Follow site authorization, lockout/tagout, and physical-safety procedures before any inspection.
2. Verify the tote position and tote-present sensor indication against the PLC input. Do not force or bypass the input.
3. Verify Conveyor 3 state, interlocks, downstream clearances, and PLC/fault/transfer timestamps. Clear or reset only the confirmed condition, then require explicit conveyor start.

Reset never implies automatic restart. The motor must remain stopped until an authorized explicit start succeeds under all interlocks.

## Simulation boundary

This project uses an in-process software model of an Omron PLC and conveyor. It has no physical PLC, field I/O, real Omron controller, conveyor, or certified safety-rated circuit.

---

# Part 4: AMR-04 remote access

## Diagnostic sequence

```bash
ping 192.168.50.104
nc -zv 192.168.50.104 22
traceroute 192.168.50.104
ssh support-user@192.168.50.104
```

- Ping proves basic ICMP reachability only.
- `nc -zv` proves whether TCP 22 is reachable. A timeout or refusal can indicate filtering, no SSH listener, or routing.
- `traceroute` shows observed hops and may stop or show `*` where ICMP or TCP response is suppressed.
- SSH authentication can be tested only after route/listener checks.

If the firewall is responsible, ping may still succeed while TCP 22 times out or is rejected, and traceroute may stop or show filtered/suppressed hops. This suggests filtering but does not identify the exact rule until firewall policy is checked.

## Short IT access request

> Please verify the approved network path from Fleet Manager `192.168.50.10` to AMR-04 `192.168.50.104` and whether TCP port `22` is allowed for the authorized support window. If policy permits, confirm the specific firewall rule or approved access method. Do not disable security controls broadly or provide credentials through chat.

---

# Part 5: Customer communication and escalation

## 11:15 shift-lead update

```text
11:15 shift update — AMR-07 has a localization failure and is paused; the log
also records separate MQTT keepalive interruptions at RSSI -79 dBm and low
battery 18%. Both AGVs are waiting at TRANSFER_2: Conv2 is running, the tote
sensor is present, and E-stop is clear, so PLC_READY is FALSE. Keep the aisle
and transfer point restricted. Do not reset or restart equipment. Check AMR-07's
localization/LiDAR-map evidence and have an authorized technician verify the
tote sensor and why Conveyor 3 is stopped. Next update: 11:45 UTC, subject to
shift-lead confirmation.
```

This text contains findings, immediate safe action, and a next-update commitment. Do not use `11:45 UTC` unless a lead confirmed it.

## AGV issue log fields

| Field | Entry |
|---|---|
| Issue/ticket and severity | `[assign according to confirmed impact]` |
| UTC start time | `[source-log time]` |
| Reported by/update time | `[source field]` |
| Observed symptom | Both AGVs wait for the shared transfer readiness handoff |
| Affected IDs/location | AGV-01, AGV-02; transfer station |
| Robot status/task | `[fresh status and task]` |
| MQTT evidence | `[broker status, timestamps, RSSI/keepalive]` |
| PLC evidence | `Conv2_Running=TRUE`, `Conv2_TotePresent=TRUE`, `EStop_Active=FALSE` |
| Conveyor/transfer evidence | `[Conv3 state, tote sensor, fault/transfer history]` |
| Likely cause | Tote-present/Conveyor 2 blockage and downstream Conveyor 3 state are hypotheses until timestamped evidence confirms them |
| Actions performed | `[only actual commands/API/UI/technician actions]` |
| Safety restriction | Keep the transfer area and aisle restricted; no bypass or forced readiness |
| Escalation owner/channel | Support lead first, then controls/robotics/network according to confirmed evidence |
| Next update | `[owner and authorized UTC time]` |
| Recovery evidence | Fresh PLC/conveyor, transfer, and alert state |
| Closure | `[after verified recovery]` |

## Evidence checklist

- UTC robot, PLC, MQTT, log, and transfer timestamps
- AMR-07 status/location/task/battery
- Localization score and LiDAR/map evidence
- Robot incident and alert IDs
- `/health`, `/api/fleet/summary`, `/api/mqtt/status`
- `/api/plc/status`, `/api/plc/conveyor`, active faults
- `/api/plc/transfers`
- HTTP responses and actions actually performed
- Safety restrictions and approvals

## Tuesday escalation message

> Support lead, Tuesday [time UTC]: AMR-07 has recurring localization uncertainty (score 0.41 below 0.55, with 38% LiDAR beams outside the map), separate MQTT keepalive interruptions at RSSI -79 dBm, and low battery 18%. Evidence includes UTC logs, task/location, LiDAR/map evidence, charging history, MQTT status and timestamps. Both AGVs wait at TRANSFER_2 with PLC_READY false: Conveyor 2 running, tote present and E-stop clear. Keep the aisle and transfer restricted. Route first to robotics/localization, then network/MQTT and controls/PLC as evidence requires. Request an authorized onsite visit if remote evidence cannot establish a safe cause or recovery.

Request onsite support when physical obstruction, field I/O, an E-stop chain, sensor/drive state, or safe access cannot be established remotely and customer authorization is available.

---

# Part 6: Architecture and walkthrough

## Architecture

```text
AGV-01 / AGV-02
      |
      v
Transfer station
      |
      v
Conveyor 2 <- Tote sensor <- E-stop
      |
      v
PLC_READY handshake ----> Software PLC model
      |
      v
Conveyor 3

Fleet Manager React UI
      |
      v
FastAPI
      |
      +--> SQLite
      +--> Fleet simulator
      +--> PLC/conveyor simulator
      +--> Paho MQTT (optional)
                 |
                 v
          Mosquitto broker (optional)
```

The UI calls FastAPI. FastAPI reads/writes SQLite, simulator, PLC, and optional MQTT state. MQTT is not physical equipment. The screenshot, recording, and diagram must all identify the system as simulated.

## Walkthrough order

1. Show 12 AMRs and 2 AGVs.
2. Show backend and MQTT status as separate services.
3. Activate AMR-07 localization; show the score, 38% LiDAR mismatch, linked alert and log.
4. Activate communication loss with RSSI `-79 dBm` and keepalive 60 seconds.
5. Activate low battery at 18%.
6. Show Conveyor 2, tote sensor, Conveyor 3, E-stop, PLC_READY and transfer waiting.
7. Activate a conveyor fault; attempt start and show HTTP 409.
8. Clear fault, reset, show motor remains stopped, then start only by explicit action.

## Project failure-and-resolution example

Verified project example:

- I built a software model where PLC fault or E-stop could stop the conveyor.
- The initial implementation exposed a readiness signal that was partly conflated with start interlocks.
- The evidence defect was that a stopped conveyor could no longer be distinguished from the exact PLC_READY handshake.
- I separated the exact assignment expression from the full `can_start` interlock list.
- I added focused tests for running, tote-present, and E-stop combinations plus fault/reset recovery.
- The corrected behavior keeps the conveyor stopped after reset and requires explicit start.

This is a software-only project example. Do not present it as real PLC, robot, or warehouse experience.

---

# `[AI]` disclosure

AI assistance was used to organize the supplied assignment details, compare them with implementation evidence, create draft text and diagrams, and identify gaps. I must personally review every answer, verify it against the original PDF, preserve the PDF's exact order and word limits, replace placeholders with source-log values, and rewrite the technical and real-experience answers in my own words. I must not submit AI-generated text without review.

The original complete assignment PDF was not found. A local HTML page titled `Robotics Support Specialist` is available and describes the scenario, but it is not a complete assignment question document. Exact PDF-only phrasing, page count and any undiscovered extra instructions cannot yet be independently verified.

## Personal actions

1. Complete the genuine real-experience answer.
2. Create the hand-drawn sketch and photograph.
3. Record the five-minute walkthrough.
4. Verify the original PDF against this draft.
5. Share or submit through the required Google Doc workflow to `hr@aurm.in` only after personal verification.
