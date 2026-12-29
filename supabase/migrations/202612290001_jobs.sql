-- Job Radar: one row per job sent in a daily digest. Server-side service key only (RLS on, no client policies).
create table if not exists public.jobs (
    id bigint generated always as identity primary key,
    job_key text not null unique,            -- source:source_id
    dedupe_key text not null,                -- company|title|city, stops cross-source repeats
    source text not null,
    title text not null,
    company text not null,
    location text not null default '',
    url text not null,
    posted_at timestamptz,
    salary text not null default '',
    score integer not null check (score between 0 and 100),
    reasons jsonb not null default '[]'::jsonb,
    description text not null default '',
    interview_questions jsonb not null default '[]'::jsonb,
    prep jsonb not null default '{}'::jsonb,
    status text not null default 'new' check (status in ('new', 'saved', 'applied', 'interview', 'rejected', 'ignored')),
    notes text not null default '',
    digest_date date not null,
    created_at timestamptz not null default now()
);
create index if not exists jobs_dedupe_key_idx on public.jobs (dedupe_key);
create index if not exists jobs_digest_date_idx on public.jobs (digest_date desc, score desc);
alter table public.jobs enable row level security;
