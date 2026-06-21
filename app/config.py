from pydantic_settings import BaseSettings
from typing import List


class Settings(BaseSettings):
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "黄山景区客流预警系统"
    
    DATABASE_URL: str = "sqlite:///./data/flowwarn.db"
    
    CROWD_LEVELS: List[str] = ["畅通", "轻度拥堵", "中度拥堵", "严重拥堵"]
    CROWD_THRESHOLDS: List[float] = [0.3, 0.6, 0.85, 1.0]
    
    WARNING_TYPES: List[str] = ["cable_car", "trail", "parking", "shuttle"]
    WARNING_LEVELS: List[str] = ["normal", "caution", "warning", "danger"]
    
    FORECAST_HOURS: int = 24
    HISTORY_DAYS: int = 14
    
    class Config:
        case_sensitive = True


settings = Settings()
