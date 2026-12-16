from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app import connectors as C
from app.core.db import get_db
from app.api.deps import current_user
from app.models import Job, Application, User, set_status
from app.services.matching import score_job
from app.services.dedupe import fingerprint, cross_site_duplicate
from app.services.pipeline import get_profile, tailor_application
from app.api.serializers import job_d

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.get("")
def list_jobs(db: Session = Depends(get_db), u: User = Depends(current_user)):
    return [dict(job_d(j), status=j.application.status if j.application else None,
                 application_id=j.application.id if j.application else None)
            for j in db.query(Job).filter_by(user_id=u.id).order_by(Job.score.desc(), Job.id.desc()).limit(500)]


@router.post("/add-link")
def add_link(body: Dict[str, Any], db: Session = Depends(get_db), u: User = Depends(current_user)):
    url = (body.get("url") or "").strip()
    if not url.startswith("http"):
        raise HTTPException(400, "Provide a full job URL")
    existing = db.query(Job).filter_by(user_id=u.id, source="manual", external_id=url).first()
    if existing:
        return dict(application_id=existing.application.id if existing.application else None)
    try:
        info = C.fetch_job_from_url(url)
    except Exception:
        info = dict(title="", company="", location="", description="", ats=C.detect_ats(url))
    fp = fingerprint(body.get("company") or info["company"], body.get("title") or info["title"], info["location"])
    same = cross_site_duplicate(db, u.id, fp, "manual")
    if same and same.application:
        return dict(application_id=same.application.id, duplicate=True,
                    message="You already have this job (%s at %s)" % (same.title, same.company))
    job = Job(user_id=u.id, source="manual", external_id=url, url=url, ats=info["ats"],
              title=body.get("title") or info["title"] or "Untitled job",
              company=body.get("company") or info["company"], location=info["location"],
              description=body.get("description") or info["description"])
    job.fingerprint = fp
    p = get_profile(db, u.id)
    job.score = score_job(job, p)
    db.add(job)
    db.flush()
    a = Application(user_id=u.id, job_id=job.id)
    db.add(a)
    set_status(db, a, "found", "Added from link", force=True)
    db.commit()
    if p.base_resume and body.get("tailor", True):
        try:
            tailor_application(db, a, p)
        except Exception as e:
            a.last_error = str(e)[:300]
            db.commit()
    return dict(application_id=a.id)


def _canonical(site: str, url: str) -> str:
    """Stable id for a job page so re-saving the same job doesn't duplicate it."""
    from urllib.parse import urlparse, parse_qs
    u = urlparse(url)
    q = parse_qs(u.query)
    if site == "linkedin":
        import re
        m = re.search(r"/jobs/view/(?:[^/]*-)?(\d+)", u.path)
        jid = m.group(1) if m else (q.get("currentJobId") or [""])[0]
        if jid:
            return "linkedin:" + jid
    if site == "indeed" and q.get("jk"):
        return "indeed:" + q["jk"][0]
    if site == "indeed" and q.get("vjk"):
        return "indeed:" + q["vjk"][0]
    return site + ":" + u.netloc + u.path.rstrip("/")


@router.post("/capture")
def capture(body: Dict[str, Any], db: Session = Depends(get_db), u: User = Depends(current_user)):
    """Receives a job read by the browser extension from a page the user is viewing."""
    url = (body.get("url") or "").strip()
    title = (body.get("title") or "").strip()
    if not url.startswith("http") or not title:
        raise HTTPException(400, "url and title are required")
    site = (body.get("site") or "manual").strip().lower()
    ext_id = _canonical(site, url)
    desc = (body.get("description") or "").strip()
    p = get_profile(db, u.id)
    job = db.query(Job).filter_by(user_id=u.id, source=site + "-ext", external_id=ext_id).first()
    duplicate = False
    if job is None:  # same company+title already saved from another site?
        fp = fingerprint(body.get("company") or "", title, body.get("location") or "")
        same = cross_site_duplicate(db, u.id, fp, site + "-ext")
        if same:
            job, duplicate = same, True
    created = job is None
    if created:
        job = Job(user_id=u.id, source=site + "-ext", external_id=ext_id, url=url, ats=C.detect_ats(url),
                  title=title[:200], company=(body.get("company") or "")[:200],
                  location=(body.get("location") or "")[:200], description=desc)
        job.fingerprint = fingerprint(job.company, job.title, job.location)
        db.add(job)
        db.flush()
    else:  # fill in anything that was missing (e.g. job first came from an alert email)
        job.title = job.title or title
        job.company = job.company or (body.get("company") or "")
        if desc and len(desc) > len(job.description or ""):
            job.description = desc
    job.score = score_job(job, p)
    a = job.application
    if not a:
        a = Application(user_id=u.id, job_id=job.id)
        db.add(a)
        db.flush()
        set_status(db, a, "found", "Saved from %s via browser extension" % site, force=True)
    db.commit()
    if body.get("applied"):
        set_status(db, a, "applied", "Marked applied from %s page" % site, force=True)
        db.commit()
    elif p.base_resume and desc and a.status in ("found", "tailored") and not a.resume_path:
        try:
            tailor_application(db, a, p)
        except Exception as e:
            a.last_error = str(e)[:300]
            db.commit()
    return dict(application_id=a.id, created=created, duplicate=duplicate, status=a.status, score=job.score,
                has_description=bool(job.description))
