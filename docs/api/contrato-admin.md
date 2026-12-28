# Contrato de la API · configuración del recorrido (`/admin`)

> Issue #42. Prioridad 1: alta de país, crear programa en borrador, montar fases, tareas y materiales, leer el árbol y publicar. Prioridad 2: editar, ordenar, eliminar, archivar y recuperar. Prioridad 3: copiar, retirar y tareas extraordinarias. Forma parte del contrato de endpoints de la #13.
> Modelo: `db/schema.sql` y ADR-010 (versiones del recorrido).
> Implementación: `src/backend/app/journey_config.py` (crear, leer, copiar, publicar y retirar), `journey_edit.py` (editar, ordenar y eliminar), `journey_changes.py` (archivar y recuperar), `extra_tasks.py` (tareas extraordinarias) y `config_schemas.py` (JSON). Lo archivado (fase, tarea o material con `archivedAt`) cuenta como si no existiera: no suma en los recuentos ni en las reglas de publicar, y no se puede añadir, editar ni eliminar (`404`). Solo se puede recuperar.

## Reglas generales
- **Rutas y campos en inglés** (`camelCase`); **valores de la BBDD en español** (`"borrador"`, `"pdf"`…), como en `AGENTS.md`.
- Entrada y salida en JSON, validadas con Pydantic. Swagger en `/docs`.
- **Errores:**
  - `404` si el recurso no existe.
  - `422` si los datos no tienen el formato correcto (lo genera FastAPI). También si un texto lleva el carácter nulo (`\u0000`), que PostgreSQL no admite.
  - `409` si la petición choca con una regla de negocio (duplicado, versión que no está en borrador, publicar incompleto). Cuerpo: `{"detail": [{"code": "...", "message": "..."}]}`, con un elemento por problema y el mensaje en español, listo para mostrar.
- Sin login hasta el 20/01: `material.subido_por` usa el usuario staff de demo (`id = 1`) de forma provisional.

## Países
| Método y ruta | Entrada | Salida |
|---|---|---|
| `GET /admin/countries` | — | `200` `[Country]` ordenados por nombre |
| `POST /admin/countries` | `{ "code": "FI", "name": "Finlandia" }` | `201` `Country` · `409 country_exists` |

`Country = { id, code, name, isActive }` · `code`: 2 letras (ISO 3166-1), se guarda en mayúsculas.

## Programas
| Método y ruta | Entrada | Salida |
|---|---|---|
| `GET /admin/programs` | filtro opcional `?countryId=` | `200` `[Program]` |
| `POST /admin/programs` | `{ "countryId": 3, "name": "Au pair Finlandia", "copyFromVersionId"?: 2 }` | `201` `Program`, con su versión 1 en `borrador` ya creada: vacía o copia de esa versión · `404` · `409 program_exists` · `409 country_inactive` · `409 program_retired` (el de origen) |

`Program = { id, countryId, countryName, name, isActive, draftVersionId, publishedVersionId, versions }` (`draftVersionId` y `publishedVersionId` pueden ser `null`; `versions = [{ id, number, status, publishedAt, phaseCount, taskCount }]` por número, para que la pantalla muestre «v1 publicada · v2 en borrador» y el resumen «6 fases · 15 tareas · publicada el 15/01/2026»; los recuentos no incluyen lo archivado ni las tareas extraordinarias).

## Estructura de una versión en borrador
Las fases y las tareas solo se pueden añadir si la versión está en `borrador` (si no: `409 version_not_draft`, ver «Mensajes de error»). Los materiales, en cualquier versión: fuera del borrador, las profes en curso que no han hecho esa tarea reciben la novedad «Hay un material nuevo en «…».».

| Método y ruta | Entrada | Salida |
|---|---|---|
| `POST /admin/versions/{id}/phases` | `{ "name": "Preparación", "order": 1 }` | `201` `Phase` · `409 order_taken` |
| `POST /admin/phases/{id}/tasks` | `{ "name", "description"?, "order", "isMilestone", "isMandatory", "requiresValidation", "isFinal" }` | `201` `Task` · `409 order_taken` · `422 final_task_not_validated` |
| `POST /admin/tasks/{id}/materials` | `{ "title", "type": "video" \| "pdf" \| "imagen", "url" }` | `201` `Material` |

Valores por defecto de una tarea: `isMilestone = false`, `isMandatory = true`, `requiresValidation = false`, `isFinal = false`.

`isFinal` es la **tarea final del recorrido** (una por versión, no por fase): la que confirma que la profe ha empezado a trabajar. En la pantalla, al marcar «Tarea final del recorrido» se marcan solas «Hito» y «La valida el equipo» y no se pueden desmarcar; la API lo comprueba igualmente.

## Editar, ordenar y eliminar
Un borrador se puede cambiar entero. En una versión `publicada` o `reemplazada` solo se corrigen textos y materiales, y si una tarea la valida el equipo. El cambio llega también a las profes que ya la siguen.

**Editar (`PATCH`).** Se envían solo los campos que cambian. `null` solo vale en `description` (la vacía); en el resto, y con campos que no se pueden editar (por ejemplo `order` o `code`), `422`. Lo archivado y las tareas extraordinarias, `404`.

| Método y ruta | Campos | Salida |
|---|---|---|
| `PATCH /admin/countries/{id}` | `name`, `isActive` | `200` `Country` · `409 country_exists` |
| `PATCH /admin/programs/{id}` | `name` | `200` `Program` · `409 program_exists` |
| `PATCH /admin/phases/{id}` | `name`, en cualquier versión | `200` `Phase` |
| `PATCH /admin/tasks/{id}` | En un borrador: `name`, `description`, `isMilestone`, `isMandatory`, `requiresValidation`, `isFinal`. En una versión publicada o reemplazada: solo `name`, `description` y `requiresValidation` (repetir el valor actual de los demás no es un error) | `200` `Task` · `409 structural_change_published` · `422 final_task_not_validated` (se comprueba cómo queda la tarea) |
| `PATCH /admin/materials/{id}` | `title`, `type`, `url`, en cualquier versión. Solo cambia esa versión | `200` `Material` |

**Eliminar (`DELETE`).** Solo en un borrador, donde nadie tiene progreso. Se elimina también lo que hay dentro.

| Método y ruta | Salida |
|---|---|
| `DELETE /admin/phases/{id}` · `DELETE /admin/tasks/{id}` · `DELETE /admin/materials/{id}` | `204` sin cuerpo · `409 version_not_draft` |

**Ordenar (`PUT`).** Solo en un borrador. La lista trae todos los ids, en el orden nuevo y sin repetir; las posiciones quedan 1, 2, 3…

| Método y ruta | Entrada | Salida |
|---|---|---|
| `PUT /admin/versions/{id}/phase-order` | `{ "phaseIds": [41, 40] }` | `200` con el árbol de la versión · `409 version_not_draft` · `409 order_mismatch` |
| `PUT /admin/phases/{id}/task-order` | `{ "taskIds": [102, 101] }` | `200` con el árbol de la versión · `409 version_not_draft` · `409 order_mismatch` |

## Archivar y recuperar
Solo en una versión `publicada` o `reemplazada`: en un borrador se elimina. No se borra nada: quien ya lo había hecho lo conserva como «ya no es necesaria» y quien lo tenía pendiente deja de verlo.

| Método y ruta | Entrada | Salida |
|---|---|---|
| `POST /admin/phases/{id}/archive` · `POST /admin/tasks/{id}/archive` | `{ "reason": "Ya no lo piden", "newFinalTaskId"?: 45 }` | `200` `ChangeResult` · `409 version_is_draft` · `409 already_archived` · `409 new_final_task_required` · `409 invalid_final_task` · `409 last_task_in_phase` (solo tareas) |
| `POST /admin/phases/{id}/unarchive` · `POST /admin/tasks/{id}/unarchive` | — | `200` `ChangeResult` · `409 version_is_draft` · `409 not_archived` |
| `POST /admin/materials/{id}/archive` | `{ "reason": "Enlace caducado" }` | `200` `ChangeResult` · `409 version_is_draft` · `409 already_archived` |
| `POST /admin/materials/{id}/unarchive` | — | `200` `ChangeResult` · `409 version_is_draft` · `409 not_archived` |
| `GET /admin/phases/{id}/impact` | — | `200` `{ pendingTeachers }` · `409 version_is_draft` |
| `GET /admin/tasks/{id}/impact` | — | `200` `{ pendingTeachers, completedTeachers }` · `409 version_is_draft` |
| `GET /admin/phases/{id}/recovery-impact` · `GET /admin/tasks/{id}/recovery-impact` | — | `200` `{ pendingTeachers, extraTeachers }` · `409 version_is_draft` · `409 not_archived` |
| `GET /admin/versions/{id}/final-task-candidates` | — | `200` `[{ id, name, phaseId, phaseName }]` |

`ChangeResult = { version, notifiedTeachers }`: el árbol ya cambiado y a cuántas profes se ha avisado. `reason` es obligatorio (hasta 500 caracteres). Lo que está dentro de una fase archivada da `404`: se recupera la fase.

- **Antes de guardar (`impact`):** `pendingTeachers` es a cuántas profes se avisaría al archivar. `completedTeachers`, cuántas tienen la tarea hecha y sin validar: entran en la cola de validación si se marca `requiresValidation` y salen si se desmarca. Nadie pierde avance, porque hecha y sin validar ya cuenta.
- **Antes de recuperar (`recovery-impact`):** `pendingTeachers` es a cuántas profes se avisaría y `extraTeachers`, a cuántas de ellas les llegaría como tarea extraordinaria.
- **A quién se avisa:** a los casos `activa` o `pausada` de esa versión con algo pendiente ahí (`novedad` de tipo `archivo` al archivar y `alta` al recuperar). Un material se archiva sin aviso; al recuperarlo se avisa, igual que con uno nuevo, a las profes en curso que no han hecho esa tarea: «El material «…» de «…» vuelve a estar disponible.».
- **Tarea final:** si se archiva la tarea final o su fase, hay que elegir la nueva en la misma petición. Candidatas: hitos obligatorios que valida el equipo y que ninguna profe en curso tiene hechos. Si no hay ninguna, el cambio va en una versión nueva. Quien ya trabaja no cambia.
- **Tareas extraordinarias sin hacer de una fase archivada:** pasan a la nueva fase actual de su profe.
- **Al recuperar, nadie vuelve atrás:** a quien ya había pasado de esa fase, lo obligatorio le llega como tarea extraordinaria en su fase actual (una copia con `origen_id`, con sus materiales); lo opcional no le llega ni se le avisa. A quien ya trabaja no le cambia nada. Si se archiva y se recupera otra vez, se reutiliza la misma copia.

## Leer el árbol
`GET /admin/versions/{id}` → `200`:

```json
{
  "id": 12, "programId": 5, "programName": "Au pair Finlandia", "countryName": "Finlandia",
  "isProgramActive": true, "number": 1, "status": "borrador", "publishedAt": null,
  "phases": [
    {
      "id": 40, "name": "Preparación", "order": 1, "archivedAt": null,
      "tasks": [
        {
          "id": 101, "name": "Empieza a trabajar", "description": null, "order": 1,
          "isMilestone": true, "isMandatory": true, "requiresValidation": true, "isFinal": true,
          "archivedAt": null,
          "materials": [
            { "id": 7, "title": "Guía de llegada", "type": "pdf", "url": "https://…", "archivedAt": null }
          ]
        }
      ]
    }
  ]
}
```

Las fases, tareas y materiales traen también `archiveReason`: el motivo si están archivados y `null` si no.

El árbol trae también `versions` (las del mismo programa, como en `Program`), para cambiar de versión desde la pantalla.

Cada tarea trae `isNew`: `true` si la versión no es la 1 y la tarea no viene copiada de la anterior (`tarea.origen_id` nulo). La pantalla la marca con «✨ Nueva» para que se vea qué cambia respecto a la versión anterior.

En un borrador, el árbol trae además `"publishIssues": [{ "code", "message" }]`: lo que impide publicar ahora mismo (lista vacía = se puede publicar). La pantalla pinta con él la lista «Antes de publicar», así la regla de publicar vive solo en la API. En una versión publicada, la lista va vacía.

Fases y tareas, por `order`. Las tareas extraordinarias (`tarea.profesor_id`) no salen en el árbol de la versión.

## Publicar
`POST /admin/versions/{id}/publish` → `200` con el árbol de la versión, como `GET /admin/versions/{id}` (`status: "publicada"`, `publishedAt`, y `versions` con la anterior ya `reemplazada`).

Antes de publicar se comprueba todo y se devuelven **todos** los problemas a la vez (`409`):

Códigos posibles: `version_not_draft`, `no_phases`, `empty_phase`, `missing_final_task`, `multiple_final_tasks` (mensajes en la tabla siguiente).

Al publicar, en una sola transacción: la versión publicada anterior del programa pasa a `reemplazada` y esta queda `publicada` con su fecha. Las profes que ya seguían la anterior no cambian.

## Crear una versión nueva
| Método y ruta | Entrada | Salida |
|---|---|---|
| `POST /admin/versions/{id}/copy` | — | `201` con el árbol del borrador nuevo, copia de esa versión · `404` · `409 draft_exists` · `409 program_retired` |
| `POST /admin/programs/{id}/versions` | — | `201` con el árbol de un borrador vacío · `404` · `409 draft_exists` · `409 program_retired` |

El borrador lleva el número siguiente. La copia trae fases, tareas y materiales; no copia lo archivado ni las tareas extraordinarias. Dentro del mismo programa conserva el `origen_id` de cada tarea, que apunta siempre a la original aunque se copie una copia. En un programa nuevo (`copyFromVersionId`) queda vacío: es otro recorrido y no comparte estadísticas.

## Retirar y reactivar un programa
| Método y ruta | Entrada | Salida |
|---|---|---|
| `POST /admin/programs/{id}/retire` | — | `200` `Program` (`isActive: false`) · `404` · `409 already_retired` |
| `POST /admin/programs/{id}/reactivate` | — | `200` `Program` (`isActive: true`) · `404` · `409 not_retired` |

Un programa retirado no se copia ni se publica (`409 program_retired`) y no admite profes nuevas. Las que están en curso siguen hasta terminar: por eso en sus versiones publicadas se puede seguir corrigiendo, archivando, recuperando y enviando tareas extraordinarias.

## Tareas extraordinarias
Una tarea para un caso concreto, en su fase actual. No cambia su fase, sus días ni su avance, y crea una `novedad` de tipo `extraordinaria` con el mensaje.

| Método y ruta | Entrada | Salida |
|---|---|---|
| `POST /admin/teachers/{code}/extra-tasks` | `{ "name", "description"?, "requiresValidation"?, "message" }` | `201` `{ id, teacherCode, phaseName, name }` · `404` · `409 case_closed` · `409 no_current_phase` |
| `GET /admin/extra-tasks/audience` | `?scope=program&programId=1`, `?scope=country&countryId=1` o `?scope=all` | `200` `{ teacherCount }` · `404` · `422` si el alcance no cuadra |
| `POST /admin/extra-tasks` | Lo de una profe más `"audience": { "scope", "programId"?, "countryId"? }` | `201` `{ teacherCount }` · `404` · `409 no_open_cases` · `422` |
| `GET /admin/extra-tasks` | — | `200` `[{ id, name, createdAt, teacherCount, doneCount, undoneAt, programs }]`, los más recientes primero. `programs`: a qué programas llegó (`["Irlanda · Crèche"]`). Solo los envíos a varias |
| `POST /admin/extra-tasks/{id}/undo` | `{ "reason": "Al final no hace falta" }` | `200` `{ teacherCount }` (avisadas) · `404` · `409 already_undone` |

- **A quién llega:** a los casos `activa` o `pausada` del alcance, también los de un programa retirado. O llegan todas o ninguna.
- **Deshacer:** archiva las tareas de ese envío (`tarea.envio_id`) y no toca ninguna otra. Quien no la había hecho deja de verla y recibe una novedad `archivo`; quien la hizo la conserva como «ya no es necesaria».
- `message` y `reason` son obligatorios (hasta 500 caracteres).
- La tarea para una sola profe no tiene botón en esta pantalla: va en su ficha (#41).

## Mensajes de error
Los ve Sonia en la pantalla de configuración. `{…}` se rellena con el dato real.

| Qué hace Sonia | Código | Mensaje |
|---|---|---|
| Da de alta un país que ya existe (mismo código o nombre), o le pone el nombre de otro | `409 country_exists` | «Ya existe un país con ese código o nombre.» |
| Crea o renombra un programa con un nombre que ya existe en ese país | `409 program_exists` | «Ya existe un programa con ese nombre en este país.» |
| Crea un programa en un país desactivado | `409 country_inactive` | «Este país está desactivado: actívalo antes de crear programas.» |
| Añade una fase o tarea en una posición ya ocupada | `409 order_taken` | «Ya hay una fase/tarea en la posición {n}.» |
| Añade una fase o tarea a una versión publicada, o la ordena | `409 version_not_draft` | «No se puede cambiar una versión publicada: las profes ya la siguen. Crea una versión nueva para hacer cambios.» |
| Crea o edita la tarea final del recorrido sin que la valide el equipo (solo llamando a la API sin la pantalla) | `422 final_task_not_validated` | «La tarea final del recorrido es la que confirma que la profe ha empezado a trabajar, así que tiene que validarla el equipo. Marca las casillas "Hito" y "La valida el equipo" en esta tarea para que el recorrido quede bien configurado y se pueda publicar.» |
| Cambia si una tarea de una versión publicada es obligatoria, hito o final | `409 structural_change_published` | «En una versión publicada solo se corrigen textos y materiales, y si la tarea la valida el equipo. Para cambiar lo demás, crea una versión nueva.» |
| Elimina una fase, tarea o material de una versión publicada | `409 version_not_draft` | «En una versión publicada no se elimina: archívalo con un motivo.» |
| Archiva algo de un borrador (solo llamando a la API sin la pantalla) | `409 version_is_draft` | «En un borrador no se archiva: elimínalo.» |
| Archiva la tarea final, o su fase, sin elegir la nueva | `409 new_final_task_required` | «Esta es la tarea final del recorrido. Elige cuál será la nueva antes de archivarla.» |
| Elige como final una tarea que no puede serlo | `409 invalid_final_task` | «Esa tarea no puede ser la final: tiene que ser un hito obligatorio que valide el equipo y que ninguna profe en curso haya hecho.» |
| Archiva la única tarea que queda en una fase | `409 last_task_in_phase` | «Es la única tarea de la fase: archiva la fase entera.» |
| Archiva algo ya archivado, o recupera algo que no lo está (otra persona se ha adelantado) | `409 already_archived` · `409 not_archived` | «Ya estaba archivada.» · «No estaba archivada.» (en un material, «archivado») |
| Ordena fases o tareas y, mientras tanto, otra persona ha añadido o quitado alguna | `409 order_mismatch` | «El recorrido ha cambiado mientras lo ordenabas. Vuelve a cargarlo.» |
| Pulsa «Publicar» en una versión ya publicada | `409 version_not_draft` | «Esta versión ya está publicada. Para cambiarla, crea una versión nueva.» |
| Pulsa «Publicar» en una versión reemplazada | `409 version_not_draft` | «Esta versión ya no está en uso: la sustituyó otra. Para cambiar el recorrido, crea una versión nueva.» |
| Publica sin fases | `409 no_phases` | «El programa necesita al menos una fase.» |
| Publica con una fase sin tareas | `409 empty_phase` | «La fase "{nombre}" no tiene tareas. Añade al menos una antes de publicar.» |
| Publica sin tarea final del recorrido | `409 missing_final_task` | «Falta la tarea final del recorrido: es la última del proceso y confirma que la profe ha empezado a trabajar (por ejemplo, "Empieza a trabajar"). Márcala antes de publicar.» |
| Publica con más de una tarea final | `409 multiple_final_tasks` | «El recorrido solo puede tener una tarea final y hay {n} ("{tarea 1}", "{tarea 2}"). Deja marcada solo la que cierra el proceso.» |
| Crea una versión nueva y el programa ya tiene un borrador | `409 draft_exists` | «Este programa ya tiene una versión en borrador. Termínala y publícala antes de crear otra.» |
| Copia o publica un programa retirado, o le crea una versión | `409 program_retired` | «Este programa está retirado: reactívalo antes de copiarlo o publicarlo.» |
| Retira un programa ya retirado, o reactiva uno que no lo está (otra persona se ha adelantado) | `409 already_retired` · `409 not_retired` | «Este programa ya está retirado.» · «Este programa no está retirado.» |
| Añade una tarea extraordinaria a una profe que ya terminó o abandonó | `409 case_closed` | «Esta profe ya terminó o abandonó: no se le pueden añadir tareas.» |
| Añade una tarea extraordinaria a una profe sin fase en curso | `409 no_current_phase` | «Esta profe no tiene ninguna fase en curso: no hay dónde añadir la tarea.» |
| Envía una tarea a un alcance sin profes en curso | `409 no_open_cases` | «No hay profes en curso en ese alcance.» |
| Deshace un envío ya deshecho (otra persona se ha adelantado) | `409 already_undone` | «Este envío ya se había deshecho.» |
| Abre algo que no existe (p. ej. un enlace viejo) | `404` | «No encontrado.» |

## Fuera de este contrato (los hace la #13)
- `GET /teachers/{code}/journey` sale de la versión del caso (`profesor.programa_version_id`), nunca de un borrador.
- Al crear un caso se le asigna la versión `publicada` vigente de su programa. Antes hay que comprobar `programa.activo`: un programa retirado no admite profes nuevas.
