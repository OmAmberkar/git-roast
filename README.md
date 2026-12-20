# Git-Roast

**Git-Roast** is a security and vulnerability report generator with a brutal sense of humor. Point it at a
GitHub repository or at a deployed website and it tells you, in plain and merciless language, what is wrong, which
attacks that weakness enables, and how to fix it.

It runs with **no API key and no cost**. Every finding comes from deterministic rules that cite a file and line (or a
header and a URL), so the report can be trusted. An optional AI-written verdict can be added by bringing your own
Gemini key.

Live app: <https://git-roast-app.onrender.com>

## What it does

| Mode | Input | What is checked |
| --- | --- | --- |
| **Repository** | A public GitHub repo URL | Committed secrets and key files, risky code patterns (Python, JavaScript, PHP), missing basics (README, license, tests, lockfile, `.gitignore`), committed dependencies |
| **Live site** | A deployed site URL (you must confirm you own it or may test it) | HTTPS and redirects, HSTS, CSP, framing protection, cookie flags, CORS, mixed content, TLS certificate, version banners, exposed `.env` and `.git` files |

Both modes produce the same kind of report:

- **Risk gauge, severity donut and area radar** (hand-built SVG, no chart library).
- **A typed verdict** in blunt language.
- **"Attacks you can expect":** one card per attack the findings enable, such as SQL injection, clickjacking or
  credential theft, with CWE and OWASP references, the impact, and which finding caused it.
- **Evidence** with file and line, or header and URL, and a **fix plan**.
- **A scope note** saying exactly what was and was not checked, for example `60 of 229 text files`.

Around that sit a few app features: light XP, levels and badges stored in your browser, a dark and a day theme,
and an installable PWA with an offline page.

## Quick start

You need **Node 20+** and **Python 3.10+**.

```bash
git clone https://github.com/OmAmberkar/git-roast.git
cd git-roast
npm install      # creates server/.venv, installs the Python packages and the client packages
npm run dev      # starts the API on :8001 and the web app on :4321
```

Open <http://localhost:4321>.

`npm install` at the project root runs `scripts/setup.mjs`. If Python is not found it prints a warning and still
installs the frontend; install Python and run `npm run setup` to finish.

### Scripts

| Command | What it does |
| --- | --- |
| `npm run dev` | Starts the backend and the frontend together |
| `npm run dev:api` | Backend only (`uvicorn` on port 8001) |
| `npm run dev:web` | Frontend only (Astro on port 4321) |
| `npm run setup` | Re-runs the backend and client install |

Production build of the client: `npm --prefix client run build`. The backend serves `client/dist` itself.

### Tests

```bash
cd server
./.venv/Scripts/python.exe -m unittest test_checks test_webscan   # Windows
./.venv/bin/python -m unittest test_checks test_webscan           # macOS and Linux
```

The tests are offline: they cover the repo rules, the attack mapping, the site scanner's safety rules (private
addresses are refused) and its finding logic.

## Configuration

Copy `.env.example` to `.env` in the project root. Every variable is optional.

| Variable | Default | Purpose |
| --- | --- | --- |
| `GITHUB_TOKEN` | none | Raises GitHub's limit from 60 to 5,000 requests per hour. A token with no scopes is enough. **Set this in production.** |
| `GEMINI_API_KEY` | none | Server-side key for the AI verdict. Leave unset to run checks only, and let users bring their own key. |
| `GEMINI_MODELS` | `gemini-2.5-flash,gemini-flash-latest` | Comma-separated models, tried in order. Flash models only, to stay on the free tier. |
| `ALLOWED_ORIGINS` | the local Astro ports | Comma-separated origins allowed to call the API (CORS). |
| `RATE_LIMIT_PER_MINUTE` | `10` | Requests per IP per minute across roasts and site scans. |
| `ROAST_CACHE_TTL` | `3600` | Seconds a result is cached, per target. |
| `LOG_LEVEL` | `INFO` | Python logging level. |
| `PORT` | `8001` | Port the server listens on. Render sets `10000`. |

### Bringing your own AI key

In repository mode you can paste a Gemini key. It is sent in the `X-Gemini-Key` header for that one request, kept in
React state only, never written to storage or logs, and cleared when you reload. Without a key you still get the
complete checks report. Site scans never use AI.

## How it works

```text
Browser (Astro + React)                      FastAPI server                         External
-----------------------                      --------------                         --------
Mode: repo | live site
POST /api/roast        ───────────────────►  rate limit, cache
POST /api/scan-site                          snapshot.py  ──► GitHub API (2 calls) + raw files (up to 60)
                                             checks.py    ──► rules → findings
                                             webscan.py   ──► the target site (passive GETs)
poll GET /api/progress/{id}  ◄─────────────  attacks.py   ──► attacks, areas, severity counts
render ReportView            ◄───────────────  optional Gemini call for the verdict (repo mode, own key)
```

- **Findings** are plain dictionaries with an `id`, `severity`, `title`, `evidence` and `suggestion`.
- **`server/attacks.py`** turns findings into attacks (with CWE and OWASP references), per-area risk and severity counts.
- **Scoring:** high = 15 points, medium = 8, low = 3, summed and capped at 100. Area risk is the points in that area
  times 3, capped at 100.
- **Progress** is real: the server records each stage and the page polls for it, so the percentage in the loader
  reflects actual work.

More detail: [docs/contributors/API.md](docs/contributors/API.md) and [docs/contributors/CHECKS.md](docs/contributors/CHECKS.md).

## Responsible use

The live-site scanner is **passive**. It sends a handful of ordinary GET requests (the home page, an HTTP variant,
a CORS probe and seven well-known paths) and reads the TLS certificate. It does not exploit, guess, fuzz or crawl.

Built-in safeguards:

- The user must confirm they own the site or have permission to test it.
- Only `http` and `https` on ports 80, 443, 8080 and 8443.
- The hostname is resolved and **every address must be public**. Loopback, private, link-local and reserved
  ranges are refused, and the scanner connects to the address it validated (no second DNS lookup), so it cannot be
  turned against the server's own network.
- Redirects are followed by hand, at most 4, each one re-validated.
- Short timeouts, capped response sizes, and the same per-IP rate limit as roasts.

Scans originate from the server's IP address, so the target will see them. Only scan sites you are allowed to test.

## Deployment

The project deploys to [Render](https://render.com) from `render.yaml` using the `Dockerfile`: it builds the client
and runs `python3 server/main.py`, which serves both the API and the built frontend. Pushing to `main` triggers a
deploy.

Set these in the Render dashboard (they are `sync: false` in `render.yaml`):

- `GITHUB_TOKEN`: recommended. Without it the server shares GitHub's 60-requests-per-hour anonymous limit.
- `GEMINI_API_KEY`: optional.

On the free plan the service sleeps when idle, so the first request after a pause is slow.

## Project structure

```text
client/                  Astro + React frontend
  src/components/        RoastForm, InputView, LoadingOverlay, ReportView, Charts, Icons, Typewriter, HudBar
  src/components/styles/ CSS (glass design tokens live in src/layouts/layouts.css)
  src/utils/             XP, levels and badges (gamification.js)
  public/                PWA manifest, service worker, offline page, icons, audio
server/                  FastAPI backend
  main.py                Routes, CORS, rate limit, cache, progress, static files
  snapshot.py            GitHub repo snapshot (metadata, tree, up to 60 text files)
  checks.py              Repo rules → findings, roast text
  webscan.py             Passive live-site scanner
  attacks.py             Findings → attacks, areas, severity counts
  test_checks.py, test_webscan.py
scripts/                 setup.mjs and run-api.mjs (used by npm install and npm run dev)
docs/contributors/       API, checks and test-suite reference for contributors
valorant/                Font used by the UI
```

## Limitations

- Repository scans read at most **60 text files** (each up to 150 KB), preferring manifests and source code over docs.
  The report states how many were read. A finding-free result on a large repo does not mean the unread files are safe.
- Code rules cover **Python, JavaScript/TypeScript and PHP**. Other languages get the secret, file and hygiene checks only.
- The site scanner looks at what an outsider can see: headers, TLS and common exposed paths. It does not test
  application logic, authentication or business rules.
- Results are cached for an hour per target.
- This is a screening tool, not a substitute for a penetration test or a dependency audit.

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Om Amberkar.

Contributors: see [CONTRIBUTING.md](CONTRIBUTING.md) for branching rules and how to submit changes.
