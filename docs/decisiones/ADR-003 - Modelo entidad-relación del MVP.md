---
tipo: adr
id: ADR-003
estado: aceptada   # propuesta | aceptada | rechazada | sustituida
fecha: 2026-12-17
decisores: [Manolo, Joaquín, Rafa, Javier]
sustituye: 
sustituida-por: 
tags: [adr, bbdd, modelo-datos]
---
# ADR-003 · Modelo entidad-relación del MVP

> [!summary] Decisión en una frase
> El MVP usa **8 tablas** en dos ramas que se cruzan: la **plantilla del recorrido** (País → Programa → Fase → Tarea) y las **personas** (Usuario → Profesor), unidas por **Progreso**, que guarda las fechas de las que salen las duraciones y los percentiles. Así Sonia cambia el recorrido sin tocar código, y la analítica trabaja con ids, sin ver datos personales.

> [!note] Ajustado por [ADR-005](<ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>)
> La revisión QA del mismo día cambió algunos puntos (sobre todo, Usuario 1 – 0..N Profesor). Este ADR recoge el modelo tal como se acordó en la reunión.

## Contexto
- Sonia quiere un seguimiento «tipo paquete DHL»: la **pantalla de la profe** (ve y marca sus pasos), el **panel del equipo** (en qué paso va cada profe y si va normal, lenta (>p75) o parada (>p90)) y los **datos detrás** (limpiar el histórico y calcular cuánto dura cada paso).
- Requisitos que condicionan el modelo: añadir países y programas **sin tocar código**, mantenible por un equipo no técnico, **RGPD**, y subir y descargar archivos en el MVP.
- [ADR-001](<ADR-001 - Tipo de base de datos.md>) fija PostgreSQL, y [ADR-002](<ADR-002 - Base de datos en Docker en local y Cloud SQL con Terraform.md>), dónde corre. Faltaba decidir **qué tablas** tiene.
- Datos de muestra (CSV del histórico): 120 profes y 320 filas. **Cada fila es un hito con fecha**, y las duraciones se calculan entre hitos. Casos difíciles: 44 profes con solo «Empieza», 5 con hitos fuera de orden y 43 filas con fiabilidad media o baja.
- Hito 1 (**21/12**): modelo de datos y BBDD en Docker con datos simulados.

### Cómo llegamos al modelo
1. **Punto de partida: un UML de Manolo.** Era muy grande y ya venía con todo relacionado, así que costaba entenderlo y discutirlo.
2. **Primero las entidades, sin relaciones.** Decidimos empezar de cero por las entidades: cuáles necesita el MVP y cuáles no.
3. **Iteraciones en el [whiteboard de discovery](https://claude.ai/artifact/Mdv1D9X36waaxFguxKyUja)** (solo lo abren las personas invitadas). Fuimos añadiendo y quitando entidades. Cada uno se tomó un tiempo para pensarlo por su cuenta y luego lo discutimos en grupo.
4. **Feedback de un agente de Claude.** Con un consenso general sobre las entidades, le pedimos una revisión.
5. **Relaciones al final.** Con acuerdo total sobre las entidades del MVP, definimos las relaciones, los atributos y las restricciones.

Separar «qué entidades» de «cómo se relacionan» permitió discutir una cosa cada vez, y por eso cada decisión de abajo tiene una alternativa descartada.

## Opciones consideradas
Una fila por decisión: lo que elegimos y lo que descartamos.

| # | Tema | Elegido | Descartado | Por qué |
|---|---|---|---|---|
| 1 | Recorrido y avance | **Plantilla separada del avance**: unas tablas dicen qué pasos existen; otras, por dónde va cada profe | Guardar los pasos dentro de cada profe | El admin cambia países, programas o tareas sin tocar código ni los datos de las profes. |
| 2 | Niveles del recorrido | **Fase → Tarea** | Fase → Subfase → Tarea | La subfase solo agrupaba tareas, y eso ya lo hace la fase. Es lo mismo que el prototipo de Sonia (fase + checklist). |
| 3 | Hitos | **Atributo `tarea.es_hito`** | Tabla `Hito` aparte | Las duraciones se calculan entre tareas que son hito; no hace falta otra tabla. |
| 4 | Dónde cuelga Progreso | **Solo de Tarea**; la fase se deduce por `tarea.fase_id` | `fase_id` también en Progreso | Guardar la fase dos veces permitiría que se contradijera. |
| 5 | Fechas del avance | **Dos fechas + fiabilidad**: `fecha_real` (cuándo pasó) y `completada_en` (cuándo se marcó) | Una sola fecha | La profe puede marcar hoy algo que pasó hace una semana. La fiabilidad conserva la calidad del dato histórico. |
| 6 | Tareas pendientes | **Fila en Progreso solo cuando pasa algo** (sin fila = pendiente) | Crear todas las tareas como pendientes al dar de alta a la profe | Evita miles de filas vacías. |
| 7 | Logins y roles | **Un login para todos**: datos personales solo en `Usuario`; Usuario 1 – 0..1 Profesor; admin es un rol | Tablas `Staff` y `Admin` separadas; profes sin email | Un solo sitio con datos personales (seudonimización, RGPD). El staff no tiene ficha de Profesor; Sonia y su empleada comparten rol. |
| 8 | Ciudad | **Texto opcional en Profesor** | Tabla `Ciudad` con FK | Te inscribes para un país; la ciudad (guardería, vivienda) se conoce al final. |
| 9 | Archivos y vídeos | **Bucket de Cloud Storage**; `Material` guarda la ruta y el vídeo es un `tipo` más | Tablas `Video` y `Material` separadas; archivos dentro de la BBDD | La BBDD no está hecha para guardar archivos grandes; un solo `Material` con tipo es más simple. |
| 10 | Percentiles (p50/p75/p90) | **Vista SQL** sobre Progreso | Tabla de benchmarks | Una tabla se quedaría desactualizada; la vista se calcula siempre con los datos del momento. |
| 11 | Historial de cambios | **Fuera del MVP** (tabla `Evento` en la fase 2) | Usar GitHub como historial | GitHub guarda el historial del código, no de los datos. |

## Decisión
**8 tablas**, en cuatro grupos:

| Grupo | Tablas | Para qué |
|---|---|---|
| Plantilla del recorrido | `pais`, `programa`, `fase`, `tarea` | Qué pasos existen en cada programa y en qué orden. |
| Personas | `usuario`, `profesor` | Quién entra a la app y qué profe sigue qué programa. |
| Avance | `progreso` | Qué tarea completó cada profe, cuándo y con qué fiabilidad; quién la validó. |
| Contenido | `material` | Vídeos, PDF e imágenes de apoyo de cada tarea (ruta en Cloud Storage). |

Relaciones:
- País 1 – N Programa · Programa 1 – N Fase · Fase 1 – N Tarea
- Programa 1 – N Profesor · Usuario 1 – 0..1 Profesor
- Profesor 1 – N Progreso · Tarea 1 – N Progreso · Usuario (staff) 1 – N Progreso validado
- Tarea 1 – N Material · Usuario 1 – N Material subido

Restricciones:
- `UNIQUE` en `usuario.email`, `pais.codigo`, `pais.nombre`, `(fase.programa_id, fase.orden)`, `(progreso.profesor_id, progreso.tarea_id)` y `profesor.usuario_id`.
- Estados, roles, tipos y fiabilidad, como `CHECK`.
- FK con `ON DELETE RESTRICT`, para no perder histórico.
- `creado_en` con `DEFAULT now()` en todas las tablas.

Diagrama y atributos: [Modelo de datos](<../arquitectura/Modelo de datos.html>) y [`2026-12-17-modelo-datos-profes-nomadas.md`](<../Modelo_Datos/2026-12-17-modelo-datos-profes-nomadas.md>).

**Fuera del MVP (fase 2):**
- `Evento` (registro de cambios).
- `Documento` (archivos que sube la profe).
- Captación: `Lead` y vídeo de captación.
- «Mi aula» completa, con `MaterialVisto`.
- `EstanciaFase` (se puede derivar de Progreso).
- `Perfil`, versiones de programa y biblioteca de pasos.

## Consecuencias
- Positivas:
  - Sonia añade países, programas, fases y tareas con un `INSERT`, sin migraciones ni código.
  - Las duraciones y los percentiles salen de una sola tabla (Progreso) con SQL directo.
  - Los datos personales viven solo en `Usuario`; el resto trabaja con ids.
  - El histórico del CSV encaja tal cual: cada hito pasa a ser una tarea con `es_hito = true`, y cada fila, un Progreso con su `fecha_real` y su `fiabilidad`.
- Negativas / deuda que asumimos:
  - Sin `Evento`, no queda rastro de quién cambió qué ni de los rechazos que se corrigen.
  - Con Usuario 1 – 0..1 Profesor, cada profe del histórico necesita un usuario técnico, y una persona no puede repetir en otro programa. Lo corrige el [ADR-005](<ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>).
  - Quedaron preguntas abiertas que cambian alguna regla: lista exacta de estados, qué tarea define «llegó», primaria y secundaria juntas en el CSV, y qué hacer con hitos fuera de orden o poco fiables. Ver `docs/Decisiones_pendientes.md`.
- Qué tendría que pasar para revisarla:
  - Que Sonia necesite un nivel más entre fase y tarea: volver a valorar la Subfase.
  - Que el recorrido cambie según el perfil de la profe: añadir `Perfil` o versiones de programa.
  - Que haya que auditar los cambios: adelantar `Evento`.

## Preguntas que nos pueden hacer en la defensa
> [!question]- ¿Cómo añade Sonia un país o un paso nuevo sin programadores?
> El recorrido son filas de las tablas de plantilla. Un paso nuevo es una fila en `tarea`, que se crea desde el admin: no cambia el esquema ni el código.

> [!question]- ¿Por qué Progreso no tiene una fila por cada tarea desde el principio?
> Porque con muchas profes serían miles de filas vacías. Si no hay fila, la tarea está pendiente; la fila aparece cuando la profe la marca.

> [!question]- ¿Por qué dos fechas?
> Porque no es lo mismo cuándo pasó una cosa que cuándo la apuntó la profe. Para las duraciones usamos la fecha real.

> [!question]- ¿Dónde se calculan los percentiles?
> En una vista SQL sobre Progreso. Si los guardáramos en una tabla, se quedarían desactualizados con cada nuevo avance.

> [!question]- ¿Dónde están los vídeos?
> En un bucket de Cloud Storage. La BBDD solo guarda la ruta y el tipo (vídeo, PDF o imagen).

> [!question]- ¿Cómo protegéis los datos personales?
> Nombre y email están solo en `Usuario`. Progreso, percentiles y panel trabajan con ids. El histórico ya llega seudonimizado («Profe 1316»).

## Relacionado
- [ADR-001 · Tipo de base de datos](<ADR-001 - Tipo de base de datos.md>) · [ADR-002 · Base de datos en Docker en local y Cloud SQL con Terraform](<ADR-002 - Base de datos en Docker en local y Cloud SQL con Terraform.md>)
- [ADR-005 · Ajustes al modelo entidad-relación tras la revisión QA](<ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>)
- [Modelo de datos](<../arquitectura/Modelo de datos.html>) · [`2026-12-17-modelo-datos-profes-nomadas.md`](<../Modelo_Datos/2026-12-17-modelo-datos-profes-nomadas.md>)
- [Diagrama ER final](<../Modelo_Datos/modelo_er.svg>) (incluye los ajustes del ADR-005) · [Whiteboard de discovery](https://claude.ai/artifact/Mdv1D9X36waaxFguxKyUja)
- [Índice de decisiones](Decisiones.md)
