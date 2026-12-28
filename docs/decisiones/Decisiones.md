---
tags: [moc, adr]
---
# 🧭 Registro de decisiones (ADRs)

Una nota por decisión de arquitectura o stack, con la plantilla `_plantillas/ADR.md`.

**Cómo crear un ADR**
1. Nombre del archivo: `ADR-NNN - Título corto.md` (número correlativo, 3 cifras). Ejemplo: `ADR-001 - Tipo de base de datos.md`.
2. Rellena la plantilla. Estado inicial `propuesta`; pasa a `aceptada` cuando el equipo lo apruebe.
3. Un ADR aceptado no se reescribe: si cambia la decisión, se crea uno nuevo y se rellenan `sustituye` / `sustituida-por`.
4. Añade la línea en la tabla de abajo.

| ADR | Decisión | Estado |
|---|---|---|
| [ADR-001](<ADR-001 - Tipo de base de datos.md>) | PostgreSQL (+ JSONB) en vez de NoSQL | aceptada |
| [ADR-002](<ADR-002 - Base de datos en Docker en local y Cloud SQL con Terraform.md>) | PostgreSQL en Docker en local; Cloud SQL en GCP creado con Terraform | propuesta |
| [ADR-003](<ADR-003 - Modelo entidad-relación del MVP.md>) | Modelo entidad-relación del MVP: 8 tablas (plantilla del recorrido + personas, unidas por `progreso`) | aceptada |
| [ADR-004](<ADR-004 - Generacion de datos simulados.md>) | Seed reproducible de 200 profes simuladas con la librería estándar de Python (`db/generate_seed.py`) | propuesta |
| [ADR-005](<ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>) | Ajustes al modelo tras la revisión QA: `profesor` como inscripción, `activo`, estados del caso (`activa`, `pausada`, `abandono`, `trabajando`), UNIQUE, coherencia y RGPD | aceptada |
| [ADR-006](<ADR-006 - Evidencias de prueba en las pull requests.md>) | Evidencias de prueba del autor y de los revisores en cada PR, comprobadas por el check «Evidencias de prueba» | propuesta |
| [ADR-007](<ADR-007 - Tecnologia de frontend.md>) | Frontend con React + Vite en versión mínima (CSS propio, `fetch` nativo, sin librerías de UI ni gestor de estado) | propuesta |
| [ADR-008](<ADR-008 - Regla del semaforo.md>) | Semáforo Normal / Más lento / Parado comparando los días en la fase con el p75 y el p90 de esa fase (`percentile_cont`), mínimo 20 casos | sustituida por ADR-012 |
| [ADR-009](<ADR-009 - Registro de contactos con las profes.md>) | Tabla `contacto` para los contactos del equipo con cada profe: registro manual ahora, preparada para leer de GoHighLevel después | propuesta |
| [ADR-010](<ADR-010 - Versiones del recorrido.md>) | Versiones del recorrido por programa (borrador, publicada, reemplazada); cada caso sigue su versión; tareas extraordinarias, novedades y archivado con motivo | propuesta |
| [ADR-011](<ADR-011 - Acceso a datos de la API con SQL directo.md>) | La API accede a PostgreSQL con SQL a mano mediante psycopg 3, sin ORM ni migraciones; `db/schema.sql` es la fuente única del esquema | propuesta |
| [ADR-012](<ADR-012 - Alerta de tarea lenta.md>) | Alerta de tarea lenta: el semáforo se calcula por tarea (p75 y p90 desde el inicio de la fase, mínimo 20 casos) y la fase toma el color de su peor tarea pendiente. Sustituye al ADR-008 | propuesta |
