# ADR-004 - Generación de datos simulados (Seed)

- **Estado:** Propuesta
- **Fecha:** 2026-12-18
- **Issue:** #9

## Contexto
Para desarrollar y probar la aplicación en local antes de recibir el histórico real anonimizado de Sonia (hito 21/12), necesitamos datos realistas que cubran todos los programas, estados y colores del semáforo.

## Decisión
Se crea el script reproducible `db/generate_seed.py` (usando únicamente la librería estándar de Python, sin dependencias externas) que genera `db/seed.sql` con:
- **Semilla fija:** `SEED = 42` para que siempre genere exactamente los mismos datos.
- **Plantilla base:** 1 país (`IE` - Irlanda), 3 programas (`Crèche`, `Primaria`, `Secundaria`), fases, tareas (`es_hito`, `obligatoria`, `requiere_validacion`) y materiales de ejemplo (`gs://profes-nomadas-mock/...`).
- **200 profes ficticias + 2 usuarios de staff:** emails claramente falsos (`@example.test`), sin datos personales reales.
- **Fechas relativas a hoy (`date.today()`):** para que los "días en fase" y percentiles `p75/p90` sigan teniendo sentido siempre.
- **Reparto de los 200 escenarios:**
  - 50% (100): activas en ritmo normal (*camino feliz*).
  - 20% (40): activas lentas/paradas (para probar el semáforo y `p75/p90`).
  - 15% (30): `llegó` (recorrido completado).
  - 10% (20): `abandono` en distintas fases.
  - 5% (10): `pausada` y casos sucios (tareas rechazadas, hitos fuera de orden y fiabilidad baja).

## Consecuencias
- Permite levantar el entorno en Docker con datos consistentes desde el día 1.
- Mantiene el cumplimiento de RGPD (cero datos reales) y de `AGENTS.md` (cero dependencias nuevas).
