"""Job sources with official, free APIs. No scraping of sites that forbid it (LinkedIn, Naukri, Indeed)."""
import html
import re
from datetime import datetime, timezone
from urllib.parse import quote, urlencode

from .http import request_json
from .models import Job

_TAGS = re.compile(r"<[^>]+>")


def clean(text):
    return re.sub(r"\s+", " ", html.unescape(_TAGS.sub(" ", text or ""))).strip()


def parse_time(value):
    """Parse ISO-ish timestamps into aware UTC datetimes; None if unusable."""
    if not value:
        return None
    text = str(value).strip().replace("Z", "+00:00")
    for candidate in (text, text.split(".")[0]):
        try:
            parsed = datetime.fromisoformat(candidate)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def adzuna_jobs(app_id, app_key, what, where, *, max_days_old=1, fetch=request_json):
    params = {"app_id": app_id, "app_key": app_key, "results_per_page": 50, "what": what,
              "where": where, "max_days_old": max_days_old, "sort_by": "date", "content-type": "application/json"}
    data = fetch("https://api.adzuna.com/v1/api/jobs/in/search/1?" + urlencode(params))
    jobs = []
    for row in data.get("results", []):
        salary = ""
        if row.get("salary_min") and row.get("salary_max"):
            salary = f"₹{int(row['salary_min']):,}–{int(row['salary_max']):,} per year"
        jobs.append(Job(
            source="adzuna", source_id=str(row.get("id", "")), title=clean(row.get("title")),
            company=clean((row.get("company") or {}).get("display_name")),
            location=clean((row.get("location") or {}).get("display_name")), url=row.get("redirect_url", ""),
            posted_at=parse_time(row.get("created")), description=clean(row.get("description")), salary=salary))
    return jobs


def jooble_jobs(api_key, keywords, location, *, since_date, fetch=request_json):
    data = fetch(f"https://jooble.org/api/{quote(api_key)}",
                 data={"keywords": keywords, "location": location, "page": 1, "datecreatedfrom": since_date})
    jobs = []
    for row in data.get("jobs", []):
        jobs.append(Job(
            source="jooble", source_id=str(row.get("id", "")), title=clean(row.get("title")),
            company=clean(row.get("company")), location=clean(row.get("location")), url=row.get("link", ""),
            posted_at=parse_time(row.get("updated")), description=clean(row.get("snippet")),
            salary=clean(row.get("salary"))))
    return jobs


_REMOTE_OK = ("india", "worldwide", "anywhere", "apac", "asia", "global")


def remotive_jobs(search, *, fetch=request_json):
    data = fetch("https://remotive.com/api/remote-jobs?" + urlencode({"category": "software-dev", "search": search}))
    jobs = []
    for row in data.get("jobs", []):
        region = (row.get("candidate_required_location") or "").lower()
        if region and not any(word in region for word in _REMOTE_OK):
            continue   # e.g. "USA only"
        jobs.append(Job(
            source="remotive", source_id=str(row.get("id", "")), title=clean(row.get("title")),
            company=clean(row.get("company_name")), location=f"Remote ({row.get('candidate_required_location') or 'anywhere'})",
            url=row.get("url", ""), posted_at=parse_time(row.get("publication_date")),
            description=clean(row.get("description"))[:2000], salary=clean(row.get("salary")), remote=True))
    return jobs


def arbeitnow_jobs(*, fetch=request_json):
    """Keyless board, mostly Europe: keep only remote roles or ones that mention India."""
    data = fetch("https://www.arbeitnow.com/api/job-board-api") or {}
    jobs = []
    for row in data.get("data", []):
        place = (row.get("location") or "").lower()
        if not (row.get("remote") or "india" in place):
            continue
        created = row.get("created_at")
        posted = datetime.fromtimestamp(created, timezone.utc) if isinstance(created, (int, float)) else parse_time(created)
        jobs.append(Job(
            source="arbeitnow", source_id=str(row.get("slug", "")), title=clean(row.get("title")),
            company=clean(row.get("company_name")), location=clean(row.get("location")) or "Remote",
            url=row.get("url", ""), posted_at=posted, description=clean(row.get("description"))[:2000],
            remote=bool(row.get("remote"))))
    return jobs
