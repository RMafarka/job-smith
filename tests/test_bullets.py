"""Pruebas de las reglas de bullets de scripts/cv_pdf.py (fórmula XYZ y estilo del usuario).

Sin red. La prueba de integración genera un PDF con Chrome (Playwright); si no está, se omite.
"""
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "cv_pdf.py"
tmp = Path(tempfile.mkdtemp(prefix="cv_bullets_test_"))

spec = importlib.util.spec_from_file_location("cv_pdf", SCRIPT)
cv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cv)
cv.BASE_CV = tmp / "no-existe.md"   # las pruebas no dependen del CV real del usuario

R = []


def ok(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    return bool(cond)


SUMMARY = ("Product Manager with 7+ years in payments and lending, building onboarding, "
           "identity and payments products from discovery to launch. Former product designer who pairs "
           "user research with data. Leads cross-functional squads with Risk and Compliance.")


def make_cv(bullets_by_role, summary=SUMMARY, spanish=False, tools="Amplitude, SQL, Jira & Confluence, AI tools"):
    h = (("Perfil", "Experiencia", "Formación", "Habilidades", "Idiomas") if spanish else
         ("Summary", "Experience", "Education", "Skills", "Languages"))
    lines = ["# Ana Pérez", "Senior Product Manager",
             "Mexico City · ana@example.com · +52 55 0000 0000 · linkedin.com/in/ana", "",
             "## " + h[0], summary, "", "## " + h[1]]
    for i, bullets in enumerate(bullets_by_role):
        lines += ["", "### Product Manager — Empresa {}".format(i + 1), "Mexico · Jan 202{} – Dec 202{}".format(i, i + 1)]
        lines += ["- " + b for b in bullets]
    lines += ["", "## " + h[2], "", "### Bachelor's degree — Universidad", "Mexico · 2010 – 2014", "",
              "## " + h[3], "Product: discovery, roadmap", ("Herramientas: " if spanish else "Tools: ") + tools,
              "", "## " + h[4], "Spanish: native · English: professional"]
    return "\n".join(lines)


def check(bullets_by_role, pdf_text="", **kw):
    return cv.check_bullets(make_cv(bullets_by_role, **kw), pdf_text)


def has(msgs, text):
    return any(text in m for m in msgs)


GOOD = "Lifted onboarding completion from 52% to 68% in 6 months by redesigning identity verification with Compliance."

# 1. Bullet XYZ limpio: ni errores ni avisos
e, w, i = check([[GOOD]])
R.append(ok(not e and not w, "bullet XYZ con base, plazo y método: sin errores ni avisos"))
R.append(ok(has(i, "Bullets: 1 · con cifra (Y): 1 · con cómo (Z): 1 · XYZ completos: 1"), "resumen de conteo XYZ en info"))

# 2. Herramientas dentro de un bullet: error (de la línea Tools: y de la lista común)
e, w, i = check([["Reduced churn 12% using Amplitude and SQL dashboards."]])
R.append(ok(has(e, "Herramienta dentro de un bullet: Amplitude, SQL"), "Amplitude y SQL de la línea Tools: dan error"))
e, w, i = check([["Cut design handoff time 30% by moving specs to Figma."]])
R.append(ok(has(e, "Figma"), "Figma (lista común) da error aunque no esté en Tools:"))
e, w, i = check([["Grew the SMB segment 20% by launching a self-serve credit line."]])
R.append(ok(not has(e, "Herramienta"), "«segment» en minúscula no es la herramienta Segment"))
e, w, i = check([["Introduced AI tools for the team, cutting discovery time 20%."]])
R.append(ok(not has(e, "Herramienta"), "«AI tools» de la línea Tools: es genérico y no cuenta como herramienta"))
e, w, i = check([["Aligned Jira workflows across 3 squads by defining a shared intake."]])
R.append(ok(has(e, "Jira"), "«Jira & Confluence» se separa: Jira dentro del bullet da error"))

# 3. Perfil: más de 75 palabras es error; más de 5 líneas, aviso
long_summary = " ".join(["word"] * 80)
e, w, i = check([[GOOD]], summary=long_summary)
R.append(ok(has(e, "El Perfil tiene 80 palabras"), "Perfil de 80 palabras da error"))
e, w, i = check([[GOOD]])
R.append(ok(not has(e, "Perfil"), "Perfil de 41 palabras pasa"))
pdf6 = "\n".join(SUMMARY[k:k + 40] for k in range(0, len(SUMMARY), 40))
e, w, i = check([[GOOD]], pdf_text=pdf6)
R.append(ok(has(w, "El Perfil ocupa 7 líneas"), "Perfil que ocupa 7 líneas en el PDF da aviso"))

# 4. Verbos débiles: al inicio es error; dentro del texto, aviso
e, w, i = check([["Responsible for the onboarding flow, cutting drop-off 10%."]])
R.append(ok(has(e, "Empieza con verbo débil"), "«Responsible for» al inicio da error"))
e, w, i = check([["Helped launch the card program, reaching 20K users."]])
R.append(ok(has(e, "Empieza con verbo débil"), "«Helped» al inicio da error"))
e, w, i = check([["Launched a referral program that helped cut CAC 15% by rewarding first payments."]])
R.append(ok(not has(e, "verbo débil") and has(w, "Verbo débil dentro del bullet"), "«helped» dentro del texto solo avisa"))
e, w, i = check([["Responsable de la app, con 20K usuarios."]], spanish=True)
R.append(ok(has(e, "Empieza con verbo débil"), "«Responsable de» al inicio da error en español"))
e, w, i = check([["Spearheaded the wallet launch, growing deposits 25% by adding cash-in at stores."]])
R.append(ok(has(w, "Verbo superfluo (Spearheaded)") and not e, "«Spearheaded» solo avisa"))

# 5. Flechas y aproximados: error
e, w, i = check([["Increased conversion 8%→11% by simplifying the form."]])
R.append(ok(has(e, "Símbolo →"), "flecha da error"))
e, w, i = check([["Grew monthly transactions from ~10K to nearly 200K by launching 3 MVPs."]])
R.append(ok(has(e, "Símbolo ~"), "«~» da error"))
e, w, i = check([["Grew monthly transactions from about 10K to nearly 200K by launching 3 MVPs."]])
R.append(ok(not e, "«about 10K» pasa"))

# 6. Gerundio de posterioridad: solo en CVs en español
e, w, i = check([["Lancé la app de pagos, logrando 1 M de descargas en 6 meses."]], spanish=True)
R.append(ok(has(e, "Gerundio de posterioridad («, logrando»)"), "«, logrando» da error en español"))
e, w, i = check([["Reduje 25% el abandono al rediseñar el KYC, cuando el regulador cambió la norma."]], spanish=True)
R.append(ok(not has(e, "Gerundio"), "«, cuando» no es gerundio"))
e, w, i = check([["Aumenté la conversión de 52% a 68% al rediseñar la verificación de identidad con Cumplimiento."]],
                spanish=True)
R.append(ok(not e and not w, "bullet en español con «de A a B» y «al + infinitivo»: limpio"))
e, w, i = check([["Optimized the 3-D Secure flow, cutting abandonment 20%."]])
R.append(ok(not has(e, "Gerundio"), "«, cutting» en inglés no se revisa como gerundio"))

# 7. Sin cifra (Y): solo aviso, nunca error
e, w, i = check([["Owned the onboarding process for credit, partnering with the Credit PM."]])
R.append(ok(not e and has(w, "Sin cifra (Y)"), "bullet sin cifra: aviso, no error"))
e, w, i = check([["Optimized the 3-D Secure flow for B2B merchants with the payments team."]])
R.append(ok(has(w, "Sin cifra (Y)"), "«3-D» y «B2B» no cuentan como cifra"))

# 8. Sin cómo (Z): aviso; dos puntos, participio y conectores cuentan como cómo
e, w, i = check([["Cut support calls 50%."]])
R.append(ok(not e and has(w, "Posible falta del «cómo» (Z)"), "bullet sin método: aviso"))
e, w, i = check([["Rebuilt product analytics, where 70%+ of events were broken: a tracking plan per funnel."]])
R.append(ok(not has(w, "cómo"), "el detalle tras «:» cuenta como cómo"))
e, w, i = check([["Redesigned the checkout, cutting abandonment 20%."]])
R.append(ok(not has(w, "cómo"), "«, cutting…» tras la acción cuenta como cómo"))

# 9. Métricas apiladas: «de A a B» cuenta como una
e, w, i = check([["Lifted conversion from 63% to 81% and cut time from 15 to 6 minutes by redesigning the flow."]])
R.append(ok(not has(w, "cifras en un bullet"), "dos pares «from A to B» son 2 métricas: sin aviso"))
e, w, i = check([["Grew deposits 10%, cards 15% and loans 20% by launching a bundle."]])
R.append(ok(has(w, "3 cifras en un bullet"), "tres métricas sueltas: aviso"))
e, w, i = check([["Aumenté la conversión de 52 % a 68 % y reduje el tiempo de 15 a 6 minutos al rediseñar el flujo."]],
                spanish=True)
R.append(ok(not has(w, "cifras en un bullet"), "«de 52 % a 68 %» (con espacio) cuenta como una métrica"))

# 10. Divisa
e, w, i = check([["Cut processing costs $120K a year by renegotiating acquirer fees."]])
R.append(ok(has(w, "«$» sin MXN o USD"), "«$» solo: aviso"))
e, w, i = check([["Cut processing costs MXN 120K a year by renegotiating acquirer fees."]])
R.append(ok(not has(w, "MXN o USD"), "MXN explícito: sin aviso"))

# 11. Largo del bullet: líneas reales del PDF o estimación
b3 = "Cut onboarding time from 15 to 6 minutes by redesigning the KYC flow with Compliance and Risk."
pdf3 = "Cut onboarding time from 15 to\n6 minutes by redesigning the KYC flow\nwith Compliance and Risk."
e, w, i = check([[b3]], pdf_text=pdf3)
R.append(ok(has(w, "Bullet de 3 líneas"), "bullet que ocupa 3 líneas en el PDF: aviso"))
pdf2 = "Cut onboarding time from 15 to 6 minutes by redesigning\nthe KYC flow with Compliance and Risk."
e, w, i = check([[b3]], pdf_text=pdf2)
R.append(ok(not has(w, "líneas"), "bullet de 2 líneas: sin aviso"))
long_b = GOOD[:-1] + ", " + ", ".join(["covering market segment {}".format(k) for k in range(8)]) + "."
e, w, i = check([[long_b]])
expected = -(-len(long_b) // cv.CHARS_PER_LINE)
R.append(ok(expected > 2 and has(w, "Bullet de {} líneas".format(expected)), "sin texto del PDF se estima por caracteres"))

# 12. Punto final: aviso
e, w, i = check([[GOOD[:-1]]])
R.append(ok(not e and has(w, "Bullet sin punto final"), "bullet sin punto: aviso, no error"))

# 13. Bullets por puesto: 5 en los dos recientes, 3 en los demás
e, w, i = check([[GOOD] * 6, [GOOD], [GOOD] * 4])
R.append(ok(has(w, "Empresa 1: 6 bullets (máximo 5") and has(w, "Empresa 3: 4 bullets (máximo 3")
            and not has(w, "Empresa 2"), "límites de bullets por puesto"))

# 14. Clichés: los inequívocos bloquean; los que a veces son válidos solo avisan
e, w, i = check([[GOOD]], summary="Passionate, results-driven Senior PM with 9+ years in fintech.")
R.append(ok(has(e, "Cliché «Passionate» en el Perfil") and has(e, "Cliché «results-driven» en el Perfil"),
            "«passionate» y «results-driven» en el Perfil dan error"))
e, w, i = check([["Lifted conversion from 8% to 10% by building a proven track record with merchants."]])
R.append(ok(has(e, "Cliché «proven track record»"), "cliché dentro de un bullet da error"))
e, w, i = check([[GOOD]], summary="Senior PM orientada a resultados con 9 años en fintech.", spanish=True)
R.append(ok(has(e, "Cliché «orientada a resultados»"), "«orientada a resultados» da error en español"))
md = make_cv([[GOOD]]).replace("Senior Product Manager\n", "Results-driven Senior Product Manager\n", 1)
e, w, i = cv.check_bullets(md)
R.append(ok(has(e, "en el título"), "cliché en el título da error"))
e, w, i = check([["Launched dynamic pricing for 3 loan products, lifting approvals 12% with Risk."]])
R.append(ok(not e and has(w, "Relleno o adjetivo vago «dynamic»"), "«dynamic» solo avisa (dynamic pricing es válido)"))
e, w, i = check([["Redesigned the onboarding wizard, cutting drop-off 15%."]])
R.append(ok(not e and has(w, "«wizard»"), "«wizard» solo avisa (onboarding wizard es válido)"))
e, w, i = check([["Integrated payment methods (cards, transfers, etc.), lifting checkout conversion 9%."]])
R.append(ok(has(w, "«etc.»"), "«etc.» avisa"))

# 15. Señales de texto de IA: solo avisan
e, w, i = check([["Not only cut fraud losses 20% but also lifted approvals 5% by tuning rules with Risk."]])
R.append(ok(not e and has(w, "not only… but also"), "«not only… but also» avisa"))
e, w, i = check([["Cut fraud losses 20% — by tuning rules with Risk."]])
R.append(ok(not e and has(w, "Raya «—»"), "raya «—» en un bullet avisa"))
md = make_cv([[GOOD]]).replace("Senior Product Manager\n", "Senior Product Manager — Fintech, Identity & Payments\n", 1)
e, w, i = cv.check_bullets(md)
R.append(ok(not has(w, "Raya"), "raya «—» en el título (subtítulo del perfil) no avisa"))
e, w, i = check([["I launched the card program, reaching 20K users with Marketing."]])
R.append(ok(has(w, "Pronombre (I)"), "bullet que empieza con «I» avisa"))
e, w, i = check([[GOOD]], summary="Senior PM; we build onboarding and our team ships KYC flows.")
R.append(ok(has(w, "Pronombre (our, we) en el Perfil"), "pronombres en el Perfil avisan"))
e, w, i = check([["Defined MIS reports for 3 squads by mapping KPIs with Finance."]])
R.append(ok(not has(w, "Pronombre"), "«MIS» en un CV en inglés no es pronombre"))
e, w, i = check([["Lancé mi primer producto de crédito con Riesgo para 20 mil clientes."]], spanish=True)
R.append(ok(has(w, "Pronombre (mi)"), "«mi» en un CV en español avisa"))

# 16. Variedad de verbos: el mismo verbo abriendo dos bullets de un puesto avisa
e, w, i = check([[GOOD, "Lifted retention from 40% to 46% by adding payment reminders with Marketing.",
                  "Cut support calls 50% by redesigning account recovery with Operations."]])
R.append(ok(has(w, "El verbo «lifted» abre 2 bullets de Empresa 1"), "verbo repetido en un puesto avisa"))
e, w, i = check([[GOOD], ["Lifted retention from 40% to 46% by adding payment reminders with Marketing."]])
R.append(ok(not has(w, "El verbo"), "el mismo verbo en puestos distintos no avisa"))

# 17. Integración: cv_pdf.py sale con 1 si hay error de bullets y con 0 si solo hay avisos
try:
    import playwright  # noqa: F401
    has_browser = True
except Exception:
    has_browser = False
if has_browser:
    def run_pdf(md_text, name):
        md = tmp / (name + ".md")
        md.write_text(md_text, encoding="utf-8")
        proc = subprocess.run([sys.executable, str(SCRIPT), str(md), "-o", str(tmp / (name + ".pdf"))],
                              capture_output=True, text=True, timeout=120)
        return proc.returncode, proc.stdout
    filler = [GOOD, "Owned the onboarding process for credit, partnering with the Credit PM.",
              "Cut support calls 50% with a new account-recovery flow designed with service blueprints."]
    code, out = run_pdf(make_cv([filler + ["Reduced churn 12% using Amplitude."]]), "con_error")
    R.append(ok(code == 1 and "Herramienta dentro de un bullet: Amplitude" in out and "FALLA" in out,
                "cv_pdf.py: herramienta en un bullet hace fallar la validación"))
    code, out = run_pdf(make_cv([filler]), "solo_avisos")
    R.append(ok(code == 0 and "Sin cifra (Y)" in out and "Validación ATS: OK" in out,
                "cv_pdf.py: bullet sin cifra solo avisa y la validación pasa"))
else:
    print("skip integración: Playwright no está instalado")

print("\n{}/{} pruebas OK".format(sum(R), len(R)))
shutil.rmtree(tmp, ignore_errors=True)
sys.exit(0 if all(R) else 1)
