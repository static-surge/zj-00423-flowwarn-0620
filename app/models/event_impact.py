from sqlalchemy import Column, Integer, String, Float, DateTime, Index
from datetime import datetime

from app.database import Base


class EventImpact(Base):
    __tablename__ = "event_impacts"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, index=True, nullable=False)
    node_id = Column(Integer, index=True, nullable=False)

    congestion_before_score = Column(Float, default=0.0)
    congestion_before_level = Column(String(20))
    congestion_after_score = Column(Float, default=0.0)
    congestion_after_level = Column(String(20))

    warnings_before_count = Column(Integer, default=0)
    warnings_after_count = Column(Integer, default=0)
    warnings_triggered = Column(Integer, default=0)

    advices_generated = Column(Integer, default=0)
    advices_types = Column(String(500))

    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_impact_event_node", "event_id", "node_id"),
    )
