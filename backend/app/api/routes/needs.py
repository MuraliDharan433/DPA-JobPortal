from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.api.deps import current_user
from app.core.db import get_db
from app.models import Application, User
from app.services import portal
from app.services.pipeline import get_profile

router = APIRouter(prefix="/api", tags=["needs"])


@router.get("/needs-attention")
def needs_attention(db: Session = Depends(get_db), u: User = Depends(current_user)):
    """Everything the bot is waiting on you for, computed from live state (so it clears itself when done)."""
    p = get_profile(db, u.id)
    items = []
    if not (p.base_resume or "").strip() or not p.target_roles:
        items.append(dict(id="profile", kind="profile", title="Add your resume and target roles",
                          message="I need your resume and the roles you want before I can search or apply.", action=dict(type="open", url="/settings", label="Open Settings")))
    states = portal.status(u.id)
    if p.portal_search is not False:
        for st in states:                      # one separate prompt per portal
            if not st["connected"]:
                items.append(dict(id="connect-" + st["name"], kind="connect", title="Connect %s" % st["label"],
                                  message=("Waiting for you to log in in the window that opened…" if st["connecting"] else
                                           "Log in to %s once so I can search and apply there. The login window opens on your computer; I never see your password." % st["label"]),
                                  action=dict(type="connect", portal=st["name"], label="Waiting…" if st["connecting"] else "Connect %s" % st["label"], disabled=bool(st["connecting"]))))
    if not (p.imap_user and p.imap_password):
        items.append(dict(id="email", kind="email", title="Add your email app password",
                          message="So I can read employer replies and update Viewed / Interview / Rejected automatically.", action=dict(type="open", url="/settings", label="Open Settings")))
    ready = 0
    for a in db.query(Application).filter_by(user_id=u.id).all():
        j = a.job
        if a.status in ("applied", "viewed", "interview", "offer", "rejected"):
            continue
        if a.pending_questions:
            items.append(dict(id="q%d" % a.id, kind="answers", title="Answer %d question(s) for %s at %s" % (len(a.pending_questions), j.title.strip()[:50], j.company or "the company"),
                              message="; ".join(q[:70] for q in a.pending_questions[:3]), action=dict(type="open", url="/applications/%d" % a.id, label="Answer now")))
        elif a.last_error and any(k in a.last_error.lower() for k in ("session has expired", "security check", "is not connected")):
            items.append(dict(id="s%d" % a.id, kind="session", title="Action needed to apply to %s" % j.title.strip()[:50],
                              message=a.last_error[:160], action=dict(type="connect_all", label="Reconnect portals")))
        elif a.status == "ready" and a.resume_path:
            ready += 1
    if ready and p.apply_mode == "review":
        items.append(dict(id="approve", kind="approve", title="%d application(s) ready for your approval" % ready,
                          message="Review mode is on. Open each one and press Approve, or switch Apply mode to Auto in Settings.", action=dict(type="open", url="/", label="Review on the board")))
    return items
