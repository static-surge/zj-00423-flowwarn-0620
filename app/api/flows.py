from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from datetime import datetime, timedelta

from app.database import get_db
from app.api.deps import get_data_collector
from app.services.data_collector import DataCollector
from app.schemas.flow import (
    PassengerFlowCreate,
    ParkingDataCreate,
    ShuttleDataCreate,
    FlowResponse,
)
from app.schemas.common import ResponseModel

router = APIRouter()


@router.post("/passenger", response_model=ResponseModel)
def collect_passenger_flow(
    flow_data: PassengerFlowCreate,
    collector: DataCollector = Depends(get_data_collector),
):
    flow = collector.collect_passenger_flow(**flow_data.model_dump())
    return ResponseModel(data=FlowResponse.model_validate(flow), message="Data collected")


@router.post("/passenger/batch", response_model=ResponseModel)
def batch_collect_flows(
    flows_data: List[PassengerFlowCreate],
    collector: DataCollector = Depends(get_data_collector),
):
    results = collector.batch_collect_flows([f.model_dump() for f in flows_data])
    return ResponseModel(data=len(results), message=f"Collected {len(results)} records")


@router.post("/parking", response_model=ResponseModel)
def collect_parking_data(
    parking_data: ParkingDataCreate,
    collector: DataCollector = Depends(get_data_collector),
):
    parking = collector.collect_parking_data(**parking_data.model_dump())
    return ResponseModel(data=parking.id, message="Parking data collected")


@router.post("/shuttle", response_model=ResponseModel)
def collect_shuttle_data(
    shuttle_data: ShuttleDataCreate,
    collector: DataCollector = Depends(get_data_collector),
):
    shuttle = collector.collect_shuttle_data(**shuttle_data.model_dump())
    return ResponseModel(data=shuttle.id, message="Shuttle data collected")


@router.get("/node/{node_id}/recent", response_model=ResponseModel)
def get_recent_flows(
    node_id: int,
    hours: int = Query(24, description="查询最近多少小时"),
    collector: DataCollector = Depends(get_data_collector),
):
    flows = collector.get_recent_flows(node_id, hours)
    return ResponseModel(data=[FlowResponse.model_validate(f) for f in flows])


@router.get("/entry-distribution", response_model=ResponseModel)
def get_entry_distribution(
    date: Optional[datetime] = Query(None, description="查询日期"),
    collector: DataCollector = Depends(get_data_collector),
):
    distribution = collector.get_entry_hour_distribution(date)
    return ResponseModel(data=distribution)


@router.get("/node/{node_id}/stay-pattern", response_model=ResponseModel)
def get_stay_pattern(
    node_id: int,
    days: int = Query(7, description="统计天数"),
    collector: DataCollector = Depends(get_data_collector),
):
    pattern = collector.get_node_stay_pattern(node_id, days)
    return ResponseModel(data=pattern)
