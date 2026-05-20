import os
from dotenv import load_dotenv
from sqlalchemy import Column, Integer, String, Float, ForeignKey, create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship

# .env 파일 로드
load_dotenv()

# 환경변수 읽기
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_NAME = os.getenv("DB_NAME", "esg_schema")

# MySQL 연결 설정 (환경변수 기반 동적 생성)
DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# 1. submissions 테이블 모델 (PCF 제출 건 정보)
class Submission(Base):
    __tablename__ = "submissions"
    
    sub_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    workflow_status = Column(String(20), default="DRAFT") # 물리적 독립 컬럼
    dqr_level = Column(String(10), default="High")       # 물리적 독립 컬럼
    total_tco2eq = Column(Float)
    
    # 관계 설정 (1:N)
    activities = relationship("ActivityData", back_populates="submission")

# 2. activity_data 테이블 모델 (활동 데이터 상세)
class ActivityData(Base):
    __tablename__ = "activity_data"
    
    act_id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    sub_id = Column(Integer, ForeignKey("submissions.sub_id"))
    raw_input = Column(String(100))           # 사용자 입력 원본
    normalized_material = Column(String(100)) # AI/Rule 기반 정규화 결과
    
    submission = relationship("Submission", back_populates="activities")

# DB 초기화 함수: 테이블이 없을 경우 생성
def init_db():
    Base.metadata.create_all(bind=engine)

# DB 세션 의존성 주입을 위한 함수
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
