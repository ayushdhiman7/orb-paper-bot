"""Gemini + Google Search finds candidate postings; we only keep ones we can verify ourselves.

Gemini is never trusted for facts. Each link is opened by this script, and a job is kept only if the page loads
and shows a posting date (structured data or 'posted N hours ago') inside the freshness window.
Sites that forbid bots (LinkedIn, Naukri, Indeed, Glassdoor) are skipped.
"""
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from . import enrich
from .http import FetchError
from .models import Job
from .sources import clean, parse_time

BLOCKED = ("linkedin.", "naukri.", "indeed.", "glassdoor.", "ambitionbox.", "facebook.", "instagram.")
_DATE = re.compile(r'"datePosted"\s*:\s*"([^"]+)"')
_AGO = re.compile(r"posted\s+(?:about\s+)?(\d+)\s*(hour|hr|minute|min|day)s?\s+ago", re.I)
_TODAY = re.compile(r"posted\s+(today|just now)", re.I)


def _get(url, *, timeout=15):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 job-radar/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.geturl(), response.read(600_000).decode("utf-8", "ignore")


def posted_at(page, now):
    """Posting time read from the page itself, or None."""
    found = _DATE.search(page)
    if found:
        parsed = parse_time(found.group(1))
        if parsed:
            return parsed
    if _TODAY.search(page):
        return now
    ago = _AGO.search(page)
    if ago:
        n, unit = int(ago.group(1)), ago.group(2).lower()
        return now - (timedelta(days=n) if unit == "day" else timedelta(hours=n) if unit in ("hour", "hr") else timedelta(minutes=n))
    return None


def _ask(prompt, *, call=None):
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key and call is None:
        return None
    body = {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]}
    for model in enrich._models():
        try:
            if call:
                return call(model, body)
            req = urllib.request.Request(enrich.GEMINI_API.format(model=model), data=json.dumps(body).encode(), method="POST",
                                         headers={"Content-Type": "application/json", "x-goog-api-key": key})
            with urllib.request.urlopen(req, timeout=60) as response:
                data = json.loads(response.read().decode())
            return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except Exception:
            continue
    return None


def candidates(cfg, *, ask=_ask):
    places = ", ".join(cfg.locations)
    prompt = (f"Search the web for software developer job openings posted in the last 24 hours in {places} (India). "
              f"Roles: {', '.join(cfg.queries)}. {cfg.experience_years} years experience level. "
              "Use company career pages and job boards; do not use LinkedIn, Naukri, Indeed or Glassdoor. "
              "Reply with ONLY a JSON array of up to 12 objects with keys title, company, location, url. "
              "Only real postings you actually found; if none, reply [].")
    text = ask(prompt)
    if not text:
        return []
    found = re.search(r"\[.*\]", text, re.S)
    try:
        rows = json.loads(found.group(0)) if found else []
    except ValueError:
        return []
    return [r for r in rows if isinstance(r, dict) and str(r.get("url", "")).startswith("http")]


def verify(rows, now, max_age_hours, *, get=_get):
    jobs = []
    for row in rows:
        try:
            final, page = get(row["url"])
        except Exception:
            continue                                   # dead or blocked link: drop it
        if any(b in final.lower() for b in BLOCKED):
            continue
        when = posted_at(page, now)
        if when is None or when < now - timedelta(hours=max_age_hours) or when > now + timedelta(hours=1):
            continue                                   # no provable date inside the window
        title, company = clean(row.get("title")), clean(row.get("company"))
        if not title or not company:
            continue
        jobs.append(Job(source="gemini", source_id=final[:200], title=title, company=company,
                        location=clean(row.get("location")), url=final, posted_at=when,
                        description=clean(re.sub(r"<(script|style).*?</\1>", " ", page, flags=re.S))[:2000]))
    return jobs


def discover(cfg, now, *, ask=_ask, get=_get):
    return verify(candidates(cfg, ask=ask), now, cfg.max_age_hours, get=get)
