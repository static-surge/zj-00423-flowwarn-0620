from datetime import datetime
from typing import Optional, List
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
