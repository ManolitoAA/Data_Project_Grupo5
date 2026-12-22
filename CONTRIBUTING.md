# Guía de contribución

Proceso de trabajo con Git y GitHub en el Data Project del Grupo 5: ramas, pull requests (PR), quién aprueba y condiciones de aprobación.

## 1. Ramas

**Ramas permanentes** (se crean una vez, nunca se borran, solo reciben cambios por PR):

| Rama | Propósito | Recibe PR desde |
|---|---|---|
| `develop` | Integración: todo entra primero aquí | Ramas de trabajo |
| `main` | Producción: versión estable y entregable (rama por defecto) | Solo `develop` |

**Ramas de trabajo** (temporales): una por tarea, salen de `develop` y se borran al mergear.

```
feature/* ─┐
fix/*     ─┤
docs/*    ─┼──(squash)──► develop ──(merge commit)──► main
chore/*   ─┘
```

**Regla de oro:** todo cambio entra siempre por `develop`. Promocionar (`develop` → `main`) no crea ni borra ramas.

## 2. Nombres de ramas de trabajo

Formato: `tipo/<nº-issue>-descripcion-corta`, en minúsculas y con guiones.

| Prefijo | Uso | Ejemplo |
|---|---|---|
| `feature/` | Nueva funcionalidad | `feature/5-teacher-view` |
| `fix/` | Arreglo de un bug | `fix/27-form-error` |
| `docs/` | Solo documentación | `docs/31-readme-setup` |
| `chore/` | Configuración (CI, repo, dependencias) | `chore/3-repo-setup` |

No se usa `hotfix/`: un bug urgente es un `fix/` que recorre el flujo normal.

## 3. Quién revisa

Revisa quien **no ha hecho la tarea**. Si la han hecho tres personas del equipo, la revisan las otras dos. Todo el equipo es code owner del repositorio (`.github/CODEOWNERS`), así que cualquier aprobación de alguien que no sea autor cuenta, y GitHub no deja aprobar la PR propia.

## 4. Requisitos para mergear

| | → `develop` | `develop` → `main` |
|---|:---:|:---:|
| Aprobaciones mínimas | 1 | 2 |
| De code owner (`.github/CODEOWNERS`) | ✅ | ✅ |
| De Javi (capitán del equipo) | — | ✅ (norma del equipo) |
| CI en verde | ✅ | ✅ |
| Sin conflictos | ✅ | ✅ |
| Conversaciones resueltas | — | ✅ |
| Issue enlazada (`Closes #N`) | ✅ | — |
| Rama origen obligatoria | — | `develop` |
| Tipo de merge | Squash and merge | Merge commit |

En todas: nadie aprueba su propia PR, y si se suben commits después de una aprobación, hay que volver a aprobar.

**Tipos de merge:** squash en `develop` deja un commit por tarea (historial limpio, fácil de revertir). Merge commit en `main` mantiene las dos ramas sincronizadas. Nunca usar squash ni rebase en la promoción `develop` → `main`.

## 5. Evidencias de prueba

Aprobar una PR es **revisarla de verdad**, no un trámite. Por eso tanto quien la hace como quien la aprueba dejan constancia de lo que han probado, **dentro de la propia PR**. Si algún día algo se aprueba mal, se puede volver a esa PR y ver qué se probó y qué salió.

| Quién | Dónde | Qué deja |
|---|---|---|
| Autor | Descripción de la PR, apartado `## Criterios de aceptación` | Los criterios de la issue como casillas, todas marcadas. |
| Autor | Descripción de la PR, apartado `## Evidencias del autor` | Qué ha ejecutado y qué ha obtenido, con los pasos para repetirlo. |
| Cada revisor que aprueba | Su review en la PR, con un apartado `## Evidencias de revisión` | Qué ha probado él mismo (siguiendo los pasos del autor o los suyos) y el resultado. |

**Cuántas aprobaciones con evidencias:** 1 en las PR a `develop` y 2 en la promoción `develop` → `main`. No cuenta la del autor.

**Formato de la review del revisor** (se puede dejar en la misma review en que se aprueba, o en una anterior sobre el mismo commit):

```markdown
## Evidencias de revisión
- Probado: <qué y cómo, p. ej. «docker compose up -d y las 3 consultas QA del #2»>
- Resultado: <qué salió, con salida o captura>
- Criterios comprobados: <cuáles>
```

**Si se sube un commit nuevo**, las evidencias anteriores dejan de valer: la aprobación se anula (regla del ruleset) y hay que volver a probar el último commit.

**Con agentes de IA:** si las pruebas las hace un agente (Claude u otro), sus evidencias se pegan igual: qué ejecutó y qué devolvió. La responsabilidad de aprobar sigue siendo de la persona.

El check **Evidencias de prueba** (`.github/workflows/evidencias.yml`) lo comprueba automáticamente; ver [docs/ci.md](docs/ci.md).

## 6. Commits

Mensajes con [Conventional Commits](https://www.conventionalcommits.org/es/): `tipo(ámbito): descripción`. **El título va en inglés y el cuerpo en español**, igual que en PRs e issues. Por ejemplo `feat(db): add initial schema` o `chore(ci): pin ruff version`. Cada commit es un cambio completo y aislado.

Al hacer squash en `develop`, el título del commit debe seguir este formato y el cuerpo debe conservar el `Closes #N`.

## 7. Ramas e issues

- Las ramas de trabajo se borran automáticamente al mergear (se pueden restaurar desde la PR).
- `develop` y `main` están protegidas contra el borrado y el force push.
- Las issues se cierran automáticamente cuando el cambio llega a `main`. Para ello, la PR a `develop` lleva `Closes #N` **escrito en la descripción** (para varias: `Closes #3, closes #2`) y no se elimina del mensaje del commit al hacer squash.

## 8. Plantilla de PR

La plantilla está en `.github/pull_request_template.md` y aparece al abrir cualquier PR. En la promoción `develop` → `main`, «Issue relacionada» se deja vacía.

## 9. CI/CD

- **CI:** se ejecuta en cada push y en cada PR hacia `develop` o `main`. Detalle en [docs/ci.md](docs/ci.md).
- **CD:** pendiente. Se añadirá en la semana del despliegue en GCP con Terraform (hito del 14/01).

La configuración de las protecciones de rama está versionada en `.github/rulesets/` y se explica en [docs/configuracion-repo.md](docs/configuracion-repo.md).

## Referencia

[GitHub flow](https://docs.github.com/en/get-started/using-github/github-flow)
