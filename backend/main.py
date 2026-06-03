from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes import (
    accepted_emissions,
    analysis_replay,
    analysis_runs,
    anomalies,
    auth,
    governance,
    pcf,
    rollup_snapshots,
    x_resolution,
)
from services.schema_bootstrap_service import run_schema_bootstrap

app = FastAPI(
    title="L-Energy PCF Governance SaaS",
    description="LG에너지솔루션 공급망 데이터 거버넌스 워크플로우 백엔드",
    version="2.0.0"
)

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# DB 테이블 생성 + WORM 트리거 설치 (Startup 시점)
@app.on_event("startup")
def on_startup():
    run_schema_bootstrap()

# 라우터 등록
app.include_router(auth.router)
app.include_router(pcf.router)
app.include_router(governance.router)
app.include_router(accepted_emissions.router)
app.include_router(anomalies.router)
app.include_router(analysis_runs.router)
app.include_router(analysis_replay.router)
app.include_router(x_resolution.router)
app.include_router(rollup_snapshots.router)

@app.get("/")
def health_check():
    return {"status": "healthy", "service": "L-Energy PCF Backend"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
