---
tipo: adr
id: ADR-010
estado: propuesta   # propuesta | aceptada | rechazada | sustituida
fecha: 2026-12-24
decisores: []
sustituye: 
sustituida-por: 
tags: [adr, bbdd, modelo-datos, recorrido]
---
# ADR-010 · Versiones del recorrido de cada programa

> [!summary] Decisión en una frase
> Cada programa tiene **versiones** (`borrador` → `publicada` → `reemplazada`) y cada caso sigue **la versión con la que empezó**, porque Sonia tiene que poder montar y mejorar sus programas desde la app sin cambiar el recorrido de las profes que ya están dentro. Lo que sí debe llegarles en vivo va como **tarea extraordinaria** con su **novedad**, y lo que se quita se **archiva** con motivo en vez de borrarse.

## Contexto
- Requisito del cliente: fases, tareas y materiales se crean desde el admin, no en código ([`PROJECT_INFO.md`](<../../PROJECT_INFO.md>) §1). El tutor pidió en la tutoría del 22/12 la administración funcionando de punta a punta (#42).
- Los programas son el producto de Sonia y en un país maduro como Irlanda casi no cambian. Pero cuando se abra un país nuevo (Finlandia, previsto en enero) el recorrido se irá ajustando con la práctica.
- Objetivo UX de la profe: **calmar la ansiedad**. Si el recorrido le cambia por debajo (una fase cerrada que se reabre, una tarea que desaparece sin explicación), pierde la confianza.
- Hoy (ADR-003 y ADR-005) hay un solo recorrido por programa: `fase` cuelga de `programa`, y `activo` en `fase` y `tarea` solo permite ocultar. Cualquier cambio afecta a todas las profes a la vez y sin aviso.
- El semáforo pasa a calcularse por tarea (ADR de la #39). Si una versión nueva copia las tareas con ids nuevos, la historia de cada tarea no se puede partir entre versiones.

## Opciones consideradas
| Opción | A favor | En contra |
|---|---|---|
| A. Un recorrido vivo por programa (como hoy) | Sin cambios en el esquema. | Cada cambio afecta a las profes en curso; no hay borradores, así que una profe puede ver un recorrido a medio montar. |
| **B. Versiones del programa + extraordinarias + archivado** | Las profes en curso no cambian salvo que Sonia lo decida; borrador para preparar sin que nadie lo vea; historial completo. | Más tablas y columnas; las consultas del recorrido pasan por la versión de cada profe. |
| C. Recorrido propio copiado en cada caso | Máxima flexibilidad por profe. | Duplica el recorrido cientos de veces; las estadísticas por tarea se vuelven muy difíciles. |

## Alternativa sin dependencia
No añade ninguna librería: son tablas, columnas e índices de PostgreSQL. Las reglas que la BBDD no puede comprobar sin triggers (una sola tarea `es_final` por versión, qué se puede tocar en una versión publicada) las comprueba la API en un solo sitio (#13 y #42).

## Decisión
Opción **B**:

1. **`programa_version`**: cada programa tiene versiones numeradas. Como mucho una en `borrador` y una `publicada` a la vez (índices únicos parciales). Al publicar una nueva, la anterior pasa a `reemplazada`.
2. **`fase` cuelga de la versión**, no del programa. El borrador solo lo ve el equipo.
3. **Cada caso sigue su versión**: `profesor.programa_version_id`, asignada al crear el caso con la versión publicada vigente. Una clave foránea compuesta obliga a que la versión sea del mismo programa que el caso.
4. **Una versión publicada no cambia de estructura**. Sí se corrigen sus textos (nombre de fases y tareas, descripción) y sus materiales, y lo ven también las profes que ya la siguen. También se puede cambiar si una tarea la valida el equipo: no mueve a nadie de fase, porque una tarea hecha y sin validar ya cuenta; solo cambia la cola de validación. En la tarea final no se puede quitar. Los cambios estructurales se preparan en una versión nueva y valen para las profes que empiecen después.
5. **Tarea extraordinaria** (`tarea.profesor_id`): una tarea para un solo caso, que aparece en su fase actual y nunca reabre una fase cerrada. Lo masivo (por programa, país o todas) crea una tarea por caso afectado; `tarea.envio_id` apunta a la primera del envío, para poder deshacerlo entero. No puede ser `es_final`.
6. **`tarea.origen_id`**: apunta a la tarea original cuando se copia una versión. Un programa nuevo creado a partir de otro lo deja vacío: es otro recorrido. Las estadísticas por tarea agrupan por `coalesce(origen_id, id)`.
7. **Archivar en vez de borrar** (`archivado_en` y `motivo_archivo` en `fase`, `tarea` y `material`). Sustituye a la columna `activo` que el ADR-005 puso en `fase` y `tarea`. Solo se borra de verdad en un borrador, donde nadie tiene progreso.
   - Lo archivado se puede recuperar. A quien ya había pasado de esa fase, lo obligatorio le llega como tarea extraordinaria, copiada con su `origen_id`, para que nadie vuelva atrás; lo opcional no, porque ya no le hace falta. A quien ya trabaja no le aparece nada.
   - Archivar la tarea final obliga a elegir la nueva en el mismo paso, y solo entre las que ninguna profe en curso ha hecho: si no, alguna pasaría a haber terminado sin que el equipo lo confirme.
8. **`novedad`**: un aviso corto para cada caso al que afecta un cambio (alta, archivo o extraordinaria), con quién lo hizo y cuándo. `leida_en` guarda cuándo pulsó la profe «Entendido»; las leídas se conservan.

## Consecuencias
- Positivas:
  - Sonia monta y mejora programas desde la app sin tocar la BBDD, y prepara un país nuevo copiando otro.
  - Las profes en curso solo ven cambios cuando Sonia lo decide, siempre con una explicación.
  - Se conserva todo el historial para las duraciones y el semáforo.
- Negativas / deuda que asumimos:
  - Todas las consultas del recorrido pasan por `profesor.programa_version_id` (#13).
  - Copiar una versión duplica sus filas de `fase`, `tarea` y `material`. A esta escala (3 programas, decenas de tareas) no importa.
  - Corregir un material de una versión publicada solo cambia esa versión.
  - Las copias extraordinarias de una tarea recuperada son independientes: reciben los materiales que se añaden, archivan o recuperan después, pero no las correcciones de texto o de enlace de la original, ni el cambio de «La valida el equipo».
  - Si el equipo deshace la validación de la tarea final, la profe deja de estar `trabajando` y lo obligatorio que se recuperó mientras tanto le sale pendiente en su fase original.
  - Mientras no haya migraciones versionadas (⏳ en `AGENTS.md`), cambiar el esquema obliga a recrear la BBDD local.
- Qué tendría que pasar para revisarla: que Sonia necesite cambiar el recorrido de todas las profes en curso a menudo (las versiones dejarían de aportar) o que haya recorridos por perfil (programa + situación).

## Cómo lo implementamos (6 PR)
Partimos la #42 en PR pequeñas para que cada una se pueda revisar sola y no bloquear a la #13:

| PR | Qué entra | Para qué |
|---|---|---|
| PR 0 (#46) | Prioridad 0: esquema, datos simulados y este ADR | Que la #13 escriba sus consultas sobre el modelo definitivo |
| PR 1 (#49) | Prioridad 1, pantalla: configuración con datos simulados y contrato `/admin` | Validar el diseño y la navegación con el equipo antes de tener API |
| PR 2 (#50) | Prioridad 1, API: endpoints `/admin` y sus tests | Que Sonia cree un país y un programa, lo monte y lo publique de verdad, sin tocar la BBDD |
| PR 3a | Prioridad 2: editar, ordenar y eliminar | Que Sonia corrija y ordene un borrador, y corrija textos y enlaces en una versión publicada |
| PR 3b | Prioridad 2: archivar, desarchivar y novedades | Quitar algo del recorrido con las profes ya dentro, con su explicación y sin perder el historial |
| PR 3c | Prioridad 3: copiar una versión o empezarla vacía, retirar un programa y tareas extraordinarias (a una profe o a muchas, con «Deshacer») | Preparar una versión o un país nuevos y añadir algo urgente a las profes que ya están dentro |

La regla de publicar (al menos una fase, ninguna fase sin tareas, una sola tarea final) vive en la API; la pantalla solo pinta lo que la API devuelve. Lo archivado cuenta como si no existiera.

## Preguntas que nos pueden hacer en la defensa
> [!question]- ¿Por qué no basta con `activo` en fase y tarea?
> Porque solo oculta: no permite preparar un borrador, no dice por qué se quitó algo y cambia el recorrido de todas a la vez.

> [!question]- ¿Y si hay que añadir algo urgente a las profes que ya están dentro?
> Para eso está la tarea extraordinaria: entra en la fase actual de cada profe afectada, con un mensaje, sin hacerla retroceder.

> [!question]- ¿Cómo no se rompe el semáforo por tarea al copiar versiones?
> Cada copia guarda `origen_id`, y las estadísticas agrupan por la tarea original.

## Relacionado
- Issue #42 (configuración del recorrido), #13 (API), #39 (semáforo por tarea), #40 y #41 (vistas).
- Modifica el [ADR-005](<ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>) (columna `activo` en `fase` y `tarea`).
- [Índice de decisiones](Decisiones.md)
