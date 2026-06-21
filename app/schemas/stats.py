from datetime import datetime
from typing import Optional, Dict, List
from pydantic import BaseModel, Field


class StatisticsResponse(BaseModel):
    id: int
    stat_type: str
    period_start: datetime
    period_end: datetime
    total_warnings: int
    warning_hits: int
    warning_misses: int
    false_alarms: int
    warning_hit_rate: float
    avg_congestion_duration: float
    max_congestion_duration: float
    total_congestion_minutes: float
    total_dispatches: int
    accepted_dispatches: int
    avg_response_minutes: float
    total_diversions: int
    diversion_rate: float
    peak_passenger_count: int
    total_passenger_count: int
    created_at: datetime

    class Config:
        from_attributes = True


class DashboardResponse(BaseModel):
    period: str
    date: str
    active_warnings: int
    pending_advices: int
    total_visitors_today: int
    peak_visitors: int
    warning_hit_rate_today: float
    total_warnings_today: int
    avg_congestion_minutes: float
    avg_dispatch_response: float
    diversion_rate_today: float
    total_diversions_today: int
    forecast_accuracy: float


class ForecastAccuracyResponse(BaseModel):
    total_forecasts: int
    mae: float
    accuracy: float


class DispatchPerformanceResponse(BaseModel):
    period_days: int
    total_dispatches: int
    by_type: Dict[str, Dict[str, int]]
    avg_response_minutes: float
    acceptance_rate: float
    total_diversions: int


class HitRateTrendItem(BaseModel):
    date: str
    total_warnings: int
    hit_rate: float
    hits: int
    false_alarms: int


class CongestionHeatmapResponse(BaseModel):
    node_id: int
    node_name: str
    node_type: str
    hourly_data: Dict[int, float]
