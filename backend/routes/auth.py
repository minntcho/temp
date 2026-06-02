from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from jose import JWTError, jwt
import os

from database.connection import get_db
from database.models import User, Company, Role
from services.auth_service import AuthService, SECRET_KEY, ALGORITHM
from pydantic import BaseModel

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# Pydantic 모델
class UserRegister(BaseModel):
    email: str
    password: str
    company_name: str
    tier_level: int # 0, 1, 2

class Token(BaseModel):
    access_token: str
    token_type: str

# 의존성: 현재 사용자 가져오기 및 토큰 검증
async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception
    return user

# NOTE: tier-based authorization moved to the action seam in security/authz.py
# (require_action). routes/auth.py now only owns authentication (get_current_user)
# and the auth endpoints. See docs/architecture/authority-contracts.md §1.

@router.post("/register")
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    # 1. 기업 확인 또는 생성
    company = db.query(Company).filter(Company.company_name == user_in.company_name).first()
    if not company:
        company = Company(company_name=user_in.company_name, tier_level=user_in.tier_level)
        db.add(company)
        db.flush()

    # 2. 중복 유저 체크
    if db.query(User).filter(User.email == user_in.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    # 3. 유저 생성 (비밀번호 해싱)
    new_user = User(
        email=user_in.email,
        hashed_password=AuthService.get_password_hash(user_in.password),
        company_id=company.company_id,
        is_active=True
    )
    db.add(new_user)
    db.commit()
    
    return {"status": "success", "message": "User registered successfully"}

@router.post("/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not AuthService.verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # 토큰 페이로드 구성 (Tier Level 포함)
    access_token_expires = timedelta(minutes=30)
    access_token = AuthService.create_access_token(
        data={
            "sub": user.email,
            "company_id": user.company_id,
            "tier_level": user.company.tier_level
        },
        expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}
