from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from typing import List, Callable
from app.db.session import get_db
from app.db.models.user import User
from app.core.security import decode_access_token
from app.core.rbac import RoleEnum, PermissionEnum, has_permission

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    username: str = payload.get("sub")
    if username is None:
        raise credentials_exception

    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user account")

    return user

def require_role(*required_roles: RoleEnum) -> Callable:
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        user_role_names = [r.name for r in current_user.roles]
        if current_user.is_superuser:
            return current_user
        for req in required_roles:
            if req.value in user_role_names:
                return current_user
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied. Required roles: {[r.value for r in required_roles]}"
        )
    return role_checker

def require_permission(required_permission: PermissionEnum) -> Callable:
    def permission_checker(current_user: User = Depends(get_current_user)) -> User:
        user_role_names = [r.name for r in current_user.roles]
        if current_user.is_superuser and required_permission not in {
            # Admins still need separate approval for financial policy changes and period locking as per GP-02 rule 81
            PermissionEnum.COSTING_APPROVE_POLICY,
            PermissionEnum.PERIOD_LOCK,
            PermissionEnum.PERIOD_REOPEN,
        }:
            return current_user

        if has_permission(user_role_names, required_permission):
            return current_user

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Access denied. Missing required permission: {required_permission.value}"
        )
    return permission_checker

