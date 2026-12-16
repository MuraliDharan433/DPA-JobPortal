import os
from typing import Any, Dict
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.core.db import SessionLocal, get_db, RESUME_DIR
from app.api.deps import current_user
from app.models import Application, User, STATUSES, set_status
from app.services.matching import score_job
from app.services.pdf import render_pdf
from app.services.pipeline import get_profile, tailor_application, submit_application, APPLYING
from app.api.serializers import app_d

router = APIRouter(prefix="/api/applications", tags=["applications"])


def _get(db, aid, u) -> Application:
    a = db.get(Application, aid)
    if not a or a.user_id != u.id:
        raise HTTPException(404, "Application not found")
    return a


@router.get("")
def list_apps(db: Session = Depends(get_db), u: User = Depends(current_user)):
    return [app_d(a) for a in db.query(Application).filter_by(user_id=u.id).order_by(Application.updated_at.desc()).limit(1000)]


@router.get("/{aid}")
def get_app(aid: int, db: Session = Depends(get_db), u: User = Depends(current_user)):
    return app_d(_get(db, aid, u), full=True)


@router.patch("/{aid}")
def patch_app(aid: int, body: Dict[str, Any], db: Session = Depends(get_db), u: User = Depends(current_user)):
    a = _get(db, aid, u)
    if "status" in body:
        if body["status"] not in STATUSES:
            raise HTTPException(400, "bad status")
        set_status(db, a, body["status"], "Status set manually: %s" % body["status"], force=True)
    for f in ("notes", "resume_text", "cover_letter"):
        if f in body:
            setattr(a, f, body[f])
    if "description" in body:
        a.job.description = body["description"]
        a.job.score = score_job(a.job, get_profile(db, u.id))
    if "resume_text" in body:
        a.resume_path = render_pdf(body["resume_text"], os.path.join(RESUME_DIR, "resume_%d.pdf" % a.id))
    db.commit()
    return app_d(a, full=True)


@router.post("/{aid}/tailor")
def retailor(aid: int, db: Session = Depends(get_db), u: User = Depends(current_user)):
    a = _get(db, aid, u)
    p = get_profile(db, u.id)
    if not p.base_resume:
        raise HTTPException(400, "Add a base resume in Settings first")
    tailor_application(db, a, p)
    return app_d(a, full=True)


def _apply_in_background(aid: int, uid: int):
    db = SessionLocal()
    try:
        a = db.get(Application, aid)
        submit_application(db, a, get_profile(db, uid))
    except Exception as e:
        db.rollback()
        a = db.get(Application, aid)
        if a:
            a.last_error = "Apply error: %s" % str(e)[:200]
            db.commit()
    finally:
        APPLYING.discard(aid)
        db.close()


@router.post("/{aid}/approve")
def approve(aid: int, bg: BackgroundTasks, db: Session = Depends(get_db), u: User = Depends(current_user)):
    """Starts the apply and returns at once (it can take a minute); poll GET /{aid} for `applying`."""
    a = _get(db, aid, u)
    if aid in APPLYING:
        return dict(started=False, applying=True)
    APPLYING.add(aid)
    bg.add_task(_apply_in_background, aid, u.id)
    return dict(started=True, applying=True)


@router.post("/{aid}/answers")
def answer_questions(aid: int, body: Dict[str, Any], bg: BackgroundTasks,
                     db: Session = Depends(get_db), u: User = Depends(current_user)):
    """Saves the user's answers to the form's questions (reused for future applications), then resumes applying."""
    a = _get(db, aid, u)
    p = get_profile(db, u.id)
    saved = list(p.answers or [])
    for x in body.get("answers", []):
        q = (x.get("question") or "").strip().lower().rstrip("*").strip()
        v = (x.get("value") or "").strip()
        if not q or not v:
            continue
        saved = [s for s in saved if s.get("match") != q] + [{"match": q, "value": v}]
    p.answers = saved
    db.commit()
    if aid in APPLYING:
        return dict(started=False, applying=True)
    APPLYING.add(aid)
    bg.add_task(_apply_in_background, aid, u.id)
    return dict(started=True, applying=True)


@router.post("/{aid}/mark-applied")
def mark_applied(aid: int, db: Session = Depends(get_db), u: User = Depends(current_user)):
    a = _get(db, aid, u)
    set_status(db, a, "applied", "Marked applied manually", force=True)
    db.commit()
    return app_d(a, full=True)


@router.delete("/{aid}")
def delete_app(aid: int, db: Session = Depends(get_db), u: User = Depends(current_user)):
    a = db.get(Application, aid)
    if a and a.user_id == u.id:
        db.delete(a)
        db.commit()
    return {"ok": True}


@router.get("/{aid}/resume.pdf")
def resume_pdf(aid: int, db: Session = Depends(get_db), u: User = Depends(current_user)):
    a = _get(db, aid, u)
    if not a.resume_path or not os.path.exists(a.resume_path):
        raise HTTPException(404, "No resume generated yet")
    return FileResponse(a.resume_path, media_type="application/pdf", filename="resume_%d.pdf" % aid)
