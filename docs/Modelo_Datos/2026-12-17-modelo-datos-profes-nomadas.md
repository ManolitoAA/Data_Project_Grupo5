# Data Project «Profes Nómadas»: contexto y modelo de datos (Grupo 5)

> [!warning] Documento histórico (17/12)
> Recoge el modelo tal como se acordó el 17/12 y **está superado** por el [ADR-003](<../decisiones/ADR-003 - Modelo entidad-relación del MVP.md>), el [ADR-005](<../decisiones/ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>) y el [diagrama ER](modelo_er.svg). Por ejemplo, aquí aún aparecen el estado `llego` y la relación 1 – 0..1. Para construir el esquema, usa el ADR-005.

Resumen para continuar en Claude Code. Fecha: 17/12/2026. Autor: Joaquín Villalobos (Grupo 5, máster IA, Big Data y Cloud de EDEM).

## 1. Qué es el proyecto (agente 1: kick-off y discovery)

- **Cliente:** Profes Nómadas (Sonia Cardona) acompaña a profes de España a trabajar en Irlanda en 3 programas: Crèche (0-5 años), Primaria y Secundaria. El tutor es Pedro Nieto.
- **Qué piden:** un seguimiento «tipo paquete DHL» con tres partes:
  1. **Pantalla de la profe:** ve y marca sus pasos.
  2. **Panel del equipo:** en qué paso va cada profe y si va normal, lenta (>p75) o parada (>p90).
  3. **Datos detrás:** limpiar el histórico y calcular la duración de cada paso.
- **Requisitos:**
  - Añadir países y programas sin tocar código.
  - Prototipo con URL.
  - Mantenible por un equipo no técnico.
  - Cumplir el RGPD.
  - La IA queda para una fase 2.
- **Entregables:**
  - Repo con CI/CD (Terraform, GitHub Actions, Docker) y despliegue automático en GCP.
  - Arquitectura con estimación de costes.
  - Modelo de BBDD con diagrama UML.
  - Vídeo demo de 5 minutos como máximo.
- **Calendario:**

  | Fecha | Hito |
  |---|---|
  | 21/12 | **Modelo de datos y BBDD en Docker con datos simulados** |
  | 31/12 | Front y API |
  | 14/01 | Desplegado en GCP; desde aquí no hay más contacto con Sonia |
  | 20/01 | Login y perfiles |
  | 28/01 | Entrega de código |
  | 01/02 | Defensa |

- **Stack acordado** (post-its de Laura en el whiteboard):
  - `docker compose` con 4 piezas: web (front), API en FastAPI, Postgres y un script `etl-seed` que limpia y carga el Excel histórico al arrancar.
  - En GCP: Cloud Run y Cloud SQL.
  - Cambios de tablas con archivos SQL numerados, uno por PR.
- **Restricción en GCP:** el proyecto es «MDIA A - DP - Gr5». El grupo tiene rol Editor, así que no puede hacer público Cloud Run ni crear permisos IAM. El capitán ha pedido el rol Owner.
- **Datos de muestra** (`Datos_reto_Profes_Nómadas.csv/.xlsx`):
  - 120 profes y 320 filas. Columnas: `profe, programa, paso, fecha, inicio, fiabilidad, tiempo_desde_que_empezo`.
  - Cada fila es un **hito con fecha**, y las duraciones se calculan entre hitos.
  - Primaria y secundaria van juntas.
  - **Casos difíciles:**
    - 44 profes solo tienen «Empieza».
    - 5 profes tienen hitos fuera de orden.
    - 43 filas tienen fiabilidad media o baja.
- **Whiteboard de discovery:** https://claude.ai/artifact/Mdv1D9X36waaxFguxKyUja
- **Bitácora completa:** documento del proyecto en claude.ai, `claude/bitacora_data_project_profes_nomadas.md`.

## 2. Qué hicimos en este agente (2): modelo entidad-relación del MVP

Partimos de la propuesta de Laura (6 tablas) y lo refinamos con el grupo en la reunión del 17/12.

### Decisiones y su porqué
1. **Plantilla separada del avance.** País → Programa → Fase → Tarea describe el camino. Usuario → Profesor → Progreso describe por dónde va cada profe. Así el admin cambia el recorrido sin tocar código.
2. **Sin Subfase.** Fase → Tarea basta, como en el prototipo de Sonia (fase + checklist).
3. **El hito es un atributo:** `tarea.es_hito`. Las duraciones se calculan entre tareas que son hito.
4. **`Progreso` cuelga solo de Tarea.** La fase se deduce por `tarea.fase_id` (sin duplicar).
5. **Dos fechas en `Progreso`:** `fecha_real` (cuándo pasó) y `completada_en` (cuándo se marcó), más la `fiabilidad`.
6. **Fila de `Progreso` solo cuando pasa algo.** Si no hay fila, la tarea está pendiente.
7. **Un login para todos:**
   - Los datos personales solo viven en `Usuario`.
   - **Usuario 1 – 0..1 Profesor**: el staff no tiene fila en Profesor.
   - Admin no es una tabla, sino un rol. Sonia y su empleada comparten rol.
8. **Ciudad como texto opcional en Profesor.** Te inscribes para un país; la ciudad (guardería o vivienda) se conoce al final.
9. **Archivos en un bucket de Cloud Storage.** `Material` guarda solo la ruta, y el vídeo es un `tipo` de material. Sonia pidió poder subir y descargar archivos en el MVP.
10. **Percentiles (p50/p75/p90) como vista SQL** sobre `Progreso`, no como tabla.
11. **Por qué no basta GitHub como historial:** GitHub guarda el historial del código, no de los datos. Para la trazabilidad de los datos haría falta `Evento`, que queda fuera del MVP.

### Modelo final (8 tablas)

```mermaid
erDiagram
    PAIS ||--o{ PROGRAMA : ofrece
    PROGRAMA ||--o{ FASE : "se divide en"
    FASE ||--o{ TAREA : agrupa
    PROGRAMA ||--o{ PROFESOR : sigue
    USUARIO ||--o| PROFESOR : "accede como"
    PROFESOR ||--o{ PROGRESO : avanza
    TAREA ||--o{ PROGRESO : "se registra en"
    USUARIO ||--o{ PROGRESO : valida
    TAREA ||--o{ MATERIAL : apoya
    USUARIO ||--o{ MATERIAL : sube

    USUARIO { int id PK
        varchar email UK
        varchar nombre
        varchar rol "staff | profe"
        boolean activo
        timestamptz creado_en }
    PROFESOR { int id PK
        int usuario_id FK
        int programa_id FK
        date fecha_inicio
        varchar estado "activa | llego | abandono | pausada"
        varchar origen "historico | app"
        varchar codigo_historico "id del CSV"
        varchar ciudad "opcional, se rellena al final"
        timestamptz creado_en }
    PAIS { int id PK
        char codigo UK "ISO, ej. IE"
        varchar nombre UK
        boolean activo
        timestamptz creado_en }
    PROGRAMA { int id PK
        int pais_id FK
        varchar nombre
        boolean activo
        timestamptz creado_en }
    FASE { int id PK
        int programa_id FK
        varchar nombre
        int orden "unico por programa"
        timestamptz creado_en }
    TAREA { int id PK
        int fase_id FK
        varchar nombre
        text descripcion
        int orden
        boolean es_hito
        boolean obligatoria
        boolean requiere_validacion
        timestamptz creado_en }
    PROGRESO { int id PK
        int profesor_id FK
        int tarea_id FK "unico con profesor_id"
        varchar estado "completada | validada | rechazada"
        date fecha_real
        varchar fiabilidad "alta | media | baja"
        timestamptz completada_en
        int validada_por FK "-> usuario"
        timestamptz validada_en
        text nota }
    MATERIAL { int id PK
        int tarea_id FK
        varchar titulo
        varchar tipo "video | pdf | imagen"
        varchar ruta_gcs
        int subido_por FK "-> usuario"
        timestamptz creado_en }
```

**Restricciones a implementar:**
- UNIQUE en `usuario.email`, `pais.codigo`, `pais.nombre`, `(fase.programa_id, fase.orden)`, `(progreso.profesor_id, progreso.tarea_id)` y `profesor.usuario_id` (para que la relación sea 1 – 0..1).
- Los estados, roles, tipos y la fiabilidad van como CHECK.
- FKs con ON DELETE RESTRICT.
- `creado_en` con `DEFAULT now()` en todas las tablas.

### Fuera del MVP (fase 2)
- **`Evento`:** log de cambios.
- **`Documento`:** archivos que sube la profe.
- **Captación:** `Lead` y vídeo de captación.
- **Mi aula completa**, junto con `MaterialVisto`.
- **`EstanciaFase`:** se deriva de `Progreso`.
- **`Perfil`, versión de programa y biblioteca de pasos.**

### Pendiente de decidir en grupo
1. **Profes del histórico sin login:** con la relación 1 – 0..1, `usuario_id` es obligatorio. La propuesta es crear un usuario técnico inactivo por cada profe del CSV.
2. **Lista exacta de estados:** de Profesor y de Progreso, y cuándo una profe pasa a «abandono».
3. **Qué tarea hito define «llegó a Irlanda»:** hay que validarlo con Sonia.
4. **Primaria y secundaria:** en el CSV van juntas, pero en la app son dos programas.
5. **Hitos fuera de orden o con fiabilidad baja:** decidir si se cargan, se marcan o se descartan.

### Material generado
- **Página interactiva del modelo** (entidades, atributos, decisiones y pendientes), privada hasta que se comparta: https://claude.ai/artifact/Do4Vgk5afLtGqcsLAJhGc6
- **Diagrama ER en imagen** (público): https://claude.ai/artifact/NqzEfSE1GxJKe1RhpCubHx, también subido al proyecto como `modelo_er_orden.png`.

## 3. Siguiente paso en Claude Code (Hito 1, 21/12)
1. Crear en el repo `db/migrations/001_init.sql` con las 8 tablas y las restricciones de arriba.
2. Crear `db/views/` con la vista de duraciones entre hitos y percentiles por fase.
3. Escribir el script `etl-seed`, que lee el CSV, normaliza y carga:
   - País Irlanda.
   - Programas, fases y tareas: los hitos del CSV se convierten en tareas con `es_hito = true`.
   - Profes históricas (`origen = historico`) y su progreso con `fecha_real` y `fiabilidad`.
4. Escribir `docker-compose.yml` con Postgres y el seed, más `.env.example` y el README.
5. Generar datos simulados de casos felices y límite: sin progreso, fuera de orden, fiabilidad baja, tareas rechazadas.
6. Exportar el diagrama UML final para la entrega.
