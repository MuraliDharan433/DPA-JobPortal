from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.db import Base, engine, migrate, backfill_fingerprints
from app.api.routes import auth, needs, oauth, portals, resumes, profile, jobs, applications, system
from app.services import scheduler

Base.metadata.create_all(engine)
migrate()
backfill_fingerprints()

app = FastAPI(title="Job Portal Automation")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
                   allow_methods=["*"], allow_headers=["*"])
for r in (auth.router, needs.router, portals.router, resumes.router, oauth.router, profile.router, jobs.router, applications.router, system.router):
    app.include_router(r)


@app.on_event("startup")
def _startup():
    scheduler.start()
