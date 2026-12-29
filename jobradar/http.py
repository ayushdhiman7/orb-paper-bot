"""Tiny HTTP helpers with timeouts and retries. Secrets in URLs are never printed."""
import json
import time
import urllib.error
import urllib.request

TIMEOUT = 20


class FetchError(RuntimeError):
    pass


def request_json(url, *, data=None, headers=None, attempts=3, sleep=time.sleep, opener=urllib.request.urlopen):
    body = None if data is None else json.dumps(data).encode()
    hdrs = {"Accept": "application/json", "User-Agent": "job-radar/1.0"}
    if body is not None:
        hdrs["Content-Type"] = "application/json"
    hdrs.update(headers or {})
    last = "unknown error"
    for attempt in range(attempts):
        try:
            req = urllib.request.Request(url, data=body, headers=hdrs, method="POST" if body is not None else "GET")
            with opener(req, timeout=TIMEOUT) as response:
                raw = response.read().decode("utf-8")
                return json.loads(raw) if raw.strip() else None
        except urllib.error.HTTPError as exc:
            last = f"HTTP {exc.code}"
            if exc.code in (400, 401, 403, 404):     # retrying will not help
                break
        except Exception as exc:                      # the message can contain the URL: keep only the type
            last = type(exc).__name__
        if attempt + 1 < attempts:
            sleep(2 ** attempt)
    raise FetchError(last)
