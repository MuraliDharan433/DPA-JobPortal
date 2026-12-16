import datetime as dt
from typing import Optional
from sqlalchemy import (Column, Integer, String, Text, Float, Boolean, DateTime,
                        ForeignKey, JSON, UniqueConstraint)
from sqlalchemy.orm import relationship
from app.core.db import Base

STATUSES = ["found", "tailored", "ready", "applied", "viewed",
            "interview", "offer", "rejected", "failed"]
RANK = {s: i for i, s in enumerate(["found", "tailored", "ready", "applied",
                                    "viewed", "interview", "offer"])}


def now():
    return dt.datetime.utcnow()


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, index=True)
    password_hash = Column(String)
    created_at = Column(DateTime, default=now)


class Profile(Base):
    __tablename__ = "profile"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True)
    last_run_at = Column(DateTime, nullable=True)
    last_mail_at = Column(DateTime, nullable=True)
    name = Column(String, default="")
    email = Column(String, default="")
    phone = Column(String, default="")
    location = Column(String, default="")
    links = Column(JSON, default=dict)            # {"linkedin": "...", "github": "..."}
    base_resume = Column(Text, default="")        # markdown-ish text
    target_roles = Column(JSON, default=list)     # ["Python Developer", ...]
    locations = Column(JSON, default=list)        # ["Remote", "Bangalore"]
    exclude_keywords = Column(JSON, default=list)  # ["intern", "senior director"]
    companies = Column(JSON, default=list)        # [{"ats":"greenhouse","slug":"stripe"}]
    sources = Column(JSON, default=lambda: ["remoteok", "remotive", "arbeitnow"])
    min_score = Column(Float, default=40)
    apply_mode = Column(String, default="review")  # review | auto
    dry_run = Column(Boolean, default=True)        # fill forms but do not submit
    schedule_minutes = Column(Integer, default=180)
    max_per_run = Column(Integer, default=10)
    scheduler_on = Column(Boolean, default=True)
    imap_host = Column(String, default="imap.gmail.com")
    imap_user = Column(String, default="")
    imap_password = Column(String, default="")    # Gmail app password
    adzuna_id = Column(String, default="")
    adzuna_key = Column(String, default="")
    adzuna_country = Column(String, default="in")
    include_unknown_location = Column(Boolean, default=False)  # keep jobs that list no location
    portal_search = Column(Boolean, default=True)  # search connected portals automatically
    answers = Column(JSON, default=list)          # [{"match": "authorized to work", "value": "Yes"}]


class Job(Base):
    __tablename__ = "jobs"
    __table_args__ = (UniqueConstraint("user_id", "source", "external_id"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    source = Column(String, index=True)
    external_id = Column(String)
    ats = Column(String, default="manual")        # greenhouse|lever|ashby|workable|manual
    fingerprint = Column(String, index=True)      # company+title hash: same job on different sites
    title = Column(String, default="")
    company = Column(String, default="")
    location = Column(String, default="")
    url = Column(String, default="")
    description = Column(Text, default="")
    posted_at = Column(String, default="")
    score = Column(Float, default=0)
    created_at = Column(DateTime, default=now)
    application = relationship("Application", back_populates="job", uselist=False)


class Application(Base):
    __tablename__ = "applications"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), unique=True)
    status = Column(String, default="found", index=True)
    resume_text = Column(Text, default="")
    resume_path = Column(String, default="")
    cover_letter = Column(Text, default="")
    notes = Column(Text, default="")
    last_error = Column(Text, default="")
    pending_questions = Column(JSON, default=list)   # unanswered required form questions
    applied_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)
    job = relationship("Job", back_populates="application")
    events = relationship("Event", back_populates="application",
                          order_by="Event.ts", cascade="all, delete-orphan")


class Event(Base):
    __tablename__ = "events"
    id = Column(Integer, primary_key=True)
    application_id = Column(Integer, ForeignKey("applications.id"))
    ts = Column(DateTime, default=now)
    message = Column(String)
    application = relationship("Application", back_populates="events")


class RunLog(Base):
    __tablename__ = "run_logs"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    ts = Column(DateTime, default=now)
    kind = Column(String)
    message = Column(Text)


class SeenMail(Base):
    __tablename__ = "seen_mail"
    __table_args__ = (UniqueConstraint("user_id", "message_id"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    message_id = Column(String)


def set_status(db, app, status: str, msg: Optional[str] = None, force: bool = False):
    """Move an application to a new status without downgrading progress."""
    old = app.status
    if not force and old != status:
        if status == "rejected" and old == "offer":
            return False
        if status not in ("rejected", "failed") and old in RANK and status in RANK \
                and RANK[status] <= RANK[old]:
            return False
    app.status = status
    if status == "applied" and not app.applied_at:
        app.applied_at = now()
    db.add(Event(application=app, message=msg or ("Status: %s -> %s" % (old, status))))
    return True


def log(db, kind: str, message: str, user_id: Optional[int] = None):
    db.add(RunLog(user_id=user_id, kind=kind, message=message))
    db.commit()


class Resume(Base):
    __tablename__ = "resumes"
    __table_args__ = (UniqueConstraint("user_id", "content_hash"),)
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    name = Column(String, default="Resume")
    text = Column(Text, default="")
    content_hash = Column(String)
    is_default = Column(Boolean, default=False)
    created_at = Column(DateTime, default=now)
