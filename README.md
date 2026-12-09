# Job-smith

**Your job search, forged with Claude Code:** LinkedIn job offers, a CV tailored to every opening, and a board to track your applications.

> **Resumen en español.** Un kit para Claude Code que acompaña toda la búsqueda de empleo. Convierte tu CV en un CV base que tú validas y busca ofertas en las páginas públicas de LinkedIn a un ritmo bajo y seguro. Para cada oferta analiza el fit y te pregunta lo que falta; después genera un CV en PDF a la medida, optimizado para ATS, sin inventar nada. También monta tu propio tablero privado en claude.ai: kanban, ofertas por día, versiones de CV, chat con Claude y un botón «Pedir CV». Está pensado para LinkedIn y mercados de habla hispana, con valores por defecto para México. Las instrucciones del agente, las skills, las plantillas y el tablero están en español.

A Claude Code kit that covers the whole job search:
- Searches LinkedIn job offers without logging in.
- Analyzes each offer against your CV and asks you about anything missing.
- Writes a tailored, ATS-friendly PDF CV without inventing anything.
- Builds your own private board on claude.ai to track your applications.

Everything personal (your CV, your answers, your searches, your applications and your tokens) stays on your machine or in your private board. None of it goes into this repository.

> **Language note.** The kit was built for Spanish-speaking job markets, with defaults for Mexico. The agent and skill instructions, templates and board interface are in Spanish. Claude follows them in any language, so you can talk to it in English and get English CVs for English-language offers.

## What's included

| Component | What it does |
|---|---|
| `jobresearch` agent (`.claude/agents/`) | Builds your base CV, plans and runs searches, analyzes offers, asks you questions and writes the tailored CV. |
| `resume-builder` skill | Checklist and writing rules: XYZ formula, action verbs, keywords and ATS formatting. Optimized for Product Management. |
| `scrapling` skill | Downloads offers from company sites and ATSs (Greenhouse, Lever…) and helps debug HTML. It also ships optional templates for logged-in sessions and Cloudflare-protected pages; the kit's workflow doesn't use them (see "Limits and warnings"). |
| `montar-tablero` skill | Publishes your board on claude.ai and loads your profile and search filters. |
| `solicitudes-tablero` skill | Handles the "Pedir CV" (request CV) requests you make from the board. |
| `scripts/linkedin_jobs.py` | LinkedIn search and offer details (public mode), with anti-blocking limits and a queue. |
| `scripts/cv_pdf.py` | Turns `cv.md` into an ATS PDF and validates it: sections, keywords, page count and bullet rules. |
| `tablero/postulaciones.html` | The board: kanban, daily offers, CV versions, a chat with Claude and "Pedir CV". |
| `postulaciones-api/` | MCP connector for Vercel. Lets the board search LinkedIn, with Apify as a fallback. |
| `diagramas/flujo-cv.html` | Diagram of the full workflow; open it in a browser. |

## How it works

```
Your CV (PDF/DOCX) ──► cv/base.md (you validate it)
                            │
   LinkedIn search ─────────┤  (Claude Code chat or "Buscar hoy" on the board)
                            ▼
   Chosen offer ──► analysis + fit + questions ──► your answers ──► cv.md ──► validated ATS PDF
                                                        │                        │
                                           cv/banco-de-hechos.md       board + Google Drive
```

**No inventions.** The CV only uses facts from `cv/base.md` or the ones you confirmed in `cv/banco-de-hechos.md` (your fact bank). If something is missing, the agent asks you before writing the CV.

## Privacy

- **Private folders.** `cv/`, `ofertas/`, `postulaciones/` and `.secrets/` are in `.gitignore`, as are `.env*` and `postulaciones-api/.vercel/`. Keep them there.
- **Board.** It is a private artifact in your claude.ai account, and its database is yours. This repository only ships the empty page.
- **Connector URL.** It carries a secret token. Treat it like a password.
- **Before publishing a fork.** Check `git status` and make sure nothing from the private folders shows up.

## Requirements

- **Machine:** macOS or Linux, with Python 3.12 or later. If you don't have it, install [uv](https://docs.astral.sh/uv/) (`brew install uv`) and the installer downloads Python just for this project.
- **Browser:** Google Chrome. Without it, the installer downloads Chromium.
- **[Claude Code](https://claude.com/claude-code)**.
- **For the board:**
  - A claude.ai account whose plan allows artifacts with a database and custom connectors.
  - The artifacts tools available in Claude Code (`mcp__claude-artifacts__*`).
- **For "Buscar hoy" (search today) on the board:**
  - A [Vercel](https://vercel.com) account (the free plan works) and its CLI: `npm i -g vercel`.
  - Upstash Redis, from the Vercel Marketplace.
- **Optional:**
  - Google Drive connected in claude.ai, to store the PDFs.
  - An [Apify](https://apify.com) account as a fallback when LinkedIn pauses requests. It costs a few cents per search.

## Getting started

### 1. Install
```bash
git clone https://github.com/RMafarka/job-smith.git
cd job-smith
./instalar.sh
```
The installer:
- creates `.venv` and installs the dependencies;
- sets up the browser for PDFs;
- creates the private folders and copies the templates to `cv/banco-de-hechos.md` (fact bank) and `cv/reglas.md` (your rules);
- runs the tests.

### 2. Open Claude Code
```bash
claude
```
The project's `jobresearch` agent and skills are now available.

### 3. Create your base CV
1. Copy your CV into `cv/`, for example `cv/my-cv.pdf`. A PDF export of your LinkedIn profile also works: on your profile, **More → Save to PDF**.
2. Ask: *"create my base CV from cv/my-cv.pdf"* (in Spanish: *«crea mi CV base a partir de cv/my-cv.pdf»*).
3. The agent writes `cv/base.md` following the templates, in the language of your original CV, with month and year on every date. It marks anything missing with a tag such as `[CONFIRMAR: start month?]`.
4. **Review and correct it.** This file is the single source of truth: no CV is tailored until you validate it.

### 4. Write your rules (optional)
Edit `cv/reglas.md`. It holds:
- what never interests you (work mode, industries, role types);
- your CV style;
- bullets that must keep a fixed position;
- questions you don't want to be asked.

These rules override the agent's general rules. The examples inside `<!-- -->` comments are ignored.

### 5. Try it locally
Ask for one of these:
- *"Find product manager jobs in Mexico from the last 7 days."* Claude returns a table with the fit and the links.
- *"Tailor my CV to https://www.linkedin.com/jobs/view/…"*

For each offer, the agent creates `postulaciones/<date>-<company>-<role>/` with the offer, the analysis and **its questions**. Answer them, and it then writes `cv.md` and the validated PDF. Your answers are saved to `cv/banco-de-hechos.md` so you're never asked twice.

### 6. Deploy the connector (for "Buscar hoy")
```bash
cd postulaciones-api
vercel login
vercel link                              # creates the project in your account
```
1. In the Vercel dashboard, open the project and connect **Upstash for Redis** from **Storage / Marketplace**. This creates `KV_REST_API_URL` and `KV_REST_API_TOKEN`.
2. Set the connector token and, optionally, the Apify token. See `postulaciones-api/.env.example`.
   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(32))"   # generates the token
   vercel env add MCP_TOKEN production                             # paste it here
   vercel env add APIFY_TOKEN production                           # optional
   ```
3. Deploy. The script copies the parser and runs the tests before uploading:
   ```bash
   ./desplegar.sh
   ```

Your connector lives at `https://<your-project>.vercel.app/mcp/<MCP_TOKEN>`. Keep it in `.secrets/` and don't share it.

### 7. Add the connector in claude.ai
In claude.ai, go to **Settings → Connectors → Add custom connector** and fill it in:
- **Name:** exactly **Postulaciones**.
- **URL:** the one from the previous step.

### 8. Set up your board
In Claude Code, ask *"set up my board"* (*«monta mi tablero»*). The `montar-tablero` skill:
1. publishes the board as a private artifact and declares its database, the connector and the chat;
2. asks for your target roles, location, work mode and deal-breakers;
3. shows you the **profile**, **fit criteria** and **search filters** it proposes, and saves them only after you approve;
4. optionally creates the "Búsqueda de empleo/CVs" folder in Google Drive;
5. saves the board's id in `cv/tablero.json` and gives you the link.

### 9. Daily use
The board's interface is in Spanish; English glosses are in parentheses.
1. On the board, **«Buscar hoy»** (search today) runs your filters. New offers show up under «Por día» (by day) with an estimated fit.
2. **Pick** the ones you like. They move to «Por aplicar» (to apply).
3. Click **«Pedir CV»** (request CV) in the offer details, with an optional note. You can also ask in the board's chat.
4. In Claude Code, say **"handle the board requests"** (*«atiende las solicitudes del tablero»*).
5. Answer the agent's questions. The CV is generated, uploaded to Drive and attached to the card.
6. Apply on LinkedIn or the company's site and move the card («Aplicación subida» = applied, «En proceso» = interviewing…).
7. **«Revisar vigencia»** (check status) flags offers that have closed.

## Structure

```
.claude/agents/jobresearch.md        main agent
.claude/skills/                      resume-builder · scrapling · montar-tablero · solicitudes-tablero
scripts/                             linkedin_jobs.py · cv_pdf.py
templates/                           CV template and style · examples of base CV, fact bank and rules
tablero/postulaciones.html           the board (artifact)
postulaciones-api/                   MCP connector for Vercel
tests/                               offline tests · tests/tablero: board tests in a browser
diagramas/flujo-cv.html              workflow diagram
cv/ ofertas/ postulaciones/ .secrets/   ← private (created by instalar.sh; never committed)
```

## Tests
```bash
.venv/bin/python tests/run_all.py          # LinkedIn parser, filters, queue, connector and bullet rules
.venv/bin/python tests/tablero/correr.py   # the board in a browser, with fictitious data
```
The tests use fictitious companies and offers.

## Limits and warnings

- **LinkedIn.** Its terms restrict scraping. This kit only uses public pages, without an account, at low volume:
  - 20–40 s between requests and 50 per day;
  - automatic pauses on a 429 or 999 response;
  - don't remove these limits.

  Use it for your personal job search and at your own risk.
- **Advanced Scrapling templates (optional).** The `scrapling` skill includes, as published by its author:
  - `templates/session_login.py` for logged-in sessions;
  - `templates/stealth_cloudflare.py` for Cloudflare-protected pages;
  - `references/cookie-vault.md` for storing cookies.

  No part of the kit uses them: the LinkedIn search runs without an account, and the agent is instructed never to bypass blocks or verifications. If you choose to use them, you do so at your own risk and in line with each site's terms of use.

  **Warning:** using them on LinkedIn goes against its terms and may get your account or IP restricted or blocked.
- **Vercel IP.** LinkedIn blocks it sooner than your home connection, so the connector makes few requests per run.
- **Apify.** The fallback runs the `valig/linkedin-jobs-scraper` actor. It is capped at 150 runs a month and USD 0.05 per run (`APIFY_TOPE_MES` and `APIFY_MAX_USD` in `postulaciones-api/api/_conector.py`).
- **Defaults for Mexico.** You can change them in the code:
  - "Mexico" as the location in filters;
  - the daily budget resets at midnight Mexico City time (`TZ` in `_conector.py`);
  - letter paper for offers in Mexico and the US.
- **Always review your CV before sending it.** The agent validates format and rules, but you are responsible for what you claim.

## Credits and license

- [MIT](LICENSE).
- The `scrapling` skill keeps its own license (MIT) and uses [Scrapling](https://github.com/D4Vinci/Scrapling).
- The XYZ formula comes from Laszlo Bock (Google). The sources for the writing rules are in `.claude/skills/resume-builder/references/`.
