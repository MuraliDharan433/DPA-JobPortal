"""LinkedIn / Naukri / Indeed support through a browser session that the USER logs in to.

How it works
- "Connect": opens a normal browser window on this computer. You log in yourself (the app never sees
  your password). The login is kept in a private browser profile under backend/data/browser_profiles/<user>.
- "Apply": the app opens the job link in that logged-in profile and walks the application steps, filling
  contact details, uploading the tailored resume and answering questions from your saved answers.
- Safeguards: dry run by default (stops before the final Submit), a daily cap, human-like pauses, one browser
  task at a time, and a hard stop on CAPTCHA / verification / login walls. It never solves CAPTCHAs.

Automating these sites is against their terms of use and your account can be restricted. Use at your own risk.
The selectors are best-effort and these sites change their pages often.
"""
import json
import os
import random
import re
import threading
import time
from urllib.parse import urlparse
from app.core.db import DATA_DIR, SHOT_DIR

PORTALS = {
    "linkedin": dict(label="LinkedIn", login="https://www.linkedin.com/login", cookies={"li_at"}),
    "naukri": dict(label="Naukri", login="https://www.naukri.com/nlogin/login", cookies={"nauk_at"}),
    "indeed": dict(label="Indeed", login="https://secure.indeed.com/auth", cookies={"PPID"}),
    "foundit": dict(label="Foundit", login="https://www.foundit.in/rio/login", cookies=set()),
    "glassdoor": dict(label="Glassdoor", login="https://www.glassdoor.co.in/profile/login_input.htm", cookies=set()),
    "shine": dict(label="Shine", login="https://www.shine.com/myshine/login/", cookies=set()),
    "timesjobs": dict(label="TimesJobs", login="https://www.timesjobs.com/candidate/login.html", cookies=set()),
    "instahyre": dict(label="Instahyre", login="https://www.instahyre.com/login/", cookies=set()),
    "wellfound": dict(label="Wellfound", login="https://wellfound.com/login", cookies=set()),
    "hirist": dict(label="Hirist", login="https://www.hirist.tech/login", cookies=set()),
}
DAILY_CAP = 15            # max portal applications per user per day
LOCK = threading.Lock()   # only one browser task at a time (they share a profile)
CONNECTING = set()        # (user_id, portal) windows currently open
CONNECT_QUEUE = {}        # user_id -> portals still waiting for their login window
CONNECT_ERRORS = {}       # (user_id, portal) -> why the last connect attempt did not finish

BLOCK = re.compile(r"captcha|verify (that )?you('| a)re (a )?human|security check|unusual activity|are you a robot|"
                   r"verification code|two-step verification|confirm it'?s you", re.I)
SUCCESS = re.compile(r"application (was )?(sent|submitted)|successfully applied|you('ve| have) (successfully )?applied|"
                     r"applied successfully|your application has been|thank you for applying", re.I)
LABEL_JS = """(e) => { const l = e.id && document.querySelector('label[for="'+e.id+'"]');
  let t = (l && l.innerText) || e.getAttribute('aria-label') || '', n = e;
  for (let i = 0; !t && i < 5 && n; i++) { n = n.parentElement;
    t = ((n && n.innerText) || '').split('\\n').map(x => x.trim()).filter(x => x && !/^select/i.test(x))[0] || ''; }
  return (t || e.name || e.id || 'field').trim().slice(0, 200) }"""


def portal_of(job_or_url):
    url = job_or_url if isinstance(job_or_url, str) else (getattr(job_or_url, "url", "") or "")
    host = urlparse(url).netloc.lower()
    for name in PORTALS:
        if name in host:
            return name
    return None


# ---------- session state (one small JSON file per user) ----------
def _dir(uid):
    d = os.path.join(DATA_DIR, "browser_profiles", str(uid))
    os.makedirs(d, exist_ok=True)
    return d


def _state_path(uid):
    return os.path.join(_dir(uid), "portals.json")


def get_state(uid):
    try:
        return json.load(open(_state_path(uid)))
    except Exception:
        return {}


def mark_connected(uid, portal, verified=True):
    st = get_state(uid)
    st[portal] = dict(connected_at=time.strftime("%Y-%m-%dT%H:%M:%S"), verified=verified)
    json.dump(st, open(_state_path(uid), "w"))


def disconnect(uid, portal):
    st = get_state(uid)
    st.pop(portal, None)
    json.dump(st, open(_state_path(uid), "w"))


COOKIE_DOMAIN = {"linkedin": "linkedin.com", "naukri": "naukri.com", "indeed": "indeed.com", "foundit": "foundit.in",
                 "glassdoor": "glassdoor", "shine": "shine.com", "timesjobs": "timesjobs.com", "instahyre": "instahyre.com",
                 "wellfound": "wellfound.com", "hirist": "hirist.tech"}


def forget(uid, portal):
    """Disconnect AND delete this portal's saved cookies from the private browser profile, so it is not used again."""
    disconnect(uid, portal)
    dom = COOKIE_DOMAIN.get(portal, portal)
    try:
        with LOCK:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                kw = dict(user_data_dir=_dir(uid), headless=True)
                try:
                    ctx = p.chromium.launch_persistent_context(channel="chrome", **kw)
                except Exception:
                    ctx = p.chromium.launch_persistent_context(**kw)
                try:
                    before = len(ctx.cookies())
                    keep = [c for c in ctx.cookies() if dom not in c.get("domain", "")]
                    ctx.clear_cookies()
                    if keep:
                        ctx.add_cookies(keep)
                    return before - len(keep)
                finally:
                    ctx.close()
    except Exception:
        return 0


def status(uid):
    st = get_state(uid)
    return [dict(name=n, label=c["label"], connected=n in st, verified=st.get(n, {}).get("verified", False),
                 connected_at=st.get(n, {}).get("connected_at"), connecting=(uid, n) in CONNECTING,
                 verifying=(uid, n) in VERIFYING, queued=n in CONNECT_QUEUE.get(uid, []) and (uid, n) not in CONNECTING, error=CONNECT_ERRORS.get((uid, n)))
            for n, c in PORTALS.items()]


def _launch(p, uid):
    kw = dict(user_data_dir=_dir(uid), headless=bool(os.environ.get("JOBPORTAL_HEADLESS")), viewport={"width": 1280, "height": 860})
    try:
        return p.chromium.launch_persistent_context(channel="chrome", **kw)   # your installed Chrome, if present
    except Exception:
        return p.chromium.launch_persistent_context(**kw)


AUTH_PAGES = {   # a page that only works when logged in (it bounces to a login page otherwise)
    "linkedin": "https://www.linkedin.com/feed/", "naukri": "https://www.naukri.com/mnjuser/homepage",
    "indeed": "https://in.indeed.com/account/view", "foundit": "https://www.foundit.in/seeker/dashboard",
    "glassdoor": "https://www.glassdoor.co.in/member/profile/", "shine": "https://www.shine.com/myshine/dashboard/",
    "timesjobs": "https://www.timesjobs.com/candidate/my-profile.html", "instahyre": "https://www.instahyre.com/candidate/opportunities/",
    "wellfound": "https://wellfound.com/jobs", "hirist": "https://www.hirist.tech/my-profile"}
LOGGED_OUT_URL = re.compile(r"login|log-in|signin|sign-in|sign_in|authwall|/auth|nlogin|/uas/|register|signup", re.I)
VERIFYING = set()


def _check_session_unlocked(uid, portal):
    """True = logged in, False = clearly logged out, None = could not tell. Uses a hidden browser window."""
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        kw = dict(user_data_dir=_dir(uid), headless=True, viewport={"width": 1200, "height": 800})
        try:
            ctx = p.chromium.launch_persistent_context(channel="chrome", **kw)
        except Exception:
            ctx = p.chromium.launch_persistent_context(**kw)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            page.goto(AUTH_PAGES[portal], wait_until="domcontentloaded", timeout=40000)
            try:
                page.wait_for_load_state("networkidle", timeout=8000)
            except Exception:
                pass
            page.wait_for_timeout(1500)
            if LOGGED_OUT_URL.search(page.url) or page.query_selector("input[type=password]"):
                return False
            body = (page.inner_text("body") or "")[:1500].lower()
            if "page not found" in body or "404" in body[:200]:
                return None                      # our guessed address does not exist: cannot tell
            return True
        except Exception:
            return None
        finally:
            try:
                ctx.close()
            except Exception:
                pass


def verify_all(uid):
    """Re-check every portal that is marked connected and correct the status. Runs in the background."""
    def run():
        try:
            for n in list(get_state(uid)):
                VERIFYING.add((uid, n))
                try:
                    with LOCK:
                        res = _check_session_unlocked(uid, n)
                    if res is True:
                        mark_connected(uid, n, True)
                    elif res is False:
                        disconnect(uid, n)
                        CONNECT_ERRORS[(uid, n)] = "You are not logged in to %s. Click Connect, log in, then close the window." % PORTALS[n]["label"]
                finally:
                    VERIFYING.discard((uid, n))
        except Exception:
            pass
    threading.Thread(target=run, daemon=True).start()


def start_connect(uid, portal):
    if portal not in PORTALS or (uid, portal) in CONNECTING:
        return False
    CONNECTING.add((uid, portal))
    CONNECT_ERRORS.pop((uid, portal), None)
    threading.Thread(target=_connect_thread, args=(uid, portal), daemon=True).start()
    return True


def start_connect_all(uid):
    """Open the login windows one after another for every portal that is not connected yet."""
    if CONNECT_QUEUE.get(uid):
        return []
    todo = [n for n in PORTALS if n not in get_state(uid)]
    if todo:
        CONNECT_QUEUE[uid] = list(todo)
        threading.Thread(target=_connect_all_thread, args=(uid, todo), daemon=True).start()
    return todo


def _connect_all_thread(uid, todo):
    try:
        for n in todo:
            CONNECTING.add((uid, n))
            CONNECT_ERRORS.pop((uid, n), None)
            _connect_thread(uid, n)          # blocks until this window is closed or login is detected
            CONNECT_QUEUE[uid] = [x for x in CONNECT_QUEUE.get(uid, []) if x != n]
    finally:
        CONNECT_QUEUE.pop(uid, None)


def _connect_thread(uid, portal):
    try:
        with LOCK:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                ctx = _launch(p, uid)
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto(PORTALS[portal]["login"], wait_until="domcontentloaded", timeout=45000)
                t0, verified = time.time(), False
                while time.time() - t0 < 600:        # give the user up to 10 minutes to log in
                    try:
                        if not ctx.pages:
                            break
                        names = {c["name"] for c in ctx.cookies()}
                    except Exception:
                        break
                    if names & PORTALS[portal]["cookies"]:
                        verified = True
                        break
                    time.sleep(2)
                if verified:
                    time.sleep(4)                    # let the session cookies flush to disk
                try:
                    ctx.close()
                except Exception:
                    pass
                if verified:
                    mark_connected(uid, portal, True)
                else:                                # window was closed: check whether you really are logged in
                    res = _check_session_unlocked(uid, portal)
                    if res is True:
                        mark_connected(uid, portal, True)
                    elif res is None and time.time() - t0 > 20:
                        mark_connected(uid, portal, False)   # cannot confirm for this site: flagged "unverified"
                    else:
                        CONNECT_ERRORS[(uid, portal)] = "You were not logged in to %s when the window closed. Click Connect, log in fully, then close it." % PORTALS[portal]["label"]
    except Exception as e:
        CONNECT_ERRORS[(uid, portal)] = "Could not open the login window: %s" % str(e)[:200].replace("\n", " ")
    finally:
        CONNECTING.discard((uid, portal))


# ---------- applying ----------
def _pause(a=0.7, b=1.7):
    time.sleep(random.uniform(a, b))


def _text(el):
    try:
        return ((el.inner_text() or el.get_attribute("value") or el.get_attribute("aria-label") or "")).strip().lower()
    except Exception:
        return ""


def _buttons(scope):
    out = []
    for b in scope.query_selector_all("button, input[type=submit], input[type=button], [role=button], a[role=button]"):
        try:
            if b.is_visible() and b.is_enabled():
                out.append((b, _text(b) or (b.get_attribute("aria-label") or "").lower()))
        except Exception:
            pass
    return out


def _builtin(label, profile):
    l = label.lower()
    first, _, last = (profile.name or "").partition(" ")
    pairs = [("phone", profile.phone), ("mobile", profile.phone), ("email", profile.email), ("first name", first),
             ("last name", last or first), ("full name", profile.name), ("your name", profile.name),
             ("city", (profile.location or "").split(",")[0]), ("location", profile.location)]
    for k, v in pairs:
        if k in l and v:
            return v
    return None


def _answer_for(label, profile, rules):
    return _builtin(label, profile) or next((v for k, v in rules if k in label.lower()), None)


def _fill_step(scope, page, profile, rules, resume_path):
    """Fill what we can in the current step; return the required questions we could not answer."""
    missing = {}
    seen_radio = set()
    for el in scope.query_selector_all("input, textarea, select"):
        try:
            typ = (el.get_attribute("type") or "").lower()
            tag = el.evaluate("e => e.tagName").lower()
            if typ in ("hidden", "submit", "button", "image", "reset") or not el.is_enabled():
                continue
            if typ == "file":
                if resume_path and not el.evaluate("e => e.files && e.files.length"):
                    el.set_input_files(resume_path)
                    _pause(1, 2)
                continue
            if not el.is_visible():
                continue
            label = page.evaluate(LABEL_JS, el)
            req = el.get_attribute("required") is not None or el.get_attribute("aria-required") == "true" or label.rstrip().endswith("*")
            ans = _answer_for(label, profile, rules)
            if typ == "radio":
                name = el.get_attribute("name") or label
                if name in seen_radio:
                    continue
                seen_radio.add(name)
                group = [r for r in scope.query_selector_all("input[type=radio]") if (r.get_attribute("name") or "") == (el.get_attribute("name") or "")]
                if any(r.is_checked() for r in group):
                    continue
                if ans:
                    for r in group:
                        lt = page.evaluate("e => (e.labels && e.labels[0] && e.labels[0].innerText) || e.value || ''", r).strip().lower()
                        if lt == ans.lower() or lt.startswith(ans.lower()):
                            r.check(force=True)
                            break
                    else:
                        missing[label] = 1
                elif req:
                    missing[label] = 1
                continue
            if typ == "checkbox":
                if ans and ans.lower() in ("yes", "true", "agree") and not el.is_checked():
                    el.check(force=True)
                elif req and not el.is_checked():
                    missing[label] = 1
                continue
            if tag == "select":
                cur = (el.evaluate("e => e.options[e.selectedIndex] ? e.options[e.selectedIndex].text : ''") or "").lower()
                if cur and not cur.startswith("select") and not cur.startswith("choose") and cur.strip():
                    continue
                if ans:
                    try:
                        el.select_option(label=ans)
                    except Exception:
                        el.select_option(index=next((i for i, t in enumerate(el.evaluate("e => [...e.options].map(o => o.text.toLowerCase())"))
                                                     if t.startswith(ans.lower())), 0))
                elif req:
                    missing[label] = 1
                continue
            if el.input_value():
                continue
            if ans:
                el.fill(str(ans))
            elif req:
                missing[label] = 1
        except Exception:
            continue
    return list(missing)


def _find_apply_button(page, portal):
    sel = {"linkedin": ["button.jobs-apply-button", "button[aria-label*='Easy Apply']"],
           "naukri": ["#apply-button", "button#apply-button", "button.apply-button"],
           "indeed": ["#indeedApplyButton", "button[id*='indeedApply']", "button[data-testid*='apply']"]}.get(portal, [])
    for s in sel:
        b = page.query_selector(s)
        if b and b.is_visible():
            return b, _text(b)
    for b, t in _buttons(page):
        if re.search(r"\b(easy apply|apply now|apply)\b", t) and "save" not in t:
            return b, t
    return None, ""


def apply_portal(job, application, profile):
    """Returns (ok, message). Sets application.pending_questions when it needs the user's answers."""
    portal = portal_of(job)
    uid = profile.user_id
    if not portal:
        return False, "Not a LinkedIn, Naukri or Indeed link"
    if portal not in get_state(uid):
        return False, "%s is not connected. Open Settings → Job portals and click Connect, then log in." % PORTALS[portal]["label"]
    if not application.resume_path or not os.path.exists(application.resume_path):
        return False, "No tailored resume PDF found"
    rules = [((a.get("match") or "").strip().lower(), str(a.get("value", "")).strip())
             for a in (profile.answers or []) if (a.get("match") or "").strip() and str(a.get("value", "")).strip()]
    shot = os.path.join(SHOT_DIR, "portal_%d_%d.png" % (application.id, int(time.time())))
    if not LOCK.acquire(timeout=5):
        return False, "Another browser task is running. Try again in a minute."
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            ctx = _launch(p, uid)
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                page.goto(job.url, wait_until="domcontentloaded", timeout=45000)
                try:
                    page.wait_for_load_state("networkidle", timeout=10000)
                except Exception:
                    pass
                _pause(1.5, 2.5)
                body = page.inner_text("body")
                if BLOCK.search(body[:3000]):
                    page.screenshot(path=shot)
                    return False, "The site is asking for a security check. Complete it yourself in Settings → Connect, then retry (screenshot %s)" % shot
                if page.query_selector("input[type=password]") or re.search(r"/(login|authwall|uas/login|nlogin)", page.url):
                    disconnect(uid, portal)
                    return False, "Your %s session has expired. Reconnect it in Settings → Job portals." % PORTALS[portal]["label"]
                if re.search(r"already applied|applied on|you applied", body[:3000], re.I):
                    return True, "Already applied on %s (found on the page)" % PORTALS[portal]["label"]
                btn, t = _find_apply_button(page, portal)
                if not btn:
                    page.screenshot(path=shot)
                    return False, "No Apply button found (the job may be closed). Screenshot %s" % shot
                if re.search(r"company site|external|careers", t):
                    return False, "This job applies on the company’s own site, not through %s. Open the link and apply there." % PORTALS[portal]["label"]
                before = len(ctx.pages)
                btn.click()
                _pause(2, 3)
                target = ctx.pages[-1] if len(ctx.pages) > before else page
                for step in range(1, 14):
                    target.wait_for_timeout(800)
                    if BLOCK.search(target.inner_text("body")[:3000]):
                        target.screenshot(path=shot)
                        return False, "Security check appeared at step %d. Complete it manually (screenshot %s)" % (step, shot)
                    scope = next((d for d in target.query_selector_all("[role=dialog]") if d.is_visible()), None) or target
                    missing = _fill_step(scope, target, profile, rules, application.resume_path)
                    application.pending_questions = missing
                    if missing:
                        target.screenshot(path=shot)
                        return False, "Needs your answers for %d question(s): %s (screenshot %s)" % (
                            len(missing), "; ".join(m[:70] for m in missing[:6]), shot)
                    _pause()
                    btns = _buttons(scope)
                    submit = next((b for b, t in btns if re.fullmatch(r"(submit( your)? application|submit|send application|apply|finish)", t.strip())), None)
                    if submit:
                        target.screenshot(path=shot)
                        if profile.dry_run:
                            return True, "DRY RUN: reached the final Submit on %s and stopped; nothing was sent (screenshot %s)" % (PORTALS[portal]["label"], shot)
                        submit.click()
                        _pause(2.5, 4)
                        if SUCCESS.search(target.inner_text("body")) or SUCCESS.search(page.inner_text("body")):
                            return True, "Submitted on %s" % PORTALS[portal]["label"]
                        target.screenshot(path=shot)
                        return False, "Clicked Submit but saw no confirmation. Check %s yourself (screenshot %s)" % (PORTALS[portal]["label"], shot)
                    nxt = next((b for b, t in btns if re.search(r"\b(next|continue|review|save and continue)\b", t) and "back" not in t), None)
                    if not nxt:
                        target.screenshot(path=shot)
                        return False, "Could not find the next step at step %d (screenshot %s)" % (step, shot)
                    nxt.click()
                    _pause()
                return False, "Gave up after 13 steps (form is longer than expected)"
            finally:
                try:
                    ctx.close()
                except Exception:
                    pass
    except Exception as e:
        return False, "Portal apply error: %s" % str(e)[:200]
    finally:
        LOCK.release()


# ---------- automatic job search on the connected portals ----------
def _q(s):
    from urllib.parse import quote_plus
    return quote_plus(s or "")


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")


SEARCH_URLS = {
    # LinkedIn: Easy Apply jobs from the last 7 days. Naukri / Indeed: newest first.
    "linkedin": lambda role, loc: "https://www.linkedin.com/jobs/search/?keywords=%s&location=%s&f_AL=true&f_TPR=r604800" % (_q(role), _q(loc)),
    "naukri": lambda role, loc: "https://www.naukri.com/%s-jobs%s" % (_slug(role), ("-in-" + _slug(loc)) if loc else ""),
    "indeed": lambda role, loc: "https://in.indeed.com/jobs?q=%s&l=%s&fromage=7" % (_q(role), _q(loc)),
    "foundit": lambda role, loc: "https://www.foundit.in/srp/results?query=%s&locations=%s" % (_q(role), _q(loc)),
    "glassdoor": lambda role, loc: "https://www.glassdoor.co.in/Job/jobs.htm?sc.keyword=%s&locKeyword=%s&fromAge=7" % (_q(role), _q(loc)),
    "shine": lambda role, loc: "https://www.shine.com/job-search/%s-jobs%s" % (_slug(role), ("-in-" + _slug(loc)) if loc else ""),
    "timesjobs": lambda role, loc: "https://www.timesjobs.com/candidate/job-search.html?searchType=personalizedSearch&from=submit&txtKeywords=%s&txtLocation=%s" % (_q(role), _q(loc)),
    "instahyre": lambda role, loc: "https://www.instahyre.com/search-jobs/?job_type=0&search=%s&location=%s" % (_q(role), _q(loc)),
    "wellfound": lambda role, loc: "https://wellfound.com/role/%s" % _slug(role),
    "hirist": lambda role, loc: "https://www.hirist.tech/search/%s-jobs%s" % (_slug(role), ("-in-" + _slug(loc)) if loc else ""),
}
LINK_ID = {"linkedin": re.compile(r"/jobs/view/(?:[^/?#]*-)?(\d{6,})"),
           "naukri": re.compile(r"/job-listings-[^?#\s]*?(\d{9,})"),
           "indeed": re.compile(r"[?&](?:jk|vjk)=([0-9a-f]{10,20})"),
           "foundit": re.compile(r"/job/[^?#\s]*?-(\d{6,})"),
           "glassdoor": re.compile(r"[?&]jl=(\d{8,})"),
           "shine": re.compile(r"/jobs/[^?#\s]*?/(\d{6,})"),
           "timesjobs": re.compile(r"/job-detail/[^?#\s]*?-(\d{5,})"),
           "instahyre": re.compile(r"/job-(\d{4,})"),
           "wellfound": re.compile(r"/jobs/(\d{6,})"),
           "hirist": re.compile(r"/j/[^?#\s]*?-(\d{5,})")}
CANON = {"linkedin": "https://www.linkedin.com/jobs/view/%s", "naukri": None, "indeed": "https://in.indeed.com/viewjob?jk=%s", "foundit": None,
         "glassdoor": "https://www.glassdoor.co.in/job-listing/j?jl=%s", "shine": None, "timesjobs": None,
         "instahyre": None, "wellfound": "https://wellfound.com/jobs/%s", "hirist": None}

EXTRACT_JS = """() => {
  const txt = (e) => e ? (e.innerText || e.textContent || '').trim() : '';
  const first = (sels) => { for (const s of sels) { try { const t = txt(document.querySelector(s)); if (t) return t } catch (e) {} } return '' };
  let ld = {};
  for (const tag of document.querySelectorAll('script[type="application/ld+json"]')) {
    try { const d = JSON.parse(tag.textContent);
      for (const it of Array.isArray(d) ? d : [d]) if (it && it['@type'] === 'JobPosting') {
        const tmp = document.createElement('div'); tmp.innerHTML = it.description || '';
        const loc = Array.isArray(it.jobLocation) ? it.jobLocation[0] : it.jobLocation;
        ld = { title: it.title, company: it.hiringOrganization && it.hiringOrganization.name,
               location: loc && loc.address && loc.address.addressLocality, description: txt(tmp) } } } catch (e) {} }
  const R = {
    title: ['.job-details-jobs-unified-top-card__job-title', '.top-card-layout__title', 'h1.styles_jd-header-title__rZwM1', "h1[class*='jd-header-title']", 'h1.jobsearch-JobInfoHeader-title', "[data-testid='jobsearch-JobInfoHeader-title']"],
    company: ['.job-details-jobs-unified-top-card__company-name', '.topcard__org-name-link', "a[class*='comp-name']", "[data-company-name='true']", "[data-testid='inlineHeader-companyName']"],
    location: ['.job-details-jobs-unified-top-card__primary-description-container', '.topcard__flavor--bullet', "[class*='location'] a", "[data-testid='inlineHeader-companyLocation']"],
    description: ['.jobs-description__content', '.show-more-less-html__markup', '#job-details', "[class*='JDC__dang-inner-html']", "[class*='job-desc']", '#jobDescriptionText'] };
  let description = first(R.description) || ld.description || '';
  if (description.length < 40) description = txt(document.querySelector('main') || document.body).slice(0, 8000);
  return { title: first(R.title) || ld.title || txt(document.querySelector('h1')) || document.title,
           company: first(R.company) || ld.company || '', location: first(R.location) || ld.location || '',
           description: description.slice(0, 12000) } }"""


def _origin_override(portal, url):
    """Test hook: JOBPORTAL_TEST_LINKEDIN=http://linkedin.localhost:8766 points a portal at a local mock site."""
    base = os.environ.get("JOBPORTAL_TEST_" + portal.upper())
    if not base:
        return url
    u = urlparse(url)
    return base.rstrip("/") + u.path + (("?" + u.query) if u.query else "")


def discover(profile, limit=10):
    """Search every connected portal for the user's target roles and return job dicts for the pipeline.
    Returns (jobs, errors). Uses the logged-in browser profile, so no links need to be pasted."""
    uid = profile.user_id
    connected = [n for n in PORTALS if n in get_state(uid)]
    roles = (profile.target_roles or [])[:3]
    if not connected or not roles:
        return [], []
    chosen = [l.strip() for l in (profile.locations or []) if l and l.strip()]
    places = [l for l in chosen if l.lower() != "remote"][:3] or [""]   # one search per chosen place (max 3)
    if not LOCK.acquire(timeout=5):
        return [], ["portal search skipped: another browser task is running"]
    jobs, errors = [], []
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            ctx = _launch(p, uid)
            try:
                page = ctx.pages[0] if ctx.pages else ctx.new_page()
                for portal in connected:
                    links, seen = [], set()
                    for role, loc in [(r, l) for l in places for r in roles[:2]]:
                        page.goto(_origin_override(portal, SEARCH_URLS[portal](role, loc)), wait_until="domcontentloaded", timeout=45000)
                        try:
                            page.wait_for_load_state("networkidle", timeout=10000)
                        except Exception:
                            pass
                        _pause(1.5, 2.5)
                        body = page.inner_text("body")[:3000]
                        if BLOCK.search(body):
                            errors.append("%s: security check; open Settings → Job portals and complete it" % PORTALS[portal]["label"])
                            break
                        if page.query_selector("input[type=password]") or re.search(r"/(login|authwall|uas/login|nlogin)", page.url):
                            disconnect(uid, portal)
                            errors.append("%s: session expired; reconnect in Settings" % PORTALS[portal]["label"])
                            break
                        for h in page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)"):
                            m = LINK_ID[portal].search(h)
                            if not m or m.group(1) in seen:
                                continue
                            seen.add(m.group(1))
                            canon = (CANON[portal] % m.group(1)) if CANON[portal] else h.split("?")[0].split("#")[0]
                            links.append((m.group(1), _origin_override(portal, canon), canon))
                    for jid, open_url, canon in links[:limit]:
                        try:
                            page.goto(open_url, wait_until="domcontentloaded", timeout=45000)
                            _pause(1.2, 2.2)
                            d = page.evaluate(EXTRACT_JS)
                            if d.get("title"):
                                jobs.append(dict(source=portal + "-bot", external_id=jid, ats="manual", title=d["title"][:200],
                                                 company=(d.get("company") or "")[:200], location=(d.get("location") or "")[:200],
                                                 url=open_url, description=d.get("description") or "", posted_at=""))
                        except Exception:
                            continue
            finally:
                try:
                    ctx.close()
                except Exception:
                    pass
    except Exception as e:
        errors.append("portal search error: %s" % str(e)[:120])
    finally:
        LOCK.release()
    return jobs, errors
