# Job Radar

Every morning (08:30 IST) it finds developer jobs posted in the last 24 hours in Mohali, Chandigarh, Delhi,
Noida and Gurgaon (plus remote roles open to India), scores them against your profile, and sends one Telegram
digest of the best 5 to 7. Each job shows why it fits, likely interview questions, and links to check the company.
The ORB trading bot is archived on branch `archive/orb-trading-final`.

## What it can and cannot tell you
- **Fresh jobs:** only jobs with a proven posting time inside 24 hours are kept. Free sources cover fewer postings than
  postings than Indeed or Naukri, so some days will have fewer than 5. The digest says so honestly.
- **Interview questions:** AI-written *likely* questions from the job post (or a built-in bank without an AI key).
  They are not questions candidates reported.
- **Reviews and company size:** not available from any free API, and the review sites forbid scraping. The digest links to the real
  pages. For exact Indeed ratings and headcount, ask Claude in chat ("company check: <name>").
- Nothing is applied for or sent for you.

## Sources (all free)
- Keyless: Remotive and Arbeitnow (remote roles open to India).
- Gemini + Google Search (uses your existing `GEMINI_API_KEY`): finds postings on company career pages. The script opens
  every link itself and keeps a job only if the page loads and shows a posting date inside 24 hours. LinkedIn, Naukri,
  Indeed and Glassdoor are never used.
- Optional extra keys: `ADZUNA_APP_ID` + `ADZUNA_APP_KEY` (free signup, check its terms) and `JOOBLE_API_KEY`.

## Setup (on EC2, once)
1. Nothing to sign up for. `.env` already needs `GEMINI_API_KEY`, `SUPABASE_URL`, `SUPABASE_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`.
2. (Optional) add the Adzuna/Jooble keys above for more jobs.
3. Test without sending or saving: `.venv/bin/python -m jobradar.daily --dry-run`
4. Install and enable the timer:
   ```
   for f in jobradar.service jobradar.timer; do sed -e "s|__DIR__|$PWD|g" -e "s|__USER__|$USER|g" deploy/$f | sudo tee /etc/systemd/system/$f >/dev/null; done
   sudo systemctl daemon-reload && sudo systemctl enable --now jobradar.timer
   ```
5. Run it once now: `sudo systemctl start jobradar.service`, then `journalctl -u jobradar -n 30 --no-pager`.

## Tuning
Environment variables (in `.env`): `JOBRADAR_QUERIES`, `JOBRADAR_LOCATIONS`, `JOBRADAR_DAILY_TARGET` (default 7),
`JOBRADAR_MIN_SCORE` (default 40), `JOBRADAR_EXPERIENCE_YEARS` (default 3), `JOBRADAR_REMOTE=off`.
Skills and weights live in `jobradar/config.py`.
