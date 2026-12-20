# Decisiones pendientes del modelo de datos

Preguntas abiertas que cambian cómo se construyen las tablas. Hay que cerrarlas **antes** de crear la BBDD (#2) y generar los datos simulados (#9).

- Modelo de datos: https://claude.ai/artifact/Do4Vgk5afLtGqcsLAJhGc6
- ⚠️ Las que dependen de Sonia, preguntarlas pronto: el último contacto es el **14/01**.

| # | Pregunta | Por qué importa | Quién decide | Estado |
|---|---|---|---|---|
| 1 | **Profes del histórico sin usuario.** Cada `profesor` tiene un `usuario` (relación 1–0..1). Las 120 profes del CSV nunca entrarán a la app. ¿Les creamos un usuario técnico inactivo o dejamos `usuario_id` vacío? | Define si `profesor.usuario_id` admite `NULL`. | Equipo | 🟡 propuesta en el ADR-005: usuarios técnicos con emails ficticios, y un usuario «Carga histórico» que firma las validaciones del CSV · la revisión QA ([ADR-005](<decisiones/ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>), 17/12) cambia la relación a **1–0..N** (Profesor = inscripción) y propone usuarios técnicos con emails ficticios (`profe1316@historico.invalid`) |
| 2 | **Lista de estados.** Propuesta (20/12, [ADR-005](<decisiones/ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>), con la definición de cada uno y un ejemplo): `profesor.estado` = `activa`, `pausada`, `abandono`, `trabajando`. «Lenta» y «parada» no son estados: los calcula el semáforo. En `progreso.estado`: ¿bastan `completada`, `validada`, `rechazada`? | Define los `CHECK` de la BBDD y la regla del semáforo. | Equipo + Sonia | 🟡 propuesta: validar con Sonia (preguntas S1-S6) |
| 3 | **Cuándo termina un caso con éxito.** Propuesta: cuando el staff valida la tarea hito **«Empieza a trabajar»** del programa contratado (estado `trabajando`). «Llega a Irlanda» es un hito intermedio: en el CSV son pasos distintos, y hay profes que ya viven allí. | Es la métrica principal del reto. | Sonia | 🟡 propuesta: validar con Sonia (S1, S2) |
| 4 | **Primaria y Secundaria juntas en el CSV.** En la app son dos programas. ¿A cuál asignamos cada profe histórica? | Sin esto no se puede cargar el histórico. | Sonia | ⏳ abierta |
| 5 | **Datos fuera de orden o poco fiables.** 5 profes con hitos fuera de orden y filas dudosas en el CSV: 6 con fiabilidad baja y 37 con media (43 en total). ¿Se cargan, se cargan con `fiabilidad = baja` o se descartan? | Afecta a los percentiles p75/p90 del semáforo. | Equipo | ⏳ abierta |
| 6 | **Profes del histórico sin hito final.** 44 profes del CSV solo tienen «Empieza con nosotras». Propuesta: no crear un quinto estado; si no tienen hitos en más de 12 meses, se cargan como `abandono` (se distinguen por `origen = 'histórico'` y por no tener hito final). | Si se cargan mal, inflan o esconden abandonos y cambian las métricas. | Equipo + Sonia | 🟡 propuesta: validar con Sonia (S5) |

## Preguntas para validar con Sonia
Le llevamos **propuestas con su supuesto**, no preguntas abiertas: que confirme o corrija. Detalle y ejemplo en el [ADR-005, Estados del caso](<decisiones/ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md#estados-del-caso>).

| # | Propuesta que le hacemos | Supuesto si no responde | Respuesta |
|---|---|---|---|
| S1 | El caso termina con éxito cuando la profe **empieza a trabajar** en Irlanda en el programa que contrató, no cuando llega. ¿O para vosotras el éxito es la primera oferta? | Empieza a trabajar. | ⏳ |
| S2 | ¿Cómo comprobáis que ha empezado a trabajar (contrato, mensaje de la profe, otra cosa)? Es lo que valida el staff. | Lo confirma la profe y el staff lo valida. | ⏳ |
| S3 | Para quien ya vive en Irlanda (p. ej. de crèche a primaria), la tarea «Llega a Irlanda» no aplica. ¿El resto del recorrido es igual? | Igual, sin esa tarea. | ⏳ |
| S4 | Una profe `pausada` que pasa **6 meses** sin volver se da por `abandono`. ¿Os parece bien el plazo? | 6 meses. | ⏳ |
| S5 | Las profes del histórico sin ningún hito en más de **12 meses** se cuentan como `abandono`. ¿Sabéis si alguna de ellas trabaja? | `abandono`. | ⏳ |
| S6 | A quien no contesta, el equipo la marca como `abandono` a mano tras intentar contactarla. ¿Cuántos intentos o cuántos días esperáis? Si vuelve al mismo programa, se reabre su caso; si cambia de programa, se abre uno nuevo. | 3 intentos en 2 semanas. | ⏳ |

## Cómo cerrar una pregunta
1. Apuntar aquí la respuesta, quién decidió y la fecha, y cambiar el estado a ✅.
2. Si cambia el esquema, avisar en #2 y #9.
3. Si es una decisión de arquitectura, crear su ADR.
