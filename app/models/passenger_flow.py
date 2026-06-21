from sqlalchemy import Column, Integer, String, Float, DateTime, Index
from datetime import datetime

from app.database import Base


class PassengerFlow(Base):
    __tablename__ = "passenger_flows"

    id = Column(Integer, primary_key=True, index=True)
    node_id = Column(Integer, index=True, nullable=False)
    timestamp = Column(DateTime, index=True, nullable=False)
    passenger_count = Column(Integer, default=0)
    entry_count = Column(Integer, default=0)
    exit_count = Column(Integer, default=0)
    avg_stay_minutes = Column(Float, default=0.0)
    entry_hour = Column(Integer, index=True)  # 入园时段：0-23
    preference_score = Column(Float, default=0.0)  # 景点偏好度
    crowd_density = Column(Float, default=0.0)  # 人群密度 0-1
    weather_condition = Column(String(50))  # sunny, cloudy, rainy, foggy
    temperature = Column(Float)
    data_source = Column(String(50))  # ticket, camera, wifi, gps
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_node_time", "node_id", "timestamp"),
    )
