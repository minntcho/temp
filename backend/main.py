from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database.connection import Base, engine, init_triggers
from routes import accepted_emissions, analysis_runs, anomalies, auth, governance, pcf, rollup_snapshots, x_resolution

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
    import time
    from sqlalchemy.exc import OperationalError
    
    # DB가 준비될 때까지 최대 5번 재시도 (WORM 원칙 및 시스템 안정성 확보)
    retries = 5
    while retries > 0:
        try:
            Base.metadata.create_all(bind=engine)
            from services.seeder import sync_schema
            sync_schema()
            init_triggers()
            print("[INFO] Database tables and WORM triggers initialized successfully.")
            break
        except OperationalError as e:
            retries -= 1
            print(f"[WARN] Database not ready yet... retrying ({5-retries}/5). Error: {e}")
            time.sleep(5)
    
    if retries == 0:
        print("[ERROR] Database connection failed after multiple retries. Service might be unstable.")

# 라우터 등록
app.include_router(auth.router)
app.include_router(pcf.router)
app.include_router(governance.router)
app.include_router(accepted_emissions.router)
app.include_router(anomalies.router)
app.include_router(analysis_runs.router)
app.include_router(x_resolution.router)
app.include_router(rollup_snapshots.router)

@app.get("/")
def health_check():
    return {"status": "healthy", "service": "L-Energy PCF Backend"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
