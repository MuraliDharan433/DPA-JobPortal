"""Browser auto-apply for Greenhouse and Lever public application forms (Playwright).
Best effort: if a form has required custom questions we cannot answer, it stops and reports."""
import os
import time
from app.core.db import SHOT_DIR

SUPPORTED = ("greenhouse", "lever")


def _split(name):
    p = (name or "").split()
    return (p[0], " ".join(p[1:]) or "-") if p else ("", "")


def _fill(page, selectors, value):
    if not value:
        return False
    for s in selectors:
        el = page.query_selector(s)
        if el:
            try:
                el.fill(value)
                return True
            except Exception:
                continue
    return False


def _unfilled_required(page):
    names = page.evaluate("""() => [...document.querySelectorAll('input[required],select[required],textarea[required]')]
        .filter(e => { if (e.type==='hidden' || e.offsetParent===null || e.type==='file') return false;
          if (e.type==='checkbox') return !e.checked;
          if (e.value) return false;
          const box = e.closest('[class*="select"]');   // dropdown questions keep the chosen value outside the input
          return !(box && box.innerText && !/Select\\.\\.\\./.test(box.innerText) && box.innerText.trim()); })
        .map(e => { const l = e.id && document.querySelector('label[for="'+e.id+'"]');
          let t = (l && l.innerText) || '', n = e;
          for (let i = 0; !t && i < 4 && n; i++) { n = n.parentElement;
            t = ((n && n.innerText) || '').split('\\n').map(x => x.trim()).filter(x => x && x !== 'Select...')[0] || ''; }
          return (t || e.name || e.id || 'field').trim().slice(0, 200) })""")
    return list(dict.fromkeys(names))


LABEL_JS = """(e) => { const l = e.id && document.querySelector('label[for="'+e.id+'"]');
  let t = (l && l.innerText) || '', n = e;
  for (let i = 0; !t && i < 4 && n; i++) { n = n.parentElement;
    t = ((n && n.innerText) || '').split('\\n').map(x => x.trim()).filter(x => x && x !== 'Select...')[0] || ''; }
  return (t || e.name || e.id || 'field').trim() }"""


def _answer_saved_questions(page, answers):
    """Fill required, still-empty fields whose label contains a saved keyword. Never guesses:
    a question with no matching saved answer is left alone (and reported by the caller)."""
    done = []
    rules = [(a.get("match", "").strip().lower(), str(a.get("value", "")).strip())
             for a in (answers or []) if a.get("match", "").strip() and str(a.get("value", "")).strip()]
    if not rules:
        return done
    for el in page.query_selector_all("input[required],select[required],textarea[required]"):
        try:
            if not el.is_visible():
                continue
            typ = (el.get_attribute("type") or "").lower()
            if typ in ("hidden", "file"):
                continue
            label = page.evaluate(LABEL_JS, el).lower()
            value = next((v for k, v in rules if k in label), None)
            if value is None:
                continue
            tag = el.evaluate("e => e.tagName").lower()
            if typ == "checkbox":
                if value.lower() in ("yes", "true", "agree", "i agree") and not el.is_checked():
                    el.check()
                    done.append(label[:50])
            elif tag == "select":
                el.select_option(label=value)
                done.append(label[:50])
            elif not el.input_value():
                box = el.evaluate_handle("e => e.closest('.select__container')").as_element()
                ctrl = box.query_selector(".select__control") if box else None
                if ctrl:
                    ctrl.click()          # dropdown question: the visible control, not the hidden input
                else:
                    el.click()
                page.wait_for_timeout(400)
                opts = [o for o in page.query_selector_all("[role=option], .select__option") if o.is_visible()]
                if opts:  # dropdown question: click the option matching the saved answer
                    want = value.lower()
                    pick = next((o for o in opts if o.inner_text().strip().lower() == want), None) or \
                        next((o for o in opts if o.inner_text().strip().lower().startswith(want)), None)
                    if pick:
                        pick.click()
                        done.append(label[:50])
                    else:
                        page.keyboard.press("Escape")
                else:
                    el.fill(value)
                    done.append(label[:50])
        except Exception:
            continue
    return done


def form_urls(job):
    """Candidate application-form URLs, best first. Many companies redirect their Greenhouse board to a
    custom careers site; Greenhouse's embed address still serves the plain form."""
    if job.ats == "greenhouse":
        slug = (job.source.split(":", 1) + [""])[1]
        if slug and job.external_id.isdigit():
            return ["https://job-boards.greenhouse.io/%s/jobs/%s" % (slug, job.external_id),
                    "https://job-boards.greenhouse.io/embed/job_app?for=%s&token=%s" % (slug, job.external_id)]
    u = form_url(job)
    return [u] if u else []


def form_url(job):
    """Direct application-form URL (company career pages often hide the form behind a button)."""
    if job.ats == "greenhouse":
        slug = (job.source.split(":", 1) + [""])[1]
        if slug and job.external_id.isdigit():
            return "https://job-boards.greenhouse.io/%s/jobs/%s" % (slug, job.external_id)
        return job.url
    if job.ats == "lever":
        return job.url.rstrip("/") + ("" if job.url.rstrip("/").endswith("/apply") else "/apply")
    return job.url


def apply_job(job, application, profile):
    """Returns (ok: bool, message: str). Raises nothing."""
    if job.ats not in SUPPORTED:
        return False, "Auto-apply not supported for %s; apply manually" % job.ats
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False, "Playwright not installed (pip install playwright && playwright install chromium)"
    if not application.resume_path or not os.path.exists(application.resume_path):
        return False, "No tailored resume PDF found"
    first, last = _split(profile.name)
    shot = os.path.join(SHOT_DIR, "app_%d_%d.png" % (application.id, int(time.time())))
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            has_form = None
            for url in form_urls(job):
                page.goto(url, wait_until="domcontentloaded", timeout=45000)
                try:
                    page.wait_for_load_state("networkidle", timeout=12000)  # let redirects settle
                except Exception:
                    pass
                page.wait_for_timeout(1500)
                try:
                    has_form = page.query_selector("#first_name, input[name='job_application[first_name]']") if job.ats == "greenhouse" \
                        else page.query_selector("input[name='name'], input[type='file']")
                except Exception:  # page navigated while checking: look once more after it settles
                    page.wait_for_timeout(3000)
                    has_form = page.query_selector("#first_name, input[name='job_application[first_name]']") if job.ats == "greenhouse" \
                        else page.query_selector("input[name='name'], input[type='file']")
                if has_form:
                    break
            if not has_form:
                page.screenshot(path=shot, full_page=True)
                browser.close()
                return False, "No standard application form (company uses a custom careers site, apply manually). Screenshot %s" % shot
            if job.ats == "greenhouse":
                _fill(page, ["#first_name", "input[name='job_application[first_name]']"], first)
                _fill(page, ["#last_name", "input[name='job_application[last_name]']"], last)
                _fill(page, ["#email", "input[name='job_application[email]']"], profile.email)
                _fill(page, ["#phone", "input[name='job_application[phone]']"], profile.phone)
            else:
                _fill(page, ["input[name='name']"], profile.name)
                _fill(page, ["input[name='email']"], profile.email)
                _fill(page, ["input[name='phone']"], profile.phone)
                _fill(page, ["input[name='org']"], "")
                _fill(page, ["input[name='urls[LinkedIn]']"], (profile.links or {}).get("linkedin", ""))
                _fill(page, ["input[name='urls[GitHub]']"], (profile.links or {}).get("github", ""))
            fi = page.query_selector("input[type='file']")
            if fi:
                fi.set_input_files(application.resume_path)
                page.wait_for_timeout(1500)
            # cover letter textarea if present
            _fill(page, ["textarea[name='comments']", "#cover_letter_text"], application.cover_letter)
            filled_email = page.evaluate("""() => { const e=document.querySelector("input[type='email'],#email,input[name='email']"); return e ? e.value : '' }""")
            if filled_email != profile.email:
                page.screenshot(path=shot, full_page=True)
                browser.close()
                return False, "Form found but could not fill fields (screenshot %s)" % shot
            answered = _answer_saved_questions(page, profile.answers)
            missing = _unfilled_required(page)
            page.screenshot(path=shot, full_page=True)
            application.pending_questions = missing
            if missing:
                browser.close()
                return False, "Needs your answers for %d question(s): %s (screenshot %s)" % (
                    len(missing), "; ".join(m[:70] for m in missing[:6]), shot)
            if profile.dry_run:
                browser.close()
                return True, "DRY RUN: form filled (%d saved answers used) but NOT submitted (screenshot %s)" % (len(answered), shot)
            btn = page.query_selector("button[type='submit'], input[type='submit'], #submit_app")
            if not btn:
                browser.close()
                return False, "Submit button not found (screenshot %s)" % shot
            btn.click()
            page.wait_for_timeout(5000)
            body = page.inner_text("body").lower()
            page.screenshot(path=shot, full_page=True)
            browser.close()
            if any(k in body for k in ("thank you", "application submitted", "application received", "thanks for applying")):
                return True, "Submitted (screenshot %s)" % shot
            return False, "Submit clicked but no confirmation seen; verify manually (screenshot %s)" % shot
    except Exception as e:
        return False, "Apply error: %s" % str(e)[:200]
