from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Index
from datetime import datetime

from app.database import Base


class SpecialEvent(Base):
    __tablename__ = "special_events"

    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(50), index=True, nullable=False)  # weather, group_arrival, spot_closed
    event_type_cn = Column(String(50))
    title = Column(String(200), nullable=False)
    description = Column(String(1000))
    severity = Column(String(20), default="normal")  # low, normal, high, critical
    affected_node_ids = Column(String(500))  # 受影响节点ID，逗号分隔
    weather_condition = Column(String(50))  # 天气事件专用
    group_size = Column(Integer)  # 团队事件专用
    closed_spot_id = Column(Integer)  # 景点关闭专用
    start_time = Column(DateTime, index=True, nullable=False)
    end_time = Column(DateTime)
    is_active = Column(Boolean, default=True)
    risk_multiplier = Column(Float, default=1.0)  # 风险乘数
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("idx_event_type_time", "event_type", "start_time"),
    )
