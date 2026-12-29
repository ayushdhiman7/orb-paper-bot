import re
from datetime import timedelta


def age_text(job, now):
    if not job.posted_at:
        return "date unknown"
    hours = (now - job.posted_at).total_seconds() / 3600
    return f"{max(1, int(hours))}h ago" if hours < 48 else f"{int(hours // 24)}d ago"


def fresh(jobs, now, max_age_hours):
    """Keep only jobs we can show were posted within the window. No date means we cannot prove it."""
    oldest, newest = now - timedelta(hours=max_age_hours), now + timedelta(hours=1)
    return [job for job in jobs if job.posted_at and oldest <= job.posted_at <= newest]


def _norm(text):
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def dedupe_key(job):
    city = _norm(job.location.split(",")[0])
    return f"{_norm(job.company)}|{_norm(job.title)}|{city}"


def dedupe(jobs):
    """One entry per company+title+city; keep the highest score, then the newest."""
    best = {}
    for job in jobs:
        key = dedupe_key(job)
        current = best.get(key)
        if current is None or (job.score, job.posted_at) > (current.score, current.posted_at):
            best[key] = job
    return list(best.values())


def select(jobs, target, min_score):
    ranked = sorted((j for j in jobs if j.score >= min_score), key=lambda j: (j.score, j.posted_at), reverse=True)
    return ranked[:target]
