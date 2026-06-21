from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.config import settings
from app.database import engine, Base
from app.api import nodes, flows, forecast, warnings, dispatches, events, statistics


Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(app: FastAPI):
    import os
    import subprocess
    import sys

    data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    os.makedirs(data_dir, exist_ok=True)

    seed_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "seed_data.py")
    if os.path.exists(seed_script):
        try:
            print("Initializing database with seed data...")
            result = subprocess.run(
                [sys.executable, seed_script],
                capture_output=True,
                text=True,
                cwd=os.path.dirname(os.path.abspath(__file__)),
            )
            if result.returncode == 0:
                print(result.stdout)
            else:
                print(f"Seed data warning: {result.stderr}")
        except Exception as e:
            print(f"Seed data error: {e}")

    yield
    print("Shutting down...")


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="黄山景区客流预警系统 - 实时客流预测、预警生成、调度建议一体化平台",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["系统"])
async def root():
    return {
        "name": settings.PROJECT_NAME,
        "version": "1.0.0",
        "status": "running",
        "api_prefix": settings.API_V1_STR,
        "docs": "/docs",
    }


@app.get("/health", tags=["系统"])
async def health_check():
    return {"status": "healthy"}


app.include_router(nodes.router, prefix=f"{settings.API_V1_STR}/nodes", tags=["节点管理"])
app.include_router(flows.router, prefix=f"{settings.API_V1_STR}/flows", tags=["数据采集"])
app.include_router(forecast.router, prefix=f"{settings.API_V1_STR}/forecast", tags=["客流预测"])
app.include_router(warnings.router, prefix=f"{settings.API_V1_STR}/warnings", tags=["预警管理"])
app.include_router(dispatches.router, prefix=f"{settings.API_V1_STR}/dispatches", tags=["调度建议"])
app.include_router(events.router, prefix=f"{settings.API_V1_STR}/events", tags=["特殊事件"])
app.include_router(statistics.router, prefix=f"{settings.API_V1_STR}/statistics", tags=["统计分析"])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
