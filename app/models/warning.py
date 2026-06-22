from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Index
from datetime import datetime

from app.database import Base


class Warning(Base):
    __tablename__ = "warnings"

    id = Column(Integer, primary_key=True, index=True)
    warning_type = Column(String(50), index=True, nullable=False)  # cable_car, trail, parking, shuttle
    node_id = Column(Integer, index=True, nullable=False)
    warning_level = Column(String(20), index=True, nullable=False)  # normal, caution, warning, danger
    warning_level_cn = Column(String(20))
    title = Column(String(200), nullable=False)
    description = Column(String(1000))
    crowd_score = Column(Float, default=0.0)
    expected_duration_minutes = Column(Integer, default=60)
    start_time = Column(DateTime, index=True, nullable=False)
    end_time = Column(DateTime)
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)  # 是否被实际情况验证
    hit_result = Column(String(20))  # hit, missed, false_alarm
    related_event_id = Column(Integer)
    is_aggregated = Column(Boolean, default=False)  # 是否为归并后的聚合预警
    aggregated_node_ids = Column(String(500))  # 归并的节点ID列表，逗号分隔
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("idx_warning_type_time", "warning_type", "start_time"),
    )
