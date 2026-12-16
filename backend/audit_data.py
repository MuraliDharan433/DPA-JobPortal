"""Finds (and with --fix removes) duplicate jobs, duplicate resumes and duplicate screening answers.

  cd backend && .venv/bin/python audit_data.py          # report only
  cd backend && .venv/bin/python audit_data.py --fix    # clean up
"""
import sys
from collections import defaultdict
from app.core.db import SessionLocal, migrate, backfill_fingerprints, Base, engine
from app.models import Application, Event, Job, Profile, Resume, User, RANK
from app.services.dedupe import family, fingerprint, text_hash
from app.services.resumes import ensure_default

FIX = "--fix" in sys.argv
Base.metadata.create_all(engine); migrate(); backfill_fingerprints()
db = SessionLocal()
problems = 0
for u in db.query(User).all():
    print("== user", u.email)
    # duplicate jobs
    groups = defaultdict(list)
    for j in db.query(Job).filter_by(user_id=u.id):
        fp = fingerprint(j.company, j.title, j.location)
        if fp:
            groups[fp].append(j)
    for fp, jobs in groups.items():
        if len(jobs) < 2:
            continue
        # keep the job whose application is furthest along
        jobs.sort(key=lambda j: -(RANK.get(j.application.status, -1) if j.application else -2))
        keep = jobs[0]
        drop = [j for j in jobs[1:] if family(j.source) != family(keep.source)]  # same-site copies are separate openings
        if not drop:
            continue
        problems += 0
        print("  cross-site duplicate: %s @ %s  (keeping #%d from %s, dropping %s)" % (
            keep.title[:45], keep.company, keep.id, family(keep.source), ", ".join(family(j.source) for j in drop)))
        problems += len(drop)
        if FIX:
            for d in drop:
                if d.application:
                    db.query(Event).filter_by(application_id=d.application.id).delete()
                    db.delete(d.application)
                db.delete(d)
    # duplicate resumes
    ensure_default(db, db.query(Profile).filter_by(user_id=u.id).first())
    seen = {}
    for r in db.query(Resume).filter_by(user_id=u.id).order_by(Resume.is_default.desc(), Resume.id):
        h = text_hash(r.text)
        if h in seen:
            problems += 1
            print("  duplicate resume: '%s' is the same as '%s'" % (r.name, seen[h]))
            if FIX:
                db.delete(r)
        else:
            seen[h] = r.name
    # duplicate screening answers
    p = db.query(Profile).filter_by(user_id=u.id).first()
    keys, clean = set(), []
    for a in (p.answers or []):
        k = (a.get("match") or "").strip().lower()
        if k in keys:
            problems += 1
            print("  duplicate screening answer:", k[:60])
            continue
        keys.add(k)
        clean.append(a)
    if FIX:
        p.answers = clean
db.commit()
print("\n%d problem(s) %s" % (problems, "fixed" if FIX else "found (run with --fix to clean up)"))
