import time
from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from typing import List, Optional
from app.db.session import get_db
from app.db.models.user import User, Role
from app.core.security import verify_password, get_password_hash, create_access_token
from app.core.auth import get_current_user
from app.modules.audit.service import log_audit_event

router = APIRouter(prefix="/auth", tags=["Authentication"])

# In-memory login attempt tracker for rate limiting / brute-force lockout (H-24)
FAILED_LOGIN_ATTEMPTS: dict[str, tuple[int, float]] = {}
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_DURATION_SECONDS = 900  # 15 minutes

def check_login_rate_limit(key: str):
    now = time.time()
    if key in FAILED_LOGIN_ATTEMPTS:
        attempts, lock_until = FAILED_LOGIN_ATTEMPTS[key]
        if lock_until > now:
            remaining = int(lock_until - now)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Account or IP temporarily locked due to multiple failed login attempts. Try again in {remaining} seconds."
            )
        elif lock_until > 0 and lock_until <= now:
            del FAILED_LOGIN_ATTEMPTS[key]

def record_failed_login(key: str):
    now = time.time()
    attempts, _ = FAILED_LOGIN_ATTEMPTS.get(key, (0, 0.0))
    attempts += 1
    if attempts >= MAX_FAILED_ATTEMPTS:
        FAILED_LOGIN_ATTEMPTS[key] = (attempts, now + LOCKOUT_DURATION_SECONDS)
    else:
        FAILED_LOGIN_ATTEMPTS[key] = (attempts, 0.0)

def record_successful_login(key: str):
    if key in FAILED_LOGIN_ATTEMPTS:
        del FAILED_LOGIN_ATTEMPTS[key]

class LoginRequest(BaseModel):
    username: str
    password: str

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str

class RoleResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None

    class Config:
        from_attributes = True

class UserResponse(BaseModel):
    id: str
    username: str
    email: str
    full_name: str
    plant_code: str
    is_active: bool
    is_superuser: bool
    roles: List[RoleResponse]

    class Config:
        from_attributes = True

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

@router.post("/login", response_model=TokenResponse)
def login(login_data: LoginRequest, request: Request, db: Session = Depends(get_db)):
    client_ip = request.client.host if request.client else "unknown"
    user_key = f"user:{login_data.username.lower().strip()}"
    ip_key = f"ip:{client_ip}"

    # Enforce brute-force lockout
    check_login_rate_limit(user_key)
    check_login_rate_limit(ip_key)

    user = db.query(User).filter(User.username == login_data.username).first()
    if not user or not verify_password(login_data.password, user.hashed_password):
        record_failed_login(user_key)
        record_failed_login(ip_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user account")

    # Clear failed attempt counters on successful authentication
    record_successful_login(user_key)
    record_successful_login(ip_key)

    roles = [r.name for r in user.roles]
    token = create_access_token(subject=user.username, claims={"roles": roles, "plant": user.plant_code})

    log_audit_event(
        db=db,
        action="LOGIN",
        entity_type="USER",
        entity_id=user.id,
        actor=user,
        reason="User logged in successfully",
        ip_address=client_ip
    )
    db.commit()

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        user=UserResponse.model_validate(user)
    )

@router.post("/change-password")
def change_password(
    data: ChangePasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect"
        )
    if len(data.new_password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be at least 8 characters long"
        )
    current_user.hashed_password = get_password_hash(data.new_password)
    client_ip = request.client.host if request.client else None
    log_audit_event(
        db=db,
        action="UPDATE",
        entity_type="USER",
        entity_id=current_user.id,
        actor=current_user,
        reason="Password changed by user",
        ip_address=client_ip
    )
    db.commit()
    return {"message": "Password changed successfully"}

@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)):
    return UserResponse.model_validate(current_user)

@router.get("/roles", response_model=List[RoleResponse])
def get_all_roles(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    roles = db.query(Role).all()
    return [RoleResponse.model_validate(r) for r in roles]

