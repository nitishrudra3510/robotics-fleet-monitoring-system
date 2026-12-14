# Robotics Support Specialist Recording Script

Target length: under five minutes. The candidate should demonstrate only the software simulation.

## Opening — 20 seconds

"I built a Robotics Fleet Monitoring and Support System for a simulated 14-robot warehouse. It provides 12 AMRs and 2 AGVs, FastAPI and SQLite, a React dashboard, optional MQTT integration and a software model of an Omron PLC and conveyor. No physical robots, PLC, broker, or customer network is being presented as tested."

## Fleet and architecture — 35 seconds

"The dashboard shows the fleet, robot status, locations, alerts and logs. AMR-07 is in Aisle 3. Both AGVs can be shown at the transfer station waiting for PLC_READY. The React UI calls FastAPI; FastAPI persists state in SQLite and optionally publishes to Paho MQTT and Mosquitto."

## AMR-07 localization — 60 seconds

"The AMR-07 localization scenario creates an error state and linked alert. The supplied evidence is a localization score of 0.41 against 0.55, plus 38 percent of LiDAR beams outside the map. I distinguish that evidence from an aisle obstruction. Moved pallets or changed racks, reflectors or temporary equipment are possible map-mismatch hypotheses, not confirmed root causes."

"I also separate communication and battery evidence. RSSI minus 79 dBm is weak and concerning, but it does not prove packet loss. The low-battery reading is 18 percent and is handled separately."

## PLC and transfer — 75 seconds

"The PLC_READY expression is Conveyor 2 running AND NOT tote present AND NOT E-stop active."

"With Conv2 running true, tote present true and E-stop false, PLC_READY is false. That is why both AGVs wait for the shared handoff."

"If Conveyor 3 is stopped, it may leave the tote without a downstream clearance path, allowing the tote sensor to remain true. I will not claim that the stopped Conveyor 3 caused the tote unless timestamped evidence establishes event order."

"I activate a sensor fault and attempt start. The backend returns HTTP 409 and lists interlocks. I clear the fault, acknowledge reset, and show the motor remains stopped. A separate explicit start succeeds only when the interlocks are clear."

## Recovery and communication — 45 seconds

"Recovery is state-verified. AMR-07 can resolve only after it reports an allowed status and no localization task. PLC recovery requires fault clearing and reset. A reset is not a restart."

"The customer update says what was observed, what is safely restricted, what is being checked, and when the next update will occur."

## Close — 20 seconds

"This project demonstrates fleet support, troubleshooting, MQTT separation, PLC safety interlocks and customer escalation. It is a verified software simulation, not evidence of physical hardware or customer incident experience."
