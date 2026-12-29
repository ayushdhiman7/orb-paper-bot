"""Supabase storage over PostgREST (service key stays on the server)."""
import json
from urllib.parse import quote

from .http import request_json


class Store:
    def __init__(self, url, key, fetch=request_json):
        self.base = url.rstrip("/") + "/rest/v1/jobs"
        self.headers = {"apikey": key, "Authorization": f"Bearer {key}"}
        self.fetch = fetch

    def known(self, job_keys, dedupe_keys):
        """Return (job_keys, dedupe_keys) already stored, so a job is never sent twice."""
        seen_jobs, seen_dedupe = set(), set()
        for column, values, bucket in (("job_key", job_keys, seen_jobs), ("dedupe_key", dedupe_keys, seen_dedupe)):
            values = [v for v in values if v]
            for start in range(0, len(values), 50):
                chunk = values[start:start + 50]
                listed = ",".join(json.dumps(v) for v in chunk)
                rows = self.fetch(f"{self.base}?select={column}&{column}=in.({quote(listed)})", headers=self.headers) or []
                bucket.update(row[column] for row in rows)
        return seen_jobs, seen_dedupe

    def save(self, rows):
        if rows:
            self.fetch(self.base + "?on_conflict=job_key", data=rows,
                       headers={**self.headers, "Prefer": "resolution=ignore-duplicates,return=minimal"})
