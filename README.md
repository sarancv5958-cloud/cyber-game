# CyberQuest X — Complete Cybersecurity Awareness Game

A responsive, web-based cybersecurity training platform built with HTML, CSS, JavaScript, Python Flask and SQLAlchemy. It supports SQLite for local development and MySQL through `DATABASE_URL` for production.

## Included features

- Signup/login, password hashing, session-based authentication and protected API routes.
- Dashboard with XP, level, completed challenges, streak and achievements.
- Seven modes: quizzes, real-world scenarios, CTF puzzles, phishing awareness, password-strength lab, social-engineering defense, and malware/ransomware response.
- Server-validated answers, instant explanations, tips and persistent XP.
- Individual leaderboard, team creation/joining with invite codes, and team XP leaderboard.
- Browser-local password strength evaluation.
- Optional Have I Been Pwned Pwned Passwords k-anonymity lookup (raw password is sent only to the backend, and only the SHA-1 prefix is sent to HIBP).
- Optional VirusTotal URL submission. URL scanning requires a server-side API key.
- Vercel serverless entry point and environment-variable configuration.

## 1. Run locally on Windows

Open PowerShell in this project folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

The default local database is SQLite, so no database server is needed to start. The app creates its tables automatically.

Run:

```powershell
.\.venv\Scripts\python.exe app.py
```

Open `http://127.0.0.1:5000`.

If `python` or `pip` is not recognized on Windows, use the exact `.venv\Scripts\python.exe` commands above.

## 2. Use MySQL locally or in production

Create a MySQL database, for example:

```sql
CREATE DATABASE cyberquest CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Set `DATABASE_URL` in `.env` (or your hosting environment):

```text
DATABASE_URL=mysql+pymysql://DB_USER:DB_PASSWORD@DB_HOST:3306/cyberquest
```

URL-encode special characters in the database password. Use a managed MySQL provider for Vercel; do not use a local MySQL server as the production database.

## 3. Environment variables

Required in production:

- `SECRET_KEY`: long, random secret; never commit it.
- `DATABASE_URL`: reachable hosted MySQL connection string.
- `COOKIE_SECURE=1`: enables Secure session cookies over HTTPS.

Optional:

- `VIRUSTOTAL_API_KEY`: enables URL submission to VirusTotal. Store only in Vercel Project Settings → Environment Variables.
- HIBP Pwned Passwords uses its public k-anonymity range endpoint and does not require a private API key.

Never place server secrets in `static/`, HTML, or JavaScript.

## 4. Vercel deployment

1. Push this project to a Git repository.
2. Import the repository into Vercel.
3. Add `SECRET_KEY`, `DATABASE_URL`, and `COOKIE_SECURE=1` under Project Settings → Environment Variables.
4. Add `VIRUSTOTAL_API_KEY` only if you want the optional URL reputation feature.
5. Deploy and test `/health`, signup, login, each game mode, leaderboard and teams.

The `api/index.py` file exposes the Flask application as a Vercel Python function. `vercel.json` routes application requests to that function and serves static assets. Vercel functions are stateless: use hosted MySQL, not a local SQLite file, for production persistence.

## 5. Security notes and scope

- Passwords are stored as Werkzeug password hashes; plaintext passwords are not stored.
- Game answers are checked on the backend. Client-side changes cannot award arbitrary XP.
- Authenticated APIs require a session.
- The password tester evaluates in the browser; it does not transmit the password until the user explicitly chooses the optional breach check.
- HIBP uses the k-anonymity range method. Do not reuse a real password for demonstrations.
- VirusTotal submissions share the URL with a third party. Do not submit confidential or private URLs.
- All CTF and attack scenarios are fictional, defensive and non-executable. No malware is downloaded or run.
- This starter does not claim formal penetration testing or a completed production security audit. Before a public launch, add CSRF protection for cookie-authenticated state-changing requests, rate limiting, HTTPS-only deployment, database backups, monitoring, and a security review.
- The “streak” increments when the user completes at least one challenge on a new day; it is not a time-zone-aware attendance system.
- Multiplayer is implemented as persistent asynchronous team competition and shared leaderboards, not live real-time chat or synchronized gameplay.

## 6. Troubleshooting

- **Database connection error:** verify `DATABASE_URL`, network access from Vercel, MySQL user permissions, and password URL encoding.
- **Vercel 500:** inspect Function Logs and confirm all environment variables are set for the deployed environment.
- **Session does not persist:** confirm `SECRET_KEY` is stable between invocations and `COOKIE_SECURE=1` is used only behind HTTPS.
- **Static files missing:** confirm the `static` directory and `vercel.json` are committed.
