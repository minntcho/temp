from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List

import database
import schemas
import services

app = FastAPI(
    title="LGES PCF Management SaaS MVP",
    description="LG에너지솔루션 공급망 탄소발자국 관리 API 서버",
    version="1.0.0"
)

# CORS 설정: 프론트엔드(React/Angular)와 통신 허용
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 서버 시작 시 데이터베이스 테이블 자동 생성
@app.on_event("startup")
def on_startup():
    try:
        database.init_db()
        print("Database tables initialized successfully.")
    except Exception as e:
        print(f"Database initialization failed: {e}")

@app.post("/api/pcf/calculate", summary="PCF 할당 계산 및 데이터 적재")
def calculate_pcf(request: schemas.PCFCalculateRequest, db: Session = Depends(database.get_db)):
    """
    물리적 인자를 바탕으로 전력 사용량을 할당하고 tCO2eq를 계산합니다.
    계산된 결과는 MySQL 'esg_schema'에 저장됩니다.
    """
    # 1. 핵심 엔진을 통한 배출량 계산 (Rule-DB 체크 포함)
    tco2_result = services.calculate_pcf_emissions(request.dict())
    
    # 2. 자재명 정규화 (2-Track)
    norm_name = services.normalize_material_name(request.rawInputMaterial)
    
    # 3. DB 트랜잭션 시작 - Submission(제출 건) 저장
    new_submission = database.Submission(
        workflow_status="DRAFT",
        dqr_level="High",
        total_tco2eq=tco2_result
    )
    db.add(new_submission)
    db.flush() # ID를 먼저 생성하기 위해 flush 실행
    
    # 4. Activity Data(활동 데이터 상세) 저장
    new_activity = database.ActivityData(
        sub_id=new_submission.sub_id,
        raw_input=request.rawInputMaterial,
        normalized_material=norm_name
    )
    db.add(new_activity)
    
    # 5. 최종 커밋
    db.commit()
    db.refresh(new_submission)
    
    return {
        "status": "success",
        "data": {
            "sub_id": new_submission.sub_id,
            "normalized_material": norm_name,
            "total_tco2eq": tco2_result,
            "workflow_status": new_submission.workflow_status
        }
    }

@app.get("/api/pcf/submissions", response_model=List[schemas.SubmissionResponse], summary="전체 제출 목록 조회")
def get_all_submissions(db: Session = Depends(database.get_db)):
    """
    현재까지 DB에 누적된 모든 PCF 계산 이력을 조회합니다.
    """
    submissions = db.query(database.Submission).all()
    return submissions

if __name__ == "__main__":
    import uvicorn
    # 로컬 테스트용 실행 설정
    uvicorn.run(app, host="0.0.0.0", port=8000)
