"""Resume library: several resumes per user, duplicate detection, best-resume choice per job."""
import io
import re
from types import SimpleNamespace
from fastapi import HTTPException
from app.models import Resume
from app.services.dedupe import text_hash
from app.services.matching import skill_overlap, title_score


def extract_text(filename: str, raw: bytes) -> str:
    name = (filename or "").lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader
        return "\n".join((pg.extract_text() or "") for pg in PdfReader(io.BytesIO(raw)).pages).strip()
    if name.endswith(".docx"):
        import docx
        return "\n".join(p.text for p in docx.Document(io.BytesIO(raw)).paragraphs).strip()
    return raw.decode("utf-8", "ignore").strip()


def resume_warnings(text: str):
    w = []
    if len(text.strip()) < 200:
        w.append("This resume is very short (under 200 characters). Check the text was read correctly.")
    if re.search(r"\[[^\]\n]{6,}\]", text):
        w.append("The resume contains bracketed placeholder text such as “[...]”. Replace or remove it before applying.")
    if not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", text):
        w.append("No email address found in the resume text.")
    return w


def ensure_default(db, profile):
    """Older accounts keep their resume in profile.base_resume: bring it into the library once."""
    if profile.base_resume and profile.base_resume.strip() and \
            not db.query(Resume).filter_by(user_id=profile.user_id).first():
        db.add(Resume(user_id=profile.user_id, name="Main resume", text=profile.base_resume,
                      content_hash=text_hash(profile.base_resume), is_default=True))
        db.commit()


def save_resume(db, profile, name: str, text: str, make_default: bool = False):
    text = (text or "").strip()
    if not text:
        raise HTTPException(400, "The resume is empty")
    ensure_default(db, profile)
    h = text_hash(text)
    dup = db.query(Resume).filter_by(user_id=profile.user_id, content_hash=h).first()
    if dup:
        raise HTTPException(409, "This resume is already saved as “%s”" % dup.name)
    first = not db.query(Resume).filter_by(user_id=profile.user_id).first()
    r = Resume(user_id=profile.user_id, name=(name or "Resume").strip()[:80], text=text,
               content_hash=h, is_default=first or make_default)
    if r.is_default:
        db.query(Resume).filter_by(user_id=profile.user_id).update({"is_default": False})
        profile.base_resume = text
    db.add(r)
    db.commit()
    return r


def pick_resume(db, profile, job):
    """Choose the library resume that fits the job best (resume name can hint the role, e.g. 'QA Automation').
    Falls back to the default. Returns (text, name)."""
    ensure_default(db, profile)
    rs = db.query(Resume).filter_by(user_id=profile.user_id).all()
    if not rs:
        return profile.base_resume, None
    def fit(r):
        return (skill_overlap(r.text, job.description or job.title)[0] + 0.5 * title_score(job.title, [r.name]),
                r.is_default)
    best = max(rs, key=fit)
    return best.text, best.name


def shim_profile(profile, text):
    """A copy of the profile whose base_resume is the chosen resume (for tailoring)."""
    return SimpleNamespace(name=profile.name, email=profile.email, phone=profile.phone,
                           location=profile.location, base_resume=text, user_id=profile.user_id)
