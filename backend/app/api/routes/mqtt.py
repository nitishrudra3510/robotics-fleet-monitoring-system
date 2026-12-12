from fastapi import APIRouter, Request

from app.mqtt.service import MQTTService
from app.schemas.mqtt import MQTTStatusResponse


router = APIRouter(prefix="/api/mqtt", tags=["mqtt"])


@router.get(
    "/status",
    response_model=MQTTStatusResponse,
    summary="Get MQTT connection status",
    description="Return broker connectivity and message metrics without credentials.",
)
def mqtt_status(request: Request) -> MQTTStatusResponse:
    service: MQTTService = request.app.state.mqtt_service
    return MQTTStatusResponse(**service.status())
