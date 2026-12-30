import { useCallback, useEffect, useMemo, useState } from "react";
import { JOB_STATUSES, loadJobs, updateJob } from "../lib/api";
import type { Job, JobStatus } from "../lib/api";
import { Empty, Notice, Panel, Stat, Stats } from "../components/ui";

const day = (iso: string) => new Date(iso).toLocaleDateString("en-IN", { timeZone: "Asia/Kolkata", day: "2-digit", month: "short" });
const ago = (iso: string | null) => {
  if (!iso) return "date unknown";
  const hours = Math.round((Date.now() - new Date(iso).getTime()) / 3_600_000);
  return hours < 1 ? "just now" : hours < 24 ? `${hours}h ago` : `${Math.round(hours / 24)}d ago`;
};
const LINK_NAMES: Record<string, string> = { reviews: "Reviews", interviews: "Interview experiences", linkedin: "LinkedIn page" };

function JobCard({ job, onChange }: { job: Job; onChange: (id: number, changes: { status?: JobStatus; notes?: string }) => void }) {
  const [open, setOpen] = useState(false);
  const [notes, setNotes] = useState(job.notes);
  const links = Object.entries(job.prep?.company_links ?? {});
  return (
    <Panel title={`${job.title} · ${job.company}`} note={`${job.location || "Location not listed"} · ${ago(job.posted_at)} · fit ${job.score}/100${job.salary ? ` · ${job.salary}` : ""}`}
      action={<select aria-label="Status" value={job.status} onChange={e => onChange(job.id, { status: e.target.value as JobStatus })}>
        {JOB_STATUSES.map(s => <option key={s} value={s}>{s}</option>)}</select>}>
      {job.prep?.why_fit && <p>{job.prep.why_fit}</p>}
      {job.reasons?.length > 0 && <p className="footnote">Matched: {job.reasons.join(" · ")}</p>}
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        <a className="btn primary" href={job.url} target="_blank" rel="noreferrer">Open job</a>
        <button className="btn" onClick={() => setOpen(o => !o)}>{open ? "Hide prep" : "Interview prep"}</button>
        {links.map(([key, href]) => <a key={key} className="btn" href={href} target="_blank" rel="noreferrer">{LINK_NAMES[key] ?? key}</a>)}
      </div>
      {open && (
        <div>
          {job.prep?.red_flags && job.prep.red_flags.length > 0 && <p className="footnote">Watch out: {job.prep.red_flags.join("; ")}</p>}
          <h3>Likely interview questions</h3>
          <p className="footnote">{`Source: ${job.prep?.source ?? "AI-made from the job post"} · likely questions, not reported by candidates.`}</p>
          <ol>{job.interview_questions.map(q => <li key={q}>{q}</li>)}</ol>
          {job.prep?.prep_focus && job.prep.prep_focus.length > 0 && <p>Revise: {job.prep.prep_focus.join(", ")}</p>}
          <textarea aria-label="Notes" rows={3} style={{ width: "100%" }} placeholder="Your notes" value={notes} onChange={e => setNotes(e.target.value)}
            onBlur={() => notes !== job.notes && onChange(job.id, { notes })} />
        </div>
      )}
    </Panel>
  );
}

export default function Jobs() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<"all" | JobStatus>("all");
  const [days, setDays] = useState(14);

  const refresh = useCallback(async () => {
    setLoading(true);
    try { setJobs(await loadJobs(days)); setError(null); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not load jobs."); }
    finally { setLoading(false); }
  }, [days]);
  useEffect(() => { void refresh(); }, [refresh]);

  const change = useCallback(async (id: number, changes: { status?: JobStatus; notes?: string }) => {
    const before = jobs;
    setJobs(js => js.map(j => (j.id === id ? { ...j, ...changes } : j)));
    try { await updateJob(id, changes); }
    catch (e) { setJobs(before); setError(e instanceof Error ? e.message : "Update failed."); }
  }, [jobs]);

  const counts = useMemo(() => Object.fromEntries(JOB_STATUSES.map(s => [s, jobs.filter(j => j.status === s).length])), [jobs]);
  const shown = jobs.filter(j => filter === "all" || j.status === filter);
  const byDay = useMemo(() => {
    const groups = new Map<string, Job[]>();
    shown.forEach(j => groups.set(j.digest_date, [...(groups.get(j.digest_date) ?? []), j]));
    return [...groups.entries()];
  }, [shown]);

  return (
    <>
      <Stats>
        <Stat label="Jobs" value={String(jobs.length)} sub={`last ${days} days`} />
        <Stat label="Saved" value={String(counts.saved ?? 0)} />
        <Stat label="Applied" value={String(counts.applied ?? 0)} />
        <Stat label="Interviews" value={String(counts.interview ?? 0)} />
      </Stats>
      <div className="seg" role="group" aria-label="Filter">
        {(["all", ...JOB_STATUSES] as const).map(s => <button key={s} className={s === filter ? "on" : ""} onClick={() => setFilter(s)}>{s}</button>)}
      </div>
      <div className="seg" role="group" aria-label="Days">
        {[7, 14, 30, 90].map(d => <button key={d} className={d === days ? "on" : ""} onClick={() => setDays(d)}>{d}d</button>)}
      </div>
      {error && <Notice kind="error" action={<button className="btn" onClick={() => void refresh()}>Retry</button>}>{error}</Notice>}
      {loading && !error && <p className="footnote">Loading…</p>}
      {!loading && !error && shown.length === 0 && <Panel><Empty title="No jobs yet" hint="The daily run saves its shortlist here after it sends the Telegram digest." /></Panel>}
      {byDay.map(([date, list]) => (
        <section key={date}>
          <h2>{day(date)}</h2>
          {list.map(j => <JobCard key={j.id} job={j} onChange={(id, c) => void change(id, c)} />)}
        </section>
      ))}
    </>
  );
}
