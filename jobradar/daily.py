"""Daily run:  python -m jobradar.daily [--dry-run]

Fetch -> keep last 24h -> score -> drop already-sent -> pick the best -> prep -> store -> one Telegram digest.
A failing source never stops the run; it is reported in the digest instead.
"""
import argparse
import os
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import digest, discover, enrich, pipeline, scoring, sources, telegram
from .config import Config
from .http import FetchError
from .store import Store

IST = ZoneInfo("Asia/Kolkata")


def collect(cfg, env, now, *, adzuna=sources.adzuna_jobs, jooble=sources.jooble_jobs, remotive=sources.remotive_jobs,
            arbeitnow=sources.arbeitnow_jobs, find=discover.discover, sleep=time.sleep):
    jobs, problems = [], []
    since = (now - timedelta(hours=cfg.max_age_hours)).strftime("%Y-%m-%d")
    days = max(1, -(-cfg.max_age_hours // 24))

    def run(name, call):
        try:
            jobs.extend(call())
        except FetchError as exc:
            problems.append(f"{name} ({exc})")

    if env.get("ADZUNA_APP_ID") and env.get("ADZUNA_APP_KEY"):
        for what in cfg.queries:
            for where in cfg.locations:
                run("adzuna", lambda w=what, p=where: adzuna(env["ADZUNA_APP_ID"], env["ADZUNA_APP_KEY"], w, p, max_days_old=days))
                sleep(0.5)
    if env.get("JOOBLE_API_KEY"):
        for what in cfg.queries:
            for where in cfg.locations:
                run("jooble", lambda w=what, p=where: jooble(env["JOOBLE_API_KEY"], w, p, since_date=since))
                sleep(0.5)
    if cfg.include_remote:
        for what in ("javascript", "react", "node"):
            run("remotive", lambda w=what: remotive(w))
        run("arbeitnow", arbeitnow)
    if env.get("GEMINI_API_KEY"):
        try:
            jobs.extend(find(cfg, now))   # Gemini search; only jobs whose page proves a fresh date survive
        except Exception as exc:
            problems.append(f"gemini search ({type(exc).__name__})")
    # The same API failing for every query is reported once, not 30 times.
    return jobs, sorted(set(problems))


def run(cfg=None, env=None, now=None, *, dry_run=False, deps=None):
    cfg, env = cfg or Config(), env if env is not None else os.environ
    now = now or datetime.now(timezone.utc)
    deps = deps or {}
    jobs, problems = deps.get("collect", collect)(cfg, env, now)
    jobs = pipeline.fresh(jobs, now, cfg.max_age_hours)
    for job in jobs:
        job.score, job.reasons = scoring.score_job(job, cfg)
    jobs = pipeline.dedupe(jobs)

    store = None
    if not dry_run and env.get("SUPABASE_URL") and env.get("SUPABASE_KEY"):
        store = deps.get("store") or Store(env["SUPABASE_URL"], env["SUPABASE_KEY"])
        try:
            seen_jobs, seen_dedupe = store.known([j.key for j in jobs], [pipeline.dedupe_key(j) for j in jobs])
            jobs = [j for j in jobs if j.key not in seen_jobs and pipeline.dedupe_key(j) not in seen_dedupe]
        except FetchError as exc:
            problems.append(f"storage read ({exc}); duplicates may repeat today")
            store = None

    chosen = pipeline.select(jobs, cfg.daily_target, cfg.min_score)
    items = []
    for job in chosen:
        matched = [s for s in cfg.skills if s in f"{job.title} {job.description}".lower()]
        items.append((job, deps.get("enrich", enrich.enrich)(job, matched)))
        if os.getenv("GEMINI_API_KEY") and "enrich" not in deps:
            time.sleep(13)   # stay under the free Gemini per-minute limit

    messages = digest.build_digest(items, now.astimezone(IST), problems)
    if dry_run:
        print("\n\n----\n\n".join(messages))
        return items
    if store and items:
        try:
            store.save([{
                "job_key": job.key, "dedupe_key": pipeline.dedupe_key(job), "source": job.source, "title": job.title,
                "company": job.company, "location": job.location, "url": job.url,
                "posted_at": job.posted_at.isoformat() if job.posted_at else None, "salary": job.salary,
                "score": job.score, "reasons": job.reasons, "description": job.description[:4000],
                "interview_questions": prep.get("interview_questions", []), "prep": prep, "digest_date": now.astimezone(IST).date().isoformat(),
            } for job, prep in items])
        except FetchError as exc:
            problems.append(f"storage write ({exc})")
            messages = digest.build_digest(items, now.astimezone(IST), problems)
    for message in messages:
        telegram.send(message)
    return items


def main():
    parser = argparse.ArgumentParser(description="Daily Job Radar")
    parser.add_argument("--dry-run", action="store_true", help="print the digest; do not store or send anything")
    args = parser.parse_args()
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    run(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
