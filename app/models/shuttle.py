from sqlalchemy import Column, Integer, String, Float, DateTime, Index
from datetime import datetime

from app.database import Base


class ShuttleData(Base):
    __tablename__ = "shuttle_data"

    id = Column(Integer, primary_key=True, index=True)
    route_id = Column(String(50), index=True, nullable=False)
    stop_node_id = Column(Integer, index=True, nullable=False)
    timestamp = Column(DateTime, index=True, nullable=False)
    scheduled_departures = Column(Integer, default=0)  # 计划班次
    actual_departures = Column(Integer, default=0)  # 实际班次
    passenger_load = Column(Integer, default=0)  # 当前载客量
    max_capacity = Column(Integer, default=45)  # 最大载客量
    load_rate = Column(Float, default=0.0)  # 0-1
    waiting_passengers = Column(Integer, default=0)  # 候车人数
    avg_wait_minutes = Column(Float, default=0.0)  # 平均等待时间
    on_time_rate = Column(Float, default=1.0)  # 准点率
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_shuttle_route_time", "route_id", "timestamp"),
    )
