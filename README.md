# <img src="docs/icon.svg" width="64" height="64" align="middle" alt=""> Job Smith

<img src="docs/version.svg" height="24" alt="v1.1 · For my CC friend with ♥">

##

**Your job search, forged with Claude Code:** LinkedIn job offers, a CV tailored to every opening, and a board to track your applications.

- Searches LinkedIn job offers without logging in.
- Gives each offer a realistic fit against your CV and asks you about anything missing.
- Writes a tailored, ATS-friendly PDF CV without inventing anything.
- Builds your own private board on claude.ai to track your applications.

> **Language note.** The kit was built for Spanish-speaking job markets, with defaults for Mexico. The agent and skill instructions, templates and board interface are in Spanish. Claude follows them in any language, so you can talk to it in English and get English CVs for English-language offers.

##
## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
  <img src="docs/how-it-works-light.svg" width="100%" alt="How Job-smith works in six steps: 1. your CV (PDF, DOCX or LinkedIn export); 2. a base CV you review once; 3. find offers on LinkedIn's public pages at a low pace; 4. fit analysis, where the agent asks what's missing; 5. a tailored ATS-ready PDF with nothing invented; 6. track every application on your board. Your answers go to a fact bank, so you're never asked twice.">
</picture>

> [!IMPORTANT]
> **The idea: nothing invented, and a realistic fit.**
> - The CV only uses facts from your base CV or answers you confirmed; if something is missing, the agent asks first. It never raises your seniority or adds keywords you can't back up.
> - Every offer gets a 0–100 % fit, weighted toward the must-haves. Below 50 %, the agent says so plainly and tells you whether it's worth applying.
> - Gaps stay out of the CV. The analysis lists them, with an honest way to address them in the interview.

##
## Requirements

- macOS or Linux, [Claude Code](https://claude.com/claude-code) and Python 3.12+ (or [uv](https://docs.astral.sh/uv/), which installs it for you).
- **For the board:** a claude.ai plan with artifacts and custom connectors. To search from the board you also need free [Vercel](https://vercel.com) and Upstash Redis accounts.
- **Optional:** Google Drive connected in claude.ai to store PDFs, and [Apify](https://apify.com) as a fallback when LinkedIn pauses requests.

##
## Install

### Option 1: from your terminal

Open a terminal in the folder where you keep your projects and run:

```bash
git clone https://github.com/RMafarka/job-smith.git
cd job-smith
./instalar.sh
```

### Option 2: from Claude Code

Open Claude Code (`claude`) in the folder where you keep your projects and ask:
> Clone https://github.com/RMafarka/job-smith.git and run its installer

When it finishes, close Claude Code and open it again inside the new folder (`cd job-smith && claude`), so it loads the agent and the skills.

##
### Deploy the connector (optional)

You only need it to search offers from the board.

```bash
cd postulaciones-api
vercel login && vercel link
```

1. In the Vercel dashboard, connect **Upstash for Redis** to the project (Storage → Marketplace).
2. Add a secret token, and optionally your Apify token:
   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(32))"
   vercel env add MCP_TOKEN production
   vercel env add APIFY_TOKEN production   # optional
   ```
3. Deploy with `./desplegar.sh`.

Your connector URL is `https://<your-project>.vercel.app/mcp/<MCP_TOKEN>`. Treat it like a password.

##
## How to use it

### 1. Create your base CV

Copy your CV to `cv/` (or your LinkedIn profile saved as PDF), open Claude Code with `claude`, and ask:
> create my base CV from cv/my-cv.pdf

Review `cv/base.md` and fill in what the agent marks as missing. Every tailored CV is built from it.

### 2. Set your preferences

Write your personal preferences in `cv/reglas.md`: deal-breakers, CV style, and questions you don't want asked. They override the agent's defaults. The installer creates the file with commented examples.

### 3. Tailor your first CV

> Tailor my CV to https://www.linkedin.com/jobs/view/…

Answer the agent's questions. Your PDF lands in `postulaciones/`.

### 4. Set up your board (optional)

1. Add the connector you deployed during installation in claude.ai under **Settings → Connectors**, named exactly **Postulaciones**.
2. In Claude Code, ask: *set up my board*.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/board-dark.png">
  <img src="docs/board-light.png" width="100%" alt="Example board with fictitious data: six columns, from «Por aplicar» (to apply) to «Rechazado» (rejected). Each card shows the company, role, fit, CV version sent and how long it has been in its column.">
</picture>

<sub>Example with fictitious data. The board's interface is in Spanish.</sub>

What you can do with it:

- **Track every application** in six columns, from *Por aplicar* (to apply) to *Final* (offer received). Cards that sit in one column for a week get flagged.
- **Search today's offers** with your saved filters in the *Por día* (by day) tab, and pick the ones you like.
- **Keep every CV version** you made for an offer, and note which one you sent.
- **Check which offers closed** on LinkedIn with *Revisar vigencia* (check status).
- **Ask Claude in the chat**, for example *«busca Product Manager remoto de los últimos 3 días»*, *«mueve la de Casa Nube a En proceso»* or *«pide un CV para la oferta de Rutafácil»*. Claude asks you to confirm on screen before changing anything.

### 5. Daily use

On the board, click **«Buscar hoy»** (search today), pick the offers you like and click **«Pedir CV»** (request CV). Then tell Claude Code: *handle the board requests*.

##
## What's included

| Component | What it does |
|---|---|
| `jobresearch` agent | Builds your base CV, searches, analyzes offers, asks questions and writes the tailored CV. |
| `resume-builder` skill | Writing rules: XYZ formula, action verbs, keywords and ATS format. Optimized for Product Management. |
| `scrapling` skill | Downloads offers from company sites and ATSs (Greenhouse, Lever…). |
| `montar-tablero` skill | Publishes your board on claude.ai with your profile and search filters. |
| `solicitudes-tablero` skill | Handles the CV requests you make from the board. |
| `scripts/linkedin_jobs.py` | LinkedIn search in public mode, with anti-blocking limits and a queue. |
| `scripts/cv_pdf.py` | Turns `cv.md` into an ATS PDF and validates it. |
| `tablero/postulaciones.html` | The board: kanban, daily offers, CV versions and a chat with Claude. |
| `postulaciones-api/` | MCP connector for Vercel, with Apify as a fallback. |

##
## Does it work?

Yes. All of these replies came in **a single week of use**: one interview confirmed, two invitations to a first call and a recruiter reaching out on LinkedIn. Names, companies and links are hidden.

<img src="docs/evidence/reply-1.png" width="80%" alt="Email inviting the candidate to book a first call for a Product Manager position">

<img src="docs/evidence/reply-2.png" width="80%" alt="Email confirming an interview for an AI Business Partner &amp; Design Manager position">

<img src="docs/evidence/reply-3.png" width="80%" alt="Email in Spanish moving an application for Growth Product Manager Sr. forward to a first call with the People team">

<img src="docs/evidence/reply-4.png" width="350" alt="LinkedIn message in Spanish from a recruiter about a Sr Product Manager role in a Consumer Electronics team">

##
## Privacy

- Your CV, answers, searches, applications and tokens stay in `cv/`, `ofertas/`, `postulaciones/` and `.secrets/`, which are git-ignored.
- Your board is a private artifact in your claude.ai account. This repository only ships the empty page.
- Before publishing a fork, check `git status` to make sure nothing private shows up.

##
## Tests
```bash
.venv/bin/python tests/run_all.py          # offline tests
.venv/bin/python tests/tablero/correr.py   # the board in a browser, with fictitious data
```

##
## Limits and warnings

- **LinkedIn** restricts scraping. The kit only reads public pages, without an account, at low volume (20–40 s between requests, 50 a day, automatic pauses). Use it for your personal search, at your own risk.
- **Optional Scrapling templates** for logged-in sessions and Cloudflare-protected pages ship with that skill but aren't used by the kit. **Warning:** using them on LinkedIn goes against its terms and may get your account or IP blocked.
- **Defaults for Mexico** (location, time zone, letter paper) can be changed in the code.
- **Review every CV before sending it.** You are responsible for what you claim.

##
## Credits and license

[MIT](LICENSE). The `scrapling` skill keeps its own MIT license and uses [Scrapling](https://github.com/D4Vinci/Scrapling). The XYZ formula comes from Laszlo Bock (Google).
