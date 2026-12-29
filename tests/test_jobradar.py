import json
import urllib.error
from datetime import datetime, timedelta, timezone

import pytest

from jobradar import daily, digest, enrich, pipeline, scoring, sources, telegram
from jobradar.config import Config
from jobradar.http import FetchError, request_json
from jobradar.models import Job
from jobradar.store import Store

NOW = datetime(2026, 12, 29, 3, 0, tzinfo=timezone.utc)   # 08:30 IST


def job(title="React Node Developer", company="Acme", location="Mohali, Punjab", hours=5, desc="", **kw):
    return Job(source=kw.pop("source", "adzuna"), source_id=kw.pop("source_id", title + company + location),
               title=title, company=company, location=location, url="https://x.test/apply",
               posted_at=None if hours is None else NOW - timedelta(hours=hours), description=desc, **kw)


def test_experience_parsing():
    assert scoring.experience_range("2-4 years of experience") == (2, 4)
    assert scoring.experience_range("3+ years in Node") == (3, None)
    assert scoring.experience_range("minimum 5 yrs") == (5, None)
    assert scoring.experience_range("great culture") is None


def test_good_fit_scores_high_and_explains_itself():
    score, reasons = scoring.score_job(job(desc="MERN, React, Node.js, MongoDB. 2-4 years. Immediate joiners."), Config())
    assert score >= 70
    assert any("Matches" in r for r in reasons) and any("Experience" in r for r in reasons)


def test_too_senior_intern_and_lead_score_low():
    cfg = Config()
    assert scoring.score_job(job(title="Senior React Developer", desc="8+ years React Node"), cfg)[0] < 50
    assert scoring.score_job(job(title="React Intern", desc="react node"), cfg)[0] < 40
    assert scoring.score_job(job(title="Tech Lead React Node", desc="react node 3 years"), cfg)[0] < 50


def test_freshness_window():
    jobs = [job(hours=23), job(title="old", hours=30), job(title="nodate", hours=None), job(title="future", hours=-5)]
    assert [j.title for j in pipeline.fresh(jobs, NOW, 24)] == ["React Node Developer"]


def test_dedupe_keeps_best_across_sources():
    a, b = job(source="adzuna", source_id="1"), job(source="jooble", source_id="2", location="Mohali")
    a.score, b.score = 60, 80
    assert pipeline.dedupe([a, b]) == [b]


def test_adzuna_jooble_remotive_parsers_and_region_filter():
    ad = sources.adzuna_jobs("id", "key", "react", "Mohali", fetch=lambda url, **k: {"results": [{
        "id": 7, "title": "<b>React</b> Dev", "company": {"display_name": "Acme"}, "location": {"display_name": "Mohali"},
        "description": "Build UIs", "redirect_url": "https://a.test/7", "created": "2026-12-29T01:00:00Z",
        "salary_min": 300000, "salary_max": 600000}]})
    assert ad[0].title == "React Dev" and ad[0].posted_at.hour == 1 and "₹300,000" in ad[0].salary
    jo = sources.jooble_jobs("key", "react", "Delhi", since_date="2026-12-28", fetch=lambda url, **k: {"jobs": [{
        "id": 9, "title": "Node Dev", "company": "Beta", "location": "Delhi", "link": "https://j.test/9",
        "updated": "2026-12-29T02:00:00.0000000", "snippet": "node"}]})
    assert jo[0].company == "Beta" and jo[0].posted_at is not None
    rem = sources.remotive_jobs("react", fetch=lambda url, **k: {"jobs": [
        {"id": 1, "title": "A", "company_name": "C", "candidate_required_location": "USA Only", "url": "u", "publication_date": "2026-12-29T00:00:00"},
        {"id": 2, "title": "B", "company_name": "C", "candidate_required_location": "Worldwide", "url": "u", "publication_date": "2026-12-29T00:00:00"}]})
    assert [j.title for j in rem] == ["B"] and rem[0].remote


def test_http_retries_then_raises_without_leaking_url():
    calls = []

    def opener(req, timeout):
        calls.append(1)
        raise urllib.error.URLError("boom")

    with pytest.raises(FetchError) as err:
        request_json("https://api.test/x?app_key=SECRET", sleep=lambda s: None, opener=opener)
    assert len(calls) == 3 and "SECRET" not in str(err.value)


def test_store_known_and_save():
    seen = []

    def fake(url, data=None, headers=None):
        seen.append((url, data, headers))
        if "job_key" in url:
            return [{"job_key": "adzuna:1"}]
        if "dedupe_key" in url:
            return [{"dedupe_key": "acme|x|mohali"}]
        return None

    store = Store("https://p.supabase.co", "svc", fetch=fake)
    assert store.known(["adzuna:1", "adzuna:2"], ["acme|x|mohali"]) == ({"adzuna:1"}, {"acme|x|mohali"})
    store.save([{"job_key": "adzuna:3"}])
    assert seen[-1][2]["Prefer"].startswith("resolution=ignore-duplicates") and "on_conflict=job_key" in seen[-1][0]


def test_enrich_ai_fallback_and_links():
    good = {"candidates": [{"content": {"parts": [{"text": json.dumps({
        "why_fit": "Stack matches", "red_flags": [], "interview_questions": ["Q%d" % i for i in range(8)], "prep_focus": ["React"]})}]}}]}
    import os
    os.environ["GEMINI_API_KEY"] = "k"
    try:
        prep = enrich.ai_prep(job(), post=lambda m, b, k: good)
        assert prep["source"].startswith("AI") and len(prep["interview_questions"]) == 8
        assert enrich.ai_prep(job(), post=lambda m, b, k: {"candidates": []}, sleep=lambda s: None) is None
    finally:
        del os.environ["GEMINI_API_KEY"]
    assert enrich.ai_prep(job()) is None                      # no key -> caller uses the bank
    fb = enrich.fallback_prep(job(), ["react", "node"])
    assert any("useEffect" in q for q in fb["interview_questions"])
    assert "Acme+Ltd" in enrich.company_links("Acme Ltd", "Dev")["Reviews (AmbitionBox)"].replace("%20", "+")


def _items(n):
    out = []
    for i in range(n):
        j = job(title=f"Developer {i}", company=f"Co{i}")
        j.score, j.reasons = 80 - i, ["Matches react, node"]
        out.append((j, {"why_fit": "x" * 150, "interview_questions": ["q" * 120] * 3, "source": "AI (m)",
                        "company_links": enrich.company_links(j.company, j.title)}))
    return out


def test_digest_chunks_within_telegram_limit_and_labels_ai():
    msgs = digest.build_digest(_items(7), NOW, ["adzuna (HTTP 401)"])
    assert all(len(m) <= 4000 for m in msgs)
    assert "AI-made from the post" in msgs[0] and "adzuna (HTTP 401)" in msgs[-1]
    empty = digest.build_digest([], NOW)
    assert len(empty) == 1 and "No new jobs" in empty[0]


class FakeStore:
    def __init__(self, seen=()):
        self.seen, self.saved = set(seen), []

    def known(self, job_keys, dedupe_keys):
        return {k for k in job_keys if k in self.seen}, set()

    def save(self, rows):
        self.saved += rows


def _fake_collect(cfg, env, now):
    jobs = [job(title=f"React Node Developer {i}", company=f"Co{i}", location="Noida", hours=3, source_id=str(i),
                desc="React Node MongoDB 2-4 years") for i in range(10)]
    jobs.append(job(title="Sales Manager", company="Z", hours=2, source_id="s"))
    jobs.append(job(title="Old React Node", company="O", hours=40, source_id="o", desc="react node"))
    return jobs, ["adzuna (HTTP 500)"]


def test_daily_pipeline_end_to_end(monkeypatch):
    sent = []
    monkeypatch.setattr(telegram, "send", lambda text: sent.append(text) or True)
    store = FakeStore(seen={"adzuna:0"})
    items = daily.run(Config(), {"SUPABASE_URL": "u", "SUPABASE_KEY": "k"}, NOW,
                      deps={"collect": _fake_collect, "store": store,
                            "enrich": lambda j, m: {"interview_questions": ["q"], "company_links": {}, "source": "bank"}})
    assert len(items) == 7                                   # capped at the daily target
    assert all(j.score >= 40 and j.key != "adzuna:0" for j, _ in items)
    assert len(store.saved) == 7 and sent and "adzuna (HTTP 500)" in sent[-1]
    assert all("Sales" not in j.title and "Old" not in j.title for j, _ in items)


def test_dry_run_sends_and_stores_nothing(monkeypatch, capsys):
    monkeypatch.setattr(telegram, "send", lambda text: pytest.fail("sent in dry run"))
    store = FakeStore()
    daily.run(Config(), {"SUPABASE_URL": "u", "SUPABASE_KEY": "k"}, NOW, dry_run=True,
              deps={"collect": _fake_collect, "store": store, "enrich": lambda j, m: {"interview_questions": [], "company_links": {}}})
    assert store.saved == [] and "Job Radar" in capsys.readouterr().out


def test_arbeitnow_keeps_remote_or_india_only():
    from jobradar.sources import arbeitnow_jobs
    now = 1_800_000_000
    rows = {"data": [
        {"slug": "a", "title": "React Dev", "company_name": "X", "location": "Berlin", "remote": False, "url": "u1", "created_at": now},
        {"slug": "b", "title": "Node Dev", "company_name": "Y", "location": "Pune, India", "remote": False, "url": "u2", "created_at": now},
        {"slug": "c", "title": "JS Dev", "company_name": "Z", "location": "Remote", "remote": True, "url": "u3", "created_at": now}]}
    jobs = arbeitnow_jobs(fetch=lambda url: rows)
    assert [j.source_id for j in jobs] == ["b", "c"]
    assert jobs[0].posted_at is not None


def test_discover_keeps_only_verified_fresh_jobs():
    from datetime import datetime, timezone, timedelta
    from jobradar import discover
    from jobradar.config import Config
    now = datetime(2026, 12, 29, 4, 0, tzinfo=timezone.utc)
    recent = (now - timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    old = (now - timedelta(days=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    pages = {
        "https://co.example/fresh": f'<script>{{"datePosted": "{recent}"}}</script> React role',
        "https://co.example/old": f'{{"datePosted": "{old}"}}',
        "https://co.example/nodate": "React role, no date here",
        "https://www.linkedin.com/jobs/1": '{"datePosted": "' + recent + '"}',
    }

    def get(url):
        if url not in pages:
            raise OSError("dead")
        return url, pages[url]

    reply = ('[' + ",".join('{"title":"React Developer","company":"Co","location":"Mohali","url":"%s"}' % u
                            for u in list(pages) + ["https://co.example/dead"]) + ']')
    jobs = discover.discover(Config(), now, ask=lambda prompt: "Here: " + reply, get=get)
    assert [j.url for j in jobs] == ["https://co.example/fresh"]
    assert discover.discover(Config(), now, ask=lambda p: None, get=get) == []
    assert discover.discover(Config(), now, ask=lambda p: "not json", get=get) == []
