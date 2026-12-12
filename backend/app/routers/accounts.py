"""Auth, user administration, public correction requests."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import CorrectionRequest, Researcher, ReviewItem, User
from ..security import ROLES, audit, create_token, current_user, hash_password, require, verify_password

router = APIRouter(prefix="/api", tags=["accounts"])


@router.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == form.username.lower()))
    if not u or not u.is_active or not verify_password(form.password, u.password_hash):
        audit(db, None, "auth.failed", "user", form.username[:60])
        db.commit()
        raise HTTPException(401, "Incorrect email or password")
    audit(db, u, "auth.login", "user", u.id)
    db.commit()
    return {"access_token": create_token(u), "token_type": "bearer",
            "user": {"id": u.id, "email": u.email, "name": u.name, "role": u.role, "permissions": sorted(ROLES[u.role])}}


@router.get("/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email, "name": user.name, "role": user.role, "permissions": sorted(ROLES[user.role])}


class UserIn(BaseModel):
    email: str
    name: str = ""
    role: str = "viewer"
    password: str = Field(min_length=10)


@router.get("/users")
def users(db: Session = Depends(get_db), user: User = Depends(require("admin"))):
    return [{"id": u.id, "email": u.email, "name": u.name, "role": u.role, "is_active": u.is_active}
            for u in db.scalars(select(User).order_by(User.id))]


@router.post("/users")
def create_user(body: UserIn, db: Session = Depends(get_db), user: User = Depends(require("admin"))):
    if body.role not in ROLES:
        raise HTTPException(422, f"role must be one of {sorted(ROLES)}")
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "email exists")
    u = User(email=body.email.lower(), name=body.name, role=body.role, password_hash=hash_password(body.password))
    db.add(u)
    audit(db, user, "user.create", "user", body.email, role=body.role)
    db.commit()
    return {"id": u.id}


@router.patch("/users/{uid}")
def update_user(uid: int, body: dict, db: Session = Depends(get_db), user: User = Depends(require("admin"))):
    u = db.get(User, uid)
    if not u:
        raise HTTPException(404)
    if "role" in body and body["role"] in ROLES:
        u.role = body["role"]
    if "is_active" in body:
        u.is_active = bool(body["is_active"])
    if body.get("password"):
        if len(body["password"]) < 10:
            raise HTTPException(422, "password too short")
        u.password_hash = hash_password(body["password"])
    audit(db, user, "user.update", "user", uid, fields=[k for k in body if k != "password"])
    db.commit()
    return {"ok": True}


class CorrectionIn(BaseModel):
    researcher_id: int | None = None
    kind: str = Field(pattern="^(correction|removal|source_review)$")
    requester_name: str = Field(min_length=2, max_length=200)
    requester_email: str = Field(min_length=5, max_length=255)
    message: str = Field(min_length=5, max_length=5000)


@router.post("/public/corrections")
def submit_correction(body: CorrectionIn, db: Session = Depends(get_db)):
    """Unauthenticated: anyone (typically the researcher) can request a correction or removal."""
    if body.researcher_id and not db.get(Researcher, body.researcher_id):
        raise HTTPException(404, "researcher not found")
    c = CorrectionRequest(**body.model_dump())
    db.add(c)
    db.flush()
    if body.researcher_id:
        db.add(ReviewItem(entity="researcher", entity_id=body.researcher_id, reason="correction_request",
                          detail={"correction_id": c.id, "kind": body.kind}))
    db.commit()
    return {"id": c.id, "status": "received"}
