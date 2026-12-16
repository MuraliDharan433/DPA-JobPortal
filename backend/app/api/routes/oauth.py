"""Social login (Google, GitHub). Enabled per provider when its client id/secret are in backend/.env.
Redirect URI to register with the provider:  {FRONTEND_URL}/api/auth/<provider>/callback"""
import os
from urllib.parse import urlencode, quote
import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import create_token, create_state, verify_state
from app.models import User
from app.services.pipeline import get_profile

router = APIRouter(prefix="/api/auth", tags=["auth"])

PROVIDERS = {
    "google": dict(auth="https://accounts.google.com/o/oauth2/v2/auth",
                   token="https://oauth2.googleapis.com/token", scope="openid email profile"),
    "github": dict(auth="https://github.com/login/oauth/authorize",
                   token="https://github.com/login/oauth/access_token", scope="read:user user:email"),
}


def _cfg(p):
    cid = os.environ.get(p.upper() + "_CLIENT_ID", "")
    sec = os.environ.get(p.upper() + "_CLIENT_SECRET", "")
    return (cid, sec) if cid and sec else None


def _front():
    return os.environ.get("FRONTEND_URL", "http://localhost:3000").rstrip("/")


def _redirect_uri(p):
    return "%s/api/auth/%s/callback" % (_front(), p)


def _fail(msg):
    return RedirectResponse("%s/login?error=%s" % (_front(), quote(msg)))


@router.get("/providers")
def providers():
    return [p for p in PROVIDERS if _cfg(p)]


@router.get("/{provider}/login")
def social_login(provider: str):
    if provider not in PROVIDERS or not _cfg(provider):
        raise HTTPException(404, "%s sign-in is not configured" % provider)
    q = dict(client_id=_cfg(provider)[0], redirect_uri=_redirect_uri(provider), response_type="code",
             scope=PROVIDERS[provider]["scope"], state=create_state(provider))
    if provider == "google":
        q["prompt"] = "select_account"
    return RedirectResponse(PROVIDERS[provider]["auth"] + "?" + urlencode(q))


def _profile_from(provider, access_token):
    h = {"Authorization": "Bearer " + access_token, "Accept": "application/json"}
    if provider == "google":
        d = httpx.get("https://openidconnect.googleapis.com/v1/userinfo", headers=h, timeout=20).json()
        return (d.get("email") if d.get("email_verified") else None), d.get("name", "")
    u = httpx.get("https://api.github.com/user", headers=h, timeout=20).json()
    emails = httpx.get("https://api.github.com/user/emails", headers=h, timeout=20).json()
    verified = [e for e in emails if isinstance(e, dict) and e.get("verified")]
    primary = next((e for e in verified if e.get("primary")), verified[0] if verified else None)
    return (primary["email"] if primary else None), (u.get("name") or u.get("login") or "")


@router.get("/{provider}/callback")
def social_callback(provider: str, code: str = "", state: str = "", error: str = "",
                    db: Session = Depends(get_db)):
    if provider not in PROVIDERS or not _cfg(provider):
        return _fail("Provider not configured")
    if error or not code:
        return _fail("Sign-in was cancelled")
    if not verify_state(state, provider):
        return _fail("Sign-in expired, please try again")
    cid, sec = _cfg(provider)
    try:
        tr = httpx.post(PROVIDERS[provider]["token"], headers={"Accept": "application/json"}, timeout=20,
                        data=dict(client_id=cid, client_secret=sec, code=code,
                                  redirect_uri=_redirect_uri(provider), grant_type="authorization_code")).json()
        email, name = _profile_from(provider, tr["access_token"])
    except Exception:
        return _fail("Could not complete %s sign-in" % provider)
    if not email:
        return _fail("Your %s account has no verified email" % provider)
    email = email.lower()
    user = db.query(User).filter_by(email=email).first()
    if not user:
        user = User(email=email, password_hash="oauth")  # no password: can only sign in via provider
        db.add(user)
        db.commit()
        p = get_profile(db, user.id)
        p.email, p.name = email, name
        db.commit()
    return RedirectResponse("%s/auth/callback#token=%s&email=%s" % (_front(), create_token(user.id), quote(email)))
