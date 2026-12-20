# Revisión QA del seed de datos simulados (#9)

Fecha: 18/12/2026 · Revisa: Joaquín (Grupo 5), con apoyo de Claude
Sobre: `db/generate_seed.py` y `db/seed.sql` (PR #17, ya en `main`) y su ADR-004.

El script cumple lo principal del #9: es reproducible (semilla 42), usa solo la librería estándar, no tiene datos reales (emails `@example.test`) y cubre todos los estados y casos sucios. Todavía no hay esquema (#2), así que **no se ha podido cargar en una BBDD**: estos puntos salen de leer el código y analizar el `seed.sql` generado.

## Bloqueantes (harán fallar la carga o chocan con lo acordado)

> Actualizado el 20/12: la PR #22 fijó en `AGENTS.md` que la BBDD va **en español**, con los valores de estado tal cual (`'llegó'`). Con eso dejan de ser problema los nombres en castellano y los estados con tilde del seed; solo hay que vigilar que el `CHECK` del esquema use exactamente los mismos valores que el seed (`'histórico'`, por ejemplo).
>
> Actualizado el 20/12 (tarde): el ADR-005 cambia los estados del caso a `activa`, `pausada`, `abandono` y `trabajando`. **`'llegó'` deja de ser un estado.** Ver el punto 8.

| # | Qué pasa | Por qué importa | Propuesta |
|---|---|---|---|
| 1 | `fecha_real` vacía en las tareas que no son hito: **287 de 761** filas de progreso. | El ADR-005 acuerda `fecha_real NOT NULL`. Con esa regla, la carga falla. | Rellenar `fecha_real` en todas las filas (en las no hito, la misma fecha que `completada_en`). |
| 2 | Inserta los `id` a mano y no reajusta los contadores de la BBDD. | Si las tablas usan `GENERATED ALWAYS AS IDENTITY`, la carga falla. Si usan `SERIAL`, la primera fila nueva desde la app chocará con un `id` repetido. | Quitar los `id` y dejar que los ponga la BBDD, o añadir `setval` al final del seed. |

## Mejoras (no rompen la carga, pero falsean la prueba)

| # | Qué pasa | Por qué importa | Propuesta |
|---|---|---|---|
| 3 | Las fechas se recortan a «ayer» cuando se pasan de hoy: **44 de 140** profes activas tienen su último avance ayer. | Profes que deberían salir **paradas** salen al día. El semáforo se prueba peor. | En vez de recortar, generar menos tareas completadas para que la última fecha caiga antes de hoy. |
| 4 | El caso «hito fuera de orden» usa `max(start_date, start_date - x)`, que siempre da `start_date`. | La fecha nunca queda antes del inicio, que era la intención. Solo queda fuera de orden respecto a las tareas anteriores. | Revisar la fórmula. |
| 5 | Las profes `histórico` tienen `completada_en` relleno. | `completada_en` es cuándo la profe marcó en la app; el histórico nunca pasó por la app. | `completada_en = NULL` cuando `origen = historico`. |
| 6 | `seed.sql` lleva fechas fijas del 18/12/2026. | El ADR-004 dice «fechas relativas a hoy», pero eso solo se cumple si se vuelve a generar. Con el tiempo, todas las profes parecerán paradas. | Generar el `seed.sql` al levantar Docker, o documentar que hay que regenerarlo. |
| 7 | Faltan los campos del ADR-005: `activo` en fase y tarea, `creado_en` en progreso, `consentimiento_en` en usuario, y ningún caso de profe con dos programas. | Si el esquema los tiene con valor por defecto, no falla; pero no se prueba el cambio de programa. | Añadir algún caso de inscripción cerrada + nueva en otro programa. |
| 8 | 30 profes tienen `profesor.estado = 'llegó'`, y el recorrido termina en «Llegada a Irlanda». | El ADR-005 (20/12) cambia el éxito: el caso se cierra como **`trabajando`** al validar la tarea hito **«Empieza a trabajar»**, porque llegar a Irlanda no es tener trabajo. `'llegó'` no estará en el `CHECK` y la carga fallará. Además, `profesor` gana la columna `estado_desde`. | 1) Añadir al final de cada programa la tarea «Empieza a trabajar» (`es_hito`, `requiere_validacion` y `es_final = true`). 2) Esas 30 profes, con `estado = 'trabajando'` y esa tarea validada. 3) Rellenar `estado_desde` en **todas** las profes: es obligatorio y no tiene valor por defecto. 4) Las profes `histórico`: validaciones firmadas por el usuario técnico «Carga histórico» (rol `staff`, inactivo) y `consentimiento_en` vacío. 5) Algún caso de `pausada` larga y de profe que vuelve tras un `abandono`, para probar las reglas del ADR-005. |
| 9 | Las fases y tareas del seed no coinciden con los hitos del CSV de Sonia («Empieza con nosotras», «Envía la solicitud al Teaching Council», «Recibe su número del Teaching Council», «Primer contacto con crèches», «Primera entrevista», «Primera oferta», «Llega a Irlanda», «Empieza a trabajar»). | Para cargar el histórico real, cada hito del CSV tiene que caer en una tarea de nuestra plantilla. Si el seed usa otro recorrido, lo que probamos con datos simulados no se parece a lo que cargaremos, y los percentiles por fase no son comparables. Los hitos del CSV son, en nuestro modelo, **tareas hito dentro de una fase**: marcan en qué paso concreto está la profe. No hace falta copiar los nombres de Sonia tal cual; podemos reorganizar el recorrido si vemos que mejora. Lo necesario es una tabla «hito del CSV → fase y tarea» y que el seed use esa misma plantilla. |

## Sobre el ADR-004
- Coincidía en número con el ADR de la revisión QA, que pasa a ser el **ADR-005**.
- No sigue la plantilla `docs/_plantillas/ADR.md` (le faltan las opciones consideradas y las preguntas de la defensa) y no estaba en el índice `Decisiones.md` (ya añadido).
