# Bullet Writing Guide — XYZ/STAR Formula & Action Verbs

## Source: Laszlo Bock (Google, 2014), Harvard Career Services, r/EngineeringResumes, Columbia STAR Method

This file is the single source of the bullet rules used to build CVs in this project: the `jobresearch` agent reads it, the `resume-builder` checklist points to it and `scripts/cv_pdf.py` enforces part of it (see the last section of "The XYZ Formula"). Research behind it: `reports/Fórmula XYZ de Google para CV.md` (2026-12-07).

---

## The XYZ Formula (Laszlo Bock, Google)

**"Accomplished [X] as measured by [Y] by doing [Z]"**

Laszlo Bock, then SVP of People Operations at Google, published it on LinkedIn on 29 Sep 2014 ("My Personal Formula for a Winning Resume"). His own explanation: *"start with an active verb, numerically measure what you accomplished, provide a baseline for comparison, and detail what you did to achieve your goal."* It is personal advice that Google's recruiters later adopted, not a screening rule: no ATS scores the XYZ shape. It helps the human reader and the AI screeners that quote the resume line proving each requirement.

- **X = the outcome.** Start with an action verb and state a result, not a duty. If the sentence could appear word for word in a job description, it is a duty.
- **Y = the measure, with a baseline when one exists.** "from 52% to 68%", "in 6 months", "vs. an average of…". A bare percentage invites "is that a lot?". Scale (users, volume, markets, team) is an acceptable Y only when no result metric exists. Domain, system type or technology is **not** a measure.
- **Z = what the PM did or decided.** The action, decision or method and, where it matters, the partner teams ("with Risk and Compliance"). **Never tool names**: tools go only in the role's `Tools:`/`Herramientas:` line and in Skills.

### How to apply it in this project

1. **Full XYZ in the 1–3 strongest bullets of each role. Don't force it everywhere.** A scope line, a qualitative result ("approved by the regulator") or a CAR-style bullet, when the obstacle is the story, is fine. Every bullet still starts with an action verb and shows an outcome or a scope.
2. **Never invent the Y or the Z.** If neither `cv/base.md` nor `cv/banco-de-hechos.md` has it, it becomes a question to the user during the offer analysis (one datum per question), before the CV is written. If there is no answer, the bullet stays without it or with `[MÉTRICA?]`.
3. **Fintech guardrail.** When the user's facts include it, pair the growth metric with the risk metric that held steady ("…while holding fraud losses flat"). Never assume a guardrail.
4. **Every Y must survive an interview:** how it was measured, over what period, with which team. It goes in the defense list of `analisis.md`.
5. **Vary the construction.** Result first ("Cut X 30% by…") and action first ("Redesigned X, cutting Y 30%") both work. Don't chain "by… by…". A CV where every bullet reads "Achieved X as measured by Y by doing Z" sounds templated or AI-written.
6. **One or two metrics per bullet.** "From A to B" counts as one. With more, split the bullet or keep the strongest.
7. **1–2 lines when rendered.** If longer, split it or move context to the role's context line.
8. **Symbols in words.** Write "from 8% to 11%" and "about 10K", never →, ~ or ≈. Digits, %, parentheses and hyphens are fine.
9. **Currency always explicit:** "MXN 120M", "USD 50K". In Mexico "$" alone usually means pesos, so it is ambiguous for an international reader. In Spanish, "billion" is "mil millones".
10. **Acronyms:** spell out regional ones once when the reader may not know them, e.g. "Know Your Customer (KYC)".
11. **Ownership:** claim the product decision and name partner teams in the Z. Use "Contributed to…" for company-level outcomes. Never turn "participated" into "led".

### Examples (illustrative; the numbers are placeholders, never copy them into a CV)

**BAD (duty):**
> Responsible for the onboarding flow

**GOOD:**
> Increased credit-application conversion from 8% to 10% in 6 months by cutting the form from 14 to 7 fields.

**BAD (tool as the "how"):**
> Reduced churn 12% using Amplitude, SQL and Figma.

**GOOD:**
> Reduced 90-day churn 12% by pinpointing 3 drop-off points in the first-payment journey and shipping a fix for each.

**BAD (bare percentage, no "how"):**
> Increased conversion by 25%.

**GOOD (with guardrail):**
> Cut loan-application drop-off from 48% to 34% by reducing the form from 22 to 9 fields, while holding fraud losses flat.

### XYZ in Spanish (CV en español)

- **Pretérito, primera persona implícita:** "Aumenté…", "Reduje…", "Lancé…".
- **El cómo con "al + infinitivo" o "mediante + sustantivo":** "Aumenté la finalización del onboarding de 52 % a 68 % en 6 meses al rediseñar la verificación de identidad con Cumplimiento."
- **Sin gerundio de posterioridad** (la RAE lo censura): "Lancé la app, logrando 1 M de descargas" ✗ → "Alcancé 1 M de descargas al lanzar la app" ✓, o "Lancé la app y alcancé 1 M de descargas" ✓.
- **Sin calcos:** nada de "He logrado… medido por…", ni voz pasiva o impersonal ("se implementó"), que borra la autoría.
- **Anglicismos del sector** (onboarding, KYC, churn, TPV): se valen como keywords, sin mezclar idiomas dentro de una misma frase.

### Clichés, filler and AI-sounding patterns (headline, Summary and bullets)

Adapted from the blacklist of [NoahMustafa/claude-ats-cv-skill](https://github.com/NoahMustafa/claude-ats-cv-skill) (v1.0.0, MIT license), with Spanish equivalents. The rest of that skill (LaTeX/Overleaf output, data-role verb bank, metrics in the Summary, banning "Owned") does not apply to this project.

- **Clichés with no legitimate use: never.** They claim a trait instead of showing it; a result proves it better.
  - EN: passionate, hardworking, team player, results-driven/oriented, detail-oriented, self-starter, go-getter, proven track record, synergy, thought leader, rockstar, ninja, guru, game-changer, best-of-breed, "fast-paced world", "I am excited to".
  - ES: apasionado/a, orientado/a a resultados o al logro, orientado/a al detalle, detallista, amplia experiencia, trayectoria/historial comprobado, sinergia, jugador/a de equipo.
- **Vague filler: avoid unless the context makes it concrete** ("dynamic pricing", "onboarding wizard" and "scalable platform" are legitimate).
  - EN: innovative, dynamic, proactive, robust, scalable, seamless, holistic, cutting-edge, exceptional, outstanding, remarkable, various, motivated, wizard, "in order to" (use "to"), "etc." (name the items or cut the list).
  - ES: innovador, dinámico, proactivo, robusto, escalable, holístico, de vanguardia, excepcional, sobresaliente, extraordinario, diversos, varios, motivado, trabajo en equipo, "con el fin de"/"a fin de" (usa "para"), "etc.".
- **AI-sounding patterns: avoid.** Recruiters increasingly read them as AI-generated text.
  - "not only… but also" / "no solo… sino también";
  - an em dash "—" joining clauses in the Summary or a bullet. Use a period, comma or colon. In the headline it is fine as the separator of the profile subtitle ("Product Manager — Payments & Lending");
  - pronouns: I, my, we, our / yo, mi, nosotros, nuestro. The CV uses an implied subject;
  - the same verb opening two bullets of the same role. Every bullet sounding alike is a sign of templated text.

### What `scripts/cv_pdf.py` checks automatically

- **Errors** (the PDF is not valid until fixed):
  - a tool name inside a bullet;
  - a Summary/Perfil of more than 75 words;
  - a bullet that starts with a weak verb;
  - arrows, "~" or "≈";
  - a cliché with no legitimate use in the headline, Summary or a bullet;
  - in Spanish CVs, a gerundio de posterioridad (", logrando…").
- **Warnings** (fix them, or justify them in the "Revisión XYZ" section of `analisis.md`):
  - no number (Y);
  - possibly no "how" (Z);
  - more than 2 lines;
  - 3 or more metrics;
  - "$" without MXN or USD;
  - a weak or superfluous verb inside the text;
  - no final period;
  - too many bullets for the role;
  - a Summary longer than 5 lines;
  - vague filler;
  - an AI-sounding pattern: "not only… but also", "—" in the Summary or a bullet, a pronoun;
  - the same verb opening two bullets of one role.
- **Not checkable by code:** whether X is a result or a duty, whether the work was the PM's or the team's, and whether the number holds up in an interview. The agent reviews those.

---

## The STAR Method (For Complex Accomplishments)

An XYZ bullet is the headline of a STAR story: the bullet prompts the interview question and STAR answers it.

When a bullet needs more context, use STAR condensed into 1-2 lines:

- **S**ituation: The context or challenge
- **T**ask: Your responsibility
- **A**ction: What you specifically did
- **R**esult: The measurable outcome

**Example:**
> Refactored legacy monolithic systems (Situation) into modular micro-flow architectures (Action), improving code maintainability and enabling independent deployment (Result) by applying SOLID principles and advanced design patterns (How)

---

## Action Verbs — Use These, Not Those

### STRONG Verbs for Product Management (English CVs)

**Strategy & Discovery:**
Assessed, Defined, Identified, Mapped, Planned, Prioritized, Researched, Scoped, Validated

**Delivery & Launch:**
Delivered, Integrated, Launched, Migrated, Piloted, Redesigned, Released, Rolled out, Shipped, Simplified, Standardized

**Experimentation & Analysis:**
Analyzed, Audited, Diagnosed, Forecasted, Measured, Modeled, Segmented, Tested (A/B)

**Leadership & Alignment:**
Aligned, Coordinated, Directed, Facilitated, Hired, Led, Managed, Mentored, Negotiated, Owned, Partnered with, Presented

**Impact / Achievement:**
Accelerated, Achieved, Cut, Decreased, Eliminated, Exceeded, Expanded, Grew, Improved, Increased, Lowered, Reduced

**Note for PMs:** "Built" and "Developed" describe engineering work. Use them only when the team is explicit ("Built a lending flow with a squad of 6 engineers"); otherwise prefer verbs that show PM ownership (Defined, Prioritized, Led, Launched).

### SUPERFLUOUS / AWKWARD Verbs (Avoid per r/EngineeringResumes)

The wiki explicitly flags these as unnecessarily complex or vague. While some appear in other sources as "good" verbs (e.g., Harvard lists "spearheaded"), the r/EngineeringResumes community recommends simpler, clearer alternatives:

amplified, conceptualized, crafted, elevated, employed, engaged, engineered, enhanced, ensured, fostered, headed, honed, innovated, mastered, orchestrated, perfected, pioneered, revolutionized, spearheaded, transformed

**Frequently misused:** leverage, enhance, utilize (see r/EngineeringResumes wiki for detailed explanations)

### WEAK Verbs (NEVER Use These)
| Weak Verb | Why It's Bad | Replace With |
|-----------|-------------|-------------|
| Responsible for | Passive, says nothing about achievement | [Specific verb]: Led, Owned, Managed |
| Helped | Diminishes your contribution | Partnered with, Contributed to, Enabled |
| Worked on | Vague, no action | Defined, Launched, Delivered |
| Assisted | Sounds junior regardless of seniority | Supported, Enabled, Facilitated |
| Handled | Generic | Managed, Prioritized, Resolved |
| Utilized | Pretentious version of "used" | Used, Applied |
| Participated in | No ownership | Contributed to, Co-led |
| Was involved in | Maximum vagueness | [Describe what you actually did] |

### Verbos de acción para Product Management (CV en español)

Siempre con tilde. Primera persona del pasado, sin pronombre ("Lancé…", no "Yo lancé…"), igual en todo el CV.

**Estrategia y discovery:** Definí, Delimité, Evalué, Identifiqué, Investigué, Mapeé, Planifiqué, Prioricé, Validé

**Ejecución y lanzamiento:** Entregué, Estandaricé, Implementé, Integré, Lancé, Liberé, Migré, Piloteé, Rediseñé, Simplifiqué

**Experimentación y análisis:** Analicé, Audité, Diagnostiqué, Medí, Modelé, Probé (A/B), Proyecté, Segmenté

**Liderazgo y alineación:** Alineé, Contraté, Coordiné, Dirigí, Facilité, Formé, Gestioné, Lideré, Negocié, Presenté

**Impacto:** Aceleré, Aumenté, Disminuí, Eliminé, Expandí, Incrementé, Logré, Mejoré, Reduje, Superé

**Nota para PMs:** "Construí" y "Desarrollé" describen trabajo de ingeniería. Úsalos solo si el equipo queda explícito ("Construí el flujo de originación con un squad de 6 ingenieros"); si no, usa verbos que muestren ownership de PM (Definí, Prioricé, Lideré, Lancé).

**Verbos débiles (evitar):**

| Débil | Por qué | Usar en su lugar |
|---|---|---|
| Responsable de / Encargado de | Describe el puesto, no el logro | Lideré, Gestioné, Definí |
| Ayudé a / Apoyé en | Diluye el aporte propio | Colaboré con [área] para…, Contribuí a, Facilité |
| Trabajé en | Vago | Lancé, Entregué, Definí |
| Participé en / Me involucré en | Sin ownership | Contribuí a, Codirigí, [describir lo que se hizo] |
| Utilicé | Rebuscado | Usé, Apliqué |

**Superfluos (evitar):** apalanqué, aseguré, encabecé, eficienticé, fomenté, orquesté, potencié, revolucioné, transformé

---

## Quantification Strategies

### When You Have Hard Metrics
Use them directly:
- "Optimized queries by 30%"
- "Led teams of 4-6 engineers"
- "Handling millions of daily requests"
- "Serving 50K+ active users"
- "Reduced integration errors by 30%"
- "Delivered 10+ production deployments"

### When You Don't Have Exact Numbers
Use scale indicators:
- **Volume:** "millions of daily requests", "thousands of users", "dozens of integrations"
- **Team size:** "teams of 4-6", "cross-functional teams"
- **Scope:** "across 3 microservices", "12+ business modules", "multiple financial products"
- **Frequency:** "daily deployments", "weekly releases"
- **Business context:** "B2B and B2C channels", "enterprise clients", "multiple industries"

Scale is a valid Y only when no result metric exists for that bullet.

### Context Is Not Quantification
These details give context. They belong in the role's context line, in the X or Z of a bullet, or in Skills, but they are **not** the Y:
- Types of systems (credit management, not just "web applications")
- Data sensitivity level (PII, financial data, legal documents)
- Industry domain (fintech, legaltech, logistics, security)
- Integration complexity (payment gateways, government registries such as RENAPO)

Tool and technology names never go inside a bullet: only in the role's `Tools:`/`Herramientas:` line and in Skills.

---

## Bullet Formatting Rules (per r/EngineeringResumes wiki)

- **End every bullet with a period**
- **1-2 lines long, aim for 1 sentence per bullet**
- **Use digits not spelled-out numbers:** 8, not "eight"; 30%, not "thirty percent"
- **No personal pronouns:** I, we, us, my, our, their
- **Don't spill onto next line with only 1-4 words** — extreme waste of space
- **Don't allow word wrapping with hyphens**
- **Avoid sub-bullets** — they clutter the resume
- **Avoid apostrophes, ampersands, and slashes** where possible
- **Avoid excessive adjectives/adverbs** (excellent, innovative, strategically, successfully, independently)
- **Order bullets from most relevant/impressive to least** within each role

## Bullet Length Guidelines

- **Ideal:** 1-2 lines (when printed/displayed)
- **Maximum:** 3 lines — if longer, split into two bullets
- **Minimum:** Don't make bullets so short they lose context

### Number of Bullets Per Role
| Role | Bullets |
|---|---|
| 2 most recent roles | 3-5 bullets |
| Earlier roles relevant to the job | 1-3 bullets |
| Old or unrelated roles | 0-1 bullet (title, company and dates are enough) |

Never pad to reach the minimum: if the base CV has fewer bullets for a role, keep fewer.

### Priority of Bullet Content (Product Management)
For each role, prioritize bullets in this order:
1. **Domain-specific accomplishments** — which fintech product (credit, payments, cards, savings, investments), for which users (B2C, B2B, SMBs), what regulated process or data (KYC, PLD/AML, credit bureau)
2. **Product decisions** — what was discovered, prioritized, launched or killed, and the trade-off behind it (discovery findings, pricing, roadmap bets, build vs. buy)
3. **Measurable impact** — product and business metrics: conversion, activation, retention, approval rate, loan book (cartera colocada), default rate (morosidad), NPS, revenue, time-to-market
4. **Leadership & alignment** — team size, squads or PMs led, stakeholders aligned (engineering, design, risk, compliance, operations, commercial)
5. **Methods & tools** — experimentation, analytics, frameworks; mention them inside other bullets, the Tools line or the Skills section, not as a standalone bullet

**PM ownership:** make clear what the PM owned (defined, prioritized, led, launched) versus what the team built.

---

## Domain Context — The Secret Weapon

**The single most impactful improvement you can make to any resume is adding domain context to every role.**

Generic bullet:
> Launched new onboarding features.

Domain-rich bullet (illustrative):
> Launched biometric KYC onboarding for a B2C lending app under CNBV regulation, with government-registry identity checks and a manual-review fallback.

The domain context transforms a generic PM into a specialized professional with relevant industry experience. This is what makes companies say "this person understands our business."

### Domain Descriptors to Always Include
- **Fintech:** credit management, card issuance, payment processing, transaction systems, financial data
- **Legaltech:** document management, electronic signatures, compliance, legal processes, regulatory validation
- **Security:** surveillance systems, access control, ID verification, traceability, security monitoring
- **Logistics:** cargo tracking, inventory management, supply chain, dispatch, fleet management
- **Healthcare:** patient data, clinical systems, regulatory compliance (HIPAA)
- **E-commerce:** product catalogs, shopping carts, payment integration, order fulfillment
- **Construction/Industrial:** equipment tracking, hauling operations, driver hour logging, SAP integration

---

## Things to NEVER Include in Bullets

1. **Personal pronouns** — no I, my, we, our, me
2. **"Responsible for"** — passive, says nothing
3. **Narrative/paragraph style** — use bullets, not prose
4. **Subjective self-assessment** — no "excellent communicator", "fast learner", "passionate"
5. **Obvious skills** — no "proficient in Microsoft Office", "experienced with email"
6. **Salary information** — never
7. **Reasons for leaving** — never
8. **Negative language** — never mention failures, conflicts, firings
9. **Abbreviations without context** — spell out on first use, then abbreviate
10. **Buzzwords without substance** — "synergy", "paradigm shift", "leverage" without concrete meaning
