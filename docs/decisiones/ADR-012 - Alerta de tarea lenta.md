---
tipo: adr
id: ADR-012
estado: propuesta   # propuesta | aceptada | rechazada | sustituida
fecha: 2026-12-27
decisores: [Rafa]
sustituye: ADR-008
sustituida-por: 
tags: [adr, semaforo, analitica]
---
# ADR-012 · Alerta de tarea lenta: el semáforo se calcula por tarea

> [!summary] Decisión en una frase
> El semáforo compara, **tarea a tarea**, los días que lleva la profe con el **p75 y el p90 de lo que tardaron las que ya la hicieron**, y la fase y el recorrido toman el color de su **peor tarea pendiente**, porque el equipo necesita saber en qué se ha atascado y no solo que va lenta.

## Contexto
- En la tutoría del 22/12, Pedro pidió avisar al equipo cuando una profe lleva en una tarea más tiempo de lo habitual («hagámosle seguimiento»).
- El [ADR-008](<ADR-008 - Regla del semaforo.md>) lo mide por **fase**: dice que una profe va lenta, pero no en qué. El equipo acordó que este ADR lo sustituya.
- Lo que sigue valiendo del ADR-008 es el porqué de los percentiles (frente a la media o a días fijos) y los nombres **Normal, Más lento y Parado**.
- Restricciones:
  - Varias tareas de una fase se hacen a la vez (título, guías docentes y C1), y no sabemos cuándo empieza cada una: `progreso` solo guarda cuándo se termina.
  - Hay pocos datos: el histórico de Sonia trae los hitos, no todas las tareas.
  - Los recorridos tienen versiones y tareas extraordinarias ([ADR-010](<ADR-010 - Versiones del recorrido.md>)).

## La regla
1. **Desde cuándo se cuenta:** desde que empezó la **fase** de la tarea, con la misma fecha que ya usa el recorrido (`startedAt`). Si la profe pasó de fase porque se **archivó** lo que le faltaba (la tarea o la fase entera), la fase nueva empieza el día del archivo. Vale igual para su recorrido y para el histórico.
2. **Lo habitual:** los días que tardaron en esa tarea las profes del mismo programa que ya la hicieron, contados igual. De ahí salen el p75 y el p90.
3. **Color de una tarea pendiente** de la fase actual:
   - hasta el p75: **Normal** (`on_track`);
   - más del p75: **Más lento** (`slow`);
   - más del p90: **Parado** (`stalled`).
4. **Mínimo de 20 casos** por tarea, como en el ADR-005. Con menos no hay color y la tarea no cuenta en el consolidado.
5. **Color de la fase y del recorrido:** el de su peor tarea pendiente con color. Si ninguna tiene color, no hay semáforo.
6. **Lo que espera al equipo no cuenta:** si la profe ya ha marcado la tarea, no sale como lenta aunque falte validarla. Si se la rechazan, vuelve a contar **sin los días que esperó la revisión** (de `fecha_real` a `validada_en`): si entrega el día 40 y se la rechazamos el 61, ese día lleva 40, no 61.
7. **Solo casos `activa`** (ADR-005) y solo tareas obligatorias. Las extraordinarias, opcionales y archivadas no dan aviso.
8. **Qué histórico no se usa:** fechas con `fiabilidad = baja`, fechas anteriores al inicio de la fase y tareas de fases que la profe aún no había empezado.
9. **Versiones:** la copia de una tarea en otra versión comparte la historia de la original (`tarea.origen_id`).

En pantalla se cuenta sin estadística: «3 de cada 4 profes la hacen antes» y «9 de cada 10 la hacen antes».

## Opciones consideradas
### Desde cuándo se cuenta
| Opción | A favor | En contra |
|---|---|---|
| **A. Desde el inicio de la fase** (elegida) | No supone ningún orden entre tareas. Reutiliza una fecha que ya existe. | Los días de una tarea incluyen lo que tardó en las otras de su fase. |
| B. Desde la tarea anterior | Mide mejor cada paso si van en fila. | Supone que se hacen en orden: si hace el C1 antes que el título, los días salen mal. |
| C. Guardar cuándo empieza cada tarea | Sería el dato exacto. | Pide otro clic a la profe y el histórico no lo tiene. |

Con los datos simulados, A y B dan casi los mismos avisos (57 y 53 profes, en una primera prueba que aún incluía las fechas poco fiables), así que gana la que no supone un orden.

### Cuántos casos hacen falta
141 profes activas del seed, a 24/12/2026:

| Mínimo | Normal | Más lento | Parado | Sin color |
|---|---|---|---|---|
| 10 | 75 | 19 | 47 | 0 |
| 15 | 69 | 17 | 47 | 8 |
| **20** (elegido) | 61 | 13 | 45 | 22 |
| 30 | 46 | 15 | 31 | 49 |

Con 10 casos, el p90 depende de una sola profe. Con 20 se mantiene el criterio del ADR-005. La regla anterior, por fase y también con 20, dejaba sin color a 52: una tarea junta casos antes que una fase entera.

### Cómo se consolida
| Opción | A favor | En contra |
|---|---|---|
| **Peor tarea pendiente** (elegida) | Se explica sola: «va lenta por el C1». Un atasco no queda tapado. | Con muchas tareas es más fácil tener alguna en rojo. |
| Media o mayoría de las tareas | Menos avisos. | Una tarea parada se diluye entre las que van bien, justo lo que Pedro quiere evitar. |

## Alternativa sin dependencia
No se añade ninguna. Los percentiles salen de `statistics.quantiles` (librería estándar), que da lo mismo que `percentile_cont` de PostgreSQL.

Se calcula en Python y no en SQL para que la fecha de inicio de cada fase salga de la **misma función** que usa el recorrido (`with_phase_states`). En SQL habría que escribir esa regla dos veces.

## Decisión
La regla descrita arriba, en un solo sitio: `src/backend/app/pace.py`. La alerta sale en la vista del equipo (lista y ficha) con el nombre de la tarea que frena a la profe (`slowTaskName`). Los tres números (75, 90 y 20) son constantes con nombre, para ajustarlos tras hablar con Sonia.

## Consecuencias
- Positivas:
  - El equipo ve qué tarea frena a cada profe.
  - Hay más profes con color que con la regla por fase.
  - No castiga a la profe por lo que tarde el equipo en validar.
- Negativas / deuda que asumimos:
  - Al principio, con el histórico de Sonia, las tareas que no son hitos saldrán sin color hasta juntar 20 casos en la app.
  - Los umbrales suben si el proceso empeora para todas: compara con las demás profes, no con un objetivo.
  - Solo se descuenta la espera del último rechazo mientras la tarea sigue rechazada. Al reenviarla se borran las fechas de la entrega anterior (`progreso` guarda una sola fila por tarea), así que en el histórico, y si se rechaza otra vez, esa primera espera cuenta como días de la profe.
  - Los días en pausa cuentan, porque no se guarda cuánto duró cada pausa (ADR-005).
  - Se recalcula en cada petición. El histórico se lee una sola vez para todas las profes: con el seed, la lista del equipo (151 casos) tarda unos 0,3 s y la ficha menos de 0,1 s. Si crece mucho, habría que guardar los umbrales.
- Qué tendría que pasar para revisarla:
  - Sonia dice que hay demasiados avisos o que faltan.
  - Se guarda la fecha en que empieza cada tarea.

## Pendiente de validar con Sonia
- ¿Le cuadran los dos avisos, o prefiere más o menos?
- ¿Hay tareas con esperas largas en las que no quiere aviso (por ejemplo, el número del Teaching Council)?

## Preguntas que nos pueden hacer en la defensa
> [!question]- ¿Por qué por tarea y no por fase?
> Porque «lleva mucho en Papeles» no dice qué hacer, y «lleva mucho con el C1» sí.

> [!question]- ¿Por qué contáis desde el inicio de la fase?
> Porque sabemos cuándo se termina una tarea, no cuándo se empieza, y varias se hacen a la vez. Como el histórico se mide igual, la comparación es justa.

> [!question]- ¿Y una tarea nueva?
> No tiene color hasta que la hayan hecho 20 profes. Preferimos no avisar a avisar mal.

> [!question]- ¿Y si la profe ya ha entregado y el equipo tarda en validar?
> No sale como lenta. Esa espera se ve en la cola de pendientes de validar.

## Relacionado
- [ADR-008](<ADR-008 - Regla del semaforo.md>) (sustituido) · [ADR-005](<ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>) estados y mínimo de casos · [ADR-010](<ADR-010 - Versiones del recorrido.md>) versiones · [ADR-011](<ADR-011 - Acceso a datos de la API con SQL directo.md>) SQL directo
- Issues #39 (esta), #13 (API) y #41 (vista del equipo)
- [Índice de decisiones](Decisiones.md)
