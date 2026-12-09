#!/usr/bin/env python3
"""Genera un CV en PDF optimizado para ATS a partir de Markdown y lo valida.

  .venv/bin/python scripts/cv_pdf.py postulaciones/<carpeta>/cv.md \
      [-o salida.pdf] [--paper letter|a4] [--keywords keywords.txt] [--subject "Rol — Empresa"]

Estructura esperada del Markdown (ver templates/cv-template.md):
  # Nombre Apellido
  Título profesional
  Ciudad, País · teléfono · correo · linkedin.com/in/usuario
  ## Sección            (Perfil, Experiencia, Formación, Habilidades, Idiomas...)
  ### Cargo — Empresa
  Ciudad · mar 2023 – Actual     (mes y año; en inglés: Mar 2023 – Present)
  - logro

El PDF sale en una columna, con texto real seleccionable, fuentes del sistema
embebidas, etiquetado (tagged PDF) y metadatos. Al final se extrae el texto como
lo haría un ATS y se comprueba orden, contacto, secciones, keywords y páginas.

También revisa los bullets y el Perfil con las reglas de
.claude/skills/resume-builder/references/bullet-writing-guide.md (fórmula XYZ):
  Errores (no hay PDF válido): herramienta nombrada en un bullet, Perfil de más de
  75 palabras, bullet que empieza con verbo débil, flechas o "~"/"≈" en lugar de
  palabras, clichés sin uso legítimo en título, Perfil o bullets ("passionate",
  "results-driven", "orientado a resultados"…) y, en CVs en español, gerundio de
  posterioridad (", logrando…").
  Avisos: bullet sin cifra (Y), sin "cómo" (Z), de más de 2 líneas o con 3+ cifras,
  "$" sin MXN/USD, verbos débiles o superfluos dentro del texto, bullet sin punto
  final, más bullets de los permitidos por puesto, Perfil de más de 5 líneas, relleno
  o adjetivos vagos ("innovative", "various", "etc."), señales de texto de IA ("not
  only… but also", raya "—", pronombres) y el mismo verbo abriendo dos bullets de
  un puesto.
Código de salida 1 si hay errores.
"""

import argparse
import html
import re
from collections import Counter
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS_PATH = ROOT / "templates" / "cv-ats.css"

STANDARD_HEADINGS = {
    "perfil", "resumen", "resumen profesional", "perfil profesional", "experiencia",
    "experiencia profesional", "experiencia laboral", "formación", "formación académica",
    "educación", "habilidades", "competencias", "aptitudes", "idiomas", "certificaciones",
    "cursos", "proyectos", "logros", "voluntariado", "publicaciones",
    "summary", "profile", "professional summary", "experience", "work experience",
    "professional experience", "education", "skills", "technical skills", "languages",
    "certifications", "projects", "achievements", "volunteering", "publications",
}
EMOJI_OR_ICON = re.compile("[\U0001F300-\U0001FAFF☀-➿-⭐⬆↔-⇿]")
PLACEHOLDER = re.compile(r"\[[^\]]*\?\]|\bTODO\b|\bXXX\b")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")


def ascii_slug(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-")


def norm(text):
    text = unicodedata.normalize("NFKC", text).lower()
    return re.sub(r"\s+", " ", text)


def normalize_md(md_text):
    """En un CV cada línea es un bloque: separa líneas consecutivas y listas con línea en blanco."""
    out, prev = [], ""
    for line in md_text.splitlines():
        is_item = bool(re.match(r"\s*[-*+]\s", line))
        prev_item = bool(re.match(r"\s*[-*+]\s", prev))
        if line.strip() and prev.strip() and not (is_item and prev_item):
            out.append("")
        out.append(line)
        prev = line
    return "\n".join(out)


def build_html(md_text, title):
    import markdown
    body = markdown.markdown(normalize_md(md_text), extensions=["sane_lists"], output_format="html5")
    # Ciudad/fechas debajo de cada puesto: clase para estilo, sigue siendo texto plano.
    body = re.sub(r"(</h3>\s*<p>)", r'</h3>\n<p class="meta">', body)
    css = CSS_PATH.read_text(encoding="utf-8")
    return ("<!doctype html><html lang=\"{lang}\"><head><meta charset=\"utf-8\">"
            "<title>{title}</title><style>{css}</style></head><body>{body}</body></html>"
            ).format(lang="es", title=html.escape(title), css=css, body=body)


def render_pdf(page_html, out_path, paper):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=True)
        except Exception:
            browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_content(page_html, wait_until="load")
        page.pdf(path=str(out_path), format=paper, print_background=False,
                 prefer_css_page_size=False, tagged=True, outline=True,
                 margin={"top": "1.5cm", "bottom": "1.5cm", "left": "1.7cm", "right": "1.7cm"})
        browser.close()


def set_metadata(pdf_path, meta):
    from pypdf import PdfReader, PdfWriter
    writer = PdfWriter(clone_from=PdfReader(str(pdf_path)))
    writer.add_metadata({k: v for k, v in meta.items() if v})
    with open(pdf_path, "wb") as fh:
        writer.write(fh)


def fonts_embedded(reader):
    missing = set()
    for page in reader.pages:
        fonts = (page.get("/Resources") or {}).get("/Font") or {}
        for ref in fonts.values():
            font = ref.get_object()
            if font.get("/Subtype") == "/Type3":   # glifos dibujados (p. ej. emojis): no llevan archivo
                continue
            desc = font.get("/FontDescriptor")
            if desc is None and font.get("/DescendantFonts"):
                desc = font["/DescendantFonts"][0].get_object().get("/FontDescriptor")
            if desc is None:
                continue
            desc = desc.get_object()
            if not any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3")):
                missing.add(str(font.get("/BaseFont")))
    return sorted(missing)


# ---------------------------------------------------------------------------
# Reglas de bullets: fórmula XYZ de Bock y reglas de estilo del usuario.
# La fuente de las reglas es .claude/skills/resume-builder/references/bullet-writing-guide.md.
# ---------------------------------------------------------------------------
BASE_CV = ROOT / "cv" / "base.md"
SUMMARY_HEADINGS = {"perfil", "resumen", "resumen profesional", "perfil profesional",
                    "summary", "profile", "professional summary"}
EXPERIENCE_HEADINGS = {"experiencia", "experiencia profesional", "experiencia laboral",
                       "experience", "work experience", "professional experience"}
SPANISH_HEADINGS = {"perfil", "resumen", "resumen profesional", "perfil profesional", "experiencia",
                    "experiencia profesional", "experiencia laboral", "formación", "formación académica",
                    "educación", "habilidades", "competencias", "aptitudes", "idiomas", "certificaciones"}
SUMMARY_MAX_WORDS = 75          # regla del usuario: ~70 palabras, 5 líneas como máximo
SUMMARY_MAX_LINES = 5
BULLET_MAX_LINES = 2
BULLET_MAX_METRICS = 2          # "de A a B" cuenta como una sola métrica
CHARS_PER_LINE = 95             # estimación si no se encuentra el bullet en el texto del PDF
MAX_BULLETS_RECENT, MAX_BULLETS_OLDER = 5, 3

# Herramientas frecuentes aunque no estén en el CV; se suman las líneas Tools:/Herramientas:
# del CV y de cv/base.md. Se buscan respetando mayúsculas ("Segment" sí, "segment" no).
COMMON_TOOLS = [
    "Amplitude", "Mixpanel", "Looker", "Tableau", "Power BI", "Metabase", "Google Analytics", "GA4",
    "Segment", "Firebase", "Hotjar", "FullStory", "Figma", "Sketch", "Miro", "Jira", "Confluence",
    "Notion", "Asana", "Trello", "Azure DevOps", "Databricks", "BigQuery", "Snowflake", "Excel",
    "Salesforce", "HubSpot", "Zendesk", "Optimizely", "LaunchDarkly", "Braze", "Postman", "ChatGPT",
]
WEAK_VERBS = (r"responsible for|helped|worked on|assisted|participated in|was involved in|handled|"
              r"utilized|responsable de|encargad[oa] de|apoyé (?:en|a)|ayudé (?:a|en)|trabajé en|"
              r"participé en|me involucré en|utilicé")
WEAK_START = re.compile(r"^(?:{})\b".format(WEAK_VERBS), re.I)
WEAK_ANY = re.compile(r"\b(?:{})\b".format(WEAK_VERBS), re.I)
SUPERFLUOUS = re.compile(
    r"\b(?:spearheaded|leveraged|orchestrated|revolutionized|pioneered|conceptualized|crafted|"
    r"elevated|fostered|honed|perfected|transformed|utilized|apalanqué|orquesté|potencié|"
    r"revolucioné|encabecé|eficienticé|fomenté|transformé)\b", re.I)
BAD_SYMBOLS = re.compile(r"[→←↑↓⇒⇑⇓↗↘➔~≈]")
GERUNDIO_POST = re.compile(r",\s+(\w+(?:ando|iendo|yendo))\b", re.I)
NO_GERUNDIO = {"cuando", "mando", "comando", "bando", "blando", "fernando", "orlando", "rolando"}
# Z: un conector de método, una cláusula de participio tras la acción ("Redesigned X, cutting Y")
# o el detalle después de dos puntos ("Rebuilt analytics: a tracking plan per funnel…").
HOW_EN = re.compile(r"\b(?:by|through|via|with|using|after)\b|,\s+\w+ing\b|:\s+\w", re.I)
HOW_ES = re.compile(r"\b(?:al|mediante|con|tras|gracias a|a través de|para)\b|:\s+\w", re.I)
# Una cifra de verdad: no "B2B", "3-D Secure" ni "P2P".
NUMBER = re.compile(r"(?<![\w-])\$?\d[\d,.]*(?:\s*%|[KMB]\b|x\b|\+)?(?!-[A-Za-z])")
RANGE = re.compile(r"\b(?:from|de)\s+(?:~|about\s+|nearly\s+|approximately\s+|unos?\s+|casi\s+)?"
                   r"\$?\d[\d,.]*(?:\s*%)?\S*\s+(?:to|a)\s+(?:~|about\s+|nearly\s+|unos?\s+|casi\s+)?\$?\d[\d,.]*",
                   re.I)

# Clichés, relleno y señales de texto de IA. Listas adaptadas de NoahMustafa/claude-ats-cv-skill
# (blacklist.md, v1.0.0, licencia MIT), con equivalentes en español. Se revisan en el título,
# el Perfil y los bullets.
def _words(*terms):
    return re.compile(r"\b(?:{})\b".format("|".join(terms)), re.I)

# Sin uso legítimo en un CV: bloquean el PDF.
CLICHE_BLOCK = _words(
    r"passionate", r"hard[- ]?working", r"team player", r"results?[- ](?:driven|oriented)",
    r"detail[- ]oriented", r"self[- ]starter", r"go[- ]getter", r"proven track record",
    r"synerg(?:y|ies)", r"thought leader", r"rock ?star", r"ninja", r"guru", r"game[- ]changer",
    r"best[- ]of[- ]breed", r"fast[- ]paced world", r"I am excited to",
    r"apasionad[oa]s?", r"orientad[oa]s? a(?:l)? (?:los )?(?:resultados|logros?)",
    r"orientad[oa]s? al detalle", r"detallista", r"amplia experiencia",
    r"(?:trayectoria|historial) comprobad[oa]", r"sinergias?", r"jugador(?:a)? de equipo")
# Válidas a veces ("dynamic pricing", "onboarding wizard", "scalable platform"): solo avisan.
CLICHE_WARN = re.compile(_words(
    r"innovative", r"dynamic", r"proactive", r"robust", r"scalable", r"seamless(?:ly)?", r"holistic",
    r"cutting[- ]edge", r"exceptional", r"outstanding", r"remarkable", r"various", r"in order to",
    r"motivated", r"wizard",
    r"innovador(?:a|es|as)?", r"dinámic[oa]s?", r"proactiv[oa]s?", r"robust[oa]s?", r"escalables?",
    r"holístic[oa]s?", r"de vanguardia", r"excepcional(?:es)?", r"sobresalientes?",
    r"extraordinari[oa]s?", r"divers[oa]s", r"vari[oa]s", r"con el fin de", r"a fin de",
    r"motivad[oa]s?", r"trabajo en equipo").pattern + r"|\betc\.", re.I)
NOT_ONLY = re.compile(r"\bnot only\b.*\bbut also\b|\bno s[oó]lo\b.*\bsino (?:también|que)\b", re.I)
PRONOUNS_EN = re.compile(r"\bI\b|\b(?i:my|we|our)\b")
PRONOUNS_ES = re.compile(r"\b(?:yo|mis?|nosotr[oa]s|nuestr[oa]s?)\b", re.I)


def plain_md(text):
    """Quita el marcado Markdown en línea (negritas, cursivas, código, enlaces)."""
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"[*_`]", "", text).strip()


def parse_cv(md_text):
    """Devuelve (headings, summary, roles): roles = [(cargo — empresa, [bullets])] de Experiencia."""
    headings, summary, roles = [], [], []
    section, role = "", None
    for line in md_text.splitlines():
        if line.startswith("## "):
            section = norm(line[3:].strip())
            headings.append(section)
            role = None
        elif section in EXPERIENCE_HEADINGS and line.startswith("### "):
            role = (line[4:].strip(), [])
            roles.append(role)
        elif re.match(r"\s*[-*+]\s", line):
            if section in EXPERIENCE_HEADINGS and role is not None:
                role[1].append(plain_md(re.sub(r"^\s*[-*+]\s+", "", line)))
        elif section in SUMMARY_HEADINGS and line.strip():
            summary.append(plain_md(line))
    return headings, " ".join(summary), roles


def headline(md_text):
    """La línea del título profesional: la primera con texto después de '# Nombre'."""
    lines = md_text.splitlines()
    for k, line in enumerate(lines):
        if line.startswith("# "):
            return next((plain_md(l) for l in lines[k + 1:] if l.strip()), "")
    return ""


def style_issues(text, where, spanish=False, check_dash=True):
    """Clichés y señales de texto de IA en un texto. Devuelve (errors, warnings)."""
    errors, warnings = [], []
    for m in sorted({m.group(0) for m in CLICHE_BLOCK.finditer(text)}):
        errors.append("Cliché «{}» en {}: bórralo y deja que un logro lo demuestre.".format(m, where))
    for m in sorted({m.group(0) for m in CLICHE_WARN.finditer(text)}):
        warnings.append("Relleno o adjetivo vago «{}» en {}: concreta o bórralo.".format(m, where))
    if NOT_ONLY.search(text):
        warnings.append("«not only… but also» / «no solo… sino también» en {}: suena a texto de IA.".format(where))
    if check_dash and "—" in text:
        warnings.append("Raya «—» en {}: suena a texto de IA; usa punto, coma o dos puntos.".format(where))
    pron = (PRONOUNS_ES if spanish else PRONOUNS_EN).findall(text)
    if pron:
        warnings.append("Pronombre ({}) en {}: el CV va sin sujeto explícito.".format(
            ", ".join(sorted(set(pron))), where))
    return errors, warnings


def tool_names(md_text):
    """Herramientas conocidas: líneas Tools:/Herramientas: del CV y de cv/base.md, más COMMON_TOOLS."""
    sources = [md_text]
    if BASE_CV.exists():
        sources.append(BASE_CV.read_text(encoding="utf-8"))
    tools = set(COMMON_TOOLS)
    for src in sources:
        for line in src.splitlines():
            m = re.match(r"\s*(?:Tools|Herramientas)\s*:\s*(.+)", plain_md(line), re.I)
            if not m:
                continue
            for part in re.split(r",|\s&\s|\sand\s|\sy\s|/", m.group(1)):
                part = part.strip().rstrip(".")
                if part and not re.search(r"\btools?\b|\bherramientas?\b", part, re.I):
                    tools.add(part)
    return sorted(tools, key=len, reverse=True)


def rendered_lines(snippet, text):
    """Líneas que ocupa `snippet` en el texto extraído del PDF, o None si no aparece."""
    target = re.sub(r"\s+", "", unicodedata.normalize("NFKC", snippet).lower())
    if not target or not text:
        return None
    chars, line_of, line = [], [], 0
    for ch in unicodedata.normalize("NFKC", text).lower():
        if ch == "\n":
            line += 1
        elif not ch.isspace():
            chars.append(ch)
            line_of.append(line)
    i = "".join(chars).find(target)
    if i < 0:
        return None
    return line_of[i + len(target) - 1] - line_of[i] + 1


def count_metrics(bullet):
    ranges = RANGE.findall(bullet)
    rest = RANGE.sub(" ", bullet)
    return len(ranges) + len(NUMBER.findall(rest))


def check_bullets(md_text, pdf_text=""):
    """Revisa bullets y Perfil con las reglas XYZ y de estilo. Devuelve (errors, warnings, info)."""
    errors, warnings, info = [], [], []
    headings, summary, roles = parse_cv(md_text)
    spanish = any(h in SPANISH_HEADINGS for h in headings)
    tools = tool_names(md_text)
    tool_rx = [(t, re.compile(r"(?<![\w-]){}(?![\w-])".format(re.escape(t)))) for t in tools]
    how_rx = HOW_ES if spanish else HOW_EN

    # En el título la raya separa el subtítulo del perfil («Senior PM — Fintech»): ahí no se revisa.
    for text, label, dash in ((headline(md_text), "el título", False), (summary, "el Perfil", True)):
        if text:
            e, w = style_issues(text, label, spanish, check_dash=dash)
            errors += e
            warnings += w

    if summary:
        words = len(summary.split())
        if words > SUMMARY_MAX_WORDS:
            errors.append("El Perfil tiene {} palabras (máximo {}).".format(words, SUMMARY_MAX_WORDS))
        lines = rendered_lines(summary, pdf_text)
        if lines and lines > SUMMARY_MAX_LINES:
            warnings.append("El Perfil ocupa {} líneas (máximo {}).".format(lines, SUMMARY_MAX_LINES))

    total = with_y = with_z = full = 0
    for idx, (role, bullets) in enumerate(roles):
        company = role.split(" — ")[-1].strip() if " — " in role else role
        limit = MAX_BULLETS_RECENT if idx < 2 else MAX_BULLETS_OLDER
        if len(bullets) > limit:
            warnings.append("{}: {} bullets (máximo {} en este puesto).".format(company, len(bullets), limit))
        first_verbs = Counter(re.sub(r"\W", "", b.split()[0]).lower() for b in bullets if b.split())
        for verb, n in sorted(first_verbs.items()):
            if n > 1 and verb:
                warnings.append("El verbo «{}» abre {} bullets de {}: varía el verbo.".format(verb, n, company))
        for b in bullets:
            total += 1
            where = "«{}…» ({})".format(b[:60].rstrip(), company)
            e, w = style_issues(b, where, spanish)
            errors += e
            warnings += w
            found = [t for t, rx in tool_rx if rx.search(b)]
            if found:
                errors.append("Herramienta dentro de un bullet: {} en {}. Va en la línea Tools:/"
                              "Herramientas: del puesto o en Habilidades.".format(", ".join(found), where))
            if WEAK_START.search(b):
                errors.append("Empieza con verbo débil: {}.".format(where))
            elif WEAK_ANY.search(b):
                warnings.append("Verbo débil dentro del bullet: {}.".format(where))
            if SUPERFLUOUS.search(b):
                warnings.append("Verbo superfluo ({}): {}.".format(SUPERFLUOUS.search(b).group(0), where))
            sym = BAD_SYMBOLS.findall(b)
            if sym:
                errors.append("Símbolo {} en {}: escríbelo con palabras (from… to…, about).".format(
                    " ".join(sorted(set(sym))), where))
            if spanish:
                g = next((m for m in GERUNDIO_POST.finditer(b) if m.group(1).lower() not in NO_GERUNDIO), None)
                if g:
                    errors.append("Gerundio de posterioridad («, {}») en {}: usa «al + infinitivo» "
                                  "o «y + verbo conjugado».".format(g.group(1), where))
            has_y = count_metrics(b) > 0
            has_z = bool(how_rx.search(b))
            with_y += has_y
            with_z += has_z
            full += has_y and has_z
            if not has_y:
                warnings.append("Sin cifra (Y): {}. Vale si es un resultado cualitativo o una línea "
                                "de alcance.".format(where))
            if not has_z:
                warnings.append("Posible falta del «cómo» (Z): {}.".format(where))
            metrics = count_metrics(b)
            if metrics > BULLET_MAX_METRICS:
                warnings.append("{} cifras en un bullet (máximo {}): {}.".format(metrics, BULLET_MAX_METRICS, where))
            if "$" in b and not re.search(r"\b(?:MXN|USD)\b|US\$|MX\$", b):
                warnings.append("«$» sin MXN o USD: {}.".format(where))
            lines = rendered_lines(b, pdf_text)
            if lines is None:
                lines = -(-len(b) // CHARS_PER_LINE)
            if lines > BULLET_MAX_LINES:
                warnings.append("Bullet de {} líneas (máximo {}): {}.".format(lines, BULLET_MAX_LINES, where))
            if not b.endswith("."):
                warnings.append("Bullet sin punto final: {}.".format(where))
    if total:
        info.append("Bullets: {} · con cifra (Y): {} · con cómo (Z): {} · XYZ completos: {}".format(
            total, with_y, with_z, full))
    return errors, warnings, info


def validate(pdf_path, md_text, keywords, max_pages):
    from pypdf import PdfReader
    errors, warnings, info = [], [], []
    reader = PdfReader(str(pdf_path))
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    ntext = norm(text)

    pages = len(reader.pages)
    (errors if pages > max_pages else info).append("Páginas: {}".format(pages))
    if len(ntext) < 400:
        errors.append("El PDF casi no tiene texto extraíble ({} caracteres).".format(len(ntext)))

    name = next((l[2:].strip() for l in md_text.splitlines() if l.startswith("# ")), "")
    if not name:
        errors.append("Falta el nombre como encabezado '# Nombre Apellido'.")
    elif norm(name) not in ntext[:300]:
        errors.append("El nombre no aparece al inicio del texto extraído.")

    for label, rx in (("correo", EMAIL), ("teléfono", PHONE)):
        in_md = rx.search(md_text)
        if not in_md:
            warnings.append("No hay {} en el CV.".format(label))
        elif not rx.search(text):
            errors.append("El {} no se extrae del PDF.".format(label))

    headings = [l[3:].strip() for l in md_text.splitlines() if l.startswith("## ")]
    pos = -1
    for h in headings:
        i = ntext.find(norm(h), pos + 1)
        if i < 0:
            errors.append("La sección '{}' no aparece en el texto extraído.".format(h))
        elif i < pos:
            errors.append("La sección '{}' sale fuera de orden.".format(h))
        else:
            pos = i
        if norm(h) not in STANDARD_HEADINGS:
            warnings.append("Encabezado no estándar para ATS: '{}'.".format(h))
    if not any(norm(h) in {"experiencia", "experiencia profesional", "experiencia laboral",
                           "experience", "work experience", "professional experience"} for h in headings):
        errors.append("Falta una sección de Experiencia con nombre estándar.")

    if PLACEHOLDER.search(md_text):
        errors.append("Quedan marcadores pendientes: {}".format(
            ", ".join(sorted(set(PLACEHOLDER.findall(md_text))))))
    if EMOJI_OR_ICON.search(md_text):
        warnings.append("Hay emojis o iconos; muchos ATS los leen como basura.")
    if re.search(r"^\s*\|.*\|\s*$", md_text, re.M):
        errors.append("Hay tablas Markdown; usa listas.")
    if re.search(r"!\[", md_text):
        errors.append("Hay imágenes; el CV ATS no lleva foto ni gráficos.")

    root = reader.trailer["/Root"]
    (info if "/StructTreeRoot" in root else warnings).append(
        "PDF etiquetado (tagged): {}".format("sí" if "/StructTreeRoot" in root else "no"))
    missing = fonts_embedded(reader)
    if missing:
        warnings.append("Fuentes sin embeber: {}".format(", ".join(missing)))
    meta = reader.metadata or {}
    info.append("Metadatos: título='{}', autor='{}'".format(meta.get("/Title", ""), meta.get("/Author", "")))

    if keywords:
        hit = [k for k in keywords if norm(k) in ntext]
        miss = [k for k in keywords if k not in hit]
        info.append("Keywords de la oferta: {}/{} ({:.0f} %)".format(len(hit), len(keywords),
                                                                     100.0 * len(hit) / len(keywords)))
        if miss:
            info.append("  Sin cubrir: " + ", ".join(miss))

    b_errors, b_warnings, b_info = check_bullets(md_text, text)
    errors += b_errors
    warnings += b_warnings
    info += b_info
    return errors, warnings, info, text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("markdown")
    ap.add_argument("-o", "--output")
    ap.add_argument("--paper", choices=["letter", "a4"], default="letter")
    ap.add_argument("--keywords", help="archivo con una keyword por línea")
    ap.add_argument("--subject", default="", help="p. ej. 'Senior PM — Empresa'")
    ap.add_argument("--max-pages", type=int, default=2)
    args = ap.parse_args()

    md_path = Path(args.markdown)
    md_text = md_path.read_text(encoding="utf-8")
    name = next((l[2:].strip() for l in md_text.splitlines() if l.startswith("# ")), "CV")
    out = Path(args.output) if args.output else md_path.with_name("{}-CV.pdf".format(ascii_slug(name)))
    keywords = []
    if args.keywords:
        keywords = [k.strip() for k in Path(args.keywords).read_text(encoding="utf-8").splitlines()
                    if k.strip() and not k.startswith("#")]

    render_pdf(build_html(md_text, "{} — CV".format(name)), out, "Letter" if args.paper == "letter" else "A4")
    set_metadata(out, {"/Title": "{} — CV".format(name), "/Author": name, "/Subject": args.subject,
                       "/Keywords": ", ".join(keywords[:30]), "/Creator": "cv_pdf.py"})

    errors, warnings, info, text = validate(out, md_text, keywords, args.max_pages)
    out.with_suffix(".ats.txt").write_text(text, encoding="utf-8")

    print("PDF: {}".format(out))
    print("Texto tal como lo leería un ATS: {}".format(out.with_suffix(".ats.txt")))
    for line in info:
        print("  · " + line)
    for line in warnings:
        print("  ⚠ " + line)
    for line in errors:
        print("  ✗ " + line)
    print("Validación ATS: {}".format("FALLA" if errors else "OK"))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
