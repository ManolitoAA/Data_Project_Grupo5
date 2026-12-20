# Revisión del modelo entidad-relación (QA) · Profes Nómadas

Fecha: 17/12/2026 · Revisa: Joaquín (Grupo 5), con apoyo de Claude
Sobre: [`2026-12-17-modelo-datos-profes-nomadas.md`](2026-12-17-modelo-datos-profes-nomadas.md) (modelo de 8 tablas acordado el 17/12)

El modelo base está bien planteado. Esta revisión recoge **huecos por los que pueden entrar datos sin sentido sin que la base de datos se queje**, y qué proponemos cambiar. Cada punto se puede convertir en una prueba de QA sobre la BBDD que se construya.

Estado de cada punto: ✅ acordado · 🟡 propuesta, falta decidir en grupo · ⏭️ fase 2 · 🔧 lo resolverá la API.

## Resumen de cambios propuestos

| # | Tema | Cambio | Estado |
|---|---|---|---|
| 1 | Progreso de otro programa | Comprobar que la tarea es del programa de la profe | 🔧 API |
| 2 | Historial de cambios | Tabla `Evento` | ⏭️ fase 2 |
| 3 | Cambio de programa (primaria → secundaria) | `Profesor` pasa a ser «una inscripción»: Usuario 1 – 0..N Profesor | ✅ |
| 4 | Retirar un paso | `activo` en `Fase` y `Tarea` | ✅ |
| 5 | Estado «llegó» incoherente | Éxito = estado `trabajando`, que solo se puede poner con la tarea hito «Empieza a trabajar» validada (revisado el 20/12) | ✅ / 🔧 API |
| 6 | `creado_en` en Progreso | Añadirlo | ✅ |
| 7 | Duplicados | 3 UNIQUE nuevos | ✅ |
| 8 | Validaciones a medias | CHECK de coherencia en Progreso | ✅ |
| 9 | Rol y ficha de Profesor | Regla rol ↔ ficha | 🔧 API |
| 10 | Emails con mayúsculas | Unicidad sin distinguir mayúsculas | ✅ |
| 11 | `fecha_real` vacía | `fecha_real` obligatoria | ✅ |
| 12 | RGPD | Consentimiento, anonimizar en vez de borrar y emails ficticios en el histórico | ✅ |

---

## 1. Una profe puede tener progreso en tareas de otro programa 🔧 API

**Qué pasa:** `Profesor` apunta a un programa y `Progreso` apunta a una tarea, pero nada comprueba que esa tarea sea de **su** programa. A una profe de Crèche se le podría marcar «Homologación» de Secundaria.

**Por qué importa:** ensucia el panel y los percentiles de la fase equivocada.

**Propuesta:** una regla en la BBDD (trigger) que, al insertar en `Progreso`, compruebe que `tarea → fase → programa` coincide con `profesor.programa_id`. Alternativa más simple: que lo controle la API. **Decisión 17/12:** lo comprobará la API cuando se construya. Ojo: el ETL del histórico no pasa por la API, así que también debe respetar esta regla.

**Prueba QA:** insertar un progreso de una tarea de otro programa → debe fallar.

## 2. Se pierde el historial de cambios → tabla `Evento` ⏭️ fase 2

**Qué pasa:** hay una sola fila por profe y tarea. Si el equipo **rechaza** una tarea y la profe la vuelve a marcar, la fila se sobrescribe y el rechazo desaparece. Lo mismo si alguien desmarca o corrige una fecha.

**Por qué no basta GitHub:** GitHub guarda el historial del código, no de los datos.

**Propuesta:** añadir `Evento`, un registro que solo crece (no se edita ni se borra):

| Campo | Tipo | Para qué |
|---|---|---|
| `id` | int PK | Identificador |
| `progreso_id` | int FK → progreso | Sobre qué avance |
| `accion` | varchar CHECK | `marcada · desmarcada · validada · rechazada · fecha_corregida` |
| `estado_anterior` | varchar | Cómo estaba |
| `estado_nuevo` | varchar | Cómo queda |
| `hecho_por` | int FK → usuario | Quién lo hizo (profe o staff) |
| `nota` | text | Motivo del rechazo, de la corrección… |
| `creado_en` | timestamptz | Cuándo |

Es una tabla barata (una fila por cada cambio). **Decisión 17/12: queda para la fase 2.** Mientras tanto, en el MVP se pierde el rastro de un rechazo cuando la profe vuelve a marcar la tarea.

## 3. Una profe que cambia de programa (primaria → secundaria) ✅

**Qué pasa:** hoy hay dos cosas que lo impiden:
- `profesor.programa_id` guarda **un solo** programa.
- `profesor.usuario_id` es UNIQUE (relación 1 – 0..1), así que una persona solo puede tener **una** ficha de Profesor.

Si una profe hizo Primaria y años después quiere Secundaria, habría que cambiar su `programa_id`. Entonces su progreso antiguo quedaría apuntando a tareas de Primaria con la profe «en» Secundaria (choca con el punto 1), y se perderían su fecha de inicio y su estado final de la primera vez.

**Propuesta:** entender `Profesor` como **una inscripción o caso** (una persona en un programa, con su inicio y su final), no como la persona:
- Usuario **1 – 0..N** Profesor (se quita el UNIQUE de `usuario_id`).
- Cada programa nuevo = una fila nueva en `Profesor` con su `fecha_inicio`, su `estado` y su progreso propio. La anterior se cierra con su estado final.
- Para que no haya dos procesos a la vez: UNIQUE parcial «un solo caso abierto (`activa` o `pausada`) por usuario» (ajustado el 20/12 con los estados nuevos).
- Los datos personales siguen solo en `Usuario`, así que no se duplican.
- Opcional: renombrar la tabla a `Inscripcion` para que se entienda.

Esto además encaja con el CSV: si una profe histórica aparece en primaria y secundaria, se crean dos casos.

## 4. No se puede «retirar» un paso ✅

**Qué pasa:** `País` y `Programa` tienen `activo`, pero `Fase` y `Tarea` no. Si Sonia quiere quitar un paso que ya tiene progreso, la BBDD no deja borrarlo (ON DELETE RESTRICT, que está bien para no perder histórico) y tampoco hay forma de ocultarlo.

**Propuesta:** añadir `activo boolean NOT NULL DEFAULT true` a `Fase` y `Tarea`.
- Paso inactivo = no se muestra a profes nuevas ni cuenta para el «¿voy bien?» de las nuevas.
- El progreso antiguo se conserva y sigue sirviendo para el histórico.
- Así se cumple «cambiar el recorrido sin tocar código».

## 5. El estado «llegó» puede contradecir el progreso ✅

**Qué pasa:** `profesor.estado` se escribe a mano. Nada impide poner `llego` a una profe que no tiene completada la tarea de llegada.

**¿Lo corrige `requiere_validacion`?** Solo en parte. La validación garantiza que **la tarea** «Llegada a Irlanda» es real (el staff da el OK), pero el campo `profesor.estado` es otro dato distinto y se puede cambiar sin mirar esa tarea.

**Propuesta (elegir una):**
- **A (elegida el 17/12):** no escribir «llegó» a mano; calcularlo en una vista: llegó = tiene validada la tarea hito de llegada. Así nunca se contradice.
- **B:** mantener el campo, con una regla que solo permita `llego` si esa tarea está validada.

Depende de un pendiente abierto: **qué tarea hito define «llegó a Irlanda»** (validar con Sonia).

**Revisado el 20/12:** llegar a Irlanda no es el éxito (en el CSV, «Llega a Irlanda» y «Empieza a trabajar» son hitos distintos, y hay profes que ya viven allí). Se pasa a la opción **B** con otro nombre: el caso se cierra como **`trabajando`**, que solo se puede poner si la tarea de éxito del programa (`tarea.es_final`, hoy «Empieza a trabajar») está validada. La tarea se reconoce por esa marca y no por su nombre, para que Sonia pueda renombrarla. Los estados quedan en `activa`, `pausada`, `abandono` y `trabajando`. Definiciones, ejemplo y porqué en el [ADR-005](<../decisiones/ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md#estados-del-caso>).

**Prueba de QA** (debe devolver 0 filas): casos `trabajando` sin la tarea hito validada.
```sql
SELECT p.id
FROM profesor p
WHERE p.estado = 'trabajando'
  AND NOT EXISTS (
    SELECT 1 FROM progreso pr
    JOIN tarea t ON t.id = pr.tarea_id
    WHERE pr.profesor_id = p.id
      AND t.es_final
      AND pr.estado = 'validada');
```

## 6. `creado_en` en Progreso ✅

**Qué pasa:** la regla dice «`creado_en` en todas las tablas», pero el diagrama de `Progreso` no lo tiene.

**Propuesta:** añadirlo, por coherencia y porque es útil: en el histórico, `completada_en` estará vacío y `creado_en` dirá cuándo se cargó la fila con el ETL. Así se distingue:
- `fecha_real`: cuándo pasó en la vida real.
- `completada_en`: cuándo lo marcó la profe en la app.
- `creado_en`: cuándo entró la fila en la BBDD.

## 7. Duplicados ✅

Añadir estas restricciones UNIQUE:
- `(programa.pais_id, programa.nombre)`: no dos «Primaria» en Irlanda.
- `(tarea.fase_id, tarea.orden)`: no dos tareas en la misma posición de una fase.
- `profesor.codigo_historico` (cuando no está vacío): el ETL no puede cargar dos veces a la misma profe del CSV. Si se acepta el punto 3, sería `(codigo_historico, programa_id)`.

## 8. Validaciones a medias ✅

CHECK de coherencia en `Progreso`:
- Si `estado` es `validada` o `rechazada` → `validada_por` y `validada_en` obligatorios.
- Si `estado` es `completada` → `validada_por` y `validada_en` vacíos.

Además, `validada_por` debe ser un usuario con rol `staff`. Eso no se puede comprobar con un CHECK simple: va en un trigger o en la API.

## 9. Rol del usuario y ficha de Profesor 🔧 API

La relación 1 – 0..1 (o 0..N con el punto 3) **permite** que el staff no tenga ficha de Profesor, y eso es correcto. Lo que falta es un **filtro** que compruebe la coherencia:
- Un usuario con rol `staff` no debería tener ficha de Profesor.
- Una ficha de Profesor solo debería colgar de un usuario con rol `profe`.

**Decisión 17/12:** lo comprobará la API al crear fichas.

## 10. Emails con mayúsculas ✅

`Ana@x.com` y `ana@x.com` hoy contarían como dos usuarios.

**Propuesta:** guardar el email siempre en minúsculas y hacer la unicidad sin distinguir mayúsculas (índice UNIQUE sobre `lower(email)` o tipo `citext`).

## 11. `fecha_real` vacía ✅

Si falta `fecha_real`, la vista de duraciones no puede calcular nada para esa fila.

**Propuesta:** `progreso.fecha_real` NOT NULL. Cuando la profe marca en la app, se rellena por defecto con el día de hoy y ella lo puede corregir.

## 12. RGPD ✅

El RGPD (ley europea de datos personales) pide, entre otras cosas: tener una base legal para guardar los datos (por ejemplo, el consentimiento), guardar solo lo necesario y poder borrar los datos de una persona cuando lo pida o cuando ya no hagan falta.

Lo que ya cumple el modelo: los datos personales (nombre, email) viven solo en `Usuario` y el resto trabaja con ids (seudonimización). El CSV histórico ya viene seudonimizado («Profe 1316»).

Lo que le falta:
- **Consentimiento:** no hay dónde guardar cuándo aceptó la profe el tratamiento de sus datos. Propuesta: `usuario.consentimiento_en timestamptz`.
- **Derecho al olvido:** con ON DELETE RESTRICT no se puede borrar un usuario que tenga progreso. Propuesta: **anonimizar** en vez de borrar (sustituir nombre y email por valores genéricos y `activo = false`). El progreso se conserva para los percentiles sin identificar a nadie.
- **Usuarios técnicos del histórico:** que usen emails ficticios no enrutables (por ejemplo, `profe1316@historico.invalid`), nunca datos reales.

---

## Pendiente para cuando se construya la API 🔧

- Al marcar un progreso: comprobar que la tarea es del programa del caso de la profe (punto 1).
- Al crear una ficha de Profesor: comprobar que el usuario tiene rol `profe` (punto 9).
- Al validar o rechazar: comprobar que `validada_por` es un usuario `staff` (punto 8).

**Consultas de QA** (deben devolver 0 filas):

```sql
-- Staff con ficha de profesor
SELECT u.id FROM usuario u JOIN profesor p ON p.usuario_id = u.id WHERE u.rol <> 'profe';
-- Progreso en una tarea de otro programa
SELECT pr.id FROM progreso pr
JOIN profesor p ON p.id = pr.profesor_id
JOIN tarea t ON t.id = pr.tarea_id
JOIN fase f ON f.id = t.fase_id
WHERE f.programa_id <> p.programa_id;
-- Validaciones hechas por alguien que no es staff
SELECT pr.id FROM progreso pr JOIN usuario u ON u.id = pr.validada_por WHERE u.rol <> 'staff';
```

## Otras incoherencias detectadas en la documentación

- El documento habla de 43 filas con fiabilidad media o baja y la página interactiva de «6 filas dudosas». Comprobado en el CSV: las dos cifras son ciertas (277 alta, 37 media, 6 baja), pero conviene decir lo mismo en ambos sitios para decidir qué se hace con «media».
- El documento dice que la página interactiva es privada, pero el enlace está compartido como público.
