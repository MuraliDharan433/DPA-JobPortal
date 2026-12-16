from typing import Optional
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import decode_token
from app.models import User


def current_user(authorization: Optional[str] = Header(None), db: Session = Depends(get_db)) -> User:
    token = (authorization or "").replace("Bearer ", "", 1).strip()
    uid = decode_token(token) if token else None
    user = db.get(User, uid) if uid else None
    if not user:
        raise HTTPException(401, "Not logged in")
    return user
