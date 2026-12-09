# 站点抓取模式经验库

每次成功抓取新类型站点后，Agent 应提示用户是否将**去敏感化后的通用经验**追加到此文件。

> 公司内站点、私有 API、登录态细节、CSRF header、真实 cookie 字段或不可公开域名，请写入本地未提交的 `site-patterns.local.md`，不要提交到公共仓库。

---

## Discourse 论坛 (linux.do, meta.discourse.org 等)

**站点特征**: Cloudflare 保护 + Ember.js SPA + 登录态区分
**推荐 Fetcher**: StealthyFetcher
**关键参数**:
- `solve_cloudflare=True` — 必须
- `network_idle=True` — 等待 Ember 渲染完成
- `timeout=60000` — CF 验证耗时长，至少 60 秒（毫秒单位）
**登录 cookie 字段**: `_forum_session`, `_t`
**不需要**: `cf_clearance`（StealthyFetcher 自动获取）
**JSON API**: `/t/topic/{id}.json`（需过 CF 后才可用）
**选择器参考**:
- 帖子列表: `.topic-post`
- 作者: `[data-user-card]::attr(data-user-card)`
- 内容: `.cooked` → `.get_all_text(strip=True)`

---

## 静态博客/文档站 (GitHub Pages, Hugo, Jekyll)

**站点特征**: 纯静态 HTML，无 JS 渲染依赖，无反爬
**推荐 Fetcher**: Fetcher（最快）
**关键参数**: `impersonate='chrome'`, `timeout=30`
**选择器参考**: `article`, `.content`, `.post-body`

---

## SPA 应用 (React/Vue/Next.js)

**站点特征**: JS 渲染，内容不在初始 HTML 中
**推荐 Fetcher**: DynamicFetcher
**关键参数**:
- `network_idle=True` — 等待 API 请求完成
- `wait_selector='.content-loaded'` — 等待关键元素（按实际调整）
- `disable_resources=True` — 跳过字体/图片加速
**备注**: 优先检查是否有 API 端点可直接用 Fetcher 请求（更快更稳定）

---

## API 端点 (REST/GraphQL)

**站点特征**: 返回 JSON，无需解析 HTML
**推荐 Fetcher**: Fetcher
**关键参数**: `impersonate='chrome'`, 自定义 `headers`
**处理方式**: `page.text` 获取 JSON → `json.loads()` 解析
**备注**: 如果 API 有反爬，可能需要带 Referer/Origin 等 header

---

## 企业 React SPA + CSRF + 懒加载工作台（泛化模式）

**站点特征**: React SPA + 企业登录态 + 分页懒加载（例如“展开更多”按钮）
**推荐方案**: Playwright 直接控制（非 scrapling Fetcher）
**原因**: DynamicFetcher 可渲染首屏但无法点击交互；直接调 API 可能因浏览器环境、CSRF 或 interceptor 校验返回空响应 / 500
**关键流程**:
1. Playwright + cookies 加载页面，`wait_until='networkidle'`
2. 循环点击"展开更多"按钮加载全部数据
3. `page.inner_text('body')` 提取纯文本，按行解析
**Cookie 格式**: `list[dict]`，必填 `name/value/domain/path`
**CSRF**: 如果站点要求 cookie 中的 CSRF token 同步到 header，优先让真实浏览器 / 页面 interceptor 自动添加
**已知限制**: 这类站点常需要用户授权、登录态和本地 site pattern；具体域名、API endpoint、cookie 字段写入 `site-patterns.local.md`
**数据结构**: 常见为文本按行排列，类型前缀 → 标题 → 状态 → 优先级 → ...

---

## LinkedIn Jobs — endpoints públicos guest (linkedin.com)

**站点特征**: HTML fragments servidos sin login; las páginas normales `/jobs/view/` piden login o muestran un muro. Bloquea con 429 o 999 ante ráfagas.
**推荐 Fetcher**: Fetcher (`impersonate='chrome'`, `retries=1`). Nunca StealthyFetcher, cookies ni session_login: no se usa la cuenta del usuario.
**Endpoints**:
- Búsqueda: `/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords=&location=&start=N` (10 tarjetas `<li>` por página). Filtros: `f_WT` (1 presencial, 2 remoto, 3 híbrido), `f_TPR` (`r86400`/`r604800`/`r2592000`), `f_E` (1–6), `f_JT` (F/P/C/T/I), `sortBy` (DD/R)
- Detalle: `/jobs-guest/jobs/api/jobPosting/{id}`
**选择器参考**:
- Tarjeta: `[data-entity-urn]` (`urn:li:jobPosting:{id}`), `.base-search-card__title`, `.base-search-card__subtitle`, `.job-search-card__location`, `time::attr(datetime)`
- Detalle: `.top-card-layout__title`, `.topcard__org-name-link`, `.num-applicants__caption`, `.show-more-less-html__markup` (descripción), `.description__job-criteria-item`
**备注**: Ante 429/999 hay que detenerse, no escalar el Fetcher. Con `Accept-Language: es` los textos de criterios y fechas vienen en español. En el proyecto CV es el modo por defecto: `scripts/linkedin_jobs.py`. La cuenta del usuario (siguiente patrón) es opcional. En la prueba del 2026-12-02 dio un 429 tras unas 10 peticiones en 15 minutos: hay que mantener el volumen bajo. El detalle público no incluye la URL de postulación externa (el enlace offsite requiere sesión); las ofertas cerradas se detectan por `closed-job` o el texto "no longer accepting / ya no se aceptan".

---

## LinkedIn Jobs — con la cuenta del usuario (linkedin.com)

**站点特征**: SPA con sesión; las tarjetas de búsqueda se renderizan al hacer scroll en la lista; las clases CSS cambian a menudo.
**推荐方案**: Playwright con perfil persistente y Chrome real (`channel="chrome"`, ventana visible); el usuario inicia sesión a mano. Análisis del HTML con Scrapling `Selector`. No usar StealthyFetcher, cookies copiadas ni automatizar login o captcha.
**Extracción robusta**:
- IDs: atributos `data-occludable-job-id` / `data-job-id`, con respaldo en enlaces `/jobs/view/(\d+)`; título, empresa y ubicación salen del `innerText` de la tarjeta por líneas.
- Detalle: `/jobs/view/{id}/` → `h1`, `#job-details` / `.jobs-description__content`, `.job-details-jobs-unified-top-card__*`
- URL de postulación externa: `/voyager/api/jobs/jobPostings/{id}` con header `csrf-token` = cookie JSESSIONID → `companyApplyUrl`
- Detección de bloqueo: redirección a `/login`, `/checkpoint`, `/authwall`; iframes de captcha.
**备注**: Implementado en `scripts/linkedin_session.py`. Pausas de 4–9 s, máximo 50 resultados por búsqueda, 10 detalles por ejecución y 120 páginas al día. Ante un fallo guarda HTML y captura en `.secrets/debug/` para ajustar los selectores.

---

## Ashby job boards (jobs.ashbyhq.com)

**站点特征**: SPA; la página de una vacante (`/<Empresa>/<uuid>`) solo trae el título en el HTML inicial, sin descripción ni ubicación.
**推荐 Fetcher**: Ninguno para la página: usar la API pública de job boards (JSON, sin login) con Fetcher o curl.
**Endpoint**:
- `https://api.ashbyhq.com/posting-api/job-board/<empresa>?includeCompensation=true` → `jobs[]` con `title`, `department`, `team`, `employmentType`, `location`, `secondaryLocations`, `workplaceType`, `isRemote`, `publishedAt`, `jobUrl`, `applyUrl`, `descriptionPlain`/`descriptionHtml`, `compensation`
**备注**: Una sola petición trae todo el tablero; filtrar por el uuid de `jobUrl` o por título. El slug de la empresa no distingue mayúsculas. Útil para confirmar modalidad, ubicación y fecha real de publicación cuando LinkedIn dice solo el país. Para localizar la vacante, buscar el título en agregadores (p. ej. Remote Rocketship), que suelen enlazar al `jobUrl` de Ashby.

---

## Greenhouse job boards (job-boards.greenhouse.io / boards.greenhouse.io)

**站点特征**: Páginas de vacantes públicas sin login; muchas empresas las enlazan desde su web de carreras ("apply through our company website").
**推荐 Fetcher**: Ninguno para la página: usar la Job Board API pública (JSON, sin login) con Fetcher o curl.
**Endpoints**:
- Tablero: `https://boards-api.greenhouse.io/v1/boards/<slug>/jobs` → `jobs[]` con `id`, `title`, `location.name`, `updated_at`, `absolute_url`. Una sola petición trae todo el tablero; filtrar por título.
- Vacante: `https://boards-api.greenhouse.io/v1/boards/<slug>/jobs/<id>` → `content` (HTML escapado: `html.unescape` y quitar etiquetas), `first_published`, `updated_at`, `departments`, `offices`, `metadata` (campos propios de la empresa, p. ej. "Workplace Type": "Onsite 5 Days").
**备注**: El slug sale de la URL pública (`job-boards.greenhouse.io/<slug>/jobs/<id>`); una empresa con varias filiales puede tener varios slugs (p. ej. uno por filial). `first_published` revela si la "fecha de publicación" de LinkedIn es una republicación. El enlace para postular es `absolute_url`.

---

## Centros de ayuda renderizados con JS (support.<empresa>.com, migrados desde Zendesk)

**站点特征**: Las URLs antiguas de Zendesk (`help.<empresa>.com/hc/en-us/articles/<id>-<slug>`) redirigen con 302 a un centro de ayuda nuevo cuyo artículo se pinta con JavaScript.
**推荐 Fetcher**: `extract fetch … --network-idle` (requiere `scrapling install`). Con `extract get` el Markdown sale vacío (0 bytes, aunque responda 200) y WebFetch solo ve el título.
**备注**: Si no hay navegadores instalados, los fragmentos de un buscador web suelen bastar para citar políticas públicas (p. ej. reglas de un marketplace); indicar en el análisis que la página no se abrió.

---

## 模板：添加新站点模式

复制以下模板，替换具体内容后追加到此文件：

```markdown
## 站点名称/类型 (代表域名)

**站点特征**: 描述
**推荐 Fetcher**: Fetcher / StealthyFetcher / DynamicFetcher
**关键参数**:
- `参数名=值` — 说明
**选择器参考**: CSS 选择器示例
**备注**: 踩坑经验
```
