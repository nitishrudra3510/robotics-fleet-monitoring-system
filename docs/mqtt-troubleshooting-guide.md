# MQTT Troubleshooting Guide

## Implemented MQTT architecture

The backend uses Paho MQTT and optional Eclipse Mosquitto. MQTT is disabled by default. When disabled or disconnected, REST APIs, SQLite persistence, the robot simulator, and PLC simulation continue operating.

Broker settings come from `MQTT_ENABLED`, `MQTT_BROKER_HOST`, `MQTT_BROKER_PORT`, `MQTT_CLIENT_ID`, `MQTT_USERNAME`, and `MQTT_PASSWORD`. The default broker endpoint is `127.0.0.1:1883`.

## Broker availability

Check the listener and broker:

```powershell
Test-NetConnection 127.0.0.1 -Port 1883
docker compose ps
docker compose logs --tail=200 mosquitto
Invoke-RestMethod http://127.0.0.1:8000/api/mqtt/status
```

Broker availability is not the same as backend MQTT client connectivity. The status endpoint reports Paho connection state and active subscriptions.

## Client connection and subscriptions

`GET /api/mqtt/status` contains:

- `connected`
- `broker_host`
- `broker_port`
- `client_id`
- `subscribed_topics`
- `last_message_received`
- `last_message_published`
- received/published counters

Healthy expected subscriptions when connected:

- `warehouse/robots/+/telemetry`
- `warehouse/robots/+/status`

An empty subscription list can indicate not connected or no successful subscription.

## Actual topic names

| Topic | Meaning |
|---|---|
| `warehouse/robots/{robot_id}/telemetry` | Telemetry for AMR-01–AMR-12 or AGV-01–AGV-02 |
| `warehouse/robots/{robot_id}/status` | Status-only update |
| `warehouse/robots/{robot_id}/commands` | Reserved topic in the documented structure; the current service does not implement command consumption |
| `warehouse/fleet/events` | Published robot status-change events |
| `warehouse/plc/status` | Software PLC status |
| `warehouse/conveyor/status` | Software conveyor state and interlocks |
| `warehouse/plc/events` | PLC state/fault events |
| `warehouse/conveyor/transfers` | Transfer completion/rejection events |

## Payload validation

Telemetry and status payloads use Pydantic models. Unknown fields are rejected and at least one telemetry value is required. Accepted robot IDs are limited to the implemented AMR-01–AMR-12 and AGV-01–AGV-02 pattern. Telemetry values include:

- `robot_id`
- optional `robot_type`: `AMR` or `AGV`
- optional `status`: `online`, `idle`, `moving`, `charging`, `offline`, or `error`
- optional `battery_level`: 0–100
- optional `current_location`
- optional `current_task`
- optional timezone-aware or otherwise parseable Pydantic `timestamp`

Status payloads require `robot_id` and `status`; extra fields are rejected. The payload robot ID must match the topic robot ID. The payload robot type must match the existing database robot type. Unknown robots are ignored and no MQTT message creates a robot.

## Timestamp and telemetry freshness

The backend status endpoint separately reports `last_message_received` and `last_message_published`. These are broker-client receipt/publish timestamps, not proof that every robot record is fresh. Check the robot’s own `updated_at` and compare it with the API refresh time.

For an incoming payload, a valid MQTT timestamp is not automatically persisted as `robot.updated_at`; accepted payload processing sets `robot.updated_at` to processing time and stores only accepted message metadata in robot logs.

## Duplicate and malformed messages

Malformed JSON, invalid UTF-8, Pydantic validation errors, unsupported topics, mismatched robot IDs, unknown robots, or mismatched robot types are rejected. The backend logs or warns according to the service path, but MQTT payload contents are not stored in logs.

Message QoS is 1 for publishes/subscriptions. Duplicate delivery can cause repeated accepted updates, although a repeated broker payload should not create duplicate robot state. Logs describe accepted MQTT telemetry/status events and may record repeated accepted messages.

## Weak Wi-Fi, RSSI, keepalive, and QoS

The Paho client sets MQTT keepalive to 60 seconds and publishes/subscribes at QoS 1. A weak RSSI value, keepalive timeout, or network interruption is an MQTT-transport hypothesis until broker logs and timestamps confirm it. The troubleshooting communication-loss scenario can record a simulated RSSI and keepalive value without changing broker or backend connectivity.

- RSSI: more negative values are weaker. The assessment's `-79 dBm` is concerning weak-signal evidence, but RSSI alone does not prove message loss.
- MQTT keepalive: no broker activity for the keepalive period can cause the client to test the connection. A 60-second keepalive is implemented in `MQTTService`.
- QoS 1: at-least-once delivery means duplicate deliveries are possible. It does not ensure application state is unique or that a payload was valid.
- Broker TCP success: proves only a TCP connection reached port 1883. It does not prove subscriptions, authentication, telemetry freshness, or robot-record updates.

## MQTT disconnection versus REST API failure

- If `/health` is healthy and `/api/robots` works while MQTT is disconnected, REST is available but broker-dependent messaging is not.
- If broker connectivity is true while `/health` fails, MQTT state alone does not prove the backend API/database is available.
- If both are healthy, broker and REST layers appear independent and must still be tested for message freshness.
- A simulator or dashboard value can update through SQLite independently of broker status.

## Verify a robot record update

1. Initialize the fleet if needed.
2. Publish an accepted telemetry/status payload to the correct topic.
3. Capture `/api/mqtt/status` receipt counters and timestamp.
4. Query `/api/robots/{robot_id}` or `/api/logs/robots/{robot_id}`.
5. Compare `updated_at`, status, battery, location, and task to the payload.
6. Record the result. Rejection or missing update is evidence of validation or broker topic mismatch.

PowerShell local example:

```powershell
$payload = '{"robot_id":"AMR-01","status":"idle","battery_level":84,"current_location":"Aisle 2","current_task":null,"timestamp":"2026-12-12T10:40:00+00:00"}'
docker compose exec mosquitto mosquitto_pub -h 127.0.0.1 -t warehouse/robots/AMR-01/telemetry -q 1 -m $payload
Invoke-RestMethod http://127.0.0.1:8000/api/robots/1
Invoke-RestMethod http://127.0.0.1:8000/api/mqtt/status
```

Mosquitto tools are only examples. Run them only if Mosquitto is installed and authorization is available. Do not claim real broker connectivity until the status endpoint, broker logs, and intended robot record all agree.
