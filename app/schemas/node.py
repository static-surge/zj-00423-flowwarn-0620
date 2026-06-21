from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class NodeBase(BaseModel):
    name: str = Field(..., max_length=100, description="节点名称")
    node_type: str = Field(..., max_length=50, description="节点类型: trail, viewpoint, parking, cable_car, shuttle_stop")
    area: Optional[str] = Field(default=None, max_length=100, description="所属区域")
    capacity: int = Field(..., gt=0, description="容量")
    latitude: Optional[float] = Field(default=None, description="纬度")
    longitude: Optional[float] = Field(default=None, description="经度")
    description: Optional[str] = Field(default=None, max_length=500, description="描述")
    is_active: Optional[bool] = Field(default=True, description="是否启用")


class NodeCreate(NodeBase):
    pass


class NodeUpdate(BaseModel):
    name: Optional[str] = Field(default=None, max_length=100)
    node_type: Optional[str] = Field(default=None, max_length=50)
    area: Optional[str] = Field(default=None, max_length=100)
    capacity: Optional[int] = Field(default=None, gt=0)
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    description: Optional[str] = Field(default=None, max_length=500)
    is_active: Optional[bool] = None


class NodeResponse(NodeBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
