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
| [ADR-006](<ADR-006 - Evidencias de prueba en las pull requests.md>) | Evidencias de prueba del autor y de los revisores en cada PR, comprobadas por el check «Evidencias de prueba» | propuesta |
