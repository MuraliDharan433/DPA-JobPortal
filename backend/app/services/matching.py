import re
from collections import Counter

STOP = set("""a an and are as at be by for from has have in is it its of on or our that the their this to we
with you your will can who what about all any more not but they them also into out up over per via etc
experience work working team teams role job years year strong ability skills skill knowledge looking
responsibilities requirements required preferred plus including include using use used within across
company candidate position apply benefits salary equal opportunity employer""".split())


def tokens(text: str):
    return [t for t in re.findall(r"[a-zA-Z][a-zA-Z0-9+#.]{1,}", (text or "").lower())
            if t not in STOP and len(t) > 1]


def title_score(title: str, roles) -> float:
    tt = set(tokens(title))
    best = 0.0
    for r in roles or []:
        rt = set(tokens(r))
        if rt:
            best = max(best, len(rt & tt) / len(rt))
    return best


def top_terms(desc: str, n: int = 40):
    return [w for w, _ in Counter(tokens(desc)).most_common(n)]


def skill_overlap(resume: str, desc: str):
    terms = top_terms(desc)
    if not terms:
        return 0.0, [], []
    rs = set(tokens(resume))
    matched = [t for t in terms if t in rs]
    missing = [t for t in terms if t not in rs]
    return len(matched) / len(terms), matched, missing


def score_job(job, profile) -> float:
    ts = title_score(job.title, profile.target_roles)
    if not job.description:
        return round(ts * 100 * 0.8, 1)
    ss, _, _ = skill_overlap(profile.base_resume, job.description)
    return round(100 * (0.55 * ts + 0.45 * min(1.0, ss * 1.6)), 1)


INDIA_CITIES = ["bengaluru", "bangalore", "chennai", "madras", "hyderabad", "pune", "mumbai", "navi mumbai", "bombay", "delhi",
                "new delhi", "noida", "gurugram", "gurgaon", "kolkata", "calcutta", "ahmedabad", "kochi", "cochin",
                "coimbatore", "jaipur", "chandigarh", "thiruvananthapuram", "trivandrum", "indore", "nagpur", "mysuru", "mysore"]
ALIASES = {"bengaluru": ["bengaluru", "bangalore"], "bangalore": ["bengaluru", "bangalore"],
           "gurugram": ["gurugram", "gurgaon"], "gurgaon": ["gurugram", "gurgaon"],
           "mumbai": ["mumbai", "navi mumbai", "bombay"], "chennai": ["chennai", "madras"],
           "kolkata": ["kolkata", "calcutta"], "kochi": ["kochi", "cochin"],
           "delhi ncr": ["delhi", "new delhi", "noida", "gurugram", "gurgaon", "ghaziabad", "faridabad"],
           "delhi": ["delhi", "new delhi"], "thiruvananthapuram": ["thiruvananthapuram", "trivandrum"],
           "united states": ["united states", "usa", "u.s.", "new york", "san francisco", "seattle", "austin", "california"],
           "united kingdom": ["united kingdom", "uk", "london", "england"], "uae": ["uae", "dubai", "abu dhabi", "united arab emirates"],
           "europe": ["europe", "emea", "germany", "france", "netherlands", "spain", "poland", "ireland"]}
# Countries a "Remote" job may be restricted to (a remote job tied to one of these is skipped unless you chose it)
FOREIGN = re.compile(r"\b(usa|us|u\.s\.|united states|canada|uk|united kingdom|europe|emea|germany|france|netherlands|spain|"
                     r"poland|brazil|mexico|australia|singapore|uae|latam|apac|ireland|romania|argentina|colombia)\b", re.I)


def _terms(sel: str):
    s = sel.strip().lower()
    if s == "india":
        return ["india"] + INDIA_CITIES
    return ALIASES.get(s, [s])


def passes_filters(job, profile) -> bool:
    """Keep only what the user asked for: skip excluded titles and anything outside the chosen locations."""
    title = (job.title or "").lower()
    for kw in profile.exclude_keywords or []:
        if kw.strip() and kw.strip().lower() in title:
            return False
    sel = [l.strip() for l in (profile.locations or []) if l and l.strip()]
    if not sel:
        return True
    jl = (job.location or "").lower()
    if not jl.strip():
        # no location listed: keep only if the user allowed it, or the portal search already used their location
        return bool(getattr(profile, "include_unknown_location", False)) or (job.source or "").endswith("-bot")
    places = [l for l in sel if l.lower() != "remote"]
    for l in places:
        if any(t in jl for t in _terms(l)):
            return True
    if any(l.lower() == "remote" for l in sel) and ("remote" in jl or "work from home" in jl or "anywhere" in jl or "remote" in title):
        named = {m.group(0).lower() for m in FOREIGN.finditer(job.location or "")}
        chosen = " ".join(sel).lower()
        return not named or any(n in chosen for n in named)   # "Remote - USA" is out unless USA was chosen
    return False
