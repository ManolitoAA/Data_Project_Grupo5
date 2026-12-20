---
tipo: adr
id: ADR-005
estado: aceptada   # propuesta | aceptada | rechazada | sustituida
fecha: 2026-12-17
decisores: [Manolo, Joaquín, Rafa, Javier]
sustituye: 
sustituida-por: 
tags: [adr, bbdd, modelo-datos, qa]
---
# ADR-005 · Ajustes al modelo entidad-relación tras la revisión QA

> [!note] Cómo se aceptó
> Los cambios del 17/12 los acordó el grupo. Los **estados del caso** y los ajustes del 20/12 (`estado_desde`, `es_final`, usuario «Carga histórico», mínimo de casos del semáforo) los propuso Joaquín como QA, después de una revisión externa, y se dan por aceptados salvo que alguien los discuta en la PR del #25. Las propuestas que dependen de Sonia están en [Decisiones pendientes](<../Decisiones_pendientes.md>).

> [!summary] Decisión en una frase
> Mantenemos el modelo de 8 tablas acordado el 17/12, pero lo **endurecemos** para que la BBDD no acepte datos sin sentido: `Profesor` pasa a ser **una inscripción** (una persona puede tener varios programas a lo largo del tiempo), los pasos se **desactivan** en vez de borrarse, el caso tiene **4 estados** (`activa`, `pausada`, `abandono` y `trabajando`, que solo se pone al validar el hito «Empieza a trabajar») y se añaden restricciones de unicidad, de coherencia y de RGPD. La tabla `Evento` (historial de cambios) queda para la **fase 2**, y las reglas entre tablas las comprobará la **API**.

## Contexto
- El grupo acordó el 17/12 un modelo de 8 tablas ([ADR-003](<ADR-003 - Modelo entidad-relación del MVP.md>)): `usuario`, `profesor`, `pais`, `programa`, `fase`, `tarea`, `progreso`, `material`. Ver [Modelo de datos](<../arquitectura/Modelo de datos.html>) y [`2026-12-17-modelo-datos-profes-nomadas.md`](<../Modelo_Datos/2026-12-17-modelo-datos-profes-nomadas.md>).
- La BBDD y el Docker los construye un compañero para el Hito 1 (**21/12**). Joaquín hace de **QA**: revisa el modelo antes de que se escriba el SQL y validará la BBDD entregada.
- En la revisión salieron **12 huecos**: casos en los que la BBDD aceptaría datos incoherentes sin quejarse. El detalle de cada uno, con su prueba de QA, está en [Revisión del modelo ER](<../Modelo_Datos/revision_modelo_er.md>).
- Principio que seguimos (el mismo de [ADR-001](<ADR-001 - Tipo de base de datos.md>)): **que la integridad la garantice la BBDD** (FK, `UNIQUE`, `CHECK`) siempre que se pueda con reglas simples; lo que necesita mirar varias tablas, lo decidimos caso a caso.
- Límite de tiempo: MVP en 5 semanas. Lo que no hace falta para el 21/12 y añade complejidad, se aplaza.

## Opciones consideradas
Una tabla por cada decisión que tuvo alternativas reales.

### 1. Una profe que cambia de programa (p. ej. de Primaria a Secundaria años después)
| Opción | A favor | En contra |
|---|---|---|
| **A. `Profesor` = inscripción** (Usuario 1 – 0..N Profesor) | Cada programa es un caso con su inicio, su estado final y su progreso; no se pierde nada; los datos personales siguen solo en `Usuario`. | Hay que impedir dos casos activos a la vez (se resuelve con un UNIQUE parcial). |
| B. Cambiar `programa_id` de la ficha | Sin cambios en el modelo. | El progreso antiguo queda apuntando a tareas del programa anterior; se pierden fecha de inicio y estado final del primer caso. |
| C. Tabla N:M `profesor_programa` | Relación explícita. | Más tablas y JOINs para lo mismo que da A; el progreso tendría que colgar de la tabla intermedia. |

### 2. Quitar un paso (fase o tarea) que ya tiene progreso
| Opción | A favor | En contra |
|---|---|---|
| **A. Columna `activo` en `fase` y `tarea`** | Se oculta a las profes nuevas y el histórico se conserva; Sonia cambia el recorrido sin tocar código. | Las consultas tienen que filtrar por `activo`. |
| B. Borrar con `ON DELETE CASCADE` | Simple. | Borra el progreso histórico y estropea los percentiles. |
| C. Dejarlo como está (`ON DELETE RESTRICT`, sin `activo`) | Protege el histórico. | Un paso con progreso no se puede ni borrar ni ocultar. |

### 3. Cómo se cierra un caso con éxito
El modelo original tenía el estado `llegó`. Al revisarlo (20/12) vimos que **llegar a Irlanda no es el éxito**:
- En el CSV de Sonia, «Llega a Irlanda» y «Empieza a trabajar» son **hitos distintos** (15 y 13 profes): se puede llegar sin tener trabajo.
- Hay profes que **ya viven en Irlanda** y contratan el servicio para pasar, por ejemplo, de crèche a primaria. Para ellas «llegar» no significa nada.

Lo que busca la profe es **trabajar de profe en Irlanda en el programa que contrató**. Por eso el estado de éxito pasa a ser `trabajando`, ligado al último hito del recorrido.

| Opción | A favor | En contra |
|---|---|---|
| A. No guardar el éxito: calcularlo en una vista desde la tarea hito validada (lo elegido el 17/12 para «llegó») | Nunca contradice el progreso. | El estado guardado no diría si el caso está cerrado: `activa` seguiría puesto en quien ya trabaja, y los cierres sin éxito (`abandono`) sí se guardarían. Dos formas distintas de cerrar un caso. |
| **B. Estado `trabajando` guardado, que solo se puede poner si la tarea hito «Empieza a trabajar» está validada** | El estado dice de un vistazo si el caso está abierto o cerrado, y cómo terminó. La regla impide marcar un éxito falso. | El dato vive en dos sitios (estado y tarea validada). La regla cruza dos tablas: la comprueba la API (opción 5.B) y QA lo vigila con una consulta. |
| C. Estado escrito a mano sin regla (modelo original) | Simple. | Se puede marcar un éxito a quien no ha empezado a trabajar. |

Nombres descartados para el éxito: `llegó` (llegar no es trabajar), `finalizada` (`abandono` también finaliza; no dice si acabó bien) y `contratada` (queda entre «Primera oferta» y «Empieza a trabajar», es ambiguo).

### 4. Historial de cambios (rechazos, correcciones de fecha)
| Opción | A favor | En contra |
|---|---|---|
| A. Tabla `Evento` ya en el MVP | No se pierde ningún rechazo ni corrección. | Más trabajo para el 21/12, cuando aún no hay API que escriba en ella. |
| **B. `Evento` en la fase 2** | El MVP llega a tiempo; la tabla se añade sin rediseñar. | Mientras tanto, si el staff rechaza una tarea y la profe la vuelve a marcar, el rechazo se pierde. |
| C. Confiar en el historial de GitHub | Gratis. | GitHub guarda el historial del código, no de los datos. |

### 5. Reglas que cruzan tablas (progreso en una tarea del programa de la profe, ficha de Profesor solo para rol `profe`, validación solo por `staff`)
| Opción | A favor | En contra |
|---|---|---|
| A. Triggers en la BBDD | Imposible saltárselas. | Más difíciles de escribir, probar y explicar; el equipo no los ha visto en el máster. |
| **B. Comprobarlas en la API** | Código que el equipo domina; mensajes de error claros para la profe. | Quien escriba directo en la BBDD (el ETL del histórico) se las salta: el ETL tiene que respetarlas y QA lo comprueba con consultas. |

### 6. Derecho al olvido (RGPD)
| Opción | A favor | En contra |
|---|---|---|
| **A. Anonimizar** (nombre y email genéricos, `activo = false`) | Cumple el RGPD y el progreso sigue sirviendo para los percentiles sin identificar a nadie. | Hay que hacerlo con un proceso, no con un `DELETE`. |
| B. Borrar el usuario y su progreso | Borrado total. | Se pierden datos para la analítica; choca con `ON DELETE RESTRICT`. |

### 7. Cómo reconoce la BBDD la tarea de éxito
La regla de `trabajando` necesita saber cuál es la tarea de éxito de cada programa (hoy, «Empieza a trabajar»).

| Opción | A favor | En contra |
|---|---|---|
| A. Por su nombre (`tarea.nombre = 'Empieza a trabajar'`) | Sin columnas nuevas. | Sonia puede renombrar tareas desde el admin (es un requisito del proyecto). Si la renombra, la regla deja de encontrarla **sin avisar**: nadie podría cerrar casos con éxito y la consulta de QA daría 0 errores sin estar mirando nada. Además obliga a escribir igual el nombre en todos los programas. |
| B. La última tarea hito del programa, por orden | Sin columnas nuevas. | Si Sonia añade un paso después (por ejemplo, «Seguimiento a los 3 meses»), el éxito cambia solo, sin que nadie lo decida. |
| **C. Una marca `es_final` en la tarea** | Es explícita: la tarea de éxito es la que está marcada, se llame como se llame y esté donde esté. Sonia renombra o reordena sin romper nada, y cada programa puede tener su propia tarea de éxito. | Una columna más. «Una sola por programa» cruza dos tablas (`tarea` → `fase` → `programa`): la comprueba la API y la vigila QA con una consulta. |

## Decisión
**Cambios en el modelo para el Hito 1** (✅ acordados el 17/12; los estados del caso y `estado_desde`, revisados el 20/12):

| Tabla | Cambio | Por qué |
|---|---|---|
| `usuario` | `consentimiento_en timestamptz` | Base legal del RGPD: saber cuándo aceptó. |
| `usuario` | Email único sin distinguir mayúsculas (índice sobre `lower(email)` o `citext`) | `Ana@x.com` y `ana@x.com` son la misma persona. |
| `usuario` | Usuarios técnicos del histórico con emails ficticios (`profe1316@historico.invalid`) | Nunca datos reales para el histórico. |
| `profesor` | Se quita el `UNIQUE` de `usuario_id` (1 – 0..N) + UNIQUE parcial «un solo caso abierto (`activa` o `pausada`) por usuario» | Opción 1.A. |
| `profesor` | `estado` con `CHECK (estado IN ('activa', 'pausada', 'abandono', 'trabajando'))` | Opción 3.B. Ver [Estados del caso](#estados-del-caso). |
| `profesor` | `estado_desde date NOT NULL`, **sin valor por defecto** (fecha del último cambio de estado) | Sin ella no se sabe cuánto lleva pausada (para que caduque) ni cuándo se cerró el caso. Sin valor por defecto a propósito: quien crea o cambia un caso (la app, el ETL o el seed) tiene que decir la fecha real; un «hoy» automático pondría fechas falsas al histórico. |
| `usuario` | `consentimiento_en` **admite vacío** | Las profes del histórico nunca usaron la app ni dieron el consentimiento; las de la app lo rellenan al registrarse. |
| `usuario` | Usuario técnico **«Carga histórico»** (rol `staff`, `activo = false`) | Firma (`validada_por`) las tareas que el histórico da por validadas, como «Empieza a trabajar». Así se cumple el `CHECK` de coherencia sin inventar que una persona del staff las validó. |
| `tarea` | `es_final boolean NOT NULL DEFAULT false`: marca la **tarea de éxito** de cada programa (hoy, «Empieza a trabajar»). Una por programa: lo comprueba la API y lo vigila QA. | La regla de `trabajando` reconoce la tarea por esta marca y no por su nombre, así que Sonia puede renombrarla desde el admin sin romper nada. |
| `profesor` | `UNIQUE (codigo_historico, programa_id)` | Que el ETL no cargue dos veces la misma profe del CSV. |
| `programa` | `UNIQUE (pais_id, nombre)` | No dos «Primaria» en Irlanda. |
| `fase`, `tarea` | `activo boolean NOT NULL DEFAULT true` | Opción 2.A. |
| `tarea` | `UNIQUE (fase_id, orden)` | No dos tareas en la misma posición. |
| `progreso` | `creado_en timestamptz` | La regla del grupo es «`creado_en` en todas las tablas»; distingue cuándo pasó (`fecha_real`), cuándo lo marcó la profe (`completada_en`) y cuándo entró la fila (`creado_en`). |
| `progreso` | `fecha_real NOT NULL` (en la app, por defecto hoy) | Sin fecha no hay duraciones. |
| `progreso` | `CHECK` de coherencia: `validada`/`rechazada` exigen `validada_por` y `validada_en`; `completada` los deja vacíos | Que no haya validaciones a medias. |

### Estados del caso
Cada fila de `profesor` es un caso (una profe en un programa). **`activa` y `pausada` son casos abiertos; `abandono` y `trabajando` son cierres.** Las métricas del reto (cuánto dura cada fase, cuántas acaban trabajando) salen de comparar esos dos cierres.

| Estado | Qué significa | Cuándo entra y quién lo pone | Puede pasar a | Semáforo |
|---|---|---|---|---|
| `activa` | Está haciendo su recorrido con Profes Nómadas. | Al darse de alta en el programa (hito «Empieza con nosotras»). Automático. | `pausada`, `abandono`, `trabajando` | Sí: normal, lenta (más días que el p75 de esa fase) o parada (más que el p90). Se calcula cada día; no son estados. |
| `pausada` | Ha parado por decisión propia y **lo ha avisado** (oposiciones, embarazo, motivos personales). Piensa volver. | Lo pone el equipo cuando ella avisa. | `activa` (vuelve) o `abandono` (si caduca) | No: así no sale como parada sin serlo. |
| `abandono` | Lo deja: lo dice ella o deja de responder. **Cierre sin éxito.** | Lo pone el equipo a mano, después de un rojo del semáforo y de intentar contactarla. Nunca automático. | `activa`, si vuelve al **mismo** programa (se reabre el caso) | No |
| `trabajando` | Ha empezado a trabajar de profe en Irlanda en el programa que contrató. **Cierre con éxito.** | Lo pone el equipo al validar la tarea de éxito del programa (`es_final`, hoy «Empieza a trabajar»). La API no deja ponerlo sin esa validación. | Ninguno: es final. | No |

Reglas que completan la tabla (**propuestas pendientes de validar con Sonia**, ver [Decisiones pendientes](<../Decisiones_pendientes.md>)):
- **El éxito es empezar a trabajar.** «Llega a Irlanda» es un hito intermedio. Para quien ya vive en Irlanda esa tarea no aplica y no cuenta como retraso (`obligatoria = false`).
- **Una `pausada` caduca:** si pasa más de **6 meses** pausada (según `estado_desde`), el equipo la pasa a `abandono`.
- **Volver tras un `abandono`:** al mismo programa, se reabre el caso (vuelve a `activa`); a otro programa, se abre un caso nuevo (otra fila de `profesor`, opción 1.A).
- **Mínimo de casos para el semáforo:** el p75 y el p90 de una fase solo se usan si hay al menos **20 profes** que la hayan terminado. Por debajo no se pinta color (o se usa el dato de todo el programa). En el CSV, solo 13 profes llegan a «Empieza a trabajar»: un p90 con 13 datos no es fiable.
- **Profes del histórico sin hito final** (44 en el CSV solo tienen «Empieza con nosotras»): no se crea un quinto estado. Supuesto: si no tiene hitos en más de 12 meses, se carga como `abandono`. Se distinguen por `origen = 'histórico'` y por no tener el hito final, así que las métricas pueden calcularse con ellas y sin ellas. Si Sonia sabe que alguna trabaja, se corrige.

#### Ejemplo: el caso de una profe, de principio a fin
Profe ficticia **PN-0042**, en España, contrata **Primaria**. Supongamos que en «Papeles» el p75 es de 35 días y el p90, de 60.

| Fecha | Qué pasa | `estado` | Semáforo |
|---|---|---|---|
| 10/01 | Paga y empieza (hito «Empieza con nosotras»). | `activa` (desde 10/01) | 🟢 normal |
| 20/02 | Lleva 41 días en «Papeles» sin terminar. | `activa` | 🟠 lenta (más que el p75) |
| 01/03 | Avisa de que se presenta a oposiciones en España y para unos meses. | `pausada` (desde 01/03) | sin color: no se la llama |
| 15/06 | Suspende, retoma el proceso y envía la solicitud al Teaching Council. | `activa` (desde 15/06) | 🟢 normal |
| 10/09 | Primera entrevista y primera oferta. | `activa` | 🟢 |
| 20/09 | Llega a Irlanda. El staff valida la tarea, pero aún no trabaja. | `activa` | 🟢 |
| 01/10 | Empieza a trabajar. El staff valida «Empieza a trabajar» y el caso se cierra. | `trabajando` (desde 01/10) | — |

Otros finales posibles del mismo caso:
- Si en marzo no hubiera avisado y llevase 65 días sin avanzar: 🔴 parada. El equipo la llama; si no contesta, la pasa a `abandono`.
- Si siguiese `pausada` el 01/09 (6 meses): el equipo la pasa a `abandono`.
- Si en 2028 vuelve para hacer **Secundaria**: se abre un caso nuevo, `activa`, y el de Primaria queda como estaba.
- Si ya viviese en Irlanda (por ejemplo, trabajando en una crèche): el recorrido es el mismo, pero «Llega a Irlanda» no aplica; su éxito también es `trabajando` cuando empiece en Primaria.

**Fuera del Hito 1:**
- ⏭️ Tabla `Evento`: fase 2 (opción 4.B).
- 🔧 Reglas entre tablas: en la API cuando se construya (opción 5.B). Mientras tanto, QA las vigila con las consultas de [la revisión](<../Modelo_Datos/revision_modelo_er.md>), que deben devolver 0 filas.

**Nombres en la BBDD:** desde la PR #22 (19/12), `AGENTS.md` fija que tablas, columnas y valores de estado van **en español**, tal como en el modelo de datos. Los nombres de este ADR se usan tal cual en el SQL.

**Fuente de los nombres:** este ADR y el [diagrama ER](<../Modelo_Datos/modelo_er.svg>) son la referencia del esquema (`AGENTS.md`, §4). El [Modelo de datos](<../arquitectura/Modelo de datos.html>) recoge el modelo del 17/12, con un aviso. **Pendiente:** el seed del #9 (`db/generate_seed.py`) aún marca a 30 profes como `'llegó'`; ver [QA del seed](<../Modelo_Datos/qa_seed.md>), punto 8.

## Consecuencias
- Positivas:
  - La BBDD rechaza sola la mayoría de datos incoherentes: menos limpieza después y percentiles más fiables.
  - El modelo aguanta casos reales (cambio de programa, pasos que Sonia retira) sin rediseñar.
  - Cada cambio tiene su prueba de QA, así que se puede comprobar que la BBDD entregada lo cumple.
  - El RGPD queda cubierto en lo básico: consentimiento, seudonimización y derecho al olvido.
- Negativas / deuda que asumimos:
  - Sin `Evento`, en el MVP se pierde el rastro de un rechazo cuando la profe vuelve a marcar la tarea.
  - Las reglas entre tablas dependen de la API y del ETL; hasta que exista la API, solo las vigilan las consultas de QA.
  - Las consultas de la app tienen que filtrar por `activo` en fases y tareas.
  - El éxito (`trabajando`) se guarda en dos sitios: el estado y la tarea hito validada. Lo protege la regla de la API y QA lo vigila con una consulta.
  - Sin `Evento` no se sabe cuánto tiempo estuvo pausada en total: al volver, los días en la fase incluyen la pausa hasta la fase 2.
  - Las 44 profes del histórico sin hito final se cargan como `abandono` por un supuesto: pueden inflar los abandonos.
  - Al reabrir un `abandono` (vuelve al mismo programa), sin `Evento` se pierde que lo hubo: las métricas contarán menos abandonos de los reales hasta la fase 2.
  - Con pocos datos por fase, el semáforo no pinta color hasta tener 20 casos.
- Qué tendría que pasar para revisarla:
  - Que Sonia necesite auditar quién cambió qué: adelantar `Evento`.
  - Que se escriba en la BBDD desde más sitios que la API y el ETL: pasar las reglas entre tablas a triggers.
  - Que Sonia diga que el éxito es otro hito (por ejemplo, la primera oferta): cambia la tarea hito, no los estados.
  - Que Sonia necesite distinguir cómo se cerró un abandono (lo deja ella o lo cierra la empresa): añadir `motivo_cierre`, no un estado nuevo.

## Preguntas que nos pueden hacer en la defensa
> [!question]- ¿Por qué `Profesor` no es simplemente la persona?
> Porque una misma persona puede hacer Primaria y, años después, Secundaria. Si fuese la persona, habría que sobrescribir su programa y perderíamos el primer caso. Como inscripción, cada programa tiene su inicio, su final y su progreso, y los datos personales siguen en una sola fila de `usuario`.

> [!question]- ¿Por qué no se borra un paso que Sonia ya no quiere?
> Porque ya tiene progreso de profes anteriores, y ese histórico alimenta los percentiles. Se marca como inactivo: desaparece para las profes nuevas y el histórico se queda.

> [!question]- ¿Por qué el éxito es «trabajando» y no «llegó»?
> Porque llegar a Irlanda no es lo que busca la profe: en el histórico de Sonia, «Llega a Irlanda» y «Empieza a trabajar» son hitos distintos, y hay profes que ya viven allí y contratan para cambiar de programa. El éxito es empezar a trabajar en el programa contratado.

> [!question]- Si el estado y la tarea validada dicen lo mismo, ¿no pueden contradecirse?
> La API solo deja poner `trabajando` si la tarea «Empieza a trabajar» está validada por el staff, y QA lo comprueba con una consulta que debe devolver cero filas. Lo guardamos como estado para que el caso diga de un vistazo si está abierto o cerrado, y cómo terminó.

> [!question]- ¿Por qué no hay un estado «lenta» o «parada»?
> Porque no los decide nadie: se calculan cada día comparando los días que lleva en la fase con el p75 y el p90 del resto. Si fuesen estados, habría que actualizarlos a mano y se quedarían desfasados.

> [!question]- ¿Por qué no guardáis el historial de cambios?
> Está diseñado (tabla `Evento`), pero lo dejamos para la fase 2 para llegar al MVP. Asumimos que, hasta entonces, un rechazo se pierde si la profe vuelve a marcar la tarea.

> [!question]- Si las reglas están en la API, ¿no se las puede saltar alguien?
> Solo quien escriba directo en la BBDD, que en el MVP es el ETL del histórico. Por eso el ETL respeta las mismas reglas y QA lo comprueba con consultas que deben devolver cero filas.

> [!question]- ¿Cómo sabe la BBDD cuál es la tarea de éxito?
> Por la marca `es_final`, no por el nombre. Sonia puede renombrar o reordenar tareas desde el admin, así que depender del nombre o de la posición rompería la regla sin que nadie se enterase.

> [!question]- ¿Cómo cumplís el RGPD si no podéis borrar usuarios?
> Anonimizamos: se sustituyen nombre y email por valores genéricos. La persona deja de ser identificable y su progreso sigue sirviendo, sin nombre, para las estadísticas.

## Relacionado
- [Revisión del modelo ER (QA)](<../Modelo_Datos/revision_modelo_er.md>): los 12 puntos con su prueba de QA
- [Modelo de datos](<../arquitectura/Modelo de datos.html>) · [`2026-12-17-modelo-datos-profes-nomadas.md`](<../Modelo_Datos/2026-12-17-modelo-datos-profes-nomadas.md>)
- [Diagrama ER con estos ajustes](<../Modelo_Datos/modelo_er.svg>)
- [ADR-003 · Modelo entidad-relación del MVP](<ADR-003 - Modelo entidad-relación del MVP.md>): el modelo de partida
- [ADR-001 · Tipo de base de datos](<ADR-001 - Tipo de base de datos.md>) · [ADR-002 · Base de datos en Docker en local y Cloud SQL con Terraform](<ADR-002 - Base de datos en Docker en local y Cloud SQL con Terraform.md>)
- [Decisiones pendientes](<../Decisiones_pendientes.md>): las propuestas de este ADR que hay que validar con Sonia (estados, hito de éxito, caducidad de la pausa, histórico sin final) y a qué programa va cada profe de primaria/secundaria
- [Índice de decisiones](Decisiones.md)
