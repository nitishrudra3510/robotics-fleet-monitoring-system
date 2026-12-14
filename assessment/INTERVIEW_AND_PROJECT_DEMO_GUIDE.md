# Interview and Project Demonstration Guide

## 60-second summary

"I built a web-based robotics fleet monitoring and support system. React presents 12 AMRs and 2 AGVs. FastAPI provides the data and control routes. SQLite stores the fleet and operational history. Optional Paho MQTT provides messaging, and the project includes a software model of an Omron PLC and conveyor.

I implemented troubleshooting scenarios for AMR-07 localization, communication loss and low battery. I also implemented PLC faults, E-stop, transfer history and safety recovery. Reset does not restart the conveyor. This is a software simulation; I have not claimed physical robot or customer-network testing."

## Five-minute demo

1. Open the dashboard and explain the simulation boundary.
2. Show 12 AMRs and 2 AGVs.
3. Open AMR-07, robot status and logs.
4. Activate localization. Explain `0.41 < 0.55` and `38%` LiDAR beams outside the map.
5. Explain moved pallets or changed environment as hypotheses, not confirmed causes.
6. Activate communication loss with RSSI `-79 dBm` and keepalive 60 seconds.
7. Explain that REST and MQTT are separate.
8. Activate low battery at 18%.
9. Show both AGVs and the PLC_READY waiting state.
10. Explain the exact PLC_READY formula and supplied `TRUE/TRUE/FALSE` values.
11. Activate a sensor fault and show HTTP 409.
12. Clear fault, reset, show motor stays stopped, then explicitly start.

## Interview questions

### What is the difference between AMR and AGV?

AMR navigates autonomously around the simulated warehouse. AGV transports totes and follows transfer-station workflow.

### What does Fleet Manager do?

It polls FastAPI and presents robot, MQTT, PLC, alert and log state. It is not a real physical controller.

### What does MQTT do here?

Paho can publish robot and PLC events and receive telemetry/status. `/api/mqtt/status` reports the actual Paho client state. MQTT being disconnected does not by itself prove REST or SQLite are unavailable.

### What is PLC_READY?

```text
PLC_READY := Conv2_Running AND NOT Conv2_TotePresent AND NOT EStop_Active
```

With running true, tote present true and E-stop false, it is false.

### Why can a stopped conveyor still be safe to start?

`plc_ready` is the assessed handshake. `can_start` is the complete safety interlock result. It should be possible for `plc_ready=false` while `can_start=true`, because the conveyor stopped state intentionally makes PLC_READY false but no dangerous fault blocks an explicit start.

### Why does reset not restart the conveyor?

Reset only clears the reset latch after safe conditions. Starting the motor requires a separate successful API/UI operator action.

### What are the likely LiDAR/map mismatch causes?

Moved pallets can alter the scan. A changed environment, moved rack or reflector can create a second mismatch pattern. Neither should be stated as a confirmed cause without fresh evidence.

### Which AMR-07 issue should be handled first?

If localization is uncertain in an aisle, protect the aisle and verify a safe position/route. Communication and battery evidence should be investigated separately. Safety-related PLC uncertainty has immediate priority under site procedures.

### How are recoveries enforced?

AMR-07 recovery requires a non-error allowed status and removal of the incident task. Low battery requires a reading at or above threshold. PLC fault recovery requires clearing active faults and acknowledging reset. The conveyor remains stopped until explicitly started.

## Demonstration safety wording

Say:

- "This is a software simulation."
- "The PLC expression is implemented in software."
- "The MQTT status is the backend Paho state."
- "The 409 response proves an interlock blocked start."
- "Reset left the motor stopped."
- "I did not test physical hardware or a customer network."

## Recording checklist

- Open with the simulation boundary.
- Show 14 robots.
- Activate AMR-07 localization.
- Show score, threshold and LiDAR evidence.
- Activate RSSI/keepalive communication scenario.
- Show backend/MQTT separation.
- Activate low battery.
- Show AGVs waiting.
- Show exact PLC formula and FALSE calculation.
- Activate PLC fault and 409.
- Clear fault and reset.
- Show motor remains stopped.
- Explicitly start only if safe.
- Explain customer update and escalation.
- State the project is software-only.
