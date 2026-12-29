"""Company links, interview prep and a one-line fit summary.

Interview questions are AI-generated from the job post, or taken from a built-in bank when no AI key
is set. They are LIKELY questions, never presented as reported by candidates.
Company reviews and headcount are NOT guessed here: we link to the real sources instead.
"""
import json
import os
import re
import time
import urllib.error
import urllib.request
from urllib.parse import quote_plus

GEMINI_API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODELS = ["gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3-flash-preview"]

BANK = {
    "react": ["How do useEffect cleanup and dependency arrays work, and what goes wrong when they are wrong?",
              "Explain how React re-renders and how you would stop needless re-renders.",
              "When would you use context, Redux or a data-fetching library for state?"],
    "node": ["Explain the Node.js event loop. Where do process.nextTick and promises run?",
             "How do you handle errors and backpressure in streams?",
             "How would you structure and secure a REST API in Express (auth, validation, rate limiting)?"],
    "javascript": ["Explain closures and give a real use. What are the gotchas with `this`?",
                   "How do promises, async/await and the microtask queue differ?",
                   "What is the difference between debounce and throttle? Write debounce."],
    "vue": ["How does Vue's reactivity work? computed vs watch?",
            "How do components communicate in Vue (props, emits, provide/inject, store)?"],
    "mongodb": ["How do indexes work and how would you find a slow query?",
                "When do you embed documents and when do you reference?"],
    "sql": ["Explain joins, indexes and how you would speed up a slow query."],
    "typescript": ["Interface vs type, generics, and how to narrow union types."],
    "mern": ["Walk me through a MERN project you built: structure, auth, deployment, what you'd improve."],
}
GENERAL = ["Walk me through your most complex project and your exact part in it (for you: the Bebang multi-tenant platform).",
           "Tell me about a bug that was hard to find and how you found it.",
           "Why are you leaving or looking now, and when can you join?"]


def company_links(company, title=""):
    """Links only. Review sites have no free API and forbid scraping, so we send you to the real pages."""
    g = "https://www.google.com/search?q="
    return {
        "Reviews (AmbitionBox)": g + quote_plus(f"{company} reviews ambitionbox"),
        "Reviews (Glassdoor/Indeed)": g + quote_plus(f"{company} reviews glassdoor indeed"),
        "Interview experiences": g + quote_plus(f"{company} {title} interview questions experience"),
        "Size & people (LinkedIn)": "https://www.linkedin.com/search/results/companies/?keywords=" + quote_plus(company),
    }


def fallback_prep(job, matched_skills):
    questions = []
    for skill in matched_skills:
        questions += BANK.get(skill, [])
    questions = list(dict.fromkeys(questions))[:6] + GENERAL
    return {"why_fit": "", "red_flags": [], "interview_questions": questions[:8],
            "prep_focus": [s for s in matched_skills[:4]], "source": "built-in bank"}


def _models():
    env = os.getenv("GEMINI_MODEL", "").strip()
    return [env] if env else list(DEFAULT_MODELS)


def _post(model, body, key):
    req = urllib.request.Request(GEMINI_API.format(model=model), data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode())


PROMPT = """You help a developer with 3 years of experience (JavaScript, Node, React, Vue; immediate joiner) prepare for a job.
Use ONLY the job post below. Do not invent facts about the company. If the post is thin, say so.
Return JSON only: {{"why_fit": "one sentence", "red_flags": ["max 2 short items, or empty"],
"interview_questions": ["8 LIKELY interview questions for this exact role and stack: 6 technical, 2 behavioural"],
"prep_focus": ["3 short topics to revise"]}}

Title: {title}
Company: {company}
Location: {location}
Post: {description}"""


def ai_prep(job, *, post=_post, sleep=time.sleep):
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    body = {"contents": [{"parts": [{"text": PROMPT.format(
        title=job.title, company=job.company, location=job.location, description=job.description[:1800])}]}],
        "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"}}
    for model in _models():
        try:
            data = post(model, body, key)
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip())
            questions = [str(q) for q in parsed.get("interview_questions", []) if str(q).strip()][:8]
            if not questions:
                continue
            return {"why_fit": str(parsed.get("why_fit", ""))[:300],
                    "red_flags": [str(x)[:120] for x in parsed.get("red_flags", [])][:2],
                    "interview_questions": questions,
                    "prep_focus": [str(x)[:60] for x in parsed.get("prep_focus", [])][:3], "source": f"AI ({model})"}
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                sleep(15)
        except Exception:
            continue
    return None


def enrich(job, matched_skills, *, ai=ai_prep):
    prep = ai(job) or fallback_prep(job, matched_skills)
    prep["company_links"] = company_links(job.company, job.title)
    return prep
