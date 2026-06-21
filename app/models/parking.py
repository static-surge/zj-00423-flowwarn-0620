from sqlalchemy import Column, Integer, String, Float, DateTime, Index
from datetime import datetime

from app.database import Base


class ParkingData(Base):
    __tablename__ = "parking_data"

    id = Column(Integer, primary_key=True, index=True)
    node_id = Column(Integer, index=True, nullable=False)
    timestamp = Column(DateTime, index=True, nullable=False)
    total_spots = Column(Integer, nullable=False)
    occupied_spots = Column(Integer, default=0)
    available_spots = Column(Integer, default=0)
    occupancy_rate = Column(Float, default=0.0)  # 0-1
    entry_count = Column(Integer, default=0)
    exit_count = Column(Integer, default=0)
    avg_parking_minutes = Column(Float, default=0.0)
    queue_length = Column(Integer, default=0)  # 入口排队车辆数
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_parking_node_time", "node_id", "timestamp"),
    )
