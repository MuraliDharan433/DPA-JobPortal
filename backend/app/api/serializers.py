from app.models import Job, Application
from app.services.matching import skill_overlap
from app.services.pipeline import APPLYING
from app.services.portal import portal_of


def job_d(j: Job):
    return dict(id=j.id, source=j.source, ats=j.ats, title=j.title, company=j.company,
                location=j.location, url=j.url, score=j.score, posted_at=j.posted_at,
                created_at=j.created_at.isoformat(), has_description=bool(j.description))


def app_d(a: Application, full=False):
    d = dict(id=a.id, status=a.status, job=job_d(a.job),
             applied_at=a.applied_at and a.applied_at.isoformat(),
             updated_at=a.updated_at.isoformat(), last_error=a.last_error,
             auto_supported=a.job.ats in ("greenhouse", "lever") or bool(portal_of(a.job)), portal=portal_of(a.job), has_resume=bool(a.resume_path), applying=a.id in APPLYING, pending_questions=a.pending_questions or [])
    if full:
        _, matched, missing = skill_overlap(a.resume_text or "", a.job.description or "")
        d.update(resume_text=a.resume_text, cover_letter=a.cover_letter, notes=a.notes,
                 description=a.job.description, matched=matched[:15], missing=missing[:15],
                 events=[dict(ts=e.ts.isoformat(), message=e.message) for e in a.events])
    return d
