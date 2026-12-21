# ADR-004 - Generación de datos simulados (Seed)

- **Estado:** Propuesta (actualizado tras QA `qa_seed.md` y ADR-005)
- **Fecha:** 2026-12-21
- **Issue:** #9

## Contexto
Para desarrollar y probar la aplicación en local antes de recibir el histórico real anonimizado de Sonia (hito 21/12), necesitamos datos realistas que cubran todos los programas, estados, casos límite y colores del semáforo, garantizando que la carga en PostgreSQL (Issue #2) cumpla las reglas del esquema y del ADR-005.

## Opciones consideradas
1. **Usar librerías externas (p. ej. `Faker`):** descartada porque añade dependencias innecesarias y choca con la regla de mantener el script sin dependencias externas (`AGENTS.md`).
2. **Escribir el `seed.sql` a mano:** descartada porque es propenso a errores, difícil de mantener y no permite regenerar fechas relativas a hoy.
3. **Script en Python puro con semilla fija (`db/generate_seed.py`):** elegida. Es reproducible, rápido, no requiere instalaciones y se adapta fácilmente si cambia el esquema.

## Decisión
Se mantiene y actualiza el script reproducible `db/generate_seed.py` (usando únicamente la librería estándar de Python) que genera `db/seed.sql` con:
- **Semilla fija:** `SEED = 42` para que todo el equipo obtenga exactamente los mismos datos.
- **Plantilla base alineada con el CSV de Sonia y ADR-005:** 1 país (`IE` - Irlanda), 3 programas (`Crèche`, `Primaria`, `Secundaria`), fases y tareas con `activo = TRUE`, `es_hito`, `obligatoria`, `requiere_validacion` y `es_final` (cerrando cada programa con la tarea hito **`Empieza a trabajar`**), además de materiales de ejemplo (`gs://profes-nomadas-mock/...`).
- **200 profes ficticias (+1 caso de cambio de programa) y 772 filas de progreso:** junto a 2 usuarios de `staff` activos y 1 usuario técnico inactivo (`Carga histórico`, `rol = 'staff'`, `activo = FALSE`) que firma las validaciones de las profes de origen `'histórico'`. Todos los emails son claramente falsos (`@example.test`), sin datos personales reales.
- **Cumplimiento estricto del ADR-005:**
  - El estado `'llegó'` se sustituye por **`'trabajando'`**.
  - `fecha_real` es **`NOT NULL`** en todas las filas de `progreso`.
  - Se incluyen `estado_desde` en `profesor`, `creado_en` en `progreso`, `consentimiento_en` en `usuario` (`NULL` en histórico) y `completada_en = NULL` cuando `origen = 'histórico'`.
- **Fechas relativas a hoy (`date.today()`) sin recortar a ayer:** si el siguiente paso supera la fecha actual, se deja de generar tareas en lugar de recortar la fecha, para no falsear el semáforo de profes paradas.
- **Reparto de los 200 escenarios:**
  - 50% (100): `activa` en ritmo normal (*camino feliz*).
  - 20% (40): `activa` lenta/parada (para probar el semáforo y `p75/p90`).
  - 15% (30): `trabajando` (con la tarea final `Empieza a trabajar` validada y ciudad asignada).
  - 10% (20): `abandono` en distintas fases.
  - 5% (10): `pausada` (incluyendo pausas largas) y casos sucios (tareas rechazadas, fechas anteriores al inicio `start_date` y fiabilidad baja).
  - +1 caso extra: profe con inscripción cerrada (`abandono`) en `Crèche` y nueva inscripción (`activa`) en `Primaria` para probar el cambio de programa.
- **Reajuste de secuencias en PostgreSQL:** al final de `seed.sql` se añaden sentencias `SELECT setval(...)` para cada tabla tras insertar IDs explícitos, evitando choques de `id` cuando la app inserte nuevas filas.

## Consecuencias
- Permite levantar el entorno en Docker (Issue #2) con datos consistentes y compatibles con los `CHECK` y `NOT NULL` del ADR-005 desde el día 1.
- Mantiene el cumplimiento de RGPD (cero datos reales) y de `AGENTS.md` (cero dependencias nuevas).
- Requiere regenerar `db/seed.sql` con `python db/generate_seed.py` cuando se quiera actualizar la fecha base a hoy.

## Preguntas de la defensa
- **¿Por qué usáis una semilla fija (`SEED = 42`)?** Para que cualquier persona del equipo que ejecute el script obtenga exactamente los mismos datos y pueda reproducir los mismos resultados y pruebas.
- **¿Por qué el script no usa librerías externas como `Faker`?** Para evitar dependencias innecesarias, cumplir las reglas de `AGENTS.md` y que funcione con cualquier instalación básica de Python.
- **¿Por qué cambiasteis `'llegó'` por `'trabajando'`?** Porque según el ADR-005, el objetivo real del programa es que la profe empiece a trabajar en Irlanda, no solo que llegue al país.
- **¿Por qué añadís `setval` al final del `seed.sql`?** Porque al insertar `id` explícitos en PostgreSQL, los contadores internos no avanzan solos; con `setval` evitamos errores de clave duplicada cuando la app cree nuevos registros.
