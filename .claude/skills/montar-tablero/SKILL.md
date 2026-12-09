---
name: montar-tablero
description: Crea o actualiza el tablero de postulaciones del usuario (artifact de claude.ai con kanban, ofertas por día, versiones de CV, chat y «Pedir CV»). Publica tablero/postulaciones.html, declara sus capacidades (base de datos, conector «Postulaciones» y Claude), propone el perfil y los filtros de búsqueda a partir de cv/base.md y, si el usuario quiere, crea la carpeta de Drive para los CV. Úsala cuando el usuario pida «monta mi tablero», «crea el tablero», «actualiza el tablero» o cambiar su perfil o sus filtros del tablero.
---

# Montar el tablero de postulaciones

El tablero es una página privada de claude.ai (un artifact) con su propia base de datos. Lo que guarda en ella es del usuario: este proceso lo crea vacío y solo escribe lo que el usuario confirma.

## Requisitos
- **Herramientas de artifacts** en esta sesión (`mcp__claude-artifacts__*`). Si no están, detente y díselo al usuario: sin ellas no se puede publicar el tablero desde Claude Code.
- **`cv/base.md` validado por el usuario.** Si no existe, pide primero «crea mi CV base» (agente `jobresearch`, fase 0).
- **Conector «Postulaciones»** (opcional para empezar): sin él, el tablero funciona pero «Buscar hoy», «Revisar vigencia» y las búsquedas del chat no. Se despliega con `postulaciones-api/` (ver README).
- **Google Drive** (opcional): para guardar los PDF de los CV.

## 0. ¿Crear o actualizar?
Lee `cv/tablero.json`.
- **No existe:** sigue con el paso 1 para crear un tablero nuevo.
- **Existe:** el usuario ya tiene tablero. No crees otro. Según lo que pida:
  - **Actualizar la página** (nueva versión del kit): `get_artifact` con el `slug` para obtener la versión viva y republica `tablero/postulaciones.html` con `publish_files` (`as: "index.html"`, `slug`, `base_version`). La base de datos no se toca.
  - **Cambiar perfil o filtros:** salta a los pasos 4 y 5.
  - **Añadir el conector** que antes no existía: paso 3.

## 1. Leer las reglas de publicación
Llama a `guide` con `topic: "pages"` del servidor de artifacts antes del primer publish de la sesión.

## 2. Publicar la página
`publish_files` sin `slug`, con:
- `files`: `[{ "as": "index.html", "path": "<ruta absoluta>/tablero/postulaciones.html" }]`
- `title`: `"Postulaciones"` · `icon`: `"kanban"`

Guarda el `slug` (UUID), la versión y la URL que devuelve. El tablero nace privado: solo el usuario lo ve.

## 3. Declarar las capacidades
`read_declaration` y después `declare_capabilities` con la versión que devolvió:
```json
{
  "db":     { "rules": [{ "path": "", "read": "view", "write": "admin" }] },
  "mcp":    { "servers": [{ "server": "Postulaciones", "tools": ["estado_linkedin", "buscar_ofertas", "ver_oferta"] }] },
  "sample": {}
}
```
- `db`: la base de datos del tablero; solo el dueño escribe.
- `mcp`: el conector. El nombre debe ser exactamente el que el usuario le dio en claude.ai («Postulaciones»). Si el usuario aún no lo tiene, declara solo `db` y `sample` y repite este paso cuando lo añada.
- `sample`: el chat del tablero y el cálculo de fit de las ofertas nuevas.

## 4. Perfil y criterios (`sistema/perfil`)
El tablero los usa para estimar el fit de cada oferta nueva y como contexto del chat. Las reglas de fit viven solo aquí, no en el código.

1. Lee `cv/base.md` y `cv/reglas.md`.
2. Pregunta al usuario lo que no esté claro, en un solo mensaje: puestos objetivo, seniority, ubicación y modalidad (presencial, híbrido, remoto), sectores o tipos de empresa que descarta, y cualquier otro motivo de descarte. Si responde con una pregunta, contéstala y espera.
3. Redacta dos textos planos y muéstraselos antes de escribir nada:
   - `resumen` (máx. 6000 caracteres): título, años de experiencia, dominios, cada empleo en una línea (cargo, empresa, fechas, lo más relevante), habilidades, idiomas y ubicación. Solo hechos de `cv/base.md`.
   - `criterios` (máx. 4000 caracteres): qué es fit alto, medio y bajo, y qué se descarta siempre. Solo lo que el usuario dijo o lo que está en `cv/reglas.md`; nunca conviertas una oferta descartada en una regla.
4. Con su OK, `db_write` (`slug` del paso 2) con `op: "set"`, `path: "sistema/perfil"` y `data: { "resumen": "…", "criterios": "…" }`. Si el documento ya existe, léelo antes (`db_get`) y pasa su versión en `ifVersion`.

## 5. Filtros de búsqueda (`filtros/<id>`)
«Buscar hoy» corre cada filtro activo en LinkedIn a través del conector.
- Propón 1–3 filtros a partir del perfil y pide confirmación. Cada uno:
  - `keywords`: búsquedas separadas por comas; cada una es una consulta aparte (máx. 6 por filtro) y se busca también con sus abreviaturas (senior↔sr, product manager↔pm…).
  - `location`: país, ciudad o región («Mexico», «Ciudad de México», «Latinoamérica»).
  - `days`: antigüedad máxima en días (1–30; 15 por defecto).
  - `modalidad`: subconjunto de `["presencial", "remoto", "hibrido"]`; `[]` busca todo.
  - `activo`: `true`; `orden`: 1, 2, 3…
- El id es un slug corto (`pm-remoto`, `po-pagos`). Escribe todos en un solo `db_write` con `op: "set"`.
- El usuario puede cambiarlos después desde el propio tablero.

## 6. Carpeta de Drive (opcional)
Si el usuario quiere guardar los CV en Drive y el conector de Google Drive está disponible, crea la carpeta «Búsqueda de empleo» y dentro «CVs». Guarda el id y la URL de «CVs». Cada CV irá en una subcarpeta por oferta (lo hace la skill `solicitudes-tablero`).

## 7. Guardar la configuración local
Escribe `cv/tablero.json` (privado, no se sube a git):
```json
{
  "slug": "<UUID del artifact>",
  "url": "https://claude.ai/artifact/…",
  "creado": "<fecha ISO>",
  "drive": { "carpetaCvsId": "<id o vacío>", "carpetaCvsUrl": "<url o vacía>" }
}
```

## 8. Entrega
Dale al usuario el enlace y explícale en pocas líneas:
- El tablero es privado.
- «Por día» muestra las ofertas nuevas de «Buscar hoy»; al elegir una pasa a «Por aplicar».
- «Mover a» cambia la columna; el detalle de la oferta tiene «Pedir CV».
- Las solicitudes de CV se atienden en Claude Code diciendo «atiende las solicitudes del tablero».
- La URL del conector es una contraseña: no la compartas.
