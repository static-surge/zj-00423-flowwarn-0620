from sqlalchemy import Column, Integer, String, Float, DateTime, Index
from datetime import datetime

from app.database import Base


class Forecast(Base):
    __tablename__ = "forecasts"

    id = Column(Integer, primary_key=True, index=True)
    node_id = Column(Integer, index=True, nullable=False)
    forecast_hour = Column(DateTime, index=True, nullable=False)  # 预测的小时
    forecast_horizon = Column(Integer)  # 预测时域（提前多少小时）
    predicted_crowd_level = Column(String(20))  # 畅通, 轻度拥堵, 中度拥堵, 严重拥堵
    predicted_crowd_score = Column(Float, default=0.0)  # 0-1
    predicted_passenger_count = Column(Integer, default=0)
    predicted_occupancy = Column(Float, default=0.0)  # 预计占用率
    confidence = Column(Float, default=0.0)  # 预测置信度 0-1
    model_version = Column(String(50))
    created_at = Column(DateTime, default=datetime.utcnow)
    actual_crowd_score = Column(Float)  # 实际值，用于事后校验

    __table_args__ = (
        Index("idx_forecast_node_hour", "node_id", "forecast_hour"),
    )
