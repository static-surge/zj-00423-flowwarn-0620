from sqlalchemy import Column, Integer, String, Float, DateTime, Index
from datetime import datetime

from app.database import Base


class Statistics(Base):
    __tablename__ = "statistics"

    id = Column(Integer, primary_key=True, index=True)
    stat_type = Column(String(50), index=True, nullable=False)  # hourly, daily, weekly
    period_start = Column(DateTime, index=True, nullable=False)
    period_end = Column(DateTime, nullable=False)
    
    total_warnings = Column(Integer, default=0)
    warning_hits = Column(Integer, default=0)
    warning_misses = Column(Integer, default=0)
    false_alarms = Column(Integer, default=0)
    warning_hit_rate = Column(Float, default=0.0)  # 预警命中率
    
    avg_congestion_duration = Column(Float, default=0.0)  # 平均拥堵持续时间（分钟）
    max_congestion_duration = Column(Float, default=0.0)
    total_congestion_minutes = Column(Float, default=0.0)
    
    total_dispatches = Column(Integer, default=0)
    accepted_dispatches = Column(Integer, default=0)
    avg_response_minutes = Column(Float, default=0.0)  # 平均响应时间
    
    total_diversions = Column(Integer, default=0)  # 总绕行人数
    diversion_rate = Column(Float, default=0.0)  # 游客绕行比例
    
    peak_passenger_count = Column(Integer, default=0)
    total_passenger_count = Column(Integer, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_stat_type_period", "stat_type", "period_start"),
    )
