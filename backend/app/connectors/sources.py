"""Job source connectors. Each returns a list of normalized job dicts:
{source, external_id, ats, title, company, location, url, description, posted_at}
Only public/official endpoints are used (no scraping of login-walled portals)."""
import html
import re
import httpx
from bs4 import BeautifulSoup

UA = {"User-Agent": "job-portal-personal-tracker/1.0"}
TIMEOUT = 25


def clean_html(html: str) -> str:
    if not html:
        return ""
    return BeautifulSoup(html, "html.parser").get_text("\n", strip=True)


def _get(url, **kw):
    r = httpx.get(url, headers=UA, timeout=TIMEOUT, follow_redirects=True, **kw)
    r.raise_for_status()
    return r.json()


def greenhouse(slug):
    data = _get("https://boards-api.greenhouse.io/v1/boards/%s/jobs?content=true" % slug)
    out = []
    for j in data.get("jobs", []):
        out.append(dict(source="greenhouse:" + slug, external_id=str(j["id"]), ats="greenhouse",
                        title=j.get("title", ""), company=j.get("company_name") or slug,
                        location=(j.get("location") or {}).get("name", ""),
                        url=j.get("absolute_url", ""),
                        description=clean_html(html.unescape(j.get("content", ""))),
                        posted_at=j.get("updated_at", "")))
    return out


def lever(slug):
    data = _get("https://api.lever.co/v0/postings/%s?mode=json" % slug)
    out = []
    for j in data:
        cats = j.get("categories") or {}
        out.append(dict(source="lever:" + slug, external_id=j["id"], ats="lever",
                        title=j.get("text", ""), company=slug,
                        location=cats.get("location", "") or "",
                        url=j.get("hostedUrl", ""),
                        description=j.get("descriptionPlain", "") or clean_html(j.get("description", "")),
                        posted_at=str(j.get("createdAt", ""))))
    return out


def ashby(slug):
    data = _get("https://api.ashbyhq.com/posting-api/job-board/%s" % slug)
    out = []
    for j in data.get("jobs", []):
        out.append(dict(source="ashby:" + slug, external_id=j["id"], ats="ashby",
                        title=j.get("title", ""), company=slug,
                        location=j.get("location", "") or "",
                        url=j.get("jobUrl", ""),
                        description=j.get("descriptionPlain", "") or clean_html(j.get("descriptionHtml", "")),
                        posted_at=j.get("publishedAt", "")))
    return out


def remoteok(**_):
    data = _get("https://remoteok.com/api")
    out = []
    for j in data:
        if not isinstance(j, dict) or "id" not in j:
            continue
        out.append(dict(source="remoteok", external_id=str(j["id"]), ats="manual",
                        title=j.get("position", ""), company=j.get("company", ""),
                        location=j.get("location", "") or "Remote",
                        url=j.get("url", ""), description=clean_html(j.get("description", "")),
                        posted_at=j.get("date", "")))
    return out


def remotive(query="", **_):
    data = _get("https://remotive.com/api/remote-jobs", params={"search": query})
    return [dict(source="remotive", external_id=str(j["id"]), ats="manual",
                 title=j.get("title", ""), company=j.get("company_name", ""),
                 location=j.get("candidate_required_location", "") or "Remote",
                 url=j.get("url", ""), description=clean_html(j.get("description", "")),
                 posted_at=j.get("publication_date", "")) for j in data.get("jobs", [])]


def arbeitnow(**_):
    data = _get("https://www.arbeitnow.com/api/job-board-api")
    return [dict(source="arbeitnow", external_id=j["slug"], ats="manual",
                 title=j.get("title", ""), company=j.get("company_name", ""),
                 location=j.get("location", ""), url=j.get("url", ""),
                 description=clean_html(j.get("description", "")),
                 posted_at=str(j.get("created_at", ""))) for j in data.get("data", [])]


def adzuna(query, app_id, app_key, country="in", where="", **_):
    if not (app_id and app_key):
        return []
    params = {"app_id": app_id, "app_key": app_key, "what": query,
              "results_per_page": 30, "content-type": "application/json"}
    if where:
        params["where"] = where
    data = _get("https://api.adzuna.com/v1/api/jobs/%s/search/1" % country, params=params)
    return [dict(source="adzuna", external_id=str(j["id"]), ats="manual",
                 title=j.get("title", ""), company=(j.get("company") or {}).get("display_name", ""),
                 location=(j.get("location") or {}).get("display_name", ""),
                 url=j.get("redirect_url", ""), description=clean_html(j.get("description", "")),
                 posted_at=j.get("created", "")) for j in data.get("results", [])]


BOARDS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby}


def detect_ats(url: str) -> str:
    u = (url or "").lower()
    if "greenhouse.io" in u:
        return "greenhouse"
    if "lever.co" in u:
        return "lever"
    if "ashbyhq.com" in u:
        return "ashby"
    if "workable.com" in u:
        return "workable"
    return "manual"


def fetch_job_from_url(url: str) -> dict:
    """Read a pasted job link: tries JSON-LD JobPosting, then page text."""
    import json
    r = httpx.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=TIMEOUT, follow_redirects=True)
    soup = BeautifulSoup(r.text, "html.parser")
    title = company = location = desc = ""
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            d = json.loads(tag.string or "")
        except Exception:
            continue
        for item in (d if isinstance(d, list) else [d]):
            if isinstance(item, dict) and item.get("@type") == "JobPosting":
                title = item.get("title", "")
                org = item.get("hiringOrganization") or {}
                company = org.get("name", "") if isinstance(org, dict) else str(org)
                loc = item.get("jobLocation")
                if isinstance(loc, list) and loc:
                    loc = loc[0]
                if isinstance(loc, dict):
                    location = (loc.get("address") or {}).get("addressLocality", "")
                desc = clean_html(item.get("description", ""))
    if not title:
        og = soup.find("meta", property="og:title")
        title = og["content"] if og and og.get("content") else (soup.title.string if soup.title else "")
    if not desc:
        for t in soup(["script", "style", "nav", "footer", "header"]):
            t.decompose()
        desc = soup.get_text("\n", strip=True)[:8000]
    return dict(title=title.strip(), company=company, location=location,
                description=desc, ats=detect_ats(url))
