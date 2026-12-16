# Job Portal Automation

One dashboard that discovers jobs, tailors your resume per job, queues/auto-applies, and tracks status from email.

## Run
```bash
# terminal 1 - backend (http://127.0.0.1:8000)
cd backend && .venv/bin/uvicorn app.main:app --port 8000
# terminal 2 - frontend (http://localhost:3000)
cd frontend && npm run dev
```
Put `GEMINI_API_KEY=...` (and `GEMINI_MODEL=gemini-3.1-flash-lite`) in `backend/.env` for AI-tailored resumes. `ANTHROPIC_API_KEY` also works as a fallback.
Auto-apply needs a browser: `backend/.venv/bin/playwright install chromium`.

## Project structure
```
backend/                      FastAPI (Python)
  app/
    main.py                   app factory: CORS, routers, scheduler start
    api/
      routes/                 HTTP layer: auth.py, oauth.py, profile.py, jobs.py, applications.py, system.py
      serializers.py          model -> JSON
    services/                 business logic: pipeline, matching, tailor, pdf, mailsync, applier, scheduler
    connectors/               job sources (Greenhouse, Lever, Ashby, RemoteOK, Remotive, Arbeitnow, Adzuna)
    models/                   SQLAlchemy tables + status rules
    core/db.py                engine, session, data folders
  data/                       SQLite db, generated resumes, apply screenshots (git-ignored)
frontend/                     Next.js 14 + TypeScript (talks to backend via /api proxy)
  src/app/                    pages: board, jobs, applications/[id], settings, logs
  src/components/             Nav, ApplicationCard
  src/lib/                    api client + shared types
```

## Accounts & login
Every user signs up with email + password (or Google / GitHub) and only ever sees their own profile, resume, jobs, applications and activity. Passwords are hashed (PBKDF2); sessions use signed tokens (set `JWT_SECRET` in `backend/.env`, otherwise one is generated in `backend/data/`).

Social login: create OAuth apps and put the keys in `backend/.env`; the buttons appear automatically.
- Google: Cloud Console -> APIs & Services -> Credentials -> OAuth client (Web). `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`.
- GitHub: Settings -> Developer settings -> OAuth Apps. `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`.
- Authorized redirect URI for both: `http://localhost:3000/api/auth/google/callback` (or `/github/callback`). If the site is served from another address, set `FRONTEND_URL`.
Accounts created through Google/GitHub have no password, so the Chrome extension (which logs in with email + password) works for email-registered accounts.

## Browser extension (LinkedIn, Naukri, Indeed, Glassdoor, Foundit, Instahyre, Wellfound)
Reads the job on the page you are viewing while logged in yourself. No password is stored and nothing is scraped in the background.
1. Chrome -> `chrome://extensions` -> turn on **Developer mode** -> **Load unpacked** -> choose the `extension/` folder.
2. Make sure the backend is running, then open any job page. A **Save to Job Portal** button appears bottom-right.
3. **Save** sends title, company, location and description; the backend scores it and tailors a resume. **Mark applied** records that you applied. After you click an Apply button it also asks "Did you apply?".
4. If the description comes back empty (site layout changed), highlight the job text on the page and click Save again.
Site selectors are best effort and portals change their HTML, so expect to adjust `extension/content.js` occasionally.

## How it works
- Sources: Greenhouse/Lever/Ashby company boards, RemoteOK, Remotive, Arbeitnow, Adzuna (free key).
- LinkedIn/Naukri/Indeed: no official APIs. Import via job-alert emails (IMAP) or paste a link; you click apply, then the app tracks replies.
- Auto-apply: Greenhouse + Lever only, with review queue and dry-run on by default.
- Scheduler (APScheduler) runs discovery every N minutes and mail sync every 30 min while the backend runs.
