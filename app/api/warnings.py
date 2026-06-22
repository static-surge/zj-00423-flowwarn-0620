from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.api.deps import get_warning_engine, get_dispatcher
from app.services.warning_engine import WarningEngine
from app.services.dispatcher import DispatchAdvisor
from app.schemas.warning import WarningResponse, WarningResolve
from app.schemas.dispatch import DispatchResponse
from app.schemas.common import ResponseModel

router = APIRouter()


@router.post("/generate", response_model=ResponseModel)
def generate_warnings(
    look_ahead_hours: int = Query(3, description="提前多少小时预警"),
    warning_engine: WarningEngine = Depends(get_warning_engine),
    dispatcher: DispatchAdvisor = Depends(get_dispatcher),
):
    warnings = warning_engine.generate_warnings(look_ahead_hours)

    for warning in warnings:
        if warning.is_active:
            dispatcher.generate_dispatch_advices(warning)

    return ResponseModel(
        data={"warnings": len(warnings)},
        message=f"Generated {len(warnings)} warnings"
    )


@router.get("/active", response_model=ResponseModel)
def get_active_warnings(
    warning_type: Optional[str] = Query(None, description="预警类型: cable_car, trail, parking, shuttle"),
    warning_engine: WarningEngine = Depends(get_warning_engine),
):
    warnings = warning_engine.get_active_warnings(warning_type)
    return ResponseModel(data=warnings)


@router.post("/{warning_id}/resolve", response_model=ResponseModel)
def resolve_warning(
    warning_id: int,
    resolve_data: WarningResolve,
    warning_engine: WarningEngine = Depends(get_warning_engine),
):
    warning = warning_engine.resolve_warning(warning_id, resolve_data.hit_result)
    if not warning:
        raise HTTPException(status_code=404, detail=f"Warning {warning_id} not found")

    return ResponseModel(message=f"Warning resolved as {resolve_data.hit_result}")


@router.get("/{warning_id}/advices", response_model=ResponseModel)
def get_warning_advices(
    warning_id: int,
    db: Session = Depends(get_db),
):
    from app.models import DispatchAdvice, Node

    advices = (
        db.query(DispatchAdvice)
        .filter(DispatchAdvice.warning_id == warning_id)
        .order_by(DispatchAdvice.priority.desc())
        .all()
    )

    result = []
    for a in advices:
        node = db.query(Node).filter(Node.id == a.target_node_id).first() if a.target_node_id else None
        affected_nodes = []
        if a.affected_node_ids:
            affected_ids = [int(x) for x in a.affected_node_ids.split(",") if x]
            if affected_ids:
                affected_objs = db.query(Node).filter(Node.id.in_(affected_ids)).all()
                affected_nodes = [
                    {"id": n.id, "name": n.name, "type": n.node_type}
                    for n in affected_objs
                ]
        result.append({
            "id": a.id,
            "type": a.advice_type,
            "type_cn": a.advice_type_cn,
            "target_node_name": node.name if node else None,
            "title": a.title,
            "description": a.description,
            "priority": a.priority,
            "expected_effect": a.expected_effect,
            "status": a.status,
            "created_at": a.created_at.isoformat(),
            "affected_nodes": affected_nodes,
        })

    return ResponseModel(data=result)
