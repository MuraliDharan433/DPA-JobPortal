from fastapi import APIRouter, Depends, HTTPException
from app.api.deps import current_user
from app.models import User
from app.services import portal

router = APIRouter(prefix="/api/portals", tags=["portals"])


@router.get("")
def list_portals(u: User = Depends(current_user)):
    return dict(portals=portal.status(u.id), daily_cap=portal.DAILY_CAP)


@router.post("/verify")
def verify(u: User = Depends(current_user)):
    """Re-checks, in a hidden window, that each connected portal is really logged in."""
    portal.verify_all(u.id)
    return {"started": True}


@router.post("/connect-all")
def connect_all(u: User = Depends(current_user)):
    """Opens each not-yet-connected portal's login window in turn, on this computer, for YOU to log in."""
    return dict(started=portal.start_connect_all(u.id))


@router.post("/{name}/connect")
def connect(name: str, u: User = Depends(current_user)):
    """Opens a browser window on this computer for YOU to log in. The app never sees your password."""
    if name not in portal.PORTALS:
        raise HTTPException(404, "Unknown portal")
    return dict(started=portal.start_connect(u.id, name))


@router.post("/{name}/disconnect")
def disconnect(name: str, u: User = Depends(current_user)):
    removed = portal.forget(u.id, name)      # also deletes that portal's saved login cookies
    return {"ok": True, "cookies_removed": removed}
