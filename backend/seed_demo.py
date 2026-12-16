"""Creates an empty login for trying the UI (no sample data). Safe to re-run.

  cd backend && .venv/bin/python seed_demo.py

Set DEMO_PASSWORD to choose the password (otherwise a random one is generated for a NEW account and printed).
"""
from app.core.db import Base, engine, SessionLocal
from app.core.security import hash_password
from app.models import User
from app.services.pipeline import get_profile

import os
import secrets

DEMO_EMAIL = os.environ.get("DEMO_EMAIL", "demo@jobportal.test")
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(9)   # printed once below if generated

Base.metadata.create_all(engine)
db = SessionLocal()
u = db.query(User).filter_by(email=DEMO_EMAIL).first()
created = False
if not u:
    created = True
    u = User(email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD))
    db.add(u)
    db.commit()
get_profile(db, u.id)  # empty profile: add your own real resume and details in Settings
print("Demo account ready:", DEMO_EMAIL)
if created and not os.environ.get("DEMO_PASSWORD"):
    print("Generated password (shown once):", DEMO_PASSWORD)
