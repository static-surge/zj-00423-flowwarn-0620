from typing import Optional
from fastapi import APIRouter, Depends, Query
from datetime import datetime

from app.api.deps import get_statistics_analyzer
from app.services.statistics import StatisticsAnalyzer
from app.schemas.common import ResponseModel, TimeRangeParams
from app.schemas.stats import (
    DashboardResponse,
    ForecastAccuracyResponse,
    DispatchPerformanceResponse,
)

router = APIRouter()


@router.get("/dashboard", response_model=ResponseModel)
def get_dashboard(
    analyzer: StatisticsAnalyzer = Depends(get_statistics_analyzer),
):
    dashboard = analyzer.get_comprehensive_dashboard()
    return ResponseModel(data=DashboardResponse(**dashboard))


@router.post("/calculate", response_model=ResponseModel)
def calculate_statistics(
    stat_type: str = Query("daily", description="统计类型: hourly, daily, weekly"),
    params: TimeRangeParams = None,
    analyzer: StatisticsAnalyzer = Depends(get_statistics_analyzer),
):
    stats = analyzer.calculate_statistics(
        stat_type,
        params.start_time if params else None,
        params.end_time if params else None
    )
    return ResponseModel(data=stats, message="Statistics calculated")


@router.get("/hit-rate-trend", response_model=ResponseModel)
def get_hit_rate_trend(
    days: int = Query(7, description="统计天数"),
    analyzer: StatisticsAnalyzer = Depends(get_statistics_analyzer),
):
    trend = analyzer.get_warning_hit_rate_trend(days)
    return ResponseModel(data=trend)


@router.get("/congestion-heatmap", response_model=ResponseModel)
def get_congestion_heatmap(
    start_time: Optional[datetime] = Query(None, description="开始日期"),
    analyzer: StatisticsAnalyzer = Depends(get_statistics_analyzer),
):
    heatmap = analyzer.get_congestion_heatmap(start_time)
    return ResponseModel(data=heatmap)


@router.get("/forecast-accuracy", response_model=ResponseModel)
def get_forecast_accuracy(
    node_id: Optional[int] = Query(None, description="节点ID"),
    hours: int = Query(24, description="统计小时数"),
    analyzer: StatisticsAnalyzer = Depends(get_statistics_analyzer),
):
    accuracy = analyzer.get_forecast_accuracy(node_id, hours)
    return ResponseModel(data=ForecastAccuracyResponse(**accuracy))


@router.get("/dispatch-performance", response_model=ResponseModel)
def get_dispatch_performance(
    days: int = Query(7, description="统计天数"),
    analyzer: StatisticsAnalyzer = Depends(get_statistics_analyzer),
):
    performance = analyzer.get_dispatch_performance(days)
    return ResponseModel(data=DispatchPerformanceResponse(**performance))


@router.post("/update-forecast-actuals", response_model=ResponseModel)
def update_forecast_actuals(
    analyzer: StatisticsAnalyzer = Depends(get_statistics_analyzer),
):
    updated = analyzer.update_forecast_actuals()
    return ResponseModel(data={"updated": updated}, message=f"Updated {updated} forecast actuals")
