# Decisiones pendientes del modelo de datos

Preguntas abiertas que cambian cómo se construyen las tablas. Hay que cerrarlas **antes** de crear la BBDD (#2) y generar los datos simulados (#9).

- Modelo de datos: https://claude.ai/artifact/Do4Vgk5afLtGqcsLAJhGc6
- ⚠️ Las que dependen de Sonia, preguntarlas pronto: el último contacto es el **14/01**.

| # | Pregunta | Por qué importa | Quién decide | Estado |
|---|---|---|---|---|
| 1 | **Profes del histórico sin usuario.** Cada `profesor` tiene un `usuario` (relación 1–0..1). Las 120 profes del CSV nunca entrarán a la app. ¿Les creamos un usuario técnico inactivo o dejamos `usuario_id` vacío? | Define si `profesor.usuario_id` admite `NULL`. | Equipo | ⏳ abierta |
| 2 | **Lista de estados.** `profesor.estado`: ¿bastan `activa`, `llegó`, `abandono`, `pausada`? ¿Cuántos días sin avanzar hacen falta para pasar a `abandono`? Y en `progreso.estado`: ¿bastan `completada`, `validada`, `rechazada`? | Define los `CHECK` de la BBDD y la regla del semáforo. | Equipo + Sonia | ⏳ abierta |
| 3 | **Qué cuenta como "llegó a Irlanda".** ¿Qué tarea hito marca el éxito en cada programa? | Es la métrica principal del reto. | Sonia | ⏳ abierta |
| 4 | **Primaria y Secundaria juntas en el CSV.** En la app son dos programas. ¿A cuál asignamos cada profe histórica? | Sin esto no se puede cargar el histórico. | Sonia | ⏳ abierta |
| 5 | **Datos fuera de orden o poco fiables.** 5 profes con hitos fuera de orden y 6 filas dudosas en el CSV. ¿Se cargan, se cargan con `fiabilidad = baja` o se descartan? | Afecta a los percentiles p75/p90 del semáforo. | Equipo | ⏳ abierta |

## Cómo cerrar una pregunta
1. Apuntar aquí la respuesta, quién decidió y la fecha, y cambiar el estado a ✅.
2. Si cambia el esquema, avisar en #2 y #9.
3. Si es una decisión de arquitectura, crear su ADR.
