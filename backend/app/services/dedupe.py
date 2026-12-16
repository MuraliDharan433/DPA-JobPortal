import hashlib
import re


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


_SUFFIX = re.compile(r"\b(inc|ltd|llc|pvt|private|limited|corp|corporation|technologies|technology|software|solutions)\b")


def fingerprint(company: str, title: str, location: str = ""):
    """Same company + title + city = same job, whichever site it came from. None if company unknown.
    Only the first part of the location counts ("Bengaluru, India" == "Bengaluru, Karnataka, India"), so the
    same role advertised in different cities stays separate."""
    c = _SUFFIX.sub("", norm(company)).strip()
    t = norm(title)
    if not c or not t:
        return None
    city = norm(re.split(r"[,;(]", location or "")[0])
    return hashlib.sha1((c + "|" + t + "|" + city).encode()).hexdigest()[:16]


def text_hash(text: str) -> str:
    return hashlib.sha256(norm(text).encode()).hexdigest()


def family(source: str) -> str:
    """Which site a job came from: 'greenhouse:okta' -> greenhouse, 'linkedin-ext' -> linkedin, 'manual' -> manual."""
    return re.split(r"[:\-]", source or "")[0]


def cross_site_duplicate(db, user_id: int, fp, source: str):
    """An existing job with the same company/title/city from a *different* site (same site = separate openings)."""
    if not fp:
        return None
    from app.models import Job
    for j in db.query(Job).filter_by(user_id=user_id, fingerprint=fp):
        if family(j.source) != family(source):
            return j
    return None
