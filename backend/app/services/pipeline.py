"""Discovery -> scoring -> tailoring -> (auto) apply pipeline."""
import os
from app import connectors as C
from app.core.db import RESUME_DIR
from app.services.matching import score_job, passes_filters, title_score
from app.models import Job, Application, Profile, Event, set_status, log
from app.services.dedupe import fingerprint, cross_site_duplicate
from app.services.resumes import pick_resume, shim_profile
from app.services.tailor import tailor
from app.services.pdf import render_pdf
from app.services.applier import apply_job, SUPPORTED
from app.services import portal as portal_mod


APPLYING = set()  # application ids being applied right now
RUNNING = set()  # user ids with a search in progress (prevents overlapping runs)


def get_profile(db, user_id: int) -> Profile:
    p = db.query(Profile).filter_by(user_id=user_id).first()
    if not p:
        p = Profile(user_id=user_id)
        db.add(p)
        db.commit()
    return p


def fetch_all(profile):
    jobs, errors = [], []
    roles = profile.target_roles or []
    for c in profile.companies or []:
        fn = C.BOARDS.get(c.get("ats"))
        if not fn:
            continue
        try:
            jobs += fn(c["slug"])
        except Exception as e:
            errors.append("%s:%s %s" % (c.get("ats"), c.get("slug"), str(e)[:80]))
    srcs = profile.sources or []
    query = roles[0] if roles else ""
    try:
        if "remoteok" in srcs:
            jobs += C.remoteok()
        if "remotive" in srcs:
            for r in roles[:3] or [""]:
                jobs += C.remotive(query=r)
        if "arbeitnow" in srcs:
            jobs += C.arbeitnow()
        if "adzuna" in srcs:
            for r in roles[:3]:
                jobs += C.adzuna(r, profile.adzuna_id, profile.adzuna_key, profile.adzuna_country,
                                 (profile.locations or [""])[0])
    except Exception as e:
        errors.append("aggregator %s" % str(e)[:80])
    return jobs, errors


def tailor_application(db, app, profile):
    job = app.job
    text, rname = pick_resume(db, profile, job)
    resume, cover, method = tailor(shim_profile(profile, text), job)
    if rname:
        method += ", from resume “%s”" % rname
    app.resume_text, app.cover_letter = resume, cover
    path = os.path.join(RESUME_DIR, "resume_%d.pdf" % app.id)
    render_pdf(resume, path)
    app.resume_path = path
    set_status(db, app, "tailored", "Resume & cover letter generated (%s)" % method)
    set_status(db, app, "ready", "Queued for your approval" if profile.apply_mode == "review"
               else "Queued for auto-apply")
    db.commit()


def _portal_cap_reached(db, user_id):
    import datetime as _dt
    today = _dt.datetime.combine(_dt.date.today(), _dt.time.min)
    n = sum(1 for a in db.query(Application).filter(Application.user_id == user_id, Application.applied_at >= today).all()
            if portal_mod.portal_of(a.job))
    return n >= portal_mod.DAILY_CAP


def submit_application(db, app, profile):
    if app.job.ats not in SUPPORTED and portal_mod.portal_of(app.job):
        if not profile.dry_run and _portal_cap_reached(db, app.user_id):
            ok, msg = False, "Daily limit reached (%d portal applications today). Try again tomorrow." % portal_mod.DAILY_CAP
        else:
            ok, msg = portal_mod.apply_portal(app.job, app, profile)
    else:
        ok, msg = apply_job(app.job, app, profile)
    app.last_error = "" if ok else msg
    if ok and profile.dry_run:
        db.add(Event(application=app, message=msg))
    elif ok:
        set_status(db, app, "applied", msg)
    elif msg.startswith("Needs your answers") or msg.startswith("No standard application form") or "is not connected" in msg or "session has expired" in msg or "security check" in msg.lower() or "company’s own site" in msg:
        # not an error: the user must answer questions / apply by hand. Keep it actionable.
        set_status(db, app, "ready", msg, force=True)
    else:
        set_status(db, app, "failed", msg, force=True)
    db.commit()
    return ok, msg


def run_pipeline(db, user_id: int):
    profile = get_profile(db, user_id)
    uid = user_id
    profile.last_run_at = __import__("datetime").datetime.utcnow()
    db.commit()
    if not profile.base_resume or not profile.target_roles:
        log(db, "discover", "Skipped: add a base resume and at least one target role in Settings", uid)
        return {"skipped": True}
    jobs, errors = fetch_all(profile)
    if profile.portal_search is not False:
        try:
            pj, perr = portal_mod.discover(profile, limit=max(5, (profile.max_per_run or 10) * 2))
            jobs += pj
            errors += perr
        except Exception as e:
            errors.append("portal search: %s" % str(e)[:100])
    new, qualified = 0, []
    for j in jobs:
        if db.query(Job).filter_by(user_id=uid, source=j["source"], external_id=j["external_id"]).first():
            continue
        job = Job(user_id=uid, **j)
        job.fingerprint = fingerprint(job.company, job.title, job.location)
        if cross_site_duplicate(db, uid, job.fingerprint, job.source):
            continue  # same job already seen on another site: never track or apply twice
        if title_score(job.title, profile.target_roles) == 0 and not job.source.startswith("adzuna"):
            continue  # unrelated role
        if not passes_filters(job, profile):
            continue
        job.score = score_job(job, profile)
        db.add(job)
        db.flush()
        new += 1
        if job.score >= profile.min_score:
            qualified.append(job)
    db.commit()
    qualified.sort(key=lambda x: -x.score)
    handled = applied = 0
    for job in qualified[: profile.max_per_run]:
        app = Application(user_id=uid, job_id=job.id, status="found")
        db.add(app)
        db.flush()
        set_status(db, app, "found", "Matched (score %.0f)" % job.score, force=True)
        try:
            tailor_application(db, app, profile)
            handled += 1
            if profile.apply_mode == "auto" and (job.ats in SUPPORTED or portal_mod.portal_of(job)):
                ok, _ = submit_application(db, app, profile)
                applied += int(ok)
        except Exception as e:
            app.last_error = str(e)[:300]
            db.commit()
    log(db, "discover", "Fetched %d, new relevant %d, qualified %d, tailored %d, auto-applied %d%s" % (
        len(jobs), new, len(qualified), handled, applied,
        ("; errors: " + " | ".join(errors)) if errors else ""), uid)
    return {"fetched": len(jobs), "new": new, "tailored": handled, "applied": applied, "errors": errors}
