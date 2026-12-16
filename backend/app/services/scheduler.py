"""One background tick (every 5 min) walks all users and runs whatever is due for each."""
import datetime as dt
from apscheduler.schedulers.background import BackgroundScheduler
from app.core.db import SessionLocal
from app.models import Profile, log
from app.services.pipeline import run_pipeline, RUNNING
from app.services.mailsync import sync_mail

sched = BackgroundScheduler()
MAIL_EVERY_MIN = 30


def _due(last, minutes):
    return last is None or dt.datetime.utcnow() - last >= dt.timedelta(minutes=minutes)


def tick():
    db = SessionLocal()
    try:
        for p in db.query(Profile).filter(Profile.scheduler_on == True).all():  # noqa: E712
            uid = p.user_id
            if uid not in RUNNING and _due(p.last_run_at, max(15, p.schedule_minutes or 180)):
                RUNNING.add(uid)
                try:
                    run_pipeline(db, uid)
                except Exception as e:
                    db.rollback()
                    log(db, "discover", "Error: %s" % str(e)[:300], uid)
                finally:
                    RUNNING.discard(uid)
            if p.imap_user and p.imap_password and _due(p.last_mail_at, MAIL_EVERY_MIN):
                p.last_mail_at = dt.datetime.utcnow()
                db.commit()
                try:
                    sync_mail(db, p)
                except Exception as e:
                    db.rollback()
                    log(db, "mail", "Error: %s" % str(e)[:300], uid)
    finally:
        db.close()


def start():
    if not sched.running:
        sched.start()
    if not sched.get_job("tick"):
        sched.add_job(tick, "interval", minutes=5, id="tick", max_instances=1, coalesce=True)


def next_runs(profile):
    if not profile.scheduler_on:
        return {}
    base = profile.last_run_at or dt.datetime.utcnow()
    nxt = base + dt.timedelta(minutes=max(15, profile.schedule_minutes or 180))
    return {"pipeline": (nxt.isoformat() + "Z")}
