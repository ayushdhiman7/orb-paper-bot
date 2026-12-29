"""Transparent, deterministic fit score (0-100). Every point comes with a reason you can read."""
import re

_EXP = re.compile(r"(\d{1,2})\s*(?:\+|(?:-|–|to)\s*(\d{1,2}))?\s*(?:years|yrs|year|yr)\b", re.I)


def experience_range(text):
    """Return (low, high) years asked for, high may be None; None when nothing is stated."""
    best = None
    for match in _EXP.finditer(text or ""):
        low = int(match.group(1))
        high = int(match.group(2)) if match.group(2) else None
        if low > 20 or (high is not None and high < low):
            continue
        best = (low, high) if best is None else best
    return best


def score_job(job, cfg):
    title, body = job.title.lower(), f"{job.title} {job.description}".lower()
    points, reasons, matched = 0, [], []
    for skill, weight in cfg.skills.items():
        in_title = skill in title
        if in_title or skill in body:
            points += weight * (2 if in_title else 1)
            matched.append(skill)
    points = min(points, 70)
    if matched:
        reasons.append("Matches " + ", ".join(matched[:5]))

    exp = experience_range(job.description) or experience_range(job.title)
    years = cfg.experience_years
    if exp:
        low, high = exp
        if low <= years + 1 and (high is None or high >= years - 1):
            points += 15
            reasons.append(f"Experience {low}{'+' if high is None else '–' + str(high)} yrs fits your {years:g}")
        elif low >= years + 3:
            points -= 30
            reasons.append(f"Asks {low}+ yrs, too senior")
        elif high is not None and high < years - 1:
            points -= 15
            reasons.append(f"Asks up to {high} yrs, below your level")

    loc = job.location.lower()
    if job.remote:
        points += 8
        reasons.append("Remote")
    elif any(place.lower() in loc for place in cfg.locations):
        points += 10
        reasons.append(f"{job.location} (preferred area)")

    if "immediate" in body:
        points += 5
        reasons.append("Immediate joiner welcome")
    if any(word in title for word in cfg.avoid_title):
        points -= 40
        reasons.append("Title looks like a different level or role")
    if any(word in body for word in cfg.avoid_description):
        points -= 40
        reasons.append("Description has a red flag")
    return max(0, min(100, points)), reasons
