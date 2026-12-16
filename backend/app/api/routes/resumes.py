from typing import Any, Dict
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.api.deps import current_user
from app.core.db import get_db
from app.models import Resume, User
from app.services.pipeline import get_profile
from app.services.resumes import ensure_default, extract_text, resume_warnings, save_resume

router = APIRouter(prefix="/api/resumes", tags=["resumes"])


def _d(r: Resume):
    return dict(id=r.id, name=r.name, chars=len(r.text or ""), is_default=r.is_default,
                created_at=r.created_at.isoformat(), warnings=resume_warnings(r.text or ""))


@router.get("")
def list_resumes(db: Session = Depends(get_db), u: User = Depends(current_user)):
    ensure_default(db, get_profile(db, u.id))
    return [_d(r) for r in db.query(Resume).filter_by(user_id=u.id).order_by(Resume.is_default.desc(), Resume.id)]


@router.post("")
async def add_resume(file: UploadFile = File(...), name: str = Form(""), db: Session = Depends(get_db),
                     u: User = Depends(current_user)):
    text = extract_text(file.filename, await file.read())
    r = save_resume(db, get_profile(db, u.id), name or (file.filename or "Resume").rsplit(".", 1)[0], text)
    return _d(r)


@router.patch("/{rid}")
def edit_resume(rid: int, body: Dict[str, Any], db: Session = Depends(get_db), u: User = Depends(current_user)):
    r = db.get(Resume, rid)
    if not r or r.user_id != u.id:
        raise HTTPException(404, "Resume not found")
    if body.get("name"):
        r.name = body["name"].strip()[:80]
    if body.get("is_default"):
        db.query(Resume).filter_by(user_id=u.id).update({"is_default": False})
        r.is_default = True
        get_profile(db, u.id).base_resume = r.text
    db.commit()
    return _d(r)


@router.delete("/{rid}")
def delete_resume(rid: int, db: Session = Depends(get_db), u: User = Depends(current_user)):
    r = db.get(Resume, rid)
    if not r or r.user_id != u.id:
        raise HTTPException(404, "Resume not found")
    if r.is_default and db.query(Resume).filter_by(user_id=u.id).count() > 1:
        raise HTTPException(400, "Make another resume the default before deleting this one")
    db.delete(r)
    db.commit()
    return {"ok": True}
