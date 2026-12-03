"""MQTT topic names and message formats shared by the backend and the devices.

Topics:
  grid/clock                  backend -> devices   "advance to interval N"
  grid/house/<id>/reading     device  -> backend   one meter reading
  grid/house/<id>/status      device  -> everyone  "online"/"offline" (retained, with Last Will)
"""

from pydantic import BaseModel, Field

CLOCK_TOPIC = "grid/clock"
READINGS_FILTER = "grid/house/+/reading"
STATUS_FILTER = "grid/house/+/status"

ONLINE = "online"
OFFLINE = "offline"


def reading_topic(house_id: str) -> str:
    return f"grid/house/{house_id}/reading"


def status_topic(house_id: str) -> str:
    return f"grid/house/{house_id}/status"


def house_from_topic(topic: str) -> str:
    """'grid/house/A/reading' -> 'A'"""
    return topic.split("/")[2]


def will_for(house_id: str) -> tuple[str, str]:
    """Last Will: the broker publishes this if the device vanishes without saying goodbye."""
    return status_topic(house_id), OFFLINE


class Tick(BaseModel):
    """Sent by the backend. The seed lets a device regenerate its simulated day after a reset."""

    interval: int = Field(ge=0)
    seed: int


class MeterReading(BaseModel):
    """Sent by a device. Validated on arrival: anything malformed is rejected."""

    house: str
    interval: int = Field(ge=0)
    gen_kwh: float = Field(ge=0)
    load_kwh: float = Field(ge=0)
