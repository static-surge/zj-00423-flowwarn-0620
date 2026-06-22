from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class AffectedNodeInfo(BaseModel):
    id: int
    name: str
    type: str


class DispatchResponse(BaseModel):
    id: int
    warning_id: Optional[int]
    advice_type: str
    advice_type_cn: str
    target_node_id: Optional[int]
    target_node_name: Optional[str]
    title: str
    description: str
    priority: int
    expected_effect: str
    status: str
    executor: Optional[str]
    response_minutes: Optional[float]
    diversion_count: int
    created_at: datetime
    affected_nodes: Optional[List[AffectedNodeInfo]] = []

    class Config:
        from_attributes = True


class DispatchExecute(BaseModel):
    executor: str = Field(..., max_length=100, description="执行人/部门")


class DispatchDiversion(BaseModel):
    diversion_count: int = Field(..., ge=0, description="实际分流人数")
