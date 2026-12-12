from datetime import datetime

from pydantic import BaseModel


class MQTTStatusResponse(BaseModel):
    connected: bool
    broker_host: str
    broker_port: int
    client_id: str
    subscribed_topics: list[str]
    last_message_received: datetime | None
    last_message_published: datetime | None
    received_message_count: int
    published_message_count: int
