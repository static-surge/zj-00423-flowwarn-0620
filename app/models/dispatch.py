from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Index
from datetime import datetime

from app.database import Base


class DispatchAdvice(Base):
    __tablename__ = "dispatch_advices"

    id = Column(Integer, primary_key=True, index=True)
    warning_id = Column(Integer, index=True)
    advice_type = Column(String(50), index=True, nullable=False)  # add_shuttle, redirect, delay_entry, route_change
    advice_type_cn = Column(String(50))
    target_node_id = Column(Integer, index=True)
    title = Column(String(200), nullable=False)
    description = Column(String(1000))
    priority = Column(Integer, default=1)  # 1-5, 5最高
    expected_effect = Column(String(500))  # 预期效果
    status = Column(String(20), default="pending")  # pending, accepted, rejected, executed
    executor = Column(String(100))  # 执行人/部门
    response_minutes = Column(Float)  # 响应时间（分钟）
    executed_at = Column(DateTime)
    diversion_count = Column(Integer, default=0)  # 实际分流人数
    affected_node_ids = Column(String(500))  # 涉及的拥堵节点ID列表，逗号分隔
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("idx_dispatch_warning", "warning_id"),
    )
