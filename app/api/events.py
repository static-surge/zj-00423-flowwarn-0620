from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.deps import get_event_handler, get_statistics_analyzer
from app.services.event_handler import EventHandler
from app.services.statistics import StatisticsAnalyzer
from app.schemas.event import (
    WeatherEventCreate,
    GroupEventCreate,
    SpotClosedEventCreate,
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


@router.get("/impact-overview", response_model=ResponseModel)
def get_events_impact_overview(
    days: int = Query(7, ge=1, le=30, description="统计天数"),
    analyzer: StatisticsAnalyzer = Depends(get_statistics_analyzer),
):
    overview = analyzer.get_all_events_impact_overview(days)
    return ResponseModel(data=overview)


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


@router.get("/{event_id}/impact-detail", response_model=ResponseModel)
def get_event_impact_detail(
    event_id: int,
    event_handler: EventHandler = Depends(get_event_handler),
):
    detail = event_handler.get_event_impact_detail(event_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Event {event_id} not found or no impact records")
    return ResponseModel(data=detail)


@router.get("/{event_id}/hit-rate-comparison", response_model=ResponseModel)
def get_event_hit_rate_comparison(
    event_id: int,
    window_hours: int = Query(3, ge=1, le=12, description="事件前后对比时间窗口(小时)"),
    analyzer: StatisticsAnalyzer = Depends(get_statistics_analyzer),
):
    comparison = analyzer.get_event_hit_rate_comparison(event_id, window_hours)
    if not comparison:
        raise HTTPException(status_code=404, detail=f"Event {event_id} not found")
    return ResponseModel(data=comparison)


@router.get("/{event_id}/response-comparison", response_model=ResponseModel)
def get_event_response_comparison(
    event_id: int,
    window_hours: int = Query(3, ge=1, le=12, description="事件前后对比时间窗口(小时)"),
    analyzer: StatisticsAnalyzer = Depends(get_statistics_analyzer),
):
    comparison = analyzer.get_event_response_comparison(event_id, window_hours)
    if not comparison:
        raise HTTPException(status_code=404, detail=f"Event {event_id} not found")
    return ResponseModel(data=comparison)
