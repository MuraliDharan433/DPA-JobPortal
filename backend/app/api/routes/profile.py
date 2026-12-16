import io
import os
from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from app.core import config
from app.core.db import get_db
from app.services.pipeline import get_profile
from app.services.resumes import extract_text, resume_warnings, save_resume, ensure_default
import re
from app.api.deps import current_user
from app.models import User

router = APIRouter(prefix="/api/profile", tags=["profile"])

FIELDS = ["name", "email", "phone", "location", "links", "base_resume", "target_roles",
          "locations", "exclude_keywords", "companies", "sources", "min_score", "apply_mode",
          "dry_run", "schedule_minutes", "max_per_run", "scheduler_on", "imap_host",
          "imap_user", "imap_password", "adzuna_id", "adzuna_key", "adzuna_country", "answers", "portal_search", "include_unknown_location"]


@router.get("")
def read_profile(db: Session = Depends(get_db), u: User = Depends(current_user)):
    p = get_profile(db, u.id)
    d = {f: getattr(p, f) for f in FIELDS}
    d["llm"] = ("gemini:" + config.gemini_model()) if config.gemini_key() else ("claude" if os.environ.get("ANTHROPIC_API_KEY") else "")
    return d


def validate(body):
    errs = []
    if "email" in body and body["email"] and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", body["email"].strip()):
        errs.append("Email address is not valid")
    if body.get("phone") and not 7 <= len(re.sub(r"\D", "", body["phone"])) <= 15:
        errs.append("Phone number should have 7 to 15 digits")
    for k, v in (body.get("links") or {}).items():
        if v and not re.match(r"^https?://", v.strip()):
            errs.append("%s link must start with http:// or https://" % k.capitalize())
    if "schedule_minutes" in body and not 15 <= int(body["schedule_minutes"] or 0) <= 10080:
        errs.append("Search interval must be between 15 minutes and 7 days")
    if "min_score" in body and not 0 <= float(body["min_score"] or 0) <= 100:
        errs.append("Minimum match must be between 0 and 100")
    if "max_per_run" in body and not 1 <= int(body["max_per_run"] or 0) <= 50:
        errs.append("Max per run must be between 1 and 50")
    for c in body.get("companies") or []:
        if c.get("ats") not in ("greenhouse", "lever", "ashby") or not c.get("slug"):
            errs.append("Company board “%s:%s” is not valid (use greenhouse:name, lever:name or ashby:name)" % (c.get("ats"), c.get("slug")))
    seen = set()
    for a in body.get("answers") or []:
        k = (a.get("match") or "").strip().lower()
        if k and k in seen:
            errs.append("Duplicate screening answer for “%s”" % k)
        seen.add(k)
    return errs


@router.put("")
def update_profile(body: Dict[str, Any], db: Session = Depends(get_db), u: User = Depends(current_user)):
    errs = validate(body)
    if errs:
        raise HTTPException(422, "; ".join(errs))
    p = get_profile(db, u.id)
    for k, v in body.items():
        if k in FIELDS:
            setattr(p, k, v)
    warnings = []
    if "base_resume" in body and (body["base_resume"] or "").strip():
        from app.models import Resume
        from app.services.dedupe import text_hash
        ensure_default(db, p)
        d = db.query(Resume).filter_by(user_id=u.id, is_default=True).first()
        if d:  # keep the default library resume in step with edits made in Settings
            d.text, d.content_hash = body["base_resume"], text_hash(body["base_resume"])
        warnings = resume_warnings(body["base_resume"])
    db.commit()
    return {"ok": True, "warnings": warnings}


@router.post("/resume")
async def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db), u: User = Depends(current_user)):
    text = extract_text(file.filename, await file.read())
    p = get_profile(db, u.id)
    r = save_resume(db, p, (file.filename or "Resume").rsplit(".", 1)[0], text, make_default=True)
    return {"chars": len(text), "text": text, "id": r.id, "warnings": resume_warnings(text)}
