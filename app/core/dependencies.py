import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.revoked_token import RevokedToken
from app.models.user import User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


def _resolve_user_from_credentials(
    credentials: HTTPAuthorizationCredentials | None,
    db: Session,
    *,
    allowed_scopes: set[str],
) -> User:
    """Decode Bearer JWT token, validate scope & revocation, and return the active User."""
    if not credentials or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token missing",
        )

    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload.get("sub"))
        token_scope = payload.get("scope", "access")
        jti = payload.get("jti")
    except (jwt.PyJWTError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    if token_scope not in allowed_scopes:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token scope",
        )

    if jti:
        revoked = db.scalar(
            select(RevokedToken.id).where(RevokedToken.jti == str(jti))
        )
        if revoked is not None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token has been revoked",
            )

    user = db.get(User, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive",
        )

    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Decode Bearer JWT access token and return the authenticated active User."""
    return _resolve_user_from_credentials(
        credentials, db, allowed_scopes={"access"}
    )


def require_rider(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated user has rider/driver role."""
    if int(current_user.role) != int(UserRole.RIDER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Rider access required",
        )
    return current_user


def require_rider_onboarding(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Allow riders with either an onboarding token (pre-approval) or access token."""
    user = _resolve_user_from_credentials(
        credentials, db, allowed_scopes={"onboarding", "access"}
    )
    if int(user.role) != int(UserRole.RIDER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Rider access required",
        )
    return user


def require_rider_onboarding_or_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Allow riders (onboarding or access) or admins."""
    user = _resolve_user_from_credentials(
        credentials, db, allowed_scopes={"onboarding", "access"}
    )
    if int(user.role) not in (int(UserRole.RIDER), int(UserRole.ADMIN)):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Driver or admin authorization required",
        )
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated user has admin/manager role."""
    if int(current_user.role) != int(UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user


def require_driver(current_user: User = Depends(get_current_user)) -> User:
    """Ensure the authenticated user has rider/driver or admin role."""
    if int(current_user.role) not in [int(UserRole.RIDER), int(UserRole.ADMIN)]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Driver authorization required",
        )
    return current_user


