"""Authentication (JWT bearer) and role-based access control."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import AuditLog, User

ALGO = "HS256"
oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# role -> permissions
ROLES = {
    "admin": {"read", "curate", "crawl", "export", "admin", "commercial"},
    "curator": {"read", "curate", "crawl", "export"},
    "viewer": {"read"},
    "sales": {"read", "commercial", "export"},
}


def _pw_bytes(pw: str) -> bytes:
    # bcrypt only uses the first 72 bytes and newer versions raise an error beyond that.
    return pw.encode()[:72]


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(_pw_bytes(pw), bcrypt.gensalt()).decode()


def verify_password(pw: str, h: str) -> bool:
    try:
        return bcrypt.checkpw(_pw_bytes(pw), h.encode())
    except ValueError:
        return False


def create_token(user: User) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=settings.token_minutes)
    return jwt.encode({"sub": str(user.id), "role": user.role, "exp": exp}, settings.secret_key, algorithm=ALGO)


def current_user(token: str = Depends(oauth2), db: Session = Depends(get_db)) -> User:
    cred_exc = HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token",
                             headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGO])
        uid = int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        raise cred_exc
    user = db.get(User, uid)
    if not user or not user.is_active:
        raise cred_exc
    return user


def require(perm: str):
    def dep(user: User = Depends(current_user)) -> User:
        if perm not in ROLES.get(user.role, set()):
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Requires '{perm}' permission")
        return user
    return dep


def audit(db: Session, user: User | None, action: str, entity: str = "", entity_id="", **detail):
    db.add(AuditLog(user_id=user.id if user else None, action=action, entity=entity, entity_id=str(entity_id), detail=detail))
