---
name: resume-builder
description: "Checklist para revisar el contenido de un CV o resume de Product Manager (fintech, México/LATAM), en español o inglés: bullets con fórmula XYZ, métricas, contexto de dominio, verbos de acción, keywords de la oferta, línea de herramientas y reglas ATS básicas. Úsalo cuando el usuario pida revisar, auditar o dar feedback sobre su CV, sus bullets o su experiencia, o comprobar si un CV adaptado cubre una oferta. Solo devuelve hallazgos y propuestas de reescritura: no genera .docx ni PDF (el PDF lo hace scripts/cv_pdf.py en el flujo del agente jobresearch). No lo uses para perfiles de LinkedIn ni portafolios."
---

# Checklist de CV — Product Manager (fintech)

## Alcance

- **Solo checklist.** Revisa y devuelve hallazgos con propuestas de reescritura. No crea, maqueta ni convierte archivos (.docx, .pdf).
- **Estructura, fechas, contacto y entrega no se evalúan con las reglas de EE. UU. de las referencias.** Los define el proyecto:
  - `templates/cv-template.md`: orden de secciones (Perfil → Experiencia → Formación → Habilidades → Idiomas), formato de fechas y línea de contacto (ciudad y teléfono incluidos).
  - `scripts/cv_pdf.py` + `templates/cv-ats.css`: PDF, tipografía, espaciado y validación ATS.
- **No inventes.** Toda propuesta se apoya en lo que ya dice el CV o en lo que el usuario confirme. Si falta un dato (p. ej., una métrica), formúlalo como pregunta; no lo rellenes.
- **Reglas de bullets:** la fuente única es `references/bullet-writing-guide.md` (fórmula XYZ de Bock y reglas del usuario). `scripts/cv_pdf.py` revisa parte de ellas al generar el PDF: errores que impiden el PDF y avisos que hay que corregir o justificar.

## Referencias

Lee las referencias antes de revisar, saltando las secciones de la columna "Ignorar":

| Archivo | Ignorar |
|---|---|
| `references/bullet-writing-guide.md` | — (usar completo) |
| `references/ats-and-keywords.md` | "Relevant Section Headings"; la frase "skills go at the top for engineers" |
| `references/common-mistakes.md` | "Formatting Mistakes", "Structural Mistakes", "Mistakes Specific to Tech / Engineering Resumes"; la línea sobre quitar el resumen (el Perfil se mantiene) |
| `references/format-and-structure.md` | "Page Layout Specifications", "Section Order", "Contact Information Format", "Date Formatting", "Location Format", "PDF Conversion & Delivery" |

## Cómo revisar

1. Identifica el idioma del CV (español o inglés) y, si la hay, la oferta objetivo.
2. Recorre el checklist de abajo, sección por sección del CV.
3. Entrega los hallazgos agrupados por sección del CV. Para cada uno: qué falla, por qué y la reescritura propuesta (o la pregunta, si falta un dato). Ordena por impacto: primero contenido y keywords, después forma.

## Checklist

### Bullets
- [ ] Los 1–3 bullets más fuertes de cada rol siguen la fórmula XYZ de Bock: resultado (X), medido con base de comparación cuando existe (Y), por la acción o decisión del PM (Z). Los demás llevan al menos verbo de acción + resultado o alcance; no se fuerza XYZ en todos
- [ ] Ningún nombre de herramienta dentro de un bullet: van solo en la línea `Tools:`/`Herramientas:` del rol y en Habilidades
- [ ] Si falta la cifra (Y) o el cómo (Z), se pregunta al usuario (un dato por pregunta); nunca se inventa
- [ ] Fintech: si el usuario tiene el dato, la métrica de crecimiento va con su guardrail de riesgo (fraude, mora, contracargos estables)
- [ ] Empieza con un verbo de PM de la lista del idioma del CV (`bullet-writing-guide.md`); pasado en roles anteriores; en el rol actual, presente o pasado sin mezclar
- [ ] Sin verbos débiles ni superfluos (EN: responsible for, helped, worked on, spearheaded, leveraged… / ES: responsable de, encargado de, apoyé en, participé en, orquesté, apalanqué…)
- [ ] Sin clichés ni relleno en título, Perfil y bullets (passionate, results-driven, proven track record, orientado a resultados, amplia experiencia…; lista completa en `bullet-writing-guide.md`)
- [ ] Sin señales de texto de IA: "not only… but also" / "no solo… sino también", raya "—" uniendo frases en Perfil o bullets, pronombres (I, we, our / yo, mi, nuestro)
- [ ] El mismo verbo no abre dos bullets del mismo puesto
- [ ] Orden dentro de cada rol según la prioridad para PM: dominio → decisión de producto → impacto medible → liderazgo y alineación → métodos y herramientas
- [ ] Queda claro qué hizo el PM (definió, priorizó, lideró, lanzó) frente a lo que construyó el equipo
- [ ] Métricas de producto o negocio donde existan (conversión, activación, retención, tasa de aprobación, cartera colocada, morosidad, NPS, ingresos, time-to-market); si no hay cifra, indicadores de escala (usuarios, productos, equipos, mercados)
- [ ] Bullets por puesto: 3–5 en los dos más recientes, 1–3 en los anteriores relevantes para la oferta, 0–1 en los antiguos o poco relevantes; nunca relleno para llegar al mínimo
- [ ] 1–2 líneas por bullet, sin sub-bullets, cifras en dígitos, sin pronombres, sin adjetivos vacíos (excelente, innovador, exitosamente)
- [ ] Máximo 2 cifras por bullet ("de A a B" cuenta como una); sin flechas, "~" ni "≈" (se escriben con palabras); divisa explícita (MXN, USD)
- [ ] Sin jerga interna ni nombres de proyectos que solo entiende alguien de la empresa
- [ ] Todos los bullets terminan con punto (decisión del usuario, 2026-12-07)

### Contexto de dominio
- [ ] Cada rol dice qué producto o negocio fintech era (crédito, pagos, tarjetas, ahorro, inversión…), para qué usuarios (B2C, B2B, PyMEs) y, si aplica, qué proceso o dato regulado implicaba (KYC, PLD, buró de crédito)

### Keywords y adaptación a la oferta
- [ ] Las keywords de la oferta que el CV puede respaldar aparecen en Perfil, bullets y Habilidades, con la misma redacción que usa la oferta (categorías de PM en `ats-and-keywords.md`)
- [ ] Ninguna keyword sin respaldo en la experiencia real
- [ ] En CV en español, los términos estándar del mercado se dejan en inglés (roadmap, discovery, OKRs, A/B testing, KYC)
- [ ] Lo más relevante para la oferta va primero en cada rol y en Habilidades
- [ ] Cada requisito obligatorio de la oferta queda cubierto en la mitad superior de la página 1 (título, Perfil y primer puesto)
- [ ] El Perfil presenta toda la trayectoria (título, años, dominios y keywords respaldadas), no se centra en un solo empleo y tiene como máximo ~70 palabras y 5 líneas
- [ ] Habilidades: solo las demostradas en el CV (en un bullet, una línea de herramientas o una certificación); las prácticas propias del proceso de producto (discovery, research, experimentación, MVPs, usability testing, priorización, roadmap) cuentan como respaldadas
- [ ] Si la empresa publica valores, los logros que los demuestran van primero; los valores no aparecen copiados como adjetivos

### Línea de herramientas (opcional)
- [ ] Si un rol la lleva: una sola línea después de los bullets, con prefijo "Herramientas:" (ES) o "Tools:" (EN), solo con herramientas usadas por el PM en ese rol y relevantes para la oferta
- [ ] No lista el stack de ingeniería del equipo
- [ ] Las herramientas clave también están en Habilidades; si la línea no aporta keywords de la oferta, se quita

### Idioma
- [ ] **Solo CV en español:** tildes correctas en verbos y palabras (Lideré, Lancé, Diseñé, Prioricé, Gestioné; análisis, métricas, decisión)
- [ ] **Solo CV en español:** español profesional, sin coloquialismos ni anglicismos innecesarios
- [ ] **Solo CV en español:** sin gerundio de posterioridad (", logrando…"): "al + infinitivo" o "y + verbo conjugado"; sin calcos de la fórmula ("He logrado… medido por…") ni voz pasiva
- [ ] **Solo CV en inglés:** ortografía de EE. UU. consistente (prioritized, analyzed)
- [ ] Si hay versión en ambos idiomas: no es traducción literal; cada una suena natural en su idioma

### Formato ATS (solo comprobar)
- [ ] Una columna; sin tablas, imágenes, iconos ni emojis
- [ ] Títulos de sección como los de `templates/cv-template.md`
- [ ] Fechas con formato consistente y raya (–); orden cronológico inverso
- [ ] Máximo 2 páginas; los roles antiguos, más cortos
- [ ] Sin foto, edad, estado civil ni dirección completa
- [ ] Sin habilidades obvias (Microsoft Office) ni autoevaluaciones (estrellas, barras, "excelente comunicador")
