from datetime import datetime, timedelta
from typing import List, Dict, Optional
from sqlalchemy.orm import Session

from app.models import DispatchAdvice, Warning, Node, Forecast, ParkingData, ShuttleData


class DispatchAdvisor:
    def __init__(self, db: Session):
        self.db = db
        self.advice_templates = {
            "add_shuttle": {
                "cn": "加车",
                "priority": 3,
                "title": "增加{route}线摆渡车班次",
                "desc": "{warning_node}候车人数已达{waiting}人，建议在{time_window}内增加{count}个班次，预计可减少{reduction}分钟等待时间。",
                "effect": "预计可提升运力{capacity}%，缓解候车压力",
            },
            "redirect": {
                "cn": "分流",
                "priority": 4,
                "title": "引导游客从{from_node}分流至{to_node}",
                "desc": "{from_node}当前密度{occupancy}%，预计持续{duration}小时。建议在{locations}设置分流引导，引导游客前往{to_node}。",
                "effect": "预计可减少{from_node}客流{diversion_pct}%，转移{diversion_count}人",
            },
            "delay_entry": {
                "cn": "延迟入园",
                "priority": 5,
                "title": "建议{group}延迟至{delay_time}后入园",
                "desc": "预计{peak_time}为入园高峰时段，{node}区域将出现{level}拥堵。建议已预约的{count}名游客延迟至{delay_time}后入园。",
                "effect": "可削减{reduction_pct}%高峰客流，缩短{wait_reduction}分钟排队时间",
            },
            "route_change": {
                "cn": "换路线",
                "priority": 3,
                "title": "建议游客更换登山路线",
                "desc": "{current_route}预计{hours}小时内{level}拥堵。建议通过{app}和现场广播引导游客选择{alt_route}路线。",
                "effect": "预计分流{percentage}%游客，减少{minutes}分钟行程时间",
            },
        }

    def generate_dispatch_advices(
        self, warning: Warning
    ) -> List[DispatchAdvice]:
        if not warning or not warning.is_active:
            return []

        existing_count = (
            self.db.query(DispatchAdvice)
            .filter(
                DispatchAdvice.warning_id == warning.id,
                DispatchAdvice.status == "pending",
            )
            .count()
        )
        if existing_count > 0:
            return []

        affected_node_ids = self._get_affected_node_ids(warning)

        advices = []

        if warning.warning_type == "cable_car":
            advices.extend(self._generate_cable_car_advices(warning, affected_node_ids))
        elif warning.warning_type == "trail":
            advices.extend(self._generate_trail_advices(warning, affected_node_ids))
        elif warning.warning_type == "parking":
            advices.extend(self._generate_parking_advices(warning, affected_node_ids))
        elif warning.warning_type == "shuttle":
            advices.extend(self._generate_shuttle_advices(warning, affected_node_ids))

        for advice in advices:
            advice.affected_node_ids = ",".join(str(nid) for nid in affected_node_ids)
            self.db.add(advice)
        self.db.commit()

        for advice in advices:
            self.db.refresh(advice)

        return advices

    def _get_affected_node_ids(self, warning: Warning) -> List[int]:
        if warning.is_aggregated and warning.aggregated_node_ids:
            return [int(x) for x in warning.aggregated_node_ids.split(",") if x]
        return [warning.node_id]

    def _get_affected_node_names(self, node_ids: List[int]) -> List[str]:
        if not node_ids:
            return []
        nodes = self.db.query(Node).filter(Node.id.in_(node_ids)).all()
        return [n.name for n in nodes]

    def _format_nodes_display(self, node_names: List[str], max_show: int = 3) -> str:
        if len(node_names) <= max_show:
            return "、".join(node_names)
        return f"{'、'.join(node_names[:max_show])}等{len(node_names)}处"

    def _generate_cable_car_advices(self, warning: Warning, affected_node_ids: List[int]) -> List[DispatchAdvice]:
        advices = []
        node = self.db.query(Node).filter(Node.id == warning.node_id).first()
        if not node:
            return advices

        affected_names = self._get_affected_node_names(affected_node_ids)
        nodes_display = self._format_nodes_display(affected_names)
        severity = warning.warning_level

        if severity in ["warning", "danger"]:
            alt_trail = self._find_alternative_trail(node.area)
            if alt_trail:
                context = {
                    "current_route": nodes_display,
                    "alt_route": alt_trail.name,
                    "hours": 3,
                    "level": warning.warning_level_cn,
                    "app": "黄山旅游APP",
                    "percentage": min(30, int(warning.crowd_score * 30)),
                    "minutes": 20,
                }
                advice = self._create_advice(
                    warning,
                    "route_change",
                    context,
                    alt_trail.id,
                )
                advices.append(advice)

        if severity == "danger":
            delay_context = {
                "group": "团队游客",
                "delay_time": (datetime.utcnow() + timedelta(hours=2)).strftime("%H:%M"),
                "peak_time": (datetime.utcnow() + timedelta(hours=1)).strftime("%H:%M"),
                "node": nodes_display,
                "level": warning.warning_level_cn,
                "count": int(warning.crowd_score * 500),
                "reduction_pct": 25,
                "wait_reduction": 45,
            }
            advice = self._create_advice(warning, "delay_entry", delay_context, node.id)
            advices.append(advice)

        return advices

    def _generate_trail_advices(self, warning: Warning, affected_node_ids: List[int]) -> List[DispatchAdvice]:
        advices = []
        node = self.db.query(Node).filter(Node.id == warning.node_id).first()
        if not node:
            return advices

        affected_names = self._get_affected_node_names(affected_node_ids)
        nodes_display = self._format_nodes_display(affected_names)
        total_capacity = sum(
            n.capacity for n in self.db.query(Node).filter(Node.id.in_(affected_node_ids)).all()
        )
        severity = warning.warning_level

        exclude_ids = affected_node_ids if warning.is_aggregated else [node.id]
        alt_node = self._find_alternative_viewpoint(node.area, exclude_ids)
        if alt_node and severity in ["warning", "danger"]:
            diversion_pct = min(40, int(warning.crowd_score * 45))
            diversion_count = int(total_capacity * warning.crowd_score * diversion_pct / 100)

            redirect_context = {
                "from_node": nodes_display,
                "to_node": alt_node.name,
                "occupancy": int(warning.crowd_score * 100),
                "duration": 2,
                "locations": "主要分叉路口、观景台入口",
                "diversion_pct": diversion_pct,
                "diversion_count": diversion_count,
            }
            advice = self._create_advice(
                warning, "redirect", redirect_context, alt_node.id
            )
            advices.append(advice)

        if severity == "danger":
            route_context = {
                "current_route": nodes_display,
                "alt_route": self._get_alternative_route_name(node.area),
                "hours": 2,
                "level": warning.warning_level_cn,
                "app": "黄山旅游APP及现场指示牌",
                "percentage": 35,
                "minutes": 25,
            }
            advice = self._create_advice(warning, "route_change", route_context, node.id)
            advices.append(advice)

        return advices

    def _find_alternative_viewpoint(self, area: str, exclude_ids: List[int]) -> Optional[Node]:
        return (
            self.db.query(Node)
            .filter(
                Node.node_type.in_(["viewpoint", "trail"]),
                Node.area == area,
                Node.id.notin_(exclude_ids),
                Node.is_active == True,
            )
            .order_by(Node.capacity.desc())
            .first()
        )

    def _generate_parking_advices(self, warning: Warning, affected_node_ids: List[int]) -> List[DispatchAdvice]:
        advices = []
        node = self.db.query(Node).filter(Node.id == warning.node_id).first()
        if not node:
            return advices

        affected_names = self._get_affected_node_names(affected_node_ids)
        nodes_display = self._format_nodes_display(affected_names)
        total_capacity = sum(
            n.capacity for n in self.db.query(Node).filter(Node.id.in_(affected_node_ids)).all()
        )
        severity = warning.warning_level

        latest_parking_data = (
            self.db.query(ParkingData)
            .filter(ParkingData.node_id.in_(affected_node_ids))
            .order_by(ParkingData.timestamp.desc())
            .first()
        )

        exclude_ids = affected_node_ids if warning.is_aggregated else [node.id]
        alt_parking = self._find_alternative_parking(node.area, exclude_ids)

        if alt_parking and severity in ["warning", "danger"]:
            occupancy_rate = latest_parking_data.occupancy_rate if latest_parking_data else warning.crowd_score
            redirect_context = {
                "from_node": nodes_display,
                "to_node": alt_parking.name,
                "occupancy": int(occupancy_rate * 100),
                "duration": 3,
                "locations": "景区入口、主要道路交叉口",
                "diversion_pct": min(50, int(warning.crowd_score * 55)),
                "diversion_count": int(total_capacity * 0.3),
            }
            advice = self._create_advice(
                warning, "redirect", redirect_context, alt_parking.id
            )
            advices.append(advice)

        if severity == "danger":
            delay_context = {
                "group": "自驾游客",
                "delay_time": (datetime.utcnow() + timedelta(hours=3)).strftime("%H:%M"),
                "peak_time": (datetime.utcnow() + timedelta(minutes=30)).strftime("%H:%M"),
                "node": nodes_display,
                "level": warning.warning_level_cn,
                "count": 200,
                "reduction_pct": 30,
                "wait_reduction": 60,
            }
            advice = self._create_advice(warning, "delay_entry", delay_context, node.id)
            advices.append(advice)

        return advices

    def _find_alternative_parking(self, area: str, exclude_ids: List[int]) -> Optional[Node]:
        return (
            self.db.query(Node)
            .filter(
                Node.node_type == "parking",
                Node.area == area,
                Node.id.notin_(exclude_ids),
                Node.is_active == True,
            )
            .order_by(Node.capacity.desc())
            .first()
        )

    def _generate_shuttle_advices(self, warning: Warning, affected_node_ids: List[int]) -> List[DispatchAdvice]:
        advices = []
        node = self.db.query(Node).filter(Node.id == warning.node_id).first()
        if not node:
            return advices

        affected_names = self._get_affected_node_names(affected_node_ids)
        nodes_display = self._format_nodes_display(affected_names)
        severity = warning.warning_level

        shuttle_data = (
            self.db.query(ShuttleData)
            .filter(ShuttleData.stop_node_id.in_(affected_node_ids))
            .order_by(ShuttleData.timestamp.desc())
            .first()
        )

        total_waiting = 0
        for nid in affected_node_ids:
            sd = (
                self.db.query(ShuttleData)
                .filter(ShuttleData.stop_node_id == nid)
                .order_by(ShuttleData.timestamp.desc())
                .first()
            )
            total_waiting += sd.waiting_passengers if sd else int(warning.crowd_score * 80)

        waiting = total_waiting if total_waiting > 0 else int(warning.crowd_score * 80)
        route_id = shuttle_data.route_id if shuttle_data else "主线路"

        extra_buses = max(1, int(warning.crowd_score * 5 * len(affected_node_ids)))
        capacity_boost = int(warning.crowd_score * 40)
        wait_reduction = int(warning.crowd_score * 20)

        shuttle_context = {
            "route": route_id,
            "warning_node": nodes_display,
            "waiting": waiting,
            "time_window": "2小时",
            "count": extra_buses,
            "reduction": wait_reduction,
            "capacity": capacity_boost,
        }
        advice = self._create_advice(warning, "add_shuttle", shuttle_context, node.id)
        advices.append(advice)

        if severity in ["warning", "danger"]:
            exclude_ids = affected_node_ids if warning.is_aggregated else [node.id]
            alt_stop = self._find_alternative_shuttle_stop(node.area, exclude_ids)
            if alt_stop:
                redirect_context = {
                    "from_node": nodes_display,
                    "to_node": alt_stop.name,
                    "occupancy": int(warning.crowd_score * 100),
                    "duration": 2,
                    "locations": "站点入口、换乘通道",
                    "diversion_pct": min(40, int(warning.crowd_score * 45)),
                    "diversion_count": int(waiting * 0.4),
                }
                advice = self._create_advice(
                    warning, "redirect", redirect_context, alt_stop.id
                )
                advices.append(advice)

        return advices

    def _find_alternative_shuttle_stop(self, area: str, exclude_ids: List[int]) -> Optional[Node]:
        return (
            self.db.query(Node)
            .filter(
                Node.node_type == "shuttle_stop",
                Node.area == area,
                Node.id.notin_(exclude_ids),
                Node.is_active == True,
            )
            .first()
        )

    def _create_advice(
        self,
        warning: Warning,
        advice_type: str,
        context: Dict,
        target_node_id: Optional[int] = None,
    ) -> DispatchAdvice:
        template = self.advice_templates.get(advice_type, {})
        title = template.get("title", "").format(**context)
        description = template.get("desc", "").format(**context)
        expected_effect = template.get("effect", "").format(**context)

        priority = template.get("priority", 1)
        if warning.warning_level == "danger":
            priority = min(5, priority + 1)
        elif warning.warning_level == "warning":
            priority = min(5, priority)

        return DispatchAdvice(
            warning_id=warning.id,
            advice_type=advice_type,
            advice_type_cn=template.get("cn", advice_type),
            target_node_id=target_node_id,
            title=title,
            description=description,
            priority=priority,
            expected_effect=expected_effect,
            status="pending",
        )

    def _find_alternative_trail(self, area: str) -> Optional[Node]:
        return (
            self.db.query(Node)
            .filter(
                Node.node_type == "trail",
                Node.area == area,
                Node.is_active == True,
            )
            .order_by(Node.capacity.desc())
            .first()
        )

    def _get_alternative_route_name(self, area: str) -> str:
        alternatives = {
            "前山": "慈光阁-半山寺-玉屏楼路线",
            "后山": "云谷寺-白鹅岭-始信峰路线",
            "西海": "排云亭-西海大峡谷-地轨缆车路线",
        }
        return alternatives.get(area, "其他游览路线")

    def execute_dispatch(self, advice_id: int, executor: str) -> Optional[DispatchAdvice]:
        advice = self.db.query(DispatchAdvice).filter(DispatchAdvice.id == advice_id).first()
        if not advice:
            return None

        advice.status = "accepted"
        advice.executor = executor
        advice.executed_at = datetime.utcnow()
        if advice.created_at:
            wait_time = (datetime.utcnow() - advice.created_at).total_seconds() / 60
            advice.response_minutes = round(wait_time, 2)

        self.db.commit()
        self.db.refresh(advice)
        return advice

    def update_diversion_count(self, advice_id: int, count: int) -> Optional[DispatchAdvice]:
        advice = self.db.query(DispatchAdvice).filter(DispatchAdvice.id == advice_id).first()
        if not advice:
            return None

        advice.diversion_count = count
        advice.status = "executed"
        advice.updated_at = datetime.utcnow()

        self.db.commit()
        self.db.refresh(advice)
        return advice

    def get_pending_advices(self) -> List[Dict]:
        advices = (
            self.db.query(DispatchAdvice)
            .filter(DispatchAdvice.status == "pending")
            .order_by(DispatchAdvice.priority.desc(), DispatchAdvice.created_at)
            .all()
        )

        result = []
        for a in advices:
            warning = self.db.query(Warning).filter(Warning.id == a.warning_id).first()
            node = self.db.query(Node).filter(Node.id == a.target_node_id).first() if a.target_node_id else None

            affected_nodes = []
            if a.affected_node_ids:
                affected_ids = [int(x) for x in a.affected_node_ids.split(",") if x]
                if affected_ids:
                    affected_objs = self.db.query(Node).filter(Node.id.in_(affected_ids)).all()
                    affected_nodes = [
                        {"id": n.id, "name": n.name, "type": n.node_type}
                        for n in affected_objs
                    ]

            result.append(
                {
                    "id": a.id,
                    "warning_id": a.warning_id,
                    "type": a.advice_type,
                    "type_cn": a.advice_type_cn,
                    "target_node_id": a.target_node_id,
                    "target_node_name": node.name if node else None,
                    "related_warning": warning.title if warning else None,
                    "title": a.title,
                    "description": a.description,
                    "priority": a.priority,
                    "expected_effect": a.expected_effect,
                    "created_at": a.created_at.isoformat(),
                    "affected_nodes": affected_nodes,
                }
            )
        return result

    def reject_dispatch(self, advice_id: int) -> Optional[DispatchAdvice]:
        advice = self.db.query(DispatchAdvice).filter(DispatchAdvice.id == advice_id).first()
        if not advice:
            return None

        advice.status = "rejected"
        advice.updated_at = datetime.utcnow()

        self.db.commit()
        self.db.refresh(advice)
        return advice
