from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from sqlalchemy.orm import Session
import numpy as np

from app.models import (
    Statistics,
    Warning,
    DispatchAdvice,
    PassengerFlow,
    Forecast,
    Node,
)
from app.config import settings


class StatisticsAnalyzer:
    def __init__(self, db: Session):
        self.db = db

    def calculate_statistics(
        self,
        stat_type: str = "daily",
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> Statistics:
        if start_time is None:
            if stat_type == "hourly":
                start_time = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
                end_time = start_time + timedelta(hours=1)
            elif stat_type == "weekly":
                start_time = (datetime.utcnow() - timedelta(days=7)).replace(hour=0, minute=0, second=0, microsecond=0)
                end_time = datetime.utcnow()
            else:
                start_time = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
                end_time = start_time + timedelta(days=1)

        warnings = self._get_warnings_in_period(start_time, end_time)
        warning_stats = self._calculate_warning_stats(warnings)

        congestion_stats = self._calculate_congestion_stats(start_time, end_time)
        dispatch_stats = self._calculate_dispatch_stats(start_time, end_time)
        diversion_stats = self._calculate_diversion_stats(start_time, end_time)
        passenger_stats = self._calculate_passenger_stats(start_time, end_time)

        stats = Statistics(
            stat_type=stat_type,
            period_start=start_time,
            period_end=end_time,
            **warning_stats,
            **congestion_stats,
            **dispatch_stats,
            **diversion_stats,
            **passenger_stats,
        )

        self.db.add(stats)
        self.db.commit()
        self.db.refresh(stats)

        return stats

    def _get_warnings_in_period(
        self, start_time: datetime, end_time: datetime
    ) -> List[Warning]:
        return (
            self.db.query(Warning)
            .filter(
                Warning.start_time >= start_time,
                Warning.start_time < end_time,
            )
            .all()
        )

    def _calculate_warning_stats(self, warnings: List[Warning]) -> Dict:
        total = len(warnings)
        hits = sum(1 for w in warnings if w.hit_result == "hit")
        misses = sum(1 for w in warnings if w.hit_result == "missed")
        false_alarms = sum(1 for w in warnings if w.hit_result == "false_alarm")

        verified = sum(1 for w in warnings if w.is_verified)
        hit_rate = hits / verified if verified > 0 else 0.0

        return {
            "total_warnings": total,
            "warning_hits": hits,
            "warning_misses": misses,
            "false_alarms": false_alarms,
            "warning_hit_rate": round(hit_rate, 4),
        }

    def _calculate_congestion_stats(
        self, start_time: datetime, end_time: datetime
    ) -> Dict:
        high_density_flows = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.timestamp >= start_time,
                PassengerFlow.timestamp < end_time,
                PassengerFlow.crowd_density >= 0.6,
            )
            .all()
        )

        if not high_density_flows:
            return {
                "avg_congestion_duration": 0.0,
                "max_congestion_duration": 0.0,
                "total_congestion_minutes": 0.0,
            }

        node_congestion_periods = self._group_congestion_by_node(high_density_flows)

        durations = []
        total_minutes = 0.0

        for node_id, periods in node_congestion_periods.items():
            for start, end in periods:
                duration = (end - start).total_seconds() / 60
                durations.append(duration)
                total_minutes += duration

        return {
            "avg_congestion_duration": round(float(np.mean(durations)) if durations else 0.0, 2),
            "max_congestion_duration": round(float(np.max(durations)) if durations else 0.0, 2),
            "total_congestion_minutes": round(total_minutes, 2),
        }

    def _group_congestion_by_node(
        self, flows: List[PassengerFlow]
    ) -> Dict[int, List[Tuple[datetime, datetime]]]:
        node_flows = {}
        for f in flows:
            if f.node_id not in node_flows:
                node_flows[f.node_id] = []
            node_flows[f.node_id].append(f)

        periods = {}
        for node_id, node_flow_list in node_flows.items():
            node_flow_list.sort(key=lambda x: x.timestamp)

            node_periods = []
            current_start = None
            current_end = None
            prev_time = None

            for f in node_flow_list:
                if f.crowd_density < 0.6:
                    if current_start:
                        node_periods.append((current_start, current_end))
                        current_start = None
                    continue

                if current_start is None:
                    current_start = f.timestamp
                    current_end = f.timestamp
                elif prev_time and (f.timestamp - prev_time).total_seconds() <= 3600:
                    current_end = f.timestamp
                else:
                    if current_start:
                        node_periods.append((current_start, current_end))
                    current_start = f.timestamp
                    current_end = f.timestamp

                prev_time = f.timestamp

            if current_start:
                node_periods.append((current_start, current_end))

            periods[node_id] = node_periods

        return periods

    def _calculate_dispatch_stats(
        self, start_time: datetime, end_time: datetime
    ) -> Dict:
        dispatches = (
            self.db.query(DispatchAdvice)
            .filter(
                DispatchAdvice.created_at >= start_time,
                DispatchAdvice.created_at < end_time,
            )
            .all()
        )

        total = len(dispatches)
        accepted = sum(1 for d in dispatches if d.status in ["accepted", "executed"])

        response_times = [
            d.response_minutes
            for d in dispatches
            if d.response_minutes is not None
        ]

        avg_response = float(np.mean(response_times)) if response_times else 0.0

        return {
            "total_dispatches": total,
            "accepted_dispatches": accepted,
            "avg_response_minutes": round(avg_response, 2),
        }

    def _calculate_diversion_stats(
        self, start_time: datetime, end_time: datetime
    ) -> Dict:
        diversions = (
            self.db.query(DispatchAdvice)
            .filter(
                DispatchAdvice.advice_type.in_(["redirect", "route_change"]),
                DispatchAdvice.status == "executed",
                DispatchAdvice.executed_at >= start_time,
                DispatchAdvice.executed_at < end_time,
            )
            .all()
        )

        total_diversion = sum(d.diversion_count for d in diversions)

        total_visitors = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.timestamp >= start_time,
                PassengerFlow.timestamp < end_time,
            )
            .with_entities(PassengerFlow.entry_count)
            .all()
        )

        total_entries = sum(row[0] for row in total_visitors)
        diversion_rate = total_diversion / total_entries if total_entries > 0 else 0.0

        return {
            "total_diversions": total_diversion,
            "diversion_rate": round(diversion_rate, 4),
        }

    def _calculate_passenger_stats(
        self, start_time: datetime, end_time: datetime
    ) -> Dict:
        flows = (
            self.db.query(PassengerFlow)
            .filter(
                PassengerFlow.timestamp >= start_time,
                PassengerFlow.timestamp < end_time,
            )
            .all()
        )

        if not flows:
            return {
                "peak_passenger_count": 0,
                "total_passenger_count": 0,
            }

        counts = [f.passenger_count for f in flows]
        total_entries = sum(f.entry_count for f in flows)

        return {
            "peak_passenger_count": int(np.max(counts)),
            "total_passenger_count": int(total_entries),
        }

    def get_warning_hit_rate_trend(
        self, days: int = 7
    ) -> List[Dict]:
        trend = []
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

        for day_offset in range(days):
            day_start = today - timedelta(days=days - day_offset - 1)
            day_end = day_start + timedelta(days=1)

            warnings = self._get_warnings_in_period(day_start, day_end)
            warning_stats = self._calculate_warning_stats(warnings)

            trend.append(
                {
                    "date": day_start.strftime("%Y-%m-%d"),
                    "total_warnings": warning_stats["total_warnings"],
                    "hit_rate": warning_stats["warning_hit_rate"],
                    "hits": warning_stats["warning_hits"],
                    "false_alarms": warning_stats["false_alarms"],
                }
            )

        return trend

    def get_congestion_heatmap(
        self, start_time: Optional[datetime] = None
    ) -> Dict:
        if start_time is None:
            start_time = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        end_time = start_time + timedelta(days=1)

        nodes = self.db.query(Node).filter(Node.is_active == True).all()
        heatmap = {}

        for node in nodes:
            hourly_data = {}
            for hour in range(24):
                hour_start = start_time + timedelta(hours=hour)
                hour_end = hour_start + timedelta(hours=1)

                flows = (
                    self.db.query(PassengerFlow)
                    .filter(
                        PassengerFlow.node_id == node.id,
                        PassengerFlow.timestamp >= hour_start,
                        PassengerFlow.timestamp < hour_end,
                    )
                    .all()
                )

                if flows:
                    avg_density = float(np.mean([f.crowd_density for f in flows]))
                    hourly_data[hour] = round(avg_density, 4)
                else:
                    forecasts = (
                        self.db.query(Forecast)
                        .filter(
                            Forecast.node_id == node.id,
                            Forecast.forecast_hour == hour_start,
                        )
                        .order_by(Forecast.created_at.desc())
                        .first()
                    )
                    hourly_data[hour] = forecasts.predicted_crowd_score if forecasts else 0.0

            heatmap[node.id] = {
                "node_name": node.name,
                "node_type": node.node_type,
                "hourly_data": hourly_data,
            }

        return heatmap

    def get_forecast_accuracy(
        self, node_id: Optional[int] = None, hours: int = 24
    ) -> Dict:
        now = datetime.utcnow()
        since = now - timedelta(hours=hours)

        query = self.db.query(Forecast).filter(
            Forecast.forecast_hour <= now,
            Forecast.forecast_hour >= since,
            Forecast.actual_crowd_score.isnot(None),
        )

        if node_id:
            query = query.filter(Forecast.node_id == node_id)

        forecasts = query.all()

        if not forecasts:
            return {"total_forecasts": 0, "mae": 0.0, "accuracy": 0.0}

        errors = []
        within_threshold = 0

        for f in forecasts:
            error = abs(f.predicted_crowd_score - f.actual_crowd_score)
            errors.append(error)
            if error < 0.15:
                within_threshold += 1

        return {
            "total_forecasts": len(forecasts),
            "mae": round(float(np.mean(errors)), 4),
            "accuracy": round(within_threshold / len(forecasts), 4),
        }

    def get_dispatch_performance(
        self, days: int = 7
    ) -> Dict:
        since = datetime.utcnow() - timedelta(days=days)

        dispatches = (
            self.db.query(DispatchAdvice)
            .filter(DispatchAdvice.created_at >= since)
            .all()
        )

        by_type = {}
        for d in dispatches:
            t = d.advice_type_cn or d.advice_type
            if t not in by_type:
                by_type[t] = {"total": 0, "accepted": 0, "executed": 0}
            by_type[t]["total"] += 1
            if d.status in ["accepted", "executed"]:
                by_type[t]["accepted"] += 1
            if d.status == "executed":
                by_type[t]["executed"] += 1

        response_times = [
            d.response_minutes
            for d in dispatches
            if d.response_minutes is not None
        ]

        return {
            "period_days": days,
            "total_dispatches": len(dispatches),
            "by_type": by_type,
            "avg_response_minutes": round(float(np.mean(response_times)) if response_times else 0.0, 2),
            "acceptance_rate": round(
                sum(1 for d in dispatches if d.status in ["accepted", "executed"]) / len(dispatches)
                if dispatches
                else 0.0,
                4,
            ),
            "total_diversions": sum(d.diversion_count for d in dispatches if d.status == "executed"),
        }

    def update_forecast_actuals(self):
        now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        since = now - timedelta(hours=48)

        forecasts = (
            self.db.query(Forecast)
            .filter(
                Forecast.forecast_hour >= since,
                Forecast.forecast_hour < now,
                Forecast.actual_crowd_score.is_(None),
            )
            .all()
        )

        updated_count = 0
        for forecast in forecasts:
            actual_flow = (
                self.db.query(PassengerFlow)
                .filter(
                    PassengerFlow.node_id == forecast.node_id,
                    PassengerFlow.timestamp >= forecast.forecast_hour,
                    PassengerFlow.timestamp < forecast.forecast_hour + timedelta(hours=1),
                )
                .order_by(PassengerFlow.timestamp.desc())
                .first()
            )

            if actual_flow:
                forecast.actual_crowd_score = actual_flow.crowd_density
                updated_count += 1

        self.db.commit()
        return updated_count

    def get_comprehensive_dashboard(self) -> Dict:
        now = datetime.utcnow()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

        daily_stats = self.calculate_statistics("daily", today_start, today_start + timedelta(days=1))
        active_warnings = (
            self.db.query(Warning).filter(Warning.is_active == True).count()
        )
        pending_advices = (
            self.db.query(DispatchAdvice).filter(DispatchAdvice.status == "pending").count()
        )
        accuracy = self.get_forecast_accuracy()

        return {
            "period": "今日",
            "date": today_start.strftime("%Y-%m-%d"),
            "active_warnings": active_warnings,
            "pending_advices": pending_advices,
            "total_visitors_today": daily_stats.total_passenger_count,
            "peak_visitors": daily_stats.peak_passenger_count,
            "warning_hit_rate_today": daily_stats.warning_hit_rate,
            "total_warnings_today": daily_stats.total_warnings,
            "avg_congestion_minutes": daily_stats.avg_congestion_duration,
            "avg_dispatch_response": daily_stats.avg_response_minutes,
            "diversion_rate_today": daily_stats.diversion_rate,
            "total_diversions_today": daily_stats.total_diversions,
            "forecast_accuracy": accuracy.get("accuracy", 0.0),
        }
