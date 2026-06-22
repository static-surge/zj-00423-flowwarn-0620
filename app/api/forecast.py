from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.api.deps import get_predictor
from app.services.predictor import CrowdPredictor
from app.schemas.warning import ForecastResponse
from app.schemas.common import ResponseModel
from app.models import Node

router = APIRouter()


@router.post("/node/{node_id}", response_model=ResponseModel)
def run_forecast(
    node_id: int,
    forecast_hours: int = Query(24, description="预测小时数"),
    predictor: CrowdPredictor = Depends(get_predictor),
):
    forecasts = predictor.predict_node_crowd(node_id, forecast_hours)

    result = []
    for f in forecasts:
        node = predictor.db.query(Node).filter(Node.id == f.node_id).first()
        result.append({
            "node_id": f.node_id,
            "node_name": node.name if node else None,
            "forecast_hour": f.forecast_hour.isoformat(),
            "horizon": f.forecast_horizon,
            "predicted_crowd_level": f.predicted_crowd_level,
            "predicted_crowd_score": f.predicted_crowd_score,
            "predicted_passenger_count": f.predicted_passenger_count,
            "confidence": f.confidence,
        })

    return ResponseModel(data=result, message=f"Generated {len(forecasts)} forecasts")


@router.post("/all", response_model=ResponseModel)
def run_forecast_all(
    forecast_hours: int = Query(24, description="预测小时数"),
    predictor: CrowdPredictor = Depends(get_predictor),
):
    all_forecasts = predictor.predict_all_nodes(forecast_hours)
    total = sum(len(f) for f in all_forecasts.values())
    return ResponseModel(data={"nodes": len(all_forecasts), "total_forecasts": total},
                        message=f"Generated forecasts for {len(all_forecasts)} nodes")


@router.get("/summary", response_model=ResponseModel)
def get_forecast_summary(
    node_id: Optional[int] = Query(None, description="节点ID（可选）"),
    predictor: CrowdPredictor = Depends(get_predictor),
):
    summary = predictor.get_forecast_summary(node_id)
    return ResponseModel(data=summary)


@router.get("/node/{node_id}/hourly", response_model=ResponseModel)
def get_hourly_distribution(
    node_id: int,
    predictor: CrowdPredictor = Depends(get_predictor),
):
    distribution = predictor.get_hourly_distribution(node_id)
    return ResponseModel(data=distribution)
