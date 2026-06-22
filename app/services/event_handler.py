from datetime import datetime, timedelta
from typing import List, Dict, Optional
from sqlalchemy.orm import Session

from app.models import SpecialEvent, Warning, Node, Forecast
from app.models.event_impact import EventImpact
from app.services.warning_engine import WarningEngine
from app.services.dispatcher import DispatchAdvisor


class EventHandler:
    def __init__(self, db: Session):
        self.db = db
        self.warning_engine = WarningEngine(db)
        self.dispatcher = DispatchAdvisor(db)
        self.event_type_config = {
            "weather": {
                "cn": "天气事件",
                "multipliers": {
                    "foggy": 1.3,
                    "rainy": 1.2,
                    "heavy_rain": 1.4,
                    "snow": 1.5,
                    "high_temp": 1.15,
                },
            },
            "group_arrival": {
                "cn": "团队入园事件",
                "multipliers": {
                    "small": 1.15,
                    "medium": 1.3,
                    "large": 1.5,
                    "extra_large": 1.8,
                },
            },
            "spot_closed": {
                "cn": "景点关闭事件",
                "multipliers": {
                    "temporary": 1.4,
                    "maintenance": 1.6,
                    "emergency": 2.0,
                },
            },
        }

    def create_weather_event(
        self,
        weather_condition: str,
        description: str,
        start_time: datetime,
        end_time: Optional[datetime] = None,
        severity: str = "normal",
        affected_node_ids: Optional[List[int]] = None,
    ) -> SpecialEvent:
        multiplier = self.event_type_config["weather"]["multipliers"].get(
            weather_condition, 1.2
        )

        before_snapshots = self._snapshot_node_states(affected_node_ids)

        event = SpecialEvent(
            event_type="weather",
            event_type_cn=self.event_type_config["weather"]["cn"],
            title=f"天气预警：{self._get_weather_name(weather_condition)}",
            description=description,
            severity=severity,
            affected_node_ids=",".join(map(str, affected_node_ids)) if affected_node_ids else None,
            weather_condition=weather_condition,
            start_time=start_time,
            end_time=end_time,
            is_active=True,
            risk_multiplier=multiplier,
        )

        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)

        self._reevaluate_risks(event, before_snapshots)

        return event

    def create_group_arrival_event(
        self,
        group_size: int,
        description: str,
        start_time: datetime,
        entry_node_id: Optional[int] = None,
        severity: str = "normal",
        affected_node_ids: Optional[List[int]] = None,
    ) -> SpecialEvent:
        size_category = self._get_group_size_category(group_size)
        multiplier = self.event_type_config["group_arrival"]["multipliers"].get(
            size_category, 1.2
        )

        title = f"团队入园：{group_size}人团队预计{start_time.strftime('%H:%M')}到达"

        before_snapshots = self._snapshot_node_states(affected_node_ids)

        event = SpecialEvent(
            event_type="group_arrival",
            event_type_cn=self.event_type_config["group_arrival"]["cn"],
            title=title,
            description=description,
            severity=severity,
            affected_node_ids=",".join(map(str, affected_node_ids)) if affected_node_ids else None,
            group_size=group_size,
            start_time=start_time,
            end_time=start_time + timedelta(hours=3),
            is_active=True,
            risk_multiplier=multiplier,
        )

        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)

        self._reevaluate_risks(event, before_snapshots)

        return event

    def create_spot_closed_event(
        self,
        closed_spot_id: int,
        description: str,
        start_time: datetime,
        end_time: Optional[datetime] = None,
        close_type: str = "temporary",
        severity: str = "high",
        affected_node_ids: Optional[List[int]] = None,
    ) -> SpecialEvent:
        closed_node = self.db.query(Node).filter(Node.id == closed_spot_id).first()
        spot_name = closed_node.name if closed_node else f"景点{closed_spot_id}"

        multiplier = self.event_type_config["spot_closed"]["multipliers"].get(
            close_type, 1.5
        )

        title = f"景点关闭：{spot_name}临时关闭"

        nearby_nodes = self._find_nearby_nodes(closed_spot_id)
        all_affected = list(set(nearby_nodes + (affected_node_ids or [])))

        before_snapshots = self._snapshot_node_states(all_affected)

        event = SpecialEvent(
            event_type="spot_closed",
            event_type_cn=self.event_type_config["spot_closed"]["cn"],
            title=title,
            description=description,
            severity=severity,
            affected_node_ids=",".join(map(str, all_affected)) if all_affected else None,
            closed_spot_id=closed_spot_id,
            start_time=start_time,
            end_time=end_time,
            is_active=True,
            risk_multiplier=multiplier,
        )

        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)

        self._reevaluate_risks(event, before_snapshots)

        return event

    def _snapshot_node_states(
        self, affected_node_ids: Optional[List[int]]
    ) -> Dict[int, Dict]:
        if affected_node_ids:
            node_ids = affected_node_ids
        else:
            active_nodes = self.db.query(Node).filter(Node.is_active == True).all()
            node_ids = [n.id for n in active_nodes]

        snapshots = {}
        now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)

        for node_id in node_ids:
            forecast = (
                self.db.query(Forecast)
                .filter(
                    Forecast.node_id == node_id,
                    Forecast.forecast_hour == now,
                )
                .order_by(Forecast.created_at.desc())
                .first()
            )

            score = forecast.predicted_crowd_score if forecast else 0.0
            level = forecast.predicted_crowd_level if forecast else "畅通"

            active_warning_count = (
                self.db.query(Warning)
                .filter(
                    Warning.node_id == node_id,
                    Warning.is_active == True,
                )
                .count()
            )

            snapshots[node_id] = {
                "score": round(score, 4),
                "level": level,
                "active_warnings": active_warning_count,
            }

        return snapshots

    def _reevaluate_risks(
        self, event: SpecialEvent, before_snapshots: Dict[int, Dict]
    ):
        new_warnings = self.warning_engine.reevaluate_with_event(event)

        for warning in new_warnings:
            warning.related_event_id = event.id

        self.db.commit()

        self._update_forecasts_with_event(event)

        all_advices = []
        for warning in new_warnings:
            if warning.is_active:
                advices = self.dispatcher.generate_dispatch_advices(warning)
                all_advices.extend(advices)

        self._record_impacts(event, before_snapshots, new_warnings, all_advices)

    def _record_impacts(
        self,
        event: SpecialEvent,
        before_snapshots: Dict[int, Dict],
        new_warnings: List[Warning],
        advices: List,
    ):
        if event.affected_node_ids:
            node_ids = [int(x) for x in event.affected_node_ids.split(",")]
        else:
            active_nodes = self.db.query(Node).filter(Node.is_active == True).all()
            node_ids = [n.id for n in active_nodes]

        event_warning_node_ids = {w.node_id for w in new_warnings}

        advice_by_node: Dict[int, List] = {}
        for advice in advices:
            nid = advice.target_node_id
            if nid is not None:
                advice_by_node.setdefault(nid, []).append(advice)

        for node_id in node_ids:
            before = before_snapshots.get(node_id, {"score": 0.0, "level": "畅通", "active_warnings": 0})

            after_forecast = (
                self.db.query(Forecast)
                .filter(
                    Forecast.node_id == node_id,
                    Forecast.forecast_hour == datetime.utcnow().replace(minute=0, second=0, microsecond=0),
                )
                .order_by(Forecast.created_at.desc())
                .first()
            )
            after_score = after_forecast.predicted_crowd_score if after_forecast else min(1.0, before["score"] * event.risk_multiplier)
            after_level = after_forecast.predicted_crowd_level if after_forecast else self._get_crowd_level(after_score)

            after_warning_count = (
                self.db.query(Warning)
                .filter(
                    Warning.node_id == node_id,
                    Warning.is_active == True,
                )
                .count()
            )

            node_advices = advice_by_node.get(node_id, [])
            advice_types = ",".join(sorted(set(a.advice_type for a in node_advices))) if node_advices else ""

            impact = EventImpact(
                event_id=event.id,
                node_id=node_id,
                congestion_before_score=before["score"],
                congestion_before_level=before["level"],
                congestion_after_score=round(after_score, 4),
                congestion_after_level=after_level,
                warnings_before_count=before["active_warnings"],
                warnings_after_count=after_warning_count,
                warnings_triggered=1 if node_id in event_warning_node_ids else 0,
                advices_generated=len(node_advices),
                advices_types=advice_types,
            )
            self.db.add(impact)

        self.db.commit()

    def _update_forecasts_with_event(self, event: SpecialEvent):
        if event.affected_node_ids:
            node_ids = [int(x) for x in event.affected_node_ids.split(",")]
        else:
            active_nodes = self.db.query(Node).filter(Node.is_active == True).all()
            node_ids = [n.id for n in active_nodes]

        now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        end_time = event.end_time or (now + timedelta(hours=4))

        forecasts = (
            self.db.query(Forecast)
            .filter(
                Forecast.node_id.in_(node_ids),
                Forecast.forecast_hour >= now,
                Forecast.forecast_hour < end_time,
            )
            .all()
        )

        for forecast in forecasts:
            adjusted_score = min(1.0, forecast.predicted_crowd_score * event.risk_multiplier)
            forecast.predicted_crowd_score = round(adjusted_score, 4)
            forecast.predicted_occupancy = round(adjusted_score, 4)
            forecast.predicted_crowd_level = self._get_crowd_level(adjusted_score)

        self.db.commit()

    def _get_crowd_level(self, score: float) -> str:
        if score < 0.3:
            return "畅通"
        elif score < 0.6:
            return "轻度拥堵"
        elif score < 0.85:
            return "中度拥堵"
        else:
            return "严重拥堵"

    def _get_weather_name(self, condition: str) -> str:
        names = {
            "foggy": "大雾",
            "rainy": "降雨",
            "heavy_rain": "暴雨",
            "snow": "降雪",
            "high_temp": "高温",
            "sunny": "晴天",
            "cloudy": "多云",
        }
        return names.get(condition, condition)

    def _get_group_size_category(self, size: int) -> str:
        if size < 50:
            return "small"
        elif size < 100:
            return "medium"
        elif size < 300:
            return "large"
        else:
            return "extra_large"

    def _find_nearby_nodes(self, closed_node_id: int, radius: int = 2) -> List[int]:
        closed_node = self.db.query(Node).filter(Node.id == closed_node_id).first()
        if not closed_node or not closed_node.area:
            return []

        nearby = (
            self.db.query(Node)
            .filter(
                Node.area == closed_node.area,
                Node.id != closed_node_id,
                Node.is_active == True,
                Node.node_type.in_(["trail", "viewpoint", "cable_car"]),
            )
            .all()
        )

        return [n.id for n in nearby]

    def get_active_events(self) -> List[Dict]:
        events = (
            self.db.query(SpecialEvent)
            .filter(SpecialEvent.is_active == True)
            .order_by(SpecialEvent.severity, SpecialEvent.start_time.desc())
            .all()
        )

        result = []
        for e in events:
            affected_nodes = []
            if e.affected_node_ids:
                node_ids = [int(x) for x in e.affected_node_ids.split(",")]
                nodes = self.db.query(Node).filter(Node.id.in_(node_ids)).all()
                affected_nodes = [{"id": n.id, "name": n.name} for n in nodes]

            result.append(
                {
                    "id": e.id,
                    "type": e.event_type,
                    "type_cn": e.event_type_cn,
                    "title": e.title,
                    "description": e.description,
                    "severity": e.severity,
                    "risk_multiplier": e.risk_multiplier,
                    "affected_nodes": affected_nodes,
                    "weather_condition": e.weather_condition,
                    "group_size": e.group_size,
                    "closed_spot_id": e.closed_spot_id,
                    "start_time": e.start_time.isoformat(),
                    "end_time": e.end_time.isoformat() if e.end_time else None,
                }
            )
        return result

    def resolve_event(self, event_id: int) -> Optional[SpecialEvent]:
        event = self.db.query(SpecialEvent).filter(SpecialEvent.id == event_id).first()
        if not event:
            return None

        event.is_active = False
        event.end_time = event.end_time or datetime.utcnow()
        event.updated_at = datetime.utcnow()

        self.db.commit()
        self.db.refresh(event)

        self._cleanup_related_warnings(event)

        return event

    def _cleanup_related_warnings(self, event: SpecialEvent):
        warnings = (
            self.db.query(Warning)
            .filter(
                Warning.related_event_id == event.id,
                Warning.is_active == True,
            )
            .all()
        )

        for warning in warnings:
            warning.related_event_id = None

        self.db.commit()

    def get_event_impact_summary(self, event_id: int) -> Dict:
        event = self.db.query(SpecialEvent).filter(SpecialEvent.id == event_id).first()
        if not event:
            return {}

        related_warnings = (
            self.db.query(Warning)
            .filter(Warning.related_event_id == event_id)
            .all()
        )

        warning_levels = {}
        for w in related_warnings:
            level = w.warning_level_cn
            warning_levels[level] = warning_levels.get(level, 0) + 1

        affected_count = (
            len(event.affected_node_ids.split(",")) if event.affected_node_ids else 0
        )

        impacts = (
            self.db.query(EventImpact)
            .filter(EventImpact.event_id == event_id)
            .all()
        )

        total_advices = sum(i.advices_generated for i in impacts)
        advice_type_set = set()
        for i in impacts:
            if i.advices_types:
                for t in i.advices_types.split(","):
                    advice_type_set.add(t)

        return {
            "event_id": event.id,
            "title": event.title,
            "risk_multiplier": event.risk_multiplier,
            "affected_nodes_count": affected_count,
            "total_warnings_generated": len(related_warnings),
            "warnings_by_level": warning_levels,
            "active_warnings": len([w for w in related_warnings if w.is_active]),
            "total_advices_generated": total_advices,
            "advice_types": sorted(advice_type_set),
        }

    def get_event_impact_detail(self, event_id: int) -> List[Dict]:
        impacts = (
            self.db.query(EventImpact)
            .filter(EventImpact.event_id == event_id)
            .all()
        )

        result = []
        for impact in impacts:
            node = self.db.query(Node).filter(Node.id == impact.node_id).first()
            result.append(
                {
                    "node_id": impact.node_id,
                    "node_name": node.name if node else "Unknown",
                    "node_type": node.node_type if node else None,
                    "before": {
                        "congestion_score": impact.congestion_before_score,
                        "congestion_level": impact.congestion_before_level,
                        "active_warnings": impact.warnings_before_count,
                    },
                    "after": {
                        "congestion_score": impact.congestion_after_score,
                        "congestion_level": impact.congestion_after_level,
                        "active_warnings": impact.warnings_after_count,
                    },
                    "delta_score": round(
                        impact.congestion_after_score - impact.congestion_before_score, 4
                    ),
                    "level_escalated": impact.congestion_after_level != impact.congestion_before_level,
                    "warnings_triggered": impact.warnings_triggered,
                    "advices_generated": impact.advices_generated,
                    "advice_types": impact.advices_types.split(",") if impact.advices_types else [],
                }
            )
        return result
