import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data")
RESUME_DIR = os.path.join(DATA_DIR, "resumes")
SHOT_DIR = os.path.join(DATA_DIR, "shots")
for d in (RESUME_DIR, SHOT_DIR):
    os.makedirs(d, exist_ok=True)

engine = create_engine(
    "sqlite:///" + os.path.join(DATA_DIR, "jobs.db"),
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def migrate():
    """Add columns introduced after a database was first created (SQLite has no auto-migrate)."""
    from sqlalchemy import text
    with engine.begin() as c:
        cols = {r[1] for r in c.execute(text("PRAGMA table_info(profile)"))}
        if cols and "include_unknown_location" not in cols:
            c.execute(text("ALTER TABLE profile ADD COLUMN include_unknown_location BOOLEAN DEFAULT 0"))
        if cols and "portal_search" not in cols:
            c.execute(text("ALTER TABLE profile ADD COLUMN portal_search BOOLEAN DEFAULT 1"))
        if cols and "answers" not in cols:
            c.execute(text("ALTER TABLE profile ADD COLUMN answers JSON"))
        jcols = {r[1] for r in c.execute(text("PRAGMA table_info(jobs)"))}
        if jcols and "fingerprint" not in jcols:
            c.execute(text("ALTER TABLE jobs ADD COLUMN fingerprint VARCHAR"))
        acols = {r[1] for r in c.execute(text("PRAGMA table_info(applications)"))}
        if acols and "pending_questions" not in acols:
            c.execute(text("ALTER TABLE applications ADD COLUMN pending_questions JSON"))


def backfill_fingerprints():
    from app.models import Job
    from app.services.dedupe import fingerprint
    db = SessionLocal()
    try:
        for j in db.query(Job).all():   # recompute: cheap, and keeps old rows in step with the current rule
            j.fingerprint = fingerprint(j.company, j.title, j.location)
        db.commit()
    finally:
        db.close()
