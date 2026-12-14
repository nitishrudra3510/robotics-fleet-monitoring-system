# Hand-Drawn Sketch Instructions

The candidate must create the photograph personally. The digital reference diagram in this folder is for preparation only and must not be presented as the photograph.

## Required labels

- React / Fleet Manager
- FastAPI
- SQLite
- MQTT broker and Paho
- 12 AMRs and 2 AGVs
- AGV-01 and AGV-02 waiting
- Transfer station / `TRANSFER_2`
- Conveyor 2
- Conveyor 3
- Tote-present sensor
- Omron PLC software-simulation boundary
- `PLC_READY`
- E-stop
- Manual reset
- PLC_READY and MQTT message arrows
- AMR-07 aisle/localization path
- Evidence and escalation arrow

## Recommended sketch layout

```text
AMR-07 <--- Localization / LiDAR / battery evidence

AGV-01 ---> Transfer station / Conveyor 2 ---> Conveyor 3
AGV-02 ----^          |
                      v
                 Tote sensor + E-stop
                      |
                      v
                Omron PLC simulation
                      |
                      v
                 PLC_READY = FALSE

React Fleet Manager --> FastAPI --> SQLite
                        |
                        v
Paho MQTT <--> Mosquitto (optional)
```

Write the exact formula beside PLC_READY:

```text
PLC_READY := Conv2_Running AND NOT Conv2_TotePresent AND NOT EStop_Active
```

Mark `SIMULATION ONLY` clearly. Photograph the complete hand-drawn page with readable labels.
