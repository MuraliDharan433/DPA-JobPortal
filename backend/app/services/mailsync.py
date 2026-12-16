"""Reads the user's mailbox over IMAP (Gmail app password) to
 1) update application status from employer replies, and
 2) import jobs from LinkedIn / Naukri / Indeed alert emails."""
import datetime as dt
import email
import imaplib
import re
from email.header import decode_header, make_header
from bs4 import BeautifulSoup
from app.models import Application, Job, SeenMail, set_status, log
from app.connectors import detect_ats

REJECT = re.compile(r"unfortunately|not (be )?moving forward|regret to inform|other candidates|"
                    r"decided not to|will not be proceeding|not selected|position has been filled", re.I)
INTERVIEW = re.compile(r"interview|schedule a (call|chat|time)|next (step|round)|assessment|"
                       r"coding challenge|technical screen|phone screen|availability", re.I)
OFFER = re.compile(r"pleased to offer|offer letter|extend (you )?an offer|job offer", re.I)
VIEWED = re.compile(r"application (was )?viewed|viewed your application|reviewing your application|"
                    r"under review|in review", re.I)
RECEIVED = re.compile(r"thank you for applying|thanks for applying|application (has been )?received|"
                      r"we received your application|successfully (applied|submitted)", re.I)

ALERT_SENDERS = {"linkedin": r"linkedin\.com/(comm/)?jobs/view/(\d+)",
                 "naukri": r"naukri\.com/job-listings[^\s\"'<>]*?(\d{8,})",
                 "indeed": r"indeed\.[a-z.]+/(?:viewjob|rc/clk|pagead/clk)[^\s\"'<>]*",
                 "glassdoor": r"glassdoor\.[a-z.]+/job-listing/[^\s\"'<>]+",
                 "foundit": r"foundit\.in/job/[^\s\"'<>]+",
                 "instahyre": r"instahyre\.com/job[^\s\"'<>]+"}


def _dec(v):
    try:
        return str(make_header(decode_header(v or "")))
    except Exception:
        return v or ""


def _body(msg):
    text, html = "", ""
    for part in msg.walk():
        ct = part.get_content_type()
        if ct not in ("text/plain", "text/html"):
            continue
        try:
            payload = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "ignore")
        except Exception:
            continue
        if ct == "text/plain":
            text += payload
        else:
            html += payload
    if not text and html:
        text = BeautifulSoup(html, "html.parser").get_text(" ", strip=True)
    return text, html


def _norm_company(c):
    return re.sub(r"\b(inc|ltd|llc|pvt|private|limited|corp|technologies|technology|software)\b\.?", "",
                  (c or "").lower()).strip(" ,.")


def classify(subject, body):
    t = subject + "\n" + body[:4000]
    if OFFER.search(t):
        return "offer"
    if REJECT.search(t):
        return "rejected"
    if INTERVIEW.search(t):
        return "interview"
    if VIEWED.search(t):
        return "viewed"
    if RECEIVED.search(t):
        return "applied"
    return None


def _import_alert(db, site, html, profile):
    uid = profile.user_id
    from app.services.matching import score_job
    soup = BeautifulSoup(html, "html.parser")
    pat = re.compile(ALERT_SENDERS[site])
    seen, added = set(), 0
    for a in soup.find_all("a", href=True):
        href = a["href"]
        m = pat.search(href)
        title = a.get_text(" ", strip=True)
        if not m or len(title) < 4 or title.lower() in ("view job", "apply", "see all jobs"):
            continue
        key = m.group(0)
        if key in seen:
            continue
        seen.add(key)
        if db.query(Job).filter_by(user_id=uid, source=site + "-alert", external_id=key).first():
            continue
        job = Job(user_id=uid, source=site + "-alert", external_id=key, ats="manual", title=title[:200],
                  company="", url=href, description="")
        job.score = score_job(job, profile)
        db.add(job)
        db.flush()
        db.add(Application(user_id=uid, job_id=job.id, status="found"))
        added += 1
    return added


def sync_mail(db, profile, days=14):
    uid = profile.user_id
    if not (profile.imap_user and profile.imap_password):
        log(db, "mail", "Mail sync skipped: IMAP user/app password not configured", profile.user_id)
        return {"skipped": True}
    M = imaplib.IMAP4_SSL(profile.imap_host or "imap.gmail.com")
    M.login(profile.imap_user, profile.imap_password)
    M.select("INBOX", readonly=True)
    since = (dt.date.today() - dt.timedelta(days=days)).strftime("%d-%b-%Y")
    _, data = M.search(None, "SINCE", since)
    ids = data[0].split()[-250:]
    updated = imported = 0
    apps = db.query(Application).join(Job).filter(
        Application.user_id == uid, Application.status.in_(["found", "tailored", "ready", "applied", "viewed", "interview"])).all()
    for mid in ids:
        _, raw = M.fetch(mid, "(RFC822)")
        msg = email.message_from_bytes(raw[0][1])
        msgid = msg.get("Message-ID") or mid.decode()
        if db.query(SeenMail).filter_by(user_id=uid, message_id=msgid).first():
            continue
        db.add(SeenMail(user_id=uid, message_id=msgid))
        sender = _dec(msg.get("From", "")).lower()
        subject = _dec(msg.get("Subject", ""))
        text, html = _body(msg)
        site = next((s for s in ALERT_SENDERS if s in sender), None)
        if site and html:
            imported += _import_alert(db, site, html, profile)
            continue
        status = classify(subject, text)
        if not status:
            continue
        hay = (sender + " " + subject + " " + text[:3000]).lower()
        best, best_len = None, 0
        for a in apps:
            c = _norm_company(a.job.company)
            if len(c) >= 3 and c in hay and len(c) > best_len:
                best, best_len = a, len(c)
        if best and set_status(db, best, status, "Email: %s (%s)" % (subject[:90], status)):
            updated += 1
    db.commit()
    M.logout()
    log(db, "mail", "Mail sync: %d status updates, %d jobs imported from alerts" % (updated, imported), uid)
    return {"updated": updated, "imported": imported}
