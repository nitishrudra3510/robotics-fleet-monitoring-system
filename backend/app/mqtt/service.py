import json
import logging
import re
import threading
from datetime import datetime, timezone
from typing import Any

import paho.mqtt.client as mqtt
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import MQTTSettings
from app.models.robot import Robot
from app.services.robot_logs import add_robot_log
from app.mqtt.schemas import RobotStatusMessage, RobotTelemetryMessage

logger = logging.getLogger(__name__)
ROBOT_TOPIC_PATTERN = re.compile(
    r"^warehouse/robots/([^/]+)/(telemetry|status)$"
)
TELEMETRY_SUBSCRIPTION = "warehouse/robots/+/telemetry"
STATUS_SUBSCRIPTION = "warehouse/robots/+/status"
FLEET_EVENTS_TOPIC = "warehouse/fleet/events"
PLC_EVENT_TOPICS = frozenset(
    {
        "warehouse/plc/status",
        "warehouse/conveyor/status",
        "warehouse/plc/events",
        "warehouse/conveyor/transfers",
    }
)


class MQTTService:
    def __init__(self, settings: MQTTSettings, session_factory: Any) -> None:
        self._settings = settings
        self._session_factory = session_factory
        self._lock = threading.RLock()
        self._client: mqtt.Client | None = None
        self._started = False
        self._stopping = False
        self._connected = False
        self._subscribed_topics: set[str] = set()
        self._last_message_received: datetime | None = None
        self._last_message_published: datetime | None = None
        self._received_message_count = 0
        self._published_message_count = 0

    def start(self) -> bool:
        if not self._settings.enabled:
            logger.info("MQTT is disabled; broker connection was not attempted.")
            return False

        with self._lock:
            if self._started:
                return True

        client: mqtt.Client | None = None
        try:
            client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id=self._settings.client_id,
                protocol=mqtt.MQTTv311,
            )
            if self._settings.username or self._settings.password:
                client.username_pw_set(
                    self._settings.username, self._settings.password
                )
            client.on_connect = self._on_connect
            client.on_disconnect = self._on_disconnect
            client.on_message = self._on_message
            client.on_publish = self._on_publish
            client.reconnect_delay_set(min_delay=1, max_delay=30)
            with self._lock:
                if self._started:
                    return True
                self._client = client
                self._started = True
                self._stopping = False
            client.connect_async(
                self._settings.broker_host,
                self._settings.broker_port,
                keepalive=60,
            )
            result = client.loop_start()
            if result != mqtt.MQTT_ERR_SUCCESS:
                raise RuntimeError(
                    f"MQTT network loop failed to start (return code {result})."
                )
        except Exception:
            logger.exception(
                "Could not start MQTT client for %s:%s.",
                self._settings.broker_host,
                self._settings.broker_port,
            )
            with self._lock:
                if self._client is client:
                    self._started = False
                    self._connected = False
                    self._client = None
                    self._subscribed_topics.clear()
            if client is not None:
                try:
                    client.disconnect()
                except Exception:
                    logger.exception("Could not disconnect the partial MQTT client.")
                try:
                    client.loop_stop()
                except Exception:
                    logger.exception("Could not stop the partially started MQTT loop.")
            return False

        logger.info(
            "MQTT connection attempt started for %s:%s.",
            self._settings.broker_host,
            self._settings.broker_port,
        )
        return True

    def stop(self) -> None:
        with self._lock:
            client = self._client
            self._stopping = True
        if client is None:
            return

        try:
            client.disconnect()
        except Exception:
            logger.exception("Error while disconnecting the MQTT client.")
        try:
            client.loop_stop()
        except Exception:
            logger.exception("Error while stopping the MQTT network loop.")
        finally:
            with self._lock:
                self._client = None
                self._started = False
                self._connected = False
                self._subscribed_topics.clear()
                self._stopping = False
        logger.info("MQTT client stopped.")

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {
                "connected": self._connected,
                "broker_host": self._settings.broker_host,
                "broker_port": self._settings.broker_port,
                "client_id": self._settings.client_id,
                "subscribed_topics": sorted(self._subscribed_topics),
                "last_message_received": self._last_message_received,
                "last_message_published": self._last_message_published,
                "received_message_count": self._received_message_count,
                "published_message_count": self._published_message_count,
            }

    def publish_plc_event(self, topic: str, payload: dict[str, Any]) -> bool:
        if topic not in PLC_EVENT_TOPICS:
            raise ValueError(f"Unsupported PLC MQTT topic: {topic}")
        return self._publish_json(topic, payload)

    def publish_robot_state(
        self, robot_state: dict[str, Any], previous_status: str
    ) -> None:
        telemetry = {
            "robot_id": robot_state["robot_id"],
            "robot_type": robot_state["robot_type"],
            "status": robot_state["status"],
            "battery_level": robot_state["battery_level"],
            "current_location": robot_state["current_location"],
            "current_task": robot_state["current_task"],
            "timestamp": robot_state["timestamp"],
        }
        try:
            validated = RobotTelemetryMessage.model_validate(telemetry)
        except ValidationError:
            logger.exception(
                "Refusing to publish invalid telemetry for robot %s.",
                robot_state.get("robot_id", "<unknown>"),
            )
            return

        robot_id = validated.robot_id
        self._publish_json(
            f"warehouse/robots/{robot_id}/telemetry",
            validated.model_dump(mode="json"),
        )
        if previous_status != validated.status:
            timestamp = (
                validated.timestamp.isoformat() if validated.timestamp else None
            )
            status_payload = {
                "robot_id": robot_id,
                "status": validated.status,
                "timestamp": timestamp,
            }
            self._publish_json(
                f"warehouse/robots/{robot_id}/status",
                status_payload,
            )
            self._publish_json(
                FLEET_EVENTS_TOPIC,
                {
                    "event": "robot_status_changed",
                    "robot_id": robot_id,
                    "robot_type": validated.robot_type,
                    "previous_status": previous_status,
                    "status": validated.status,
                    "timestamp": timestamp,
                },
            )

    def _publish_json(self, topic: str, payload: dict[str, Any]) -> bool:
        with self._lock:
            client = self._client
            connected = self._connected
        if client is None or not connected:
            logger.debug("Skipping MQTT publish while disconnected: %s", topic)
            return False

        try:
            result = client.publish(
                topic,
                json.dumps(payload, separators=(",", ":")),
                qos=1,
                retain=False,
            )
        except Exception:
            logger.exception("MQTT publish raised an error for topic %s.", topic)
            return False
        if result.rc != mqtt.MQTT_ERR_SUCCESS:
            logger.warning(
                "MQTT client rejected publish for %s with return code %s.",
                topic,
                result.rc,
            )
            return False
        return True

    def _on_connect(
        self,
        client: mqtt.Client,
        userdata: Any,
        flags: Any,
        reason_code: Any,
        properties: Any,
    ) -> None:
        del userdata, flags, properties
        if self._reason_failed(reason_code):
            with self._lock:
                self._connected = False
                self._subscribed_topics.clear()
            logger.warning("MQTT broker rejected the connection: %s", reason_code)
            return

        with self._lock:
            if self._stopping:
                return
            self._connected = True

        subscribed: set[str] = set()
        for topic in (TELEMETRY_SUBSCRIPTION, STATUS_SUBSCRIPTION):
            try:
                result, _ = client.subscribe(topic, qos=1)
            except Exception:
                logger.exception("Failed to subscribe to MQTT topic %s.", topic)
                continue
            if result == mqtt.MQTT_ERR_SUCCESS:
                subscribed.add(topic)
            else:
                logger.warning(
                    "MQTT subscription failed for %s with return code %s.",
                    topic,
                    result,
                )

        with self._lock:
            if self._client is client and not self._stopping:
                self._subscribed_topics = subscribed
        logger.info("MQTT connected; active subscriptions: %s", sorted(subscribed))

    def _on_disconnect(
        self,
        client: mqtt.Client,
        userdata: Any,
        disconnect_flags: Any,
        reason_code: Any,
        properties: Any,
    ) -> None:
        del client, userdata, disconnect_flags, properties
        with self._lock:
            self._connected = False
            self._subscribed_topics.clear()
            stopping = self._stopping
        if not stopping and self._reason_failed(reason_code):
            logger.warning("MQTT broker disconnected the client: %s", reason_code)
        else:
            logger.info("MQTT client disconnected.")

    def _on_message(
        self, client: mqtt.Client, userdata: Any, message: Any
    ) -> None:
        del client, userdata
        with self._lock:
            self._received_message_count += 1
            self._last_message_received = datetime.now(timezone.utc)
        try:
            self._process_message(message.topic, message.payload)
        except (UnicodeDecodeError, json.JSONDecodeError, ValidationError) as error:
            logger.warning("Rejected MQTT message on %s: %s", message.topic, error)
        except SQLAlchemyError:
            logger.exception(
                "Database error while processing MQTT message on %s.",
                message.topic,
            )
        except Exception:
            logger.exception(
                "Unexpected error while processing MQTT message on %s.",
                message.topic,
            )

    def _process_message(self, topic: str, raw_payload: bytes) -> None:
        match = ROBOT_TOPIC_PATTERN.fullmatch(topic)
        if match is None:
            logger.warning("Rejected MQTT message with unsupported topic %s.", topic)
            return

        topic_robot_id, message_type = match.groups()
        payload_data = json.loads(raw_payload.decode("utf-8"))
        if message_type == "telemetry":
            payload = RobotTelemetryMessage.model_validate(payload_data)
        else:
            payload = RobotStatusMessage.model_validate(payload_data)
        if payload.robot_id != topic_robot_id:
            logger.warning(
                "Rejected MQTT payload robot ID that does not match topic %s.",
                topic,
            )
            return

        session: Session = self._session_factory()
        try:
            robot = session.scalar(
                select(Robot).where(Robot.robot_code == topic_robot_id)
            )
            if robot is None:
                logger.warning("Ignoring telemetry for unknown robot %s.", topic_robot_id)
                return

            if (
                message_type == "telemetry"
                and payload.robot_type is not None
                and payload.robot_type != robot.robot_type
            ):
                logger.warning(
                    "Ignoring mismatched robot type in MQTT telemetry for %s.",
                    topic_robot_id,
                )
                return

            if message_type == "telemetry":
                updates = payload.model_dump(
                    exclude={"robot_id", "timestamp"},
                    exclude_none=True,
                    exclude_unset=True,
                )
            else:
                updates = {"status": payload.status}
            for field, value in updates.items():
                setattr(robot, field, value)
            robot.updated_at = datetime.now(timezone.utc)
            add_robot_log(
                session,
                timestamp=robot.updated_at,
                robot=robot,
                severity="DEBUG" if message_type == "telemetry" else "INFO",
                component="MQTT",
                event_code=(
                    "MQTT_TELEMETRY_RECEIVED"
                    if message_type == "telemetry"
                    else "MQTT_STATUS_RECEIVED"
                ),
                message=f"Received validated MQTT {message_type} for {robot.robot_code}.",
                event_metadata={"message_type": message_type},
            )
            session.commit()
        except SQLAlchemyError:
            session.rollback()
            raise
        finally:
            session.close()
        logger.debug("Persisted MQTT %s for robot %s.", message_type, topic_robot_id)

    def _on_publish(
        self,
        client: mqtt.Client,
        userdata: Any,
        mid: int,
        reason_code: Any,
        properties: Any,
    ) -> None:
        del client, userdata, mid, properties
        if self._reason_failed(reason_code):
            logger.warning("MQTT broker did not acknowledge a published message.")
            return
        with self._lock:
            self._published_message_count += 1
            self._last_message_published = datetime.now(timezone.utc)

    @staticmethod
    def _reason_failed(reason_code: Any) -> bool:
        failure = getattr(reason_code, "is_failure", None)
        if failure is not None:
            return bool(failure)
        return int(reason_code) != 0
