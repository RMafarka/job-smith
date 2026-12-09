# Job-smith

**Tu búsqueda de empleo, forjada con Claude Code:** ofertas de LinkedIn, CVs a la medida de cada vacante y un tablero para seguir tus postulaciones.

> **English summary.** A Claude Code kit for job hunting. It is built around LinkedIn and Spanish-speaking job markets, with defaults for Mexico. It turns your CV into a validated master CV and searches LinkedIn's public job pages at a low, safe pace. For each offer it analyzes the fit and asks you about the gaps, then writes a tailored, ATS-friendly PDF CV without inventing anything. It also builds your own private claude.ai board: a kanban, daily offers, CV versions, an in-board chat and a "Request CV" button. The docs are in Spanish.

Un kit para Claude Code que acompaña toda la búsqueda de empleo:
- Busca ofertas en LinkedIn sin iniciar sesión.
- Analiza cada oferta frente a tu CV y te pregunta lo que falta.
- Genera un CV en PDF a medida, optimizado para ATS, sin inventar nada.
- Monta tu propio tablero privado en claude.ai para seguir tus postulaciones.

Todo lo personal (tu CV, tus respuestas, tus búsquedas, tus postulaciones y tus tokens) se queda en tu equipo o en tu tablero privado. Nada de eso entra en este repositorio.

## Qué incluye

| Pieza | Qué hace |
|---|---|
| Agente `jobresearch` (`.claude/agents/`) | Crea tu CV base, planifica y ejecuta búsquedas, analiza ofertas, te hace preguntas y construye el CV a medida. |
| Skill `resume-builder` | Checklist y reglas de redacción: fórmula XYZ, verbos, keywords y formato ATS. Optimizada para Product Management. |
| Skill `scrapling` | Descarga ofertas de webs de empresas y ATS (Greenhouse, Lever…) y ayuda a depurar el HTML. Trae además plantillas opcionales para sesiones con login y para páginas con Cloudflare: el flujo del kit no las usa (ver «Límites y avisos»). |
| Skill `montar-tablero` | Publica tu tablero en claude.ai y le carga tu perfil y tus filtros de búsqueda. |
| Skill `solicitudes-tablero` | Atiende los «Pedir CV» que hagas desde el tablero. |
| `scripts/linkedin_jobs.py` | Búsqueda y detalle de ofertas en LinkedIn (modo público), con límites anti-bloqueo y cola. |
| `scripts/cv_pdf.py` | Convierte `cv.md` en PDF ATS y lo valida: secciones, keywords, páginas y reglas de bullets. |
| `tablero/postulaciones.html` | El tablero: kanban, ofertas por día, versiones de CV, chat con Claude y «Pedir CV». |
| `postulaciones-api/` | Conector MCP para Vercel. Deja que el tablero busque en LinkedIn y tiene Apify como plan B. |
| `diagramas/flujo-cv.html` | Diagrama del flujo completo; ábrelo en el navegador. |

## Cómo funciona

```
Tu CV (PDF/DOCX) ──► cv/base.md (lo validas tú)
                          │
   Búsqueda en LinkedIn ──┤  (chat de Claude Code o «Buscar hoy» en el tablero)
                          ▼
   Oferta elegida ──► análisis + fit + preguntas ──► tus respuestas ──► cv.md ──► PDF ATS validado
                                                          │                         │
                                             cv/banco-de-hechos.md        tablero + Google Drive
```

**Sin invenciones.** El CV solo usa hechos de `cv/base.md` o los que confirmaste en `cv/banco-de-hechos.md`. Si falta un dato, el agente te lo pregunta antes de escribir el CV.

## Privacidad

- **Carpetas privadas.** `cv/`, `ofertas/`, `postulaciones/` y `.secrets/` están en `.gitignore`, igual que `.env*` y `postulaciones-api/.vercel/`. No las quites de ahí.
- **Tablero.** Es un artifact privado de tu cuenta de claude.ai, y su base de datos es tuya. El repositorio solo trae la página vacía.
- **URL del conector.** Lleva un token secreto. Trátala como una contraseña.
- **Antes de publicar un fork.** Revisa `git status` y que no aparezca nada de las carpetas privadas.

## Requisitos

- **Equipo:** macOS o Linux, con Python 3.12 o superior. Si no lo tienes, instala [uv](https://docs.astral.sh/uv/) (`brew install uv`) y el instalador descarga Python solo para este proyecto.
- **Navegador:** Google Chrome. Si no lo tienes, el instalador descarga Chromium.
- **[Claude Code](https://claude.com/claude-code)**.
- **Para el tablero:**
  - Una cuenta de claude.ai cuyo plan permita artifacts con base de datos y conectores personalizados.
  - Las herramientas de artifacts disponibles en Claude Code (`mcp__claude-artifacts__*`).
- **Para «Buscar hoy» en el tablero:**
  - Una cuenta de [Vercel](https://vercel.com) (el plan gratuito sirve) y la CLI: `npm i -g vercel`.
  - Upstash Redis, desde el Marketplace de Vercel.
- **Opcionales:**
  - Google Drive conectado en claude.ai, para guardar los PDF.
  - Una cuenta de [Apify](https://apify.com) como plan B cuando LinkedIn pausa las peticiones. Cuesta unos centavos por búsqueda.

## Puesta en marcha

### 1. Instalar
```bash
git clone <este-repo> job-smith
cd job-smith
./instalar.sh
```
El instalador:
- crea `.venv` e instala las dependencias;
- prepara el navegador para los PDF;
- crea las carpetas privadas y copia las plantillas a `cv/banco-de-hechos.md` y `cv/reglas.md`;
- corre las pruebas.

### 2. Abrir Claude Code
```bash
claude
```
Tienes el agente `jobresearch` y las skills del proyecto.

### 3. Crear tu CV base
1. Copia tu CV a `cv/`, por ejemplo `cv/mi-cv.pdf`. También sirve la exportación de tu perfil de LinkedIn: en tu perfil, **Más → Guardar como PDF**.
2. Pide: *«crea mi CV base a partir de cv/mi-cv.pdf»*.
3. El agente escribe `cv/base.md` siguiendo `templates/base.example.md`, con mes y año en las fechas, y marca con `[CONFIRMAR?]` lo dudoso.
4. **Revísalo y corrígelo.** Ese archivo es la única fuente de verdad: ningún CV se adapta hasta que lo valides.

### 4. Escribir tus reglas (opcional)
Edita `cv/reglas.md`. Ahí van:
- lo que nunca te interesa (modalidad, sectores, tipos de rol);
- tu estilo de CV;
- bullets con orden fijo;
- las preguntas que no quieres que te hagan.

Estas reglas mandan sobre las generales del agente.

### 5. Probar en local
Pide una de estas dos cosas:
- *«Busca ofertas de product manager en México de los últimos 7 días»*. Claude te devuelve una tabla con el fit y los enlaces.
- *«Adapta mi CV a https://www.linkedin.com/jobs/view/…»*.

Para cada oferta, el agente crea `postulaciones/<fecha>-<empresa>-<rol>/` con la oferta, el análisis y **sus preguntas**. Respóndelas y entonces genera `cv.md` y el PDF validado. Tus respuestas se guardan en `cv/banco-de-hechos.md` para no volver a preguntarlas.

### 6. Desplegar el conector (para «Buscar hoy»)
```bash
cd postulaciones-api
vercel login
vercel link                              # crea el proyecto en tu cuenta
```
1. En el dashboard de Vercel, entra al proyecto y conecta **Upstash for Redis** desde **Storage / Marketplace**. Eso crea `KV_REST_API_URL` y `KV_REST_API_TOKEN`.
2. Define el token del conector y, si quieres, el de Apify. Mira `postulaciones-api/.env.example`.
   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(32))"   # genera el token
   vercel env add MCP_TOKEN production                             # pégalo aquí
   vercel env add APIFY_TOKEN production                           # opcional
   ```
3. Despliega. El script copia el parser y corre las pruebas antes de subir:
   ```bash
   ./desplegar.sh
   ```

Tu conector queda en `https://<tu-proyecto>.vercel.app/mcp/<MCP_TOKEN>`. Guárdalo en `.secrets/` y no lo compartas.

### 7. Añadir el conector en claude.ai
En claude.ai, ve a **Settings → Connectors → Add custom connector** y llénalo así:
- **Nombre:** exactamente **Postulaciones**.
- **URL:** la del paso anterior.

### 8. Montar tu tablero
En Claude Code pide *«monta mi tablero»*. La skill `montar-tablero`:
1. publica el tablero como artifact privado y declara su base de datos, el conector y el chat;
2. te pregunta tus puestos objetivo, ubicación, modalidad y descartes;
3. te muestra el **perfil**, los **criterios de fit** y los **filtros de búsqueda** que propone, y solo los guarda cuando los apruebas;
4. si quieres, crea en Drive la carpeta «Búsqueda de empleo/CVs»;
5. guarda el slug del tablero en `cv/tablero.json` y te da el enlace.

### 9. Uso diario
1. En el tablero, **«Buscar hoy»** corre tus filtros. Las ofertas nuevas salen en «Por día» con su fit estimado.
2. **Elige** las que te interesan. Pasan a «Por aplicar».
3. **«Pedir CV»** en el detalle de la oferta, con una nota si quieres. También puedes pedirlo en el chat del tablero.
4. En Claude Code: **«atiende las solicitudes del tablero»**.
5. Responde las preguntas del agente. El CV se genera, se sube a Drive y aparece en la tarjeta.
6. Postula en LinkedIn o en la web de la empresa y mueve la tarjeta («Aplicación subida», «En proceso»…).
7. **«Revisar vigencia»** marca las ofertas que ya cerraron.

## Estructura

```
.claude/agents/jobresearch.md        agente principal
.claude/skills/                      resume-builder · scrapling · montar-tablero · solicitudes-tablero
scripts/                             linkedin_jobs.py · cv_pdf.py
templates/                           plantilla y estilo del CV · ejemplos de base, banco y reglas
tablero/postulaciones.html           el tablero (artifact)
postulaciones-api/                   conector MCP para Vercel
tests/                               pruebas sin red · tests/tablero: pruebas del tablero en navegador
diagramas/flujo-cv.html              diagrama del flujo
cv/ ofertas/ postulaciones/ .secrets/   ← privados (los crea instalar.sh; nunca se suben)
```

## Pruebas
```bash
.venv/bin/python tests/run_all.py          # parser de LinkedIn, filtros, cola, conector y reglas de bullets
.venv/bin/python tests/tablero/correr.py   # el tablero en un navegador, con datos ficticios
```
Las pruebas usan empresas y ofertas ficticias.

## Límites y avisos

- **LinkedIn.** Sus términos restringen el scraping. Este kit usa solo las páginas públicas, sin cuenta, y a bajo volumen:
  - 20–40 s entre peticiones y 50 al día;
  - pausas automáticas ante un 429 o un 999;
  - no quites esos límites.

  Úsalo para tu búsqueda personal y bajo tu responsabilidad.
- **Plantillas avanzadas de Scrapling (uso opcional).** La skill `scrapling` incluye, tal como la publicó su autor:
  - `templates/session_login.py` para sesiones con login;
  - `templates/stealth_cloudflare.py` para páginas protegidas por Cloudflare;
  - `references/cookie-vault.md` para guardar cookies.

  Ninguna parte del kit las usa: la búsqueda en LinkedIn va sin cuenta y el agente tiene prohibido saltarse bloqueos o verificaciones. Si decides usarlas, es bajo tu responsabilidad y respetando los términos de uso de cada web.

  **Advertencia:** usarlas con LinkedIn va contra sus términos y puede llevar a que restrinjan o bloqueen tu cuenta o tu IP.
- **IP de Vercel.** LinkedIn la bloquea antes que la de tu equipo, así que el conector hace pocas peticiones por corrida.
- **Apify.** El plan B corre el actor `valig/linkedin-jobs-scraper`. Tiene un tope de 150 corridas al mes y USD 0.05 por corrida (`APIFY_TOPE_MES` y `APIFY_MAX_USD` en `postulaciones-api/api/_conector.py`).
- **Valores por defecto para México.** Los cambias en el código:
  - ubicación «Mexico» en los filtros;
  - presupuesto diario que se reinicia a medianoche de Ciudad de México (`TZ` en `_conector.py`);
  - papel carta para ofertas de México y EE. UU.
- **Revisa siempre el CV antes de enviarlo.** El agente valida formato y reglas, pero la responsabilidad de lo que afirmas es tuya.

## Créditos y licencia

- [MIT](LICENSE).
- La skill `scrapling` conserva su propia licencia (MIT) y usa [Scrapling](https://github.com/D4Vinci/Scrapling).
- La fórmula XYZ es de Laszlo Bock (Google). Las fuentes de las reglas de redacción están en `.claude/skills/resume-builder/references/`.
