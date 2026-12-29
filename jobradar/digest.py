from .pipeline import age_text

LIMIT = 3500


def format_job(index, job, prep, now):
    lines = [f"{index}. {job.title} — {job.company}",
             f"📍 {job.location} · 🕒 {age_text(job, now)} · ⭐ Fit {job.score}/100"]
    if job.salary:
        lines.append(f"💰 {job.salary}")
    if prep.get("why_fit"):
        lines.append(f"Why: {prep['why_fit']}")
    if job.reasons:
        lines.append("✅ " + "; ".join(job.reasons[:3]))
    if prep.get("red_flags"):
        lines.append("⚠️ " + "; ".join(prep["red_flags"]))
    questions = prep.get("interview_questions", [])[:3]
    if questions:
        label = "Likely questions" + (" (AI-made from the post)" if str(prep.get("source", "")).startswith("AI") else " (generic bank)")
        lines.append(f"🎯 {label}:")
        lines += [f"  • {q}" for q in questions]
    lines.append(f"👉 Apply: {job.url}")
    links = prep.get("company_links", {})
    lines.append("🏢 Check the company: " + " | ".join(f"{name}: {url}" for name, url in list(links.items())[:2]))
    return "\n".join(lines)


def build_digest(items, now, problems=()):
    """items: list of (job, prep). Returns a list of message texts, each within Telegram's limit."""
    head = f"🧭 Job Radar · {now.strftime('%d %b')} · {len(items)} fresh job{'s' if len(items) != 1 else ''} (last 24h)"
    notes = [f"⚠️ Source problem: {p}" for p in problems]
    if not items:
        return ["\n".join([head, "No new jobs cleared your fit bar today. Nothing posted in the last 24h scored high enough."] + notes)]
    messages, current = [], head
    for index, (job, prep) in enumerate(items, 1):
        block = format_job(index, job, prep, now)
        if len(current) + len(block) + 2 > LIMIT:
            messages.append(current)
            current = f"(continued)"
        current += "\n\n" + block
    messages.append(current + ("\n\n" + "\n".join(notes) if notes else ""))
    return messages
