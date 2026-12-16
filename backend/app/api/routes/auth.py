import re
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.api.deps import current_user
from app.core.db import get_db
from app.core.security import hash_password, verify_password, create_token
from app.models import User
from app.services.pipeline import get_profile

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _out(u: User):
    return dict(token=create_token(u.id), user=dict(id=u.id, email=u.email))


@router.post("/register")
def register(body: Dict[str, Any], db: Session = Depends(get_db)):
    email = (body.get("email") or "").strip().lower()
    pw = body.get("password") or ""
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        raise HTTPException(400, "Enter a valid email")
    if len(pw) < 8:
        raise HTTPException(400, "Password must be at least 8 characters")
    if db.query(User).filter_by(email=email).first():
        raise HTTPException(409, "An account with this email already exists")
    u = User(email=email, password_hash=hash_password(pw))
    db.add(u)
    db.commit()
    p = get_profile(db, u.id)
    p.email = email
    p.name = (body.get("name") or "").strip()
    db.commit()
    return _out(u)


@router.post("/login")
def login(body: Dict[str, Any], db: Session = Depends(get_db)):
    u = db.query(User).filter_by(email=(body.get("email") or "").strip().lower()).first()
    if not u or not verify_password(body.get("password") or "", u.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return _out(u)


@router.get("/me")
def me(u: User = Depends(current_user)):
    return dict(id=u.id, email=u.email)
