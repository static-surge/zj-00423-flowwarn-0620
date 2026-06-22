from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import get_event_handler
from app.services.event_handler import EventHandler
from app.schemas.event import (
    WeatherEventCreate,
    GroupEventCreate,
    SpotClosedEventCreate,
    EventResponse,
)
from app.schemas.common import ResponseModel

router = APIRouter()


@router.post("/weather", response_model=ResponseModel)
def create_weather_event(
    event_data: WeatherEventCreate,
    event_handler: EventHandler = Depends(get_event_handler),
):
    event = event_handler.create_weather_event(**event_data.model_dump())
    return ResponseModel(
        data=event_handler.get_event_impact_summary(event.id),
        message="Weather event created, risks re-evaluated"
    )


@router.post("/group-arrival", response_model=ResponseModel)
def create_group_arrival_event(
    event_data: GroupEventCreate,
    event_handler: EventHandler = Depends(get_event_handler),
):
    event = event_handler.create_group_arrival_event(**event_data.model_dump())
    return ResponseModel(
        data=event_handler.get_event_impact_summary(event.id),
        message="Group arrival event created, risks re-evaluated"
    )


@router.post("/spot-closed", response_model=ResponseModel)
def create_spot_closed_event(
    event_data: SpotClosedEventCreate,
    event_handler: EventHandler = Depends(get_event_handler),
):
    event = event_handler.create_spot_closed_event(**event_data.model_dump())
    return ResponseModel(
        data=event_handler.get_event_impact_summary(event.id),
        message="Spot closed event created, risks re-evaluated"
    )


@router.get("/active", response_model=ResponseModel)
def get_active_events(
    event_handler: EventHandler = Depends(get_event_handler),
):
    events = event_handler.get_active_events()
    return ResponseModel(data=events)


@router.post("/{event_id}/resolve", response_model=ResponseModel)
def resolve_event(
    event_id: int,
    event_handler: EventHandler = Depends(get_event_handler),
):
    event = event_handler.resolve_event(event_id)
    if not event:
        raise HTTPException(status_code=404, detail=f"Event {event_id} not found")

    return ResponseModel(message="Event resolved")


@router.get("/{event_id}/impact", response_model=ResponseModel)
def get_event_impact(
    event_id: int,
    event_handler: EventHandler = Depends(get_event_handler),
):
    impact = event_handler.get_event_impact_summary(event_id)
    if not impact:
        raise HTTPException(status_code=404, detail=f"Event {event_id} not found")
    return ResponseModel(data=impact)
