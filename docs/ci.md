# Continuous Integration (CI)

El CI comprueba automáticamente los cambios que se suben al repositorio, para detectar errores antes de integrarlos y facilitar el trabajo entre todo el equipo.

Está definido en [`.github/workflows/ci.yml`](../.github/workflows/ci.yml) y se ejecuta con GitHub Actions. Además, [`.github/workflows/rama-origen.yml`](../.github/workflows/rama-origen.yml) comprueba que las PR hacia `main` solo salen de `develop`, y [`.github/workflows/evidencias.yml`](../.github/workflows/evidencias.yml) comprueba las evidencias de prueba de cada PR (ver más abajo).

## Cuándo se ejecuta

| Evento | Cuándo |
|---|---|
| `push` | En cada push a cualquier rama. Al mergear una PR se produce un push en la rama destino, así que el CI también se ejecuta tras cada merge. |
| `pull_request` | Al abrir o actualizar una PR hacia `develop` o `main`. |

Una rama con una PR abierta genera dos ejecuciones por cada push: una por el `push` y otra por la PR. El job `report` solo se ejecuta en la de la PR; en la del `push` aparece como omitido (*skipped*), y es lo esperado. Si llega un push nuevo, las ejecuciones anteriores de la misma rama o PR se cancelan.

## Activación automática

Todavía no hay código en el repositorio. Para no tener que reescribir el CI cada vez que aparece algo nuevo, cada job detecta si existe lo que tiene que comprobar:

- Si **no existe**, termina en verde con un aviso y el informe lo marca como `Pendiente`.
- Si **existe**, ejecuta la comprobación y el informe lo marca como `Activo`.

Así, en cuanto alguien añade por ejemplo el `docker-compose.yml` de la base de datos, el job de integración empieza a levantarla en cada PR sin tocar el workflow.

## Jobs

Los jobs de comprobación son independientes: un fallo en uno no impide que se ejecuten los demás.

| Job | Qué comprueba | Se activa cuando existe | Herramienta |
|---|---|---|---|
| `actionlint` | Que los propios workflows son válidos | Siempre activo | actionlint |
| `format` | Formato y reglas de código del backend | Algún `.py` en `src/backend` | Ruff |
| `security` | Vulnerabilidades conocidas en las dependencias del backend | `src/backend/requirements.txt` | pip-audit |
| `tests` | Que los tests pasan | `test_*.py` o `*_test.py` en `src/backend` | pytest |
| `integration` | Que los servicios arrancan y quedan sanos | `docker-compose.yml` en la raíz | Docker Compose |
| `report` | Publica en la PR un comentario con el resultado | Siempre en PR | GitHub Actions |

Las comprobaciones de `format`, `security` y `tests` suponen un backend en Python, como en el proyecto de referencia. Si el equipo elige otro lenguaje, hay que adaptar esos tres jobs.

### `format`

Ruff con Python 3.12 sobre `src/backend`. Solo comprueba, nunca reescribe ficheros:

- `ruff format --check src/backend`
- `ruff check src/backend` (se ejecuta aunque falle el anterior, para ver todos los problemas de una vez)

Para arreglarlo en local: `ruff format src/backend && ruff check --fix src/backend`.

### `security`

`pip-audit --strict -r src/backend/requirements.txt`. Falla si alguna dependencia tiene una vulnerabilidad conocida o no se puede auditar. No analiza el código de la aplicación.

### `tests`

Instala `src/backend/requirements.txt` (si existe) y ejecuta `pytest src/backend`.

### `integration`

1. Si hay `.env.example` y no `.env`, lo copia como `.env` (solo valores de ejemplo).
2. `docker compose config --quiet`: la configuración es válida.
3. `docker compose up -d --build --wait`: levanta los servicios y espera a que los que tienen *healthcheck* estén sanos. Por eso el servicio de PostgreSQL debe tener un `healthcheck`.
4. Si algo falla, muestra el estado y los logs. Al terminar, apaga los contenedores y borra los volúmenes.

Como el servicio de la API tiene un *healthcheck* sobre `/health`, este job también comprueba que la API arranca y llega a la base de datos. Pendiente: comprobar más endpoints con `curl`, como en el proyecto de referencia.

## Informe en la PR

El job `report` publica (o actualiza) un comentario en la PR con el resultado y el estado de implementación de cada job, el commit evaluado y un enlace a la ejecución completa. El mensaje general distingue tres casos:

- `❌ CI con comprobaciones no superadas`: indica qué jobs han fallado y qué comprobaban.
- `✅ Comprobaciones activas superadas · ⏳ Pendientes`: todo lo activo pasa, pero hay jobs sin código que comprobar.
- `✅ Todas las comprobaciones superadas`.

## Evidencias de prueba

Workflow aparte: [`.github/workflows/evidencias.yml`](../.github/workflows/evidencias.yml), con la lógica en [`.github/scripts/evidencias.js`](../.github/scripts/evidencias.js). La norma está en [`CONTRIBUTING.md`](../CONTRIBUTING.md) (§Evidencias de prueba).

| Comprueba | Falla si |
|---|---|
| Criterios de aceptación | Falta el apartado, no tiene casillas o queda alguna sin marcar. |
| Evidencias del autor | Falta el apartado o está vacío (los comentarios `<!-- -->` no cuentan). |
| Evidencias de revisión | Hay menos aprobaciones con `## Evidencias de revisión` sobre el último commit que las exigidas: 1 en `develop`, 2 en `main`. No cuentan las del autor ni las aprobaciones anuladas o seguidas de «pedir cambios». |

- **Cuándo se ejecuta:** al abrir, editar o actualizar una PR hacia `develop` o `main`, y cada vez que alguien envía, edita o anula una review. Es normal que esté en rojo hasta que llega la última aprobación con evidencias.
- **Seguridad:** el script se lee de la rama destino, no de la PR, para que una PR no pueda relajar su propia comprobación. En la PR que lo introduce (la rama destino aún no lo tiene) se omite con un aviso.
- **Resultado:** el motivo del fallo aparece en el check y en el resumen de la ejecución.
- **Tests de la lógica:** `node --test .github/scripts/evidencias.test.js` (16 casos, con el runner que trae Node; sin dependencias).
- **Obligatorio:** solo bloquea el merge si está en los rulesets de `develop` y `main` como check requerido (`Evidencias de prueba`). Lo añade un administrador; ver [configuracion-repo.md](configuracion-repo.md).

## Versiones fijadas

Las acciones se fijan por SHA completo del commit y las herramientas de Python por versión exacta. Para actualizarlas, cambia el SHA o la versión y el comentario que la acompaña, en una rama `chore/`.

## CD

Pendiente. El despliegue continuo a GCP con Terraform se añadirá en la semana del hito del 14/01.
