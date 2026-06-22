from datetime import datetime
from typing import Optional, List, Dict
from pydantic import BaseModel, Field


class WarningNodeInfo(BaseModel):
    id: int
    name: str
    type: str


class WarningResponse(BaseModel):
    id: int
    warning_type: str
    warning_type_cn: str
    node_id: int
    node_name: Optional[str]
    warning_level: str
    warning_level_cn: str
    title: str
    description: str
    crowd_score: float
    expected_duration_minutes: int
    start_time: datetime
    is_active: bool
    related_event_id: Optional[int]
    is_aggregated: Optional[bool] = False
    aggregated_nodes: Optional[List[WarningNodeInfo]] = []

    class Config:
        from_attributes = True


class WarningResolve(BaseModel):
    hit_result: str = Field(default="hit", description="命中结果: hit, missed, false_alarm")


class ForecastResponse(BaseModel):
    node_id: int
    node_name: Optional[str]
    forecast_hour: datetime
    horizon: int
    predicted_crowd_level: str
    predicted_crowd_score: float
    predicted_passenger_count: int
    confidence: float

    class Config:
        from_attributes = True
