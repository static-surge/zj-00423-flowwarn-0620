from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class PassengerFlowCreate(BaseModel):
    node_id: int = Field(..., description="节点ID")
    timestamp: datetime = Field(..., description="时间戳")
    passenger_count: int = Field(default=0, ge=0, description="当前人数")
    entry_count: int = Field(default=0, ge=0, description="进入人数")
    exit_count: int = Field(default=0, ge=0, description="离开人数")
    avg_stay_minutes: float = Field(default=0.0, ge=0, description="平均停留时间(分钟)")
    weather_condition: Optional[str] = Field(default=None, max_length=50, description="天气状况")
    temperature: Optional[float] = Field(default=None, description="温度")
    data_source: Optional[str] = Field(default="camera", max_length=50, description="数据来源")


class ParkingDataCreate(BaseModel):
    node_id: int = Field(..., description="停车场节点ID")
    timestamp: datetime = Field(..., description="时间戳")
    total_spots: int = Field(..., gt=0, description="总车位")
    occupied_spots: int = Field(default=0, ge=0, description="已占用车位")
    entry_count: int = Field(default=0, ge=0, description="进入车辆数")
    exit_count: int = Field(default=0, ge=0, description="离开车辆数")
    avg_parking_minutes: float = Field(default=0.0, ge=0, description="平均停车时间")
    queue_length: int = Field(default=0, ge=0, description="排队车辆数")


class ShuttleDataCreate(BaseModel):
    route_id: str = Field(..., max_length=50, description="线路ID")
    stop_node_id: int = Field(..., description="站点节点ID")
    timestamp: datetime = Field(..., description="时间戳")
    scheduled_departures: int = Field(default=0, ge=0, description="计划班次")
    actual_departures: int = Field(default=0, ge=0, description="实际班次")
    passenger_load: int = Field(default=0, ge=0, description="载客量")
    max_capacity: int = Field(default=45, gt=0, description="最大载客量")
    waiting_passengers: int = Field(default=0, ge=0, description="候车人数")
    avg_wait_minutes: float = Field(default=0.0, ge=0, description="平均等待时间")
    on_time_rate: float = Field(default=1.0, ge=0, le=1, description="准点率")


class FlowResponse(BaseModel):
    id: int
    node_id: int
    timestamp: datetime
    passenger_count: int
    crowd_density: float
    preference_score: float
    created_at: datetime

    class Config:
        from_attributes = True
