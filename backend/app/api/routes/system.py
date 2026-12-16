from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.api.deps import current_user
from app.core.db import SessionLocal, get_db
from app.models import Application, Job, RunLog, User, log
from app.services import scheduler
from app.services.mailsync import sync_mail
from app.services.pipeline import get_profile, run_pipeline, RUNNING

router = APIRouter(prefix="/api", tags=["system"])


def _search_in_background(uid: int):
    db = SessionLocal()
    try:
        run_pipeline(db, uid)
    except Exception as e:
        db.rollback()
        log(db, "discover", "Error: %s" % str(e)[:300], uid)
    finally:
        RUNNING.discard(uid)
        db.close()


@router.post("/run/discover")
def run_discover(bg: BackgroundTasks, u: User = Depends(current_user)):
    """Starts the search and returns immediately; poll /run/status for completion."""
    if u.id in RUNNING:
        return {"started": False, "running": True}
    RUNNING.add(u.id)
    bg.add_task(_search_in_background, u.id)
    return {"started": True, "running": True}


@router.get("/run/status")
def run_status(u: User = Depends(current_user)):
    return {"running": u.id in RUNNING}


@router.post("/run/mail")
def run_mail(db: Session = Depends(get_db), u: User = Depends(current_user)):
    try:
        return sync_mail(db, get_profile(db, u.id))
    except Exception as e:
        log(db, "mail", "Error: %s" % str(e)[:300], u.id)
        raise HTTPException(400, "Mail sync failed: %s" % str(e)[:200])


@router.get("/stats")
def stats(db: Session = Depends(get_db), u: User = Depends(current_user)):
    by_status = {s: n for s, n in db.query(Application.status, func.count()).filter(Application.user_id == u.id).group_by(Application.status)}
    by_source = {s.split(":")[0]: n for s, n in db.query(Job.source, func.count()).filter(Job.user_id == u.id).group_by(Job.source)}
    import datetime as dt
    today = dt.date.today()
    since = dt.datetime.combine(today - dt.timedelta(days=13), dt.time.min)
    per_day = {}
    for (ts,) in db.query(Application.created_at).filter(Application.user_id == u.id, Application.created_at >= since):
        per_day[ts.date()] = per_day.get(ts.date(), 0) + 1
    daily = [dict(date=(today - dt.timedelta(days=i)).isoformat(), count=per_day.get(today - dt.timedelta(days=i), 0))
             for i in range(13, -1, -1)]
    return dict(daily=daily, by_status=by_status, by_source=by_source, total_jobs=db.query(Job).filter_by(user_id=u.id).count(),
                next_runs=scheduler.next_runs(get_profile(db, u.id)))


@router.get("/logs")
def logs(db: Session = Depends(get_db), u: User = Depends(current_user)):
    return [dict(ts=l.ts.isoformat(), kind=l.kind, message=l.message)
            for l in db.query(RunLog).filter_by(user_id=u.id).order_by(RunLog.id.desc()).limit(100)]


@router.get("/health")
def health():
    return {"ok": True}


@router.get("/export")
def export_data(db: Session = Depends(get_db), u: User = Depends(current_user)):
    """Everything stored for this user as JSON (backup). Secrets (email app password, API keys) are left out."""
    from app.models import Resume
    from app.api.routes.profile import FIELDS
    p = get_profile(db, u.id)
    prof = {f: getattr(p, f) for f in FIELDS if f not in ("imap_password", "adzuna_key")}
    return dict(
        profile=prof,
        resumes=[dict(name=r.name, is_default=r.is_default, text=r.text) for r in db.query(Resume).filter_by(user_id=u.id)],
        applications=[dict(status=a.status, job=dict(title=a.job.title, company=a.job.company, location=a.job.location,
                      url=a.job.url, source=a.job.source, score=a.job.score), applied_at=a.applied_at and a.applied_at.isoformat(),
                      notes=a.notes, resume_text=a.resume_text, cover_letter=a.cover_letter,
                      timeline=[dict(ts=e.ts.isoformat(), message=e.message) for e in a.events])
                      for a in db.query(Application).filter_by(user_id=u.id)])
