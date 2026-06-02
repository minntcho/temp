from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from datetime import timedelta
from typing import Optional
from jose import JWTError, jwt

from database.connection import get_db
from database.models import User, Company
from security.principal import PENDING_PRINCIPAL_TIER
from services.auth_service import AuthService, SECRET_KEY, ALGORITHM
from pydantic import BaseModel

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# Self-registered companies are created without authority. Tier (supply-chain
# position) and any role/permission are assigned later by an administrator/seeder,
# never by the registering client. See authority-contracts.md §1.5.
SELF_REGISTERED_DEFAULT_TIER = PENDING_PRINCIPAL_TIER
PRINCIPAL_VERSION = 1

# Pydantic 모델
class UserRegister(BaseModel):
    email: str
    password: str
    company_name: str

class Token(BaseModel):
    access_token: str
    token_type: str


class PrincipalUser(BaseModel):
    user_id: int
    email: str


class PrincipalCompany(BaseModel):
    company_id: int
    name: str


class RuntimePrincipal(BaseModel):
    user: PrincipalUser
    company: PrincipalCompany
    supply_chain_tier: Optional[int]
    roles: list[str]
    capabilities: list[str]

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

@router.get("/me", response_model=RuntimePrincipal)
def get_me(current_user: User = Depends(get_current_user)):
    from security.authz import resolve_capabilities

    company = current_user.company
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    roles = [current_user.role.role_name] if current_user.role else []
    return {
        "user": {
            "user_id": current_user.user_id,
            "email": current_user.email,
        },
        "company": {
            "company_id": company.company_id,
            "name": company.company_name,
        },
        "supply_chain_tier": company.tier_level,
        "roles": roles,
        "capabilities": [action.value for action in resolve_capabilities(current_user)],
    }


@router.post("/register")
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    # 1. 기존 회사 합류 금지: public register는 기존 회사의 권한을 승계할 수 없다.
    #    (기존 회사명으로 가입해 그 회사의 tier 권한을 획득하는 경로 차단.)
    #    기존 회사에 사람을 추가하는 것은 admin/seeder의 권한 부여 경로로만 가능.
    if db.query(Company).filter(Company.company_name == user_in.company_name).first():
        raise HTTPException(
            status_code=409,
            detail="Company already exists; ask an administrator to add you to it",
        )

    # 2. 중복 유저 체크
    if db.query(User).filter(User.email == user_in.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    # 3. 무권한 회사 생성: 클라이언트는 tier를 고를 수 없고, pending principal로 고정된다.
    company = Company(
        company_name=user_in.company_name,
        tier_level=SELF_REGISTERED_DEFAULT_TIER,
    )
    db.add(company)
    db.flush()

    # 4. 유저 생성 (비밀번호 해싱). role_id는 미할당(무권한).
    new_user = User(
        email=user_in.email,
        hashed_password=AuthService.get_password_hash(user_in.password),
        company_id=company.company_id,
        is_active=True,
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
            "principal_version": PRINCIPAL_VERSION,
        },
        expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer"}
