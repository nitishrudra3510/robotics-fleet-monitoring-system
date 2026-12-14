# Customer Communication and Escalation

Use short, factual language. Separate observed impact from hypotheses, do not invent ETAs, and include UTC timestamps where available.

## Severity and escalation criteria

| Severity | Example | Initial owner | Escalate to |
|---|---|---|---|
| SEV-1 | Fleet-wide stop or safety-critical uncertainty | Robotics support/Fleet Manager | Controls/PLC, network, robotics/vendor support immediately; operations/safety owner |
| SEV-2 | Multiple robots or transfer station unavailable | Robotics support | Controls/PLC or network engineering based on evidence |
| SEV-3 | Single robot or one simulation/PLC fault | Robotics support | Robotics/vendor or controls if evidence reaches subsystem boundaries |
| SEV-4 | No service impact; investigation/request | Support | Normal team queue |

Escalate to controls/PLC engineering when PLC health/fault/reset/interlocks or conveyor behavior is confirmed. Escalate to network/MQTT engineering when broker TCP, subscriptions, payload freshness, or network loss is confirmed. Escalate to Fleet Manager/backend engineering when REST health, database state, API validation, or simulator behavior conflicts with fresh telemetry. Escalate to robotics/vendor support when mechanical obstruction, fleet hardware, field I/O, or a real robot boundary is the confirmed or strongly supported next step.

Start with the support lead through the approved internal ticket or escalation channel. The lead routes the evidence to robotics/localization, network/MQTT, controls/PLC, or backend engineering as appropriate. Do not send credentials, private keys, or unrestricted raw logs.

## 1. Initial customer response

**Observed impact:**  
[Specific robots, station, time, and service impact.]

**Current investigation status:**  
We are validating fleet status, location, logs, backend health, MQTT, and PLC/conveyor state.

**Evidence available:**  
[Timestamped API/dashboard observations. State whether no evidence is confirmed yet.]

**Next action:**  
[First non-destructive diagnostic or approved recovery action.]

**Customer-facing update:**  
"We received the impact report and are checking whether the issue affects the fleet, communication, or transfer equipment. We have not confirmed the cause."

## 2. Incident acknowledgement

**Observed impact:**  
[Confirmed scope.]

**Current investigation status:**  
Incident acknowledged at [UTC timestamp]; evidence collection underway.

**Evidence available:**  
[Customer description, dashboard snapshot, API response.]

**Next action:**  
[Owner, next evidence check.]

**Customer-facing update:**  
"We are acknowledging this incident and correlating the affected robot and transfer station data."

## 3. Investigation update

**Observed impact:**  
[Same scope; record changes if any.]

**Current investigation status:**  
[Confirmed facts and clearly labeled hypotheses.]

**Evidence available:**  
[Latest logs, alerts, MQTT/PLC responses.]

**Next action:**  
[Specific check or authorized action.]

**Customer-facing update:**  
"So far we confirmed [fact]. We are investigating [hypothesis] and have not yet changed [system state]."

## 4. Request for additional evidence

**Observed impact:**  
[Why additional evidence is needed.]

**Current investigation status:**  
[Current state.]

**Evidence available:**  
[Available evidence.]

**Next action:**  
"Please provide [time window, alarm, photo, network log, or operator action] and confirm authorization for [action]."

**Customer-facing update:**  
"We need one additional evidence item to separate [A] from [B]."

## 5. Escalation to controls/PLC engineer

**Observed impact:**  
[Transfer stop/conveyor or PLC symptoms.]

**Current investigation status:**  
[AUTO/MANUAL, health, E-stop, reset, sensor, motor, active faults.]

**Evidence available:**  
[Status and fault/transfer JSON, UTC timestamps.]

**Next action:**  
Controls review and approved reset/clear action.

**Customer-facing update:**  
"The event is with controls/PLC engineering for the confirmed PLC/conveyor evidence."

## 6. Escalation to network/MQTT engineer

**Observed impact:**  
[Communication or telemetry effect.]

**Current investigation status:**  
[Broker TCP/API/MQTT status, subscriptions, freshness.]

**Evidence available:**  
[Status response, broker logs, topics, counters.]

**Next action:**  
Network/broker engineering investigation.

**Customer-facing update:**  
"We are separating backend availability from MQTT delivery using the evidence collected."

## 7. Escalation to robotics/vendor support

**Observed impact:**  
[Robot, location, task, status.]

**Current investigation status:**  
[Logs and incidents.]

**Evidence available:**  
[Robot payload, navigation/alert/history data.]

**Next action:**  
Vendor/robotics support reviews hardware or field operation.

**Customer-facing update:**  
"Software observations are recorded and being handed to robotics/vendor support for the affected asset."

## 8. Recovery confirmation

**Observed impact:**  
[Before and after state.]

**Current investigation status:**  
Recovery verified by [fresh API/state evidence].

**Evidence available:**  
[HTTP responses, log entries, incident status, motor state.]

**Next action:**  
Monitor the affected robot/conveyor and confirm user acceptance.

**Customer-facing update:**  
"[Affected system] has reached [confirmed state]. The conveyor, if stopped, remains stopped until an explicit start action."

Do not confirm recovery for a robot, PLC, or conveyor unless a fresh response proves it.

## 9. Incident closure

**Observed impact:**  
[Final impact summary.]

**Current investigation status:**  
Resolved or monitoring.

**Evidence available:**  
[Confirmed root condition, actions, validation.]

**Next action:**  
[Final validation or follow-up owner.]

**Customer-facing update:**  
"The incident is closed/monitoring based on confirmed evidence. No estimated recovery time was used unless independently confirmed."

## Escalation evidence packet

- UTC start/end timestamps
- Customer impact statement
- Affected robot and equipment IDs
- For a recurring AMR-07 localization case: task/location, localization score if available, LiDAR/map evidence, pallet/environment changes, software version, battery/charging history, and prior recovery attempts
- `/health` and `/api/fleet/summary` responses
- Robot status/location/task/updated timestamp
- `/api/mqtt/status`
- Relevant MQTT topics and receipt/publish timestamps
- `/api/plc/status`, `/api/plc/conveyor`, active fault and fault history
- `/api/plc/transfers`
- `/api/logs/robots/{robot_id}`, incident, and alert data
- Actions attempted and HTTP responses
- Confirmed observations versus hypotheses
- Authorization and communication log
- No passwords, tokens, broker credentials, or private configuration

For an AMR-07 escalation, send the support-lead-first message in the [assessment preparation guide](assessment-preparation-guide.md#tuesday-escalation-message-under-100-words). It is a prepared example, not a record of a real customer escalation; replace source-log placeholders and use the approved channel.

## Shift-lead status update

Use at the start of the next shift or during a major state change:

- Impact and affected IDs from the latest evidence.
- Current confirmed state versus unresolved hypotheses.
- Safety or operational restrictions.
- Actions already completed and verification results.
- Current owner and next planned evidence collection.
- Exact next-update time only when the team has authorized and committed to it.

Example: "The AMR-07 aisle incident and conveyor sensor fault are recorded separately. Fleet Manager and REST remain healthy; MQTT is disconnected in this software session. The conveyor stays stopped until the active fault is cleared, reset is acknowledged, and an explicit start succeeds."

## Customer IT / firewall / SSH evidence request

Ask only for information required to test the specific route:

- Source and destination hostnames/IPs
- TCP port and expected listener
- SSH user and authentication method
- Firewall/NAT or VPN change history
- Date/time of observed failure
- Authorized remote-access window
- DNS resolution evidence

Do not ask the customer to disable security controls broadly. Do not collect passwords or private keys in the incident issue log.

AMR-04 request example:

> Please verify the approved route from Fleet Manager `192.168.50.10` to AMR-04 `192.168.50.104` on TCP port `22` for the authorized support window. If policy permits, confirm the specific firewall rule or approved access method. We will not request credentials or ask that security controls be disabled.

## Incident issue log template

| Field | Entry |
|---|---|
| Issue/ticket ID and severity |  |
| Start time (UTC) |  |
| Reported by and report time (UTC) |  |
| Reported impact |  |
| Affected AGV/robot/equipment IDs and location |  |
| Expected versus actual behavior |  |
| Confirmed observations and PLC inputs |  |
| Hypotheses (clearly labeled) |  |
| Evidence packet location and relevant timestamps |  |
| Safety restrictions |  |
| Actions/tests performed and results (API, SSH, network, or technician checks) |  |
| Escalation owner and approved channel |  |
| Customer communication and next-update commitment |  |
| Recovery evidence and verification time (UTC) |  |
| Closure status, resolution, and follow-up owner |  |

### Example: AGV transfer-station wait

| Field | Entry |
|---|---|
| Issue/ticket ID and severity | `AGV-TRANSFER-[source timestamp]`; assess severity from confirmed operational impact |
| Start time (UTC) | `[transcribe the assignment log timestamp]` |
| Reported by and report time (UTC) | `[record source/report time]` |
| Reported impact | Both AGVs are waiting for the shared `PLC_READY` handoff |
| Affected AGV/robot/equipment IDs and location | `AGV-01`, `AGV-02`; assignment label `TRANSFER_2`, dashboard label `Transfer Station` |
| Robot status and assigned task | Record both AGVs' status and any waiting task from the source or fresh API response |
| Expected versus actual behavior | Expected: transfer when handshake and safety conditions are met. Actual: `PLC_READY=FALSE`; record each AGV's observed state from the source |
| Confirmed observations and PLC inputs | `Conv2_Running=TRUE`, `Conv2_TotePresent=TRUE`, `EStop_Active=FALSE`; therefore `PLC_READY=FALSE`; record Conveyor 3 state and timestamps |
| Hypotheses (clearly labeled) | The tote-present input prevents readiness; the stopped Conveyor 3 may be preventing the tote handoff. Verify before naming a root cause |
| Evidence packet location and relevant timestamps | `[attach timestamped PLC/conveyor, transfer, AGV, and log evidence]` |
| Safety restrictions | Keep transfer equipment restricted; do not bypass the sensor/interlock or restart without authorized checks |
| Actions/tests performed and results (API, SSH, network, or technician checks) | `[record only actions actually performed; no physical check is implied by this example]` |
| Escalation owner and approved channel | Support lead first; route to controls/PLC and operations as evidence requires |
| Customer communication and next-update commitment | `[record owner, approved channel, and confirmed update time]` |
| Recovery evidence and verification time (UTC) | Not verified; enter fresh status/transfer evidence only after approved recovery |
| Closure status, resolution, and follow-up owner | Open pending source-log correlation and safe investigation |

## Site-visit escalation criteria

Escalate to an authorized on-site visit when:

- A physical obstruction or mechanical fault cannot be distinguished safely by remote evidence.
- PLC I/O, a real E-stop chain, field sensor, or drive requires physical inspection.
- Customer authorization and safety procedure cannot be satisfied remotely.
- Remote SSH/firewall/network evidence remains inconclusive after the documented checks.
- An active safety fault requires hardware validation before the simulated software model can be reset.

The project cannot prove or arrange real site work. A visit recommendation must identify the physical evidence or safe access the visitor should collect.

## Next-update commitments

Record a next update only after the support lead confirms:

- the next expected action,
- who owns it,
- a realistic review window,
- the communication channel,
- whether the update may state only progress or actual recovery.

Never provide an ETA that is inferred or unsupported by the evidence.
