from typing import Generator
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.data_collector import DataCollector
from app.services.predictor import CrowdPredictor
from app.services.warning_engine import WarningEngine
from app.services.dispatcher import DispatchAdvisor
from app.services.event_handler import EventHandler
from app.services.statistics import StatisticsAnalyzer


def get_data_collector(db: Session = next(get_db())) -> DataCollector:
    return DataCollector(db)


def get_predictor(db: Session = next(get_db())) -> CrowdPredictor:
    return CrowdPredictor(db)


def get_warning_engine(db: Session = next(get_db())) -> WarningEngine:
    return WarningEngine(db)


def get_dispatcher(db: Session = next(get_db())) -> DispatchAdvisor:
    return DispatchAdvisor(db)


def get_event_handler(db: Session = next(get_db())) -> EventHandler:
    return EventHandler(db)


def get_statistics_analyzer(db: Session = next(get_db())) -> StatisticsAnalyzer:
    return StatisticsAnalyzer(db)
