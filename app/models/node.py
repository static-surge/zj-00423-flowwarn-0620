from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean
from datetime import datetime

from app.database import Base


class Node(Base):
    __tablename__ = "nodes"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), index=True, nullable=False)
    node_type = Column(String(50), index=True, nullable=False)  # trail, viewpoint, parking, cable_car, shuttle_stop
    area = Column(String(100))
    capacity = Column(Integer, nullable=False)
    latitude = Column(Float)
    longitude = Column(Float)
    description = Column(String(500))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<Node(id={self.id}, name='{self.name}', type='{self.node_type}')>"
