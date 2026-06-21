from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from sqlalchemy.orm import Session
import numpy as np

from app.models import PassengerFlow, ParkingData, ShuttleData, Node
from app.config import settings


class DataCollector:
    def __init__(self, db: Session):
        self.db = db

    def collect_passenger_flow(
        self,
        node_id: int,
        timestamp: datetime,
        passenger_count: int,
        entry_count: int = 0,
        exit_count: int = 0,
        avg_stay_minutes: float = 0.0,
        weather_condition: str = "sunny",
        temperature: float = 20.0,
        data_source: str = "camera",
    ) -> PassengerFlow:
        node = self.db.query(Node).filter(Node.id == node_id).first()
        if not node:
            raise ValueError(f"Node {node_id} not found")

        crowd_density = min(1.0, passenger_count / max(node.capacity, 1))
        entry_hour = timestamp.hour
        preference_score = self._calculate_preference_score(node_id, timestamp)

        flow = PassengerFlow(
            node_id=node_id,
            timestamp=timestamp,
            passenger_count=passenger_count,
            entry_count=entry_count,
            exit_count=exit_count,
            avg_stay_minutes=avg_stay_minutes,
            entry_hour=entry_hour,
            preference_score=preference_score,
            crowd_density=crowd_density,
            weather_condition=weather_condition,
            temperature=temperature,
            data_source=data_source,
        )
        self.db.add(flow)
        self.db.commit()
        self.db.refresh(flow)
        return flow

    def collect_parking_data(
        self,
        node_id: int,
        timestamp: datetime,
        total_spots: int,
        occupied_spots: int,
        entry_count: int = 0,
        exit_count: int = 0,
        avg_parking_minutes: float = 0.0,
        queue_length: int = 0,
    ) -> ParkingData:
        node = self.db.query(Node).filter(Node.id == node_id).first()
        if not node or node.node_type != "parking":
            raise ValueError(f"Parking node {node_id} not found")

        available_spots = max(0, total_spots - occupied_spots)
        occupancy_rate = occupied_spots / max(total_spots, 1)

        parking = ParkingData(
            node_id=node_id,
            timestamp=timestamp,
            total_spots=total_spots,
            occupied_spots=occupied_spots,
            available_spots=available_spots,
            occupancy_rate=occupancy_rate,
            entry_count=entry_count,
            exit_count=exit_count,
            avg_parking_minutes=avg_parking_minutes,
            queue_length=queue_length,
        )
        self.db.add(parking)
        self.db.commit()
        self.db.refresh(parking)
        return parking

    def collect_shuttle_data(
        self,
        route_id: str,
        stop_node_id: int,
        timestamp: datetime,
        scheduled_departures: int = 0,
        actual_departures: int = 0,
        passenger_load: int = 0,
        max_capacity: int = 45,
        waiting_passengers: int = 0,
        avg_wait_minutes: float = 0.0,
        on_time_rate: float = 1.0,
    ) -> ShuttleData:
        load_rate = passenger_load / max(max_capacity, 1)

        shuttle = ShuttleData(
            route_id=route_id,
            stop_node_id=stop_node_id,
            timestamp=timestamp,
            scheduled_departures=scheduled_departures,
            actual_departures=actual_departures,
            passenger_load=passenger_load,
            max_capacity=max_capacity,
            load_rate=load_rate,
            waiting_passengers=waiting_passengers,
            avg_wait_minutes=avg_wait_minutes,
            on_time_rate=on_time_rate,
        )
        self.db.add(shuttle)
        self.db.commit()
        self.db.refresh(shuttle)
        return shuttle

    def batch_collect_flows(
        self, flow_data: List[Dict]
    ) -> List[PassengerFlow]:
        results = []
        for data in flow_data:
            flow = self.collect_passenger_flow(**data)
            results.append(flow)
        return results

    def get_recent_flows(
        self, node_id: int, hours: int = 24
    ) -> List[PassengerFlow]:
        since = datetime.utcnow() - timedelta(hours=hours)
        return (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.node_id == node_id,
                PassengerFlow.timestamp >= since,
            )
            .order_by(PassengerFlow.timestamp)
            .all()
        )

    def get_entry_hour_distribution(
        self, date: Optional[datetime] = None
    ) -> Dict[int, int]:
        if date is None:
            date = datetime.utcnow()
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = start_of_day + timedelta(days=1)

        flows = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.timestamp >= start_of_day,
                PassengerFlow.timestamp < end_of_day,
            )
            .all()
        )

        distribution = {hour: 0 for hour in range(24)}
        for flow in flows:
            if flow.entry_hour is not None:
                distribution[flow.entry_hour] += flow.entry_count
        return distribution

    def _calculate_preference_score(
        self, node_id: int, timestamp: datetime
    ) -> float:
        thirty_days_ago = timestamp - timedelta(days=30)
        hour = timestamp.hour

        recent_flows = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.node_id == node_id,
                PassengerFlow.timestamp >= thirty_days_ago,
                PassengerFlow.entry_hour == hour,
            )
            .all()
        )

        if not recent_flows:
            return 0.5

        total_visits = sum(f.passenger_count for f in recent_flows)
        avg_visits = total_visits / len(recent_flows) if recent_flows else 0

        all_nodes_flows = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.timestamp >= thirty_days_ago,
                PassengerFlow.entry_hour == hour,
            )
            .all()
        )

        if not all_nodes_flows:
            return 0.5

        total_all = sum(f.passenger_count for f in all_nodes_flows)
        node_count = (
            self.db.query(PassengerFlow.node_id)
            .filter(PassengerFlow.timestamp >= thirty_days_ago)
            .distinct()
            .count()
        )

        if total_all == 0 or node_count == 0:
            return 0.5

        avg_all = total_all / (node_count * len(set(f.timestamp.hour for f in all_nodes_flows)) or 1)
        score = min(1.0, avg_visits / max(avg_all, 1))
        return round(score, 2)

    def get_node_stay_pattern(
        self, node_id: int, days: int = 7
    ) -> Dict[str, float]:
        since = datetime.utcnow() - timedelta(days=days)
        flows = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.node_id == node_id,
                PassengerFlow.timestamp >= since,
                PassengerFlow.avg_stay_minutes > 0,
            )
            .all()
        )

        if not flows:
            return {"avg_stay": 0.0, "median_stay": 0.0, "max_stay": 0.0}

        stay_times = [f.avg_stay_minutes for f in flows]
        return {
            "avg_stay": float(np.mean(stay_times)),
            "median_stay": float(np.median(stay_times)),
            "max_stay": float(np.max(stay_times)),
        }
