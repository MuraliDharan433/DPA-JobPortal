"""Resume + cover letter tailoring. Uses Gemini (GEMINI_API_KEY, GEMINI_MODEL) when a key is set,
then Claude if ANTHROPIC_API_KEY is set, otherwise a keyword-based fallback. Never invents experience."""
import json
import os
import re
import httpx
from app.core import config
from app.services.matching import skill_overlap

MODEL = os.environ.get("TAILOR_MODEL", "claude-haiku-5-5")

PROMPT = """You tailor resumes. Rewrite the candidate's resume for the job below.
Rules: use ONLY facts present in the base resume. Never invent employers, titles, dates,
degrees or skills. You may reorder sections/bullets, rephrase, and emphasise skills that
genuinely match the job. STRICT: copy every number, metric, count, percentage and date exactly as written in the base resume; never add numbers together, round, or compute new figures (if two projects mention 180 and 150 test cases, do not write 330). Every experience bullet in your resume must be a rewording of exactly one bullet in the base resume. Do NOT add new bullets, tools, metrics, responsibilities, soft skills or working styles that the base resume does not state. In the cover letter, state interest in the role freely, but describe the candidate only with facts from the base resume.
Keep it to one page of plain markdown-ish text using:
"# Name", a contact line, "## Section" headings and "- " bullets.
Also write a concise, specific cover letter (150-220 words) in the candidate's voice.
Return ONLY JSON: {{"resume": "...", "cover_letter": "..."}}

CANDIDATE: {name} | {email} | {phone} | {location}

BASE RESUME:
{resume}

JOB: {title} at {company} ({job_location})
{description}
"""


def _prompt(profile, job):
    return PROMPT.format(
        name=profile.name, email=profile.email, phone=profile.phone,
        location=profile.location, resume=profile.base_resume,
        title=job.title, company=job.company, job_location=job.location,
        description=(job.description or "")[:6000])


def _parse(text):
    data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    return data["resume"].strip(), data["cover_letter"].strip()


def tailor_with_gemini(profile, job):
    """One retry: Gemini occasionally stalls, so use a short timeout instead of waiting minutes."""
    last = None
    for _ in range(2):
        try:
            r = httpx.post(
                "https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % config.gemini_model(),
                headers={"x-goog-api-key": config.gemini_key()}, timeout=30,
                json={"contents": [{"parts": [{"text": _prompt(profile, job)}]}],
                      "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4}})
            if r.status_code in (429, 500, 502, 503, 504):
                last = Exception("HTTP %d" % r.status_code)
                continue
            r.raise_for_status()
            parts = r.json()["candidates"][0]["content"]["parts"]
            return _parse("".join(p.get("text", "") for p in parts))
        except (httpx.TimeoutException, httpx.TransportError) as e:
            last = e
    raise last


def tailor_with_llm(profile, job):
    import anthropic
    client = anthropic.Anthropic()
    prompt = PROMPT.format(
        name=profile.name, email=profile.email, phone=profile.phone,
        location=profile.location, resume=profile.base_resume,
        title=job.title, company=job.company, job_location=job.location,
        description=(job.description or "")[:6000])
    msg = client.messages.create(model=MODEL, max_tokens=3500,
                                 messages=[{"role": "user", "content": prompt}])
    text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
    data = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
    return data["resume"].strip(), data["cover_letter"].strip()


def tailor_fallback(profile, job):
    _, matched, _ = skill_overlap(profile.base_resume, job.description or job.title)
    base = profile.base_resume.strip()
    focus = ", ".join(matched[:12])
    lines = base.split("\n")
    out = []
    inserted = False
    for ln in lines:
        out.append(ln)
        if not inserted and ln.startswith("# "):
            if focus:
                out.append("")
                out.append("Targeting: %s | Relevant strengths: %s" % (job.title, focus))
            inserted = True
    if not inserted and focus:
        out.insert(0, "Targeting: %s | Relevant strengths: %s" % (job.title, focus))
    resume = "\n".join(out)
    cover = (
        "Dear Hiring Team at %s,\n\n"
        "I am writing to apply for the %s position. My background lines up well with what you are "
        "looking for, particularly in %s.\n\n"
        "I would welcome the chance to discuss how I can contribute to your team. Thank you for your "
        "time and consideration.\n\nBest regards,\n%s\n%s | %s"
        % (job.company or "the company", job.title, focus or "the areas in your description",
           profile.name, profile.email, profile.phone))
    return resume, cover


def tailor(profile, job):
    """Returns (resume_text, cover_letter, method)."""
    err = ""
    if config.gemini_key():
        try:
            r, c = tailor_with_gemini(profile, job)
            return r, c, "gemini:" + config.gemini_model()
        except Exception as e:
            err = "Gemini error: %s" % str(e)[:140]
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            r, c = tailor_with_llm(profile, job)
            return r, c, "claude"
        except Exception as e:
            err = "Claude error: %s" % str(e)[:140]
    r, c = tailor_fallback(profile, job)
    return r, c, "fallback (%s)" % (err or "no GEMINI_API_KEY set")
