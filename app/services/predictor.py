from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Optional
from sqlalchemy.orm import Session
from sqlalchemy import func
import numpy as np

from app.models import PassengerFlow, Forecast, Node, SpecialEvent
from app.config import settings


class CrowdPredictor:
    def __init__(self, db: Session):
        self.db = db
        self.model_version = "v1.0"
        self.levels = settings.CROWD_LEVELS
        self.thresholds = settings.CROWD_THRESHOLDS

    def predict_node_crowd(
        self,
        node_id: int,
        forecast_hours: int = 24,
    ) -> List[Forecast]:
        node = self.db.query(Node).filter(Node.id == node_id).first()
        if not node:
            raise ValueError(f"Node {node_id} not found")

        now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        forecasts = []

        event_multiplier = self._get_event_multiplier(node_id, now)

        for horizon in range(forecast_hours):
            target_hour = now + timedelta(hours=horizon)
            crowd_score = self._calculate_crowd_score(
                node_id, target_hour, node.capacity, event_multiplier
            )

            crowd_level = self._get_crowd_level(crowd_score)
            predicted_count = int(crowd_score * node.capacity)
            confidence = self._calculate_confidence(node_id, target_hour)

            forecast = Forecast(
                node_id=node_id,
                forecast_hour=target_hour,
                forecast_horizon=horizon,
                predicted_crowd_level=crowd_level,
                predicted_crowd_score=round(crowd_score, 4),
                predicted_passenger_count=predicted_count,
                predicted_occupancy=round(crowd_score, 4),
                confidence=round(confidence, 4),
                model_version=self.model_version,
            )
            self.db.add(forecast)
            forecasts.append(forecast)

        self.db.commit()
        return forecasts

    def predict_all_nodes(self, forecast_hours: int = 24) -> Dict[int, List[Forecast]]:
        nodes = self.db.query(Node).filter(Node.is_active == True).all()
        all_forecasts = {}

        for node in nodes:
            forecasts = self.predict_node_crowd(node.id, forecast_hours)
            all_forecasts[node.id] = forecasts

        return all_forecasts

    def _calculate_crowd_score(
        self,
        node_id: int,
        target_time: datetime,
        capacity: int,
        event_multiplier: float = 1.0,
    ) -> float:
        hour = target_time.hour
        weekday = target_time.weekday()
        is_weekend = 1 if weekday >= 5 else 0
        days_from_now = (target_time.date() - datetime.utcnow().date()).days

        historical_pattern = self._get_historical_pattern(node_id, hour, weekday)
        recent_trend = self._get_recent_trend(node_id, target_time)
        weather_factor = self._get_weather_factor(target_time)
        hour_factor = self._get_hour_factor(hour)

        base_score = (
            historical_pattern * 0.4
            + recent_trend * 0.3
            + weather_factor * 0.15
            + hour_factor * 0.15
        )

        weekend_boost = 1.2 if is_weekend else 1.0
        day_ahead_discount = max(0.7, 1.0 - days_from_now * 0.05)

        final_score = min(
            1.0, base_score * weekend_boost * day_ahead_discount * event_multiplier
        )

        return max(0.0, final_score)

    def _get_historical_pattern(
        self, node_id: int, hour: int, weekday: int
    ) -> float:
        fourteen_days_ago = datetime.utcnow() - timedelta(days=14)

        flows = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.node_id == node_id,
                PassengerFlow.timestamp >= fourteen_days_ago,
                PassengerFlow.entry_hour == hour,
            )
            .all()
        )

        if not flows:
            return 0.3

        same_weekday_flows = [
            f for f in flows if f.timestamp.weekday() == weekday
        ]

        if same_weekday_flows:
            densities = [f.crowd_density for f in same_weekday_flows]
        else:
            densities = [f.crowd_density for f in flows]

        return float(np.mean(densities)) if densities else 0.3

    def _get_recent_trend(self, node_id: int, target_time: datetime) -> float:
        hours_ahead = (target_time - datetime.utcnow()).total_seconds() / 3600

        lookback_hours = min(4, int(max(1, hours_ahead / 3)))
        since = datetime.utcnow() - timedelta(hours=lookback_hours * 6)

        recent_flows = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.node_id == node_id,
                PassengerFlow.timestamp >= since,
            )
            .order_by(PassengerFlow.timestamp.desc())
            .limit(12)
            .all()
        )

        if len(recent_flows) < 2:
            return 0.3

        densities = [f.crowd_density for f in recent_flows]
        weights = np.linspace(0.5, 1.0, len(densities))

        weighted_avg = np.average(densities, weights=weights)

        recent_change = densities[-1] - densities[0] if len(densities) >= 2 else 0
        trend_factor = 1.0 + recent_change * 0.3

        return min(1.0, max(0.0, weighted_avg * trend_factor))

    def _get_weather_factor(self, target_time: datetime) -> float:
        hour = target_time.hour
        weekday = target_time.weekday()

        recent_flows = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.timestamp >= datetime.utcnow() - timedelta(days=30),
                PassengerFlow.entry_hour == hour,
            )
            .all()
        )

        if not recent_flows:
            return 1.0

        weather_effects = {
            "sunny": 1.2,
            "cloudy": 1.0,
            "rainy": 0.6,
            "foggy": 0.5,
        }

        current_weather = self._get_current_weather()
        return weather_effects.get(current_weather, 1.0)

    def _get_hour_factor(self, hour: int) -> float:
        hour_factors = {
            0: 0.05, 1: 0.03, 2: 0.02, 3: 0.02, 4: 0.05, 5: 0.15,
            6: 0.4, 7: 0.7, 8: 0.9, 9: 0.95, 10: 1.0, 11: 0.98,
            12: 0.9, 13: 0.92, 14: 0.95, 15: 0.9, 16: 0.85, 17: 0.7,
            18: 0.5, 19: 0.3, 20: 0.2, 21: 0.15, 22: 0.1, 23: 0.08,
        }
        return hour_factors.get(hour, 0.3)

    def _get_event_multiplier(self, node_id: int, target_time: datetime) -> float:
        active_events = (
            self.db.query(SpecialEvent)
            .filter(
                SpecialEvent.is_active == True,
                SpecialEvent.start_time <= target_time,
                (SpecialEvent.end_time == None) | (SpecialEvent.end_time >= target_time),
            )
            .all()
        )

        multiplier = 1.0
        for event in active_events:
            if event.affected_node_ids:
                affected_ids = [int(x) for x in event.affected_node_ids.split(",")]
                if node_id in affected_ids:
                    multiplier *= event.risk_multiplier
            else:
                multiplier *= event.risk_multiplier

        return multiplier

    def _get_current_weather(self) -> str:
        recent = (
            self.db.query(PassengerFlow.weather_condition)
            .filter(PassengerFlow.weather_condition.isnot(None))
            .order_by(PassengerFlow.timestamp.desc())
            .first()
        )
        return recent[0] if recent else "sunny"

    def _get_crowd_level(self, score: float) -> str:
        for i, threshold in enumerate(self.thresholds):
            if score < threshold:
                return self.levels[i]
        return self.levels[-1]

    def _calculate_confidence(self, node_id: int, target_time: datetime) -> float:
        fourteen_days_ago = datetime.utcnow() - timedelta(days=14)
        hour = target_time.hour
        weekday = target_time.weekday()

        data_points = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.node_id == node_id,
                PassengerFlow.timestamp >= fourteen_days_ago,
                PassengerFlow.entry_hour == hour,
            )
            .count()
        )

        hours_ahead = (target_time - datetime.utcnow()).total_seconds() / 3600

        data_confidence = min(1.0, data_points / 14.0)
        time_decay = max(0.5, 1.0 - hours_ahead * 0.01)

        sql_weekday = (weekday + 1) % 7
        weekday_match = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.node_id == node_id,
                PassengerFlow.timestamp >= fourteen_days_ago,
                func.strftime('%w', PassengerFlow.timestamp) == str(sql_weekday),
            )
            .count()
        )
        weekday_factor = min(1.0, weekday_match / 2.0)

        confidence = data_confidence * 0.5 + time_decay * 0.3 + weekday_factor * 0.2
        return max(0.3, confidence)

    def get_forecast_summary(self, node_id: Optional[int] = None) -> List[Dict]:
        now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        query = self.db.query(Forecast).filter(Forecast.forecast_hour >= now)

        if node_id:
            query = query.filter(Forecast.node_id == node_id)

        forecasts = query.order_by(Forecast.node_id, Forecast.forecast_hour).all()

        result = []
        for f in forecasts:
            result.append(
                {
                    "node_id": f.node_id,
                    "forecast_hour": f.forecast_hour.isoformat(),
                    "horizon": f.forecast_horizon,
                    "level": f.predicted_crowd_level,
                    "score": f.predicted_crowd_score,
                    "predicted_count": f.predicted_passenger_count,
                    "confidence": f.confidence,
                }
            )
        return result

    def get_hourly_distribution(self, node_id: int) -> Dict[int, float]:
        now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        forecasts = (
            self.db.query(Forecast)
            .filter(
                Forecast.node_id == node_id,
                Forecast.forecast_hour >= now,
                Forecast.forecast_hour < now + timedelta(hours=24),
            )
            .all()
        )

        distribution = {}
        for f in forecasts:
            hour = f.forecast_hour.hour
            distribution[hour] = f.predicted_crowd_score
        return distribution
