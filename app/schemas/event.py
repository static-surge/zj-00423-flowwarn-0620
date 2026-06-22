from datetime import datetime
from typing import Optional, List, Dict
from pydantic import BaseModel, Field


class WeatherEventCreate(BaseModel):
    weather_condition: str = Field(..., max_length=50, description="天气状况: foggy, rainy, heavy_rain, snow, high_temp")
    description: str = Field(..., max_length=1000, description="事件描述")
    start_time: datetime = Field(..., description="开始时间")
    end_time: Optional[datetime] = Field(default=None, description="结束时间")
    severity: str = Field(default="normal", description="严重程度: low, normal, high, critical")
    affected_node_ids: Optional[List[int]] = Field(default=None, description="受影响节点ID列表")


class GroupEventCreate(BaseModel):
    group_size: int = Field(..., gt=0, description="团队人数")
    description: str = Field(..., max_length=1000, description="事件描述")
    start_time: datetime = Field(..., description="预计到达时间")
    entry_node_id: Optional[int] = Field(default=None, description="入口节点ID")
    severity: str = Field(default="normal", description="严重程度")
    affected_node_ids: Optional[List[int]] = Field(default=None, description="受影响节点ID列表")


class SpotClosedEventCreate(BaseModel):
    closed_spot_id: int = Field(..., description="关闭景点ID")
    description: str = Field(..., max_length=1000, description="事件描述")
    start_time: datetime = Field(..., description="开始时间")
    end_time: Optional[datetime] = Field(default=None, description="结束时间")
    close_type: str = Field(default="temporary", description="关闭类型: temporary, maintenance, emergency")
    severity: str = Field(default="high", description="严重程度")
    affected_node_ids: Optional[List[int]] = Field(default=None, description="受影响节点ID列表")


class EventResponse(BaseModel):
    id: int
    event_type: str
    event_type_cn: str
    title: str
    description: str
    severity: str
    risk_multiplier: float
    weather_condition: Optional[str]
    group_size: Optional[int]
    closed_spot_id: Optional[int]
    start_time: datetime
    end_time: Optional[datetime]
    is_active: bool
    affected_nodes: List[dict] = []

    class Config:
        from_attributes = True


class NodeImpactBefore(BaseModel):
    congestion_score: float
    congestion_level: str
    active_warnings: int


class NodeImpactAfter(BaseModel):
    congestion_score: float
    congestion_level: str
    active_warnings: int


class EventImpactDetailItem(BaseModel):
    node_id: int
    node_name: str
    node_type: Optional[str]
    before: NodeImpactBefore
    after: NodeImpactAfter
    delta_score: float
    level_escalated: bool
    warnings_triggered: int
    advices_generated: int
    advice_types: List[str]


class EventImpactSummaryResponse(BaseModel):
    event_id: int
    title: str
    risk_multiplier: float
    affected_nodes_count: int
    total_warnings_generated: int
    warnings_by_level: Dict[str, int] = {}
    active_warnings: int
    total_advices_generated: int
    advice_types: List[str]


class EventHitRatePeriod(BaseModel):
    period_start: str
    period_end: str
    total_warnings: int
    hit_rate: float
    hits: int
    false_alarms: int


class EventResponsePeriod(BaseModel):
    total_dispatches: int
    avg_response_minutes: float
    accepted: int


class EventHitRateComparisonResponse(BaseModel):
    event_id: int
    event_title: str
    event_type: str
    window_hours: int
    before: EventHitRatePeriod
    after: EventHitRatePeriod
    event_triggered_warnings: int
    event_triggered_hit_rate: float
    non_event_warnings: int
    hit_rate_change: float


class EventResponseComparisonResponse(BaseModel):
    event_id: int
    event_title: str
    window_hours: int
    before: EventResponsePeriod
    after: EventResponsePeriod
    event_triggered: EventResponsePeriod
    response_time_change: float
    congestion_delta_avg: float
    nodes_escalated: int


class EventImpactOverviewItem(BaseModel):
    event_id: int
    event_type: str
    title: str
    start_time: str
    risk_multiplier: float
    affected_nodes: int
    avg_congestion_delta: float
    nodes_escalated: int
    warnings_triggered: int
    advices_generated: int
    hit_rate: float
