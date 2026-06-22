from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from sqlalchemy.orm import Session

from app.models import (
    Warning,
    Forecast,
    Node,
    PassengerFlow,
    ParkingData,
    ShuttleData,
    SpecialEvent,
)
from app.config import settings


class WarningEngine:
    def __init__(self, db: Session):
        self.db = db
        self.warning_levels = {
            "normal": {"cn": "正常", "threshold": 0.6},
            "caution": {"cn": "注意", "threshold": 0.7},
            "warning": {"cn": "预警", "threshold": 0.85},
            "danger": {"cn": "危险", "threshold": 1.0},
        }
        self.warning_templates = {
            "cable_car": {
                "caution": {
                    "title": "缆车排队预警",
                    "desc": "{name}预计排队时间超过{minutes}分钟，建议游客调整登山时间或选择步行上山。",
                },
                "warning": {
                    "title": "缆车排队严重",
                    "desc": "{name}当前排队已超过{minutes}分钟，预期{end_time}后缓解，请建议游客改乘其他交通工具。",
                },
                "danger": {
                    "title": "缆车紧急预警",
                    "desc": "{name}排队已达极限状态，预计等待{minutes}分钟以上，强烈建议游客调整行程。",
                },
            },
            "trail": {
                "caution": {
                    "title": "步道人流预警",
                    "desc": "{name}预计未来{hours}小时内人流较大，通行速度可能放缓。",
                },
                "warning": {
                    "title": "步道拥堵预警",
                    "desc": "{name}当前密度已达{occupancy}%，预计持续{hours}小时，请考虑改道。",
                },
                "danger": {
                    "title": "步道严重拥堵",
                    "desc": "{name}已达饱和状态，建议暂停进入，等待{end_time}后再前往。",
                },
            },
            "parking": {
                "caution": {
                    "title": "停车场车位紧张",
                    "desc": "{name}当前剩余车位不足{spots}个，占用率{occupancy}%，建议游客提前规划。",
                },
                "warning": {
                    "title": "停车场即将满载",
                    "desc": "{name}预计{minutes}分钟内满载，建议引导至备用停车场。",
                },
                "danger": {
                    "title": "停车场已满",
                    "desc": "{name}已完全满载，入口排队{queue}辆车，请立即分流。",
                },
            },
            "shuttle": {
                "caution": {
                    "title": "摆渡车运力紧张",
                    "desc": "{name}站点候车人数{waiting}人，平均等待{wait_min}分钟，建议增加班次。",
                },
                "warning": {
                    "title": "摆渡车不足预警",
                    "desc": "{name}站点候车人数已达{waiting}人，运力缺口{shortage}%，需加车支援。",
                },
                "danger": {
                    "title": "摆渡车严重不足",
                    "desc": "{name}站点候车人数超过{waiting}人，平均等待{wait_min}分钟，请紧急调度车辆。",
                },
            },
        }

    def generate_warnings(
        self, look_ahead_hours: int = 3
    ) -> List[Warning]:
        active_nodes = self.db.query(Node).filter(Node.is_active == True).all()
        candidate_warnings = []

        for node in active_nodes:
            node_warnings = self._check_node_warnings(node.id, node.node_type, look_ahead_hours)
            candidate_warnings.extend(node_warnings)

        aggregated_warnings = self._aggregate_warnings(candidate_warnings)
        return aggregated_warnings

    def _aggregate_warnings(self, candidate_warnings: List[Warning]) -> List[Warning]:
        if len(candidate_warnings) <= 1:
            return candidate_warnings

        area_groups = {}
        single_warnings = []

        for w in candidate_warnings:
            node = self.db.query(Node).filter(Node.id == w.node_id).first()
            if not node:
                single_warnings.append(w)
                continue

            key = (node.area, w.warning_type, w.warning_level)
            if key not in area_groups:
                area_groups[key] = []
            area_groups[key].append((w, node))

        result = []
        for key, group in area_groups.items():
            if len(group) == 1:
                result.append(group[0][0])
            else:
                aggregated = self._merge_group_warnings(key, group)
                if aggregated:
                    for orig_w, _ in group:
                        if orig_w.id and not orig_w.is_aggregated:
                            self._deactivate_single_warning(orig_w)
                    result.append(aggregated)

        result.extend(single_warnings)
        return result

    def _merge_group_warnings(self, key: Tuple, group: List[Tuple[Warning, Node]]) -> Optional[Warning]:
        area, warning_type, warning_level = key
        warnings_list = [w for w, _ in group]
        nodes_list = [n for _, n in group]

        existing_agg = self._find_existing_aggregated_warning(area, warning_type, warning_level)
        if existing_agg:
            self._update_aggregated_warning(existing_agg, warnings_list, nodes_list)
            return existing_agg

        primary_node = max(nodes_list, key=lambda n: n.capacity)
        primary_warning = next(w for w, n in group if n.id == primary_node.id)

        node_ids = [n.id for n in nodes_list]
        node_names = [n.name for n in nodes_list]

        template = self.warning_templates.get(warning_type, {}).get(warning_level, {})
        if not template:
            return None

        title = self._build_aggregated_title(template["title"], node_names, warning_level)
        description = self._build_aggregated_description(template["desc"], node_names, warnings_list, nodes_list, warning_type)

        max_crowd_score = max(w.crowd_score for w in warnings_list)
        max_duration = max(w.expected_duration_minutes for w in warnings_list)
        avg_score = sum(w.crowd_score for w in warnings_list) / len(warnings_list)

        warning = Warning(
            warning_type=warning_type,
            node_id=primary_node.id,
            warning_level=warning_level,
            warning_level_cn=self.warning_levels[warning_level]["cn"],
            title=title,
            description=description,
            crowd_score=round(max_crowd_score, 4),
            expected_duration_minutes=max_duration,
            start_time=min(w.start_time for w in warnings_list),
            is_active=True,
            is_aggregated=True,
            aggregated_node_ids=",".join(str(nid) for nid in node_ids),
        )

        self.db.add(warning)
        self.db.commit()
        self.db.refresh(warning)
        return warning

    def _find_existing_aggregated_warning(self, area: str, warning_type: str, warning_level: str) -> Optional[Warning]:
        now = datetime.utcnow()
        recent = now - timedelta(hours=2)

        all_agg = (
            self.db.query(Warning)
            .filter(
                Warning.is_aggregated == True,
                Warning.warning_type == warning_type,
                Warning.warning_level == warning_level,
                Warning.is_active == True,
                Warning.created_at >= recent,
            )
            .all()
        )

        for w in all_agg:
            if not w.aggregated_node_ids:
                continue
            node_ids = [int(x) for x in w.aggregated_node_ids.split(",") if x]
            for nid in node_ids:
                node = self.db.query(Node).filter(Node.id == nid).first()
                if node and node.area == area:
                    return w
        return None

    def _update_aggregated_warning(self, warning: Warning, new_warnings: List[Warning], nodes_list: List[Node]):
        existing_ids = set()
        if warning.aggregated_node_ids:
            existing_ids = set(int(x) for x in warning.aggregated_node_ids.split(",") if x)
        new_ids = set(n.id for n in nodes_list)
        merged_ids = existing_ids | new_ids

        if merged_ids == existing_ids:
            return

        all_nodes = (
            self.db.query(Node).filter(Node.id.in_(list(merged_ids))).all()
        )
        node_names = [n.name for n in all_nodes]

        max_score = max([warning.crowd_score] + [w.crowd_score for w in new_warnings])
        max_duration = max([warning.expected_duration_minutes] + [w.expected_duration_minutes for w in new_warnings])

        template = self.warning_templates.get(warning.warning_type, {}).get(warning.warning_level, {})
        if template:
            warning.title = self._build_aggregated_title(template["title"], node_names, warning.warning_level)

        warning.crowd_score = round(max_score, 4)
        warning.expected_duration_minutes = max_duration
        warning.aggregated_node_ids = ",".join(str(nid) for nid in merged_ids)
        warning.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(warning)

    def _deactivate_single_warning(self, warning: Warning):
        warning.is_active = False
        warning.end_time = datetime.utcnow()
        warning.updated_at = datetime.utcnow()
        self.db.commit()

    def _build_aggregated_title(self, base_title: str, node_names: List[str], warning_level: str) -> str:
        count = len(node_names)
        level_cn = self.warning_levels[warning_level]["cn"]
        if count <= 3:
            names_str = "、".join(node_names)
            return f"【{count}处】{level_cn}：{names_str}"
        else:
            names_str = "、".join(node_names[:3])
            return f"【{count}处】{level_cn}：{names_str}等{count}处"

    def _build_aggregated_description(
        self,
        base_desc: str,
        node_names: List[str],
        warnings_list: List[Warning],
        nodes_list: List[Node],
        warning_type: str,
    ) -> str:
        count = len(node_names)
        names_str = "、".join(node_names)
        max_score = max(w.crowd_score for w in warnings_list)

        type_desc_map = {
            "cable_car": f"{names_str}共{count}处缆车预计同时出现高负荷，最高密度达{int(max_score * 100)}%。",
            "trail": f"{names_str}共{count}处步道/观景台预计同时拥堵，最高密度达{int(max_score * 100)}%。",
            "parking": f"{names_str}共{count}处停车场车位同时紧张，最高占用率达{int(max_score * 100)}%。",
            "shuttle": f"{names_str}共{count}处摆渡车站点运力同时不足，最高候车密度达{int(max_score * 100)}%。",
        }
        prefix = type_desc_map.get(warning_type, f"{names_str}共{count}处节点同时预警。")
        return prefix + " 请运营人员统筹协调处置。"

    def _check_node_warnings(
        self, node_id: int, node_type: str, look_ahead_hours: int
    ) -> List[Warning]:
        warnings = []
        now = datetime.utcnow()

        current_forecast = self._get_current_forecast(node_id)
        if not current_forecast:
            return warnings

        max_score, max_hour = self._get_max_forecast_score(node_id, look_ahead_hours)
        crowd_score = max(current_forecast.predicted_crowd_score, max_score)

        warning_type = self._map_node_type_to_warning(node_type)
        if not warning_type:
            return warnings

        warning_level = self._determine_warning_level(crowd_score, warning_type)
        if warning_level == "normal":
            return warnings

        existing_warning = self._get_existing_active_warning(node_id, warning_type)
        if existing_warning:
            if existing_warning.warning_level == warning_level:
                return warnings
            else:
                self._update_existing_warning(existing_warning, warning_level, crowd_score)
                return [existing_warning]

        warning = self._create_warning(
            node_id,
            warning_type,
            warning_level,
            crowd_score,
            max_hour,
        )
        if warning:
            warnings.append(warning)

        return warnings

    def _map_node_type_to_warning(self, node_type: str) -> Optional[str]:
        mapping = {
            "cable_car": "cable_car",
            "trail": "trail",
            "viewpoint": "trail",
            "parking": "parking",
            "shuttle_stop": "shuttle",
        }
        return mapping.get(node_type)

    def _get_current_forecast(self, node_id: int) -> Optional[Forecast]:
        now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        return (
            self.db.query(Forecast)
            .filter(
                Forecast.node_id == node_id,
                Forecast.forecast_hour == now,
            )
            .order_by(Forecast.created_at.desc())
            .first()
        )

    def _get_max_forecast_score(
        self, node_id: int, hours: int
    ) -> Tuple[float, datetime]:
        now = datetime.utcnow().replace(minute=0, second=0, microsecond=0)
        end_time = now + timedelta(hours=hours)

        forecasts = (
            self.db.query(Forecast)
            .filter(
                Forecast.node_id == node_id,
                Forecast.forecast_hour >= now,
                Forecast.forecast_hour < end_time,
            )
            .all()
        )

        if not forecasts:
            return 0.0, now

        max_forecast = max(forecasts, key=lambda f: f.predicted_crowd_score)
        return max_forecast.predicted_crowd_score, max_forecast.forecast_hour

    def _determine_warning_level(
        self, crowd_score: float, warning_type: str
    ) -> str:
        if warning_type == "cable_car":
            if crowd_score >= 0.9:
                return "danger"
            elif crowd_score >= 0.8:
                return "warning"
            elif crowd_score >= 0.65:
                return "caution"
        elif warning_type == "trail":
            if crowd_score >= 0.9:
                return "danger"
            elif crowd_score >= 0.75:
                return "warning"
            elif crowd_score >= 0.6:
                return "caution"
        elif warning_type == "parking":
            parking_data = self._get_latest_parking_data()
            if parking_data:
                occupancy = parking_data.occupancy_rate
                if occupancy >= 0.98:
                    return "danger"
                elif occupancy >= 0.9:
                    return "warning"
                elif occupancy >= 0.75:
                    return "caution"
        elif warning_type == "shuttle":
            shuttle_data = self._get_latest_shuttle_data()
            if shuttle_data:
                load_rate = shuttle_data.load_rate
                waiting = shuttle_data.waiting_passengers
                if load_rate >= 0.95 or waiting >= 100:
                    return "danger"
                elif load_rate >= 0.85 or waiting >= 50:
                    return "warning"
                elif load_rate >= 0.7 or waiting >= 20:
                    return "caution"

        return "normal"

    def _get_latest_parking_data(self) -> Optional[ParkingData]:
        return (
            self.db.query(ParkingData)
            .order_by(ParkingData.timestamp.desc())
            .first()
        )

    def _get_latest_shuttle_data(self) -> Optional[ShuttleData]:
        return (
            self.db.query(ShuttleData)
            .order_by(ShuttleData.timestamp.desc())
            .first()
        )

    def _get_existing_active_warning(
        self, node_id: int, warning_type: str
    ) -> Optional[Warning]:
        return (
            self.db.query(Warning)
            .filter(
                Warning.node_id == node_id,
                Warning.warning_type == warning_type,
                Warning.is_active == True,
            )
            .order_by(Warning.created_at.desc())
            .first()
        )

    def _update_existing_warning(
        self, warning: Warning, new_level: str, crowd_score: float
    ):
        warning.warning_level = new_level
        warning.warning_level_cn = self.warning_levels[new_level]["cn"]
        warning.crowd_score = crowd_score
        warning.updated_at = datetime.utcnow()
        self.db.commit()
        self.db.refresh(warning)

    def _create_warning(
        self,
        node_id: int,
        warning_type: str,
        warning_level: str,
        crowd_score: float,
        peak_hour: datetime,
    ) -> Optional[Warning]:
        node = self.db.query(Node).filter(Node.id == node_id).first()
        if not node:
            return None

        template = self.warning_templates.get(warning_type, {}).get(warning_level, {})
        if not template:
            return None

        context = self._build_warning_context(node, warning_type, crowd_score, peak_hour)
        title = template["title"]
        description = template["desc"].format(**context)

        expected_duration = self._estimate_duration(warning_type, warning_level, crowd_score)

        warning = Warning(
            warning_type=warning_type,
            node_id=node_id,
            warning_level=warning_level,
            warning_level_cn=self.warning_levels[warning_level]["cn"],
            title=title,
            description=description,
            crowd_score=round(crowd_score, 4),
            expected_duration_minutes=expected_duration,
            start_time=datetime.utcnow(),
            is_active=True,
        )

        self.db.add(warning)
        self.db.commit()
        self.db.refresh(warning)

        return warning

    def _build_warning_context(
        self,
        node: Node,
        warning_type: str,
        crowd_score: float,
        peak_hour: datetime,
    ) -> Dict:
        context = {
            "name": node.name,
            "hours": 2,
            "minutes": 30,
            "occupancy": int(crowd_score * 100),
            "end_time": (peak_hour + timedelta(hours=2)).strftime("%H:%M"),
            "spots": max(0, int(node.capacity * (1 - crowd_score))),
            "queue": int(crowd_score * 20),
            "waiting": int(crowd_score * 80),
            "wait_min": int(crowd_score * 40),
            "shortage": int((crowd_score - 0.7) * 100),
        }

        if warning_type == "parking":
            parking_data = (
                self.db.query(ParkingData)
                .filter(ParkingData.node_id == node.id)
                .order_by(ParkingData.timestamp.desc())
                .first()
            )
            if parking_data:
                context["spots"] = parking_data.available_spots
                context["occupancy"] = int(parking_data.occupancy_rate * 100)
                context["queue"] = parking_data.queue_length

        if warning_type == "shuttle":
            shuttle_data = (
                self.db.query(ShuttleData)
                .filter(ShuttleData.stop_node_id == node.id)
                .order_by(ShuttleData.timestamp.desc())
                .first()
            )
            if shuttle_data:
                context["waiting"] = shuttle_data.waiting_passengers
                context["wait_min"] = int(shuttle_data.avg_wait_minutes)

        return context

    def _estimate_duration(
        self, warning_type: str, warning_level: str, crowd_score: float
    ) -> int:
        base_durations = {
            "cable_car": {"caution": 45, "warning": 90, "danger": 150},
            "trail": {"caution": 60, "warning": 120, "danger": 180},
            "parking": {"caution": 30, "warning": 60, "danger": 120},
            "shuttle": {"caution": 40, "warning": 80, "danger": 120},
        }
        base = base_durations.get(warning_type, {}).get(warning_level, 60)
        score_multiplier = 1.0 + (crowd_score - 0.7) * 2
        return int(base * max(0.5, score_multiplier))

    def get_active_warnings(
        self, warning_type: Optional[str] = None
    ) -> List[Dict]:
        query = self.db.query(Warning).filter(Warning.is_active == True)

        if warning_type:
            query = query.filter(Warning.warning_type == warning_type)

        warnings = query.order_by(Warning.warning_level, Warning.created_at.desc()).all()

        result = []
        for w in warnings:
            node = self.db.query(Node).filter(Node.id == w.node_id).first()
            aggregated_nodes = []
            if w.is_aggregated and w.aggregated_node_ids:
                node_ids = [int(x) for x in w.aggregated_node_ids.split(",") if x]
                agg_nodes = self.db.query(Node).filter(Node.id.in_(node_ids)).all()
                aggregated_nodes = [
                    {"id": n.id, "name": n.name, "type": n.node_type}
                    for n in agg_nodes
                ]
            result.append(
                {
                    "id": w.id,
                    "type": w.warning_type,
                    "type_cn": self._get_type_cn(w.warning_type),
                    "level": w.warning_level,
                    "level_cn": w.warning_level_cn,
                    "node_id": w.node_id,
                    "node_name": node.name if node else "Unknown",
                    "title": w.title,
                    "description": w.description,
                    "crowd_score": w.crowd_score,
                    "expected_duration": w.expected_duration_minutes,
                    "start_time": w.start_time.isoformat(),
                    "is_aggregated": w.is_aggregated or False,
                    "aggregated_nodes": aggregated_nodes,
                }
            )
        return result

    def _get_type_cn(self, warning_type: str) -> str:
        mapping = {
            "cable_car": "缆车",
            "trail": "步道/观景台",
            "parking": "停车场",
            "shuttle": "摆渡车",
        }
        return mapping.get(warning_type, warning_type)

    def resolve_warning(self, warning_id: int, hit_result: str = "hit") -> Optional[Warning]:
        warning = self.db.query(Warning).filter(Warning.id == warning_id).first()
        if not warning:
            return None

        warning.is_active = False
        warning.end_time = datetime.utcnow()
        warning.is_verified = True
        warning.hit_result = hit_result
        warning.updated_at = datetime.utcnow()

        if warning.is_aggregated and warning.aggregated_node_ids:
            node_ids = [int(x) for x in warning.aggregated_node_ids.split(",") if x]
            for nid in node_ids:
                related = (
                    self.db.query(Warning)
                    .filter(
                        Warning.node_id == nid,
                        Warning.warning_type == warning.warning_type,
                        Warning.is_active == True,
                        Warning.id != warning.id,
                    )
                    .all()
                )
                for rw in related:
                    rw.is_active = False
                    rw.end_time = datetime.utcnow()
                    rw.is_verified = True
                    rw.hit_result = hit_result
                    rw.updated_at = datetime.utcnow()

        self.db.commit()
        self.db.refresh(warning)
        return warning

    def reevaluate_with_event(
        self, event: SpecialEvent, look_ahead_hours: int = 4
    ) -> List[Warning]:
        if event.affected_node_ids:
            node_ids = [int(x) for x in event.affected_node_ids.split(",")]
        else:
            active_nodes = self.db.query(Node).filter(Node.is_active == True).all()
            node_ids = [n.id for n in active_nodes]

        new_warnings = []
        for node_id in node_ids:
            node = self.db.query(Node).filter(Node.id == node_id).first()
            if not node:
                continue

            warning_type = self._map_node_type_to_warning(node.node_type)
            if not warning_type:
                continue

            forecast = self._get_current_forecast(node_id)
            base_score = forecast.predicted_crowd_score if forecast else 0.5
            adjusted_score = min(1.0, base_score * event.risk_multiplier)

            warning_level = self._determine_warning_level(adjusted_score, warning_type)
            if warning_level == "normal":
                continue

            existing = self._get_existing_active_warning(node_id, warning_type)
            if existing and existing.warning_level != warning_level:
                self._update_existing_warning(existing, warning_level, adjusted_score)
                new_warnings.append(existing)
            elif not existing:
                warning = self._create_warning(
                    node_id,
                    warning_type,
                    warning_level,
                    adjusted_score,
                    datetime.utcnow() + timedelta(hours=1),
                )
                if warning:
                    warning.related_event_id = event.id
                    self.db.commit()
                    self.db.refresh(warning)
                    new_warnings.append(warning)

        return new_warnings
