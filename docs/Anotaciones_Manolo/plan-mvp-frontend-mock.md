# Mock del MVP (frontend) · plan de implementación

> **Para agentes:** sub-skill obligatoria: `superpowers:executing-plans` o `superpowers:subagent-driven-development`. Los pasos usan checkboxes (`- [ ]`).

**Objetivo:** un mock navegable de la pantalla de la profe (#5) y del panel del equipo (#6), con datos simulados y sin API. Sirve para enseñar la estética y los flujos, y para contar los clics de cada acción.

**Arquitectura:** React + Vite (ADR-007, propuesta) en `src/frontend/`. Toda la comunicación con los datos pasa por **un solo módulo**, `src/api.js`. Hoy lee mocks en memoria; cuando exista la API, basta con poner `VITE_API_URL` y ninguna pantalla cambia. Sin router: `App.jsx` elige la vista por la query (`?vista=admin`).

**Stack:** React, React DOM, Vite. Nada más: CSS propio, `fetch` nativo, estado con `useState`.

**Spec:** issues #5 y #6, más `PROJECT_INFO.md` §1 (objetivo UX: *calmar la ansiedad*).

## Restricciones globales
- Código en inglés; textos de la interfaz en español; los valores de estado se escriben como en la BBDD (`completada`, `pendiente`, `rechazada`…).
- Dependencias: solo `react`, `react-dom` y `vite` (este último de desarrollo), con `package-lock.json` versionado.
- Fases, tareas y materiales salen de los datos (`mocks/`), **nunca** escritos dentro de los componentes.
- La lógica de negocio (fase actual, % de progreso, semáforo) la calcula la API. El mock ya trae esos valores calculados, así que el front **no** calcula reglas: solo pinta.
- Mobile-first: se diseña a 390 px y se amplía hasta 1440. Objetivos táctiles de ≥ 44 px.
- Sin gráficas de librería: la distribución por fase son barras CSS hasta que haya ADR de gráficas.
- Sin datos personales: la profe se identifica por su `codigo` (`P-001`).
- Nada de commit, push ni PR sin que Manolo lo pida.

## TasteSkill: qué se aplica y qué no
TasteSkill está pensada para webs de empresa (hero, fotografías, una sección por pantalla), y esto es una **app**. Se aplica su sistema y no su plan de página:
- **Sí:** tokens de color y tipografía, una sola familia de botones y tarjetas y una escala de radios; micro-animaciones (el botón sube al pasar el ratón y se hunde al pulsar, el check se dibuja); foco visible; tamaño táctil; contraste; nada de violeta.
- **No:** hero, fotografías de stock, «una sección por pantalla», efectos y el gate `gate.mjs`, que suspendería la app por reglas de web de marketing.

## Flujos y clics (objetivo de fricción)

| Quién | Acción | Clics | Cómo |
|---|---|---|---|
| Profe | Saber en qué fase está y si va bien | **0** | Es lo primero que ve al abrir el enlace: fase actual, días y mensaje tranquilizador. |
| Profe | Marcar una tarea como hecha | **1** | Check en la lista de la fase actual, que ya está abierta. |
| Profe | Desmarcarla | **1** | El mismo check. |
| Profe | Abrir el material de una tarea | **1** | Chip «Vídeo / PDF» en la propia tarea. |
| Profe | Ver qué viene después | **0** | Tarjeta «Lo siguiente» bajo la checklist. |
| Profe | Ver las tareas de una fase ya hecha | **1** | Pulsar la fase en el recorrido. |
| Equipo | Ver quién está parada | **0** | La lista sale ordenada: rojo → ámbar → verde. |
| Equipo | Filtrar por programa | **1** | Pestañas Crèche / Primaria / Secundaria / Todos. |
| Equipo | Validar una tarea | **1** | Botón «Validar» en la cola «Pendientes de validar». |
| Equipo | Rechazar una tarea con nota | **2** + escribir | «Rechazar» → nota → «Enviar». |

## Estructura de ficheros

```
src/frontend/
├── README.md               ← cómo arrancar
├── package.json / package-lock.json
├── vite.config.js
├── index.html
└── src/
    ├── main.jsx            ← monta <App/>
    ├── App.jsx             ← ?vista=admin → AdminPanel; si no → TeacherProgress(?codigo, por defecto P-001)
    ├── api.js              ← ÚNICO acceso a datos (mock o API real)
    ├── styles.css          ← tokens + estilos base + componentes
    ├── TeacherProgress.jsx
    ├── AdminPanel.jsx
    ├── components/
    │   ├── PhaseTimeline.jsx
    │   ├── ProgressBar.jsx
    │   ├── TaskChecklist.jsx
    │   ├── TrafficLight.jsx
    │   └── PhaseDistribution.jsx
    └── mocks/
        ├── teachers.json   ← recorrido de 3 profes (al día, parada, con tarea rechazada)
        └── admin.json      ← ~12 profes, distribución y cola de validación
```

Nombres de fases y tareas copiados de `db/seed.sql` (p. ej. Primaria: Preparación inicial → Registro Teaching Council → Búsqueda de colegio → Llegada a Irlanda).

## Review focus
1. **Profe sin tareas en su fase actual** (fase recién creada desde el admin): la checklist muestra «Aún no hay tareas en esta fase» y nunca queda en blanco. → Task 3.
2. **`?codigo=` que no existe:** mensaje «No encontramos ese código» y no una pantalla rota. → Task 3.
3. **Última fase completada** (`trabajando`): la profe ve un mensaje de llegada y no una «fase actual» vacía. → Task 3.
4. **Nombres largos de fase o tarea a 390 px:** el texto salta de línea sin desbordar ni pisar el check. → Task 5.
5. **Rechazar sin escribir nota:** «Enviar» queda desactivado hasta que haya texto. → Task 4.

---

### Task 1: Esqueleto React + Vite con tokens de diseño

**Files:**
- Create: `src/frontend/` (con `npm create vite@latest src/frontend -- --template react`), luego borrar el demo (`App.css`, `assets/react.svg`, `public/vite.svg`)
- Create: `src/frontend/README.md`, `src/frontend/src/styles.css`
- Modify: `.gitignore` (`node_modules/`, `dist/`), `AGENTS.md` §3 (fila «Arrancar frontend»: `cd src/frontend && npm install && npm run dev`)

**Interfaces:**
- Produces: tokens CSS en `:root` (`--color-bg`, `--color-surface`, `--color-ink`, `--color-muted`, `--color-accent`, `--color-ok`, `--color-warn`, `--color-stop`, `--radius`, `--space-1..6`, `--font-body`, `--font-heading`); clases base `.card`, `.button`, `.button--ghost`, `.chip`.

- [ ] **Step 1:** generar el proyecto y borrar el demo.
- [ ] **Step 2:** escribir `styles.css`: tokens, fuente del sistema (sin webfonts), base mobile-first, `.button` con hover (`translateY(-2px)`) y active (`translateY(1px)`), `:focus-visible` con anillo, y `prefers-reduced-motion` que apaga transiciones. Estética de profesnomadas.com: coral `#E94A4A` para acciones, rosa `#DFBCDB` para superficies suaves, crema `#FBF3E2` de fondo, tinta `#2E2A24` y salvia `#768F75`. Poppins en títulos y Figtree en texto, **autoalojadas** en `public/fonts/` (sin Google Fonts, por privacidad). Botones en píldora con la flecha en un círculo y radios amplios. El semáforo usa tonos propios (verde salvia `#4F7A4E`, ámbar `#B7791F`, rojo oscuro `#A3262A`) y siempre lleva texto, para no confundirlo con el coral de marca.
- [ ] **Step 3:** verificar.
  Run: `cd src/frontend && npm install && npm run build`
  Expected: `dist/` generado, sin errores.
- [ ] **Step 4:** commit (solo si Manolo lo pide): `chore(frontend): scaffold React + Vite app`.

### Task 2: `api.js` y datos simulados

**Files:**
- Create: `src/frontend/src/api.js`, `src/frontend/src/mocks/teachers.json`, `src/frontend/src/mocks/admin.json`
- Modify: `.env.example` (añadir `VITE_API_URL=` vacío, con un comentario: vacío = mocks)

**Interfaces:**
- Produces (todas `async`, devuelven objetos planos):
  - `getTeacherJourney(teacherCode: string) -> { teacherCode, program, status, progressPercent, daysInCurrentPhase, pace: 'on_track'|'slow'|'stalled', currentPhaseId, phases: [{ id, name, order, state: 'done'|'current'|'next', tasks: [{ id, name, isRequired, progressStatus: null|'completada'|'validada'|'rechazada', requiresValidation, note, materials: [{ type: 'video'|'pdf'|'imagen', title, url }] }] }] } | null`
  - `setTaskCompleted(teacherCode: string, taskId: number, isCompleted: boolean) -> journey actualizado`
  - `getAdminOverview(program?: string) -> { counts: { on_track, slow, stalled }, teachers: [{ teacherCode, program, phaseName, daysInPhase, pace }], distribution: [{ phaseName, program, total }], pendingValidations: [{ progressId, teacherCode, taskName, phaseName, submittedAt }] }`
  - `reviewTask(progressId: number, decision: 'validada'|'rechazada', note?: string) -> overview actualizado`
- Si `import.meta.env.VITE_API_URL` está vacío, trabaja sobre una copia en memoria de los mocks (con un retardo de 150 ms para que se vea el estado de carga). Si no, `fetch` a la API. Es el único sitio que conoce URLs.

- [ ] **Step 1:** escribir los mocks: `P-001` en Primaria y al día; `P-002` en Crèche, parada 41 días en «Trámites y papeles»; `P-003` en Secundaria, con «Registro aprobado» `rechazada` y su nota. En `admin.json`, 12 profes repartidas entre los 3 programas, con distribución y 3 validaciones pendientes.
- [ ] **Step 2:** implementar `api.js` con las 4 funciones. Las respuestas de los mocks ya traen `pace` y `progressPercent`: no se recalculan aquí.
- [ ] **Step 3:** verificar.
  Run: `npm run build`
  Expected: compila. Con `VITE_API_URL` vacío, ninguna petición de red en la consola del navegador.

### Task 3: Pantalla de la profe

**Files:**
- Create: `src/frontend/src/TeacherProgress.jsx`, `components/ProgressBar.jsx`, `components/PhaseTimeline.jsx`, `components/TaskChecklist.jsx`
- Modify: `src/frontend/src/App.jsx`, `src/frontend/src/main.jsx`

**Interfaces:**
- Consumes: `getTeacherJourney`, `setTaskCompleted` (Task 2).
- Produces: `<ProgressBar percent={number} />`, `<PhaseTimeline phases={[]} selectedPhaseId onSelect={(id)=>{}} />`, `<TaskChecklist tasks={[]} onToggle={(taskId, isCompleted)=>{}} />`.

Orden en pantalla (390 px, de arriba abajo):
1. Cabecera: «Profes Nómadas» y el programa.
2. Tarjeta de estado: «Estás en **{fase}**» · «Día {n}» · mensaje según `pace` (`on_track`: «Vas al ritmo de la mayoría»; `slow`: «Esta fase suele llevar algo más; sigue así»; `stalled`: «Llevas un tiempo aquí. Escríbenos si te has atascado»). Debajo, `ProgressBar`.
3. `TaskChecklist` de la fase seleccionada (por defecto, la actual): un check por tarea, etiqueta «Opcional» si `!isRequired`, «Pendiente de validar» o «Rechazada · {nota}» según el estado, y chips de materiales.
4. Tarjeta «Lo siguiente»: nombre de la siguiente fase.
5. `PhaseTimeline` con todas las fases: ✓ hechas, la actual resaltada y las siguientes atenuadas. Pulsar una cambia la checklist.

- [ ] **Step 1:** implementar los componentes y la pantalla, con estados de carga («Cargando tu proceso…»), código inexistente («No encontramos ese código»), fase sin tareas («Aún no hay tareas en esta fase») y estado `trabajando` («¡Ya estás trabajando en Irlanda!»).
- [ ] **Step 2:** el check cambia al instante (optimista) y llama a `setTaskCompleted`. Si falla, se revierte y avisa.
- [ ] **Step 3:** verificar en el navegador `?codigo=P-001`, `P-002`, `P-003` y `P-999`. Marcar y desmarcar con 1 clic y ver que la barra se actualiza.

### Task 4: Panel del equipo

**Files:**
- Create: `src/frontend/src/AdminPanel.jsx`, `components/TrafficLight.jsx`, `components/PhaseDistribution.jsx`

**Interfaces:**
- Consumes: `getAdminOverview`, `reviewTask` (Task 2).
- Produces: `<TrafficLight pace="on_track|slow|stalled" />` (punto de color + texto, nunca solo color); `<PhaseDistribution rows={[]} />` (barras CSS, ancho proporcional al máximo).

Orden: tres contadores (bien / despacio / parada) → pestañas de programa → lista de profes ordenada por `pace` (`stalled` primero) y después por días → «Pendientes de validar» con «Validar» y «Rechazar» (este abre un textarea; «Enviar» desactivado si está vacío) → distribución por fase.

- [ ] **Step 1:** implementar la pantalla y los dos componentes.
- [ ] **Step 2:** verificar `?vista=admin`: filtrar por programa con 1 clic; validar con 1 clic quita la fila; rechazar sin nota no deja enviar.

### Task 5: Repaso visual y de flujos

- [ ] **Step 1:** con el servidor (`npm run dev`), capturas a 390×844 y a 1440×900 de `?codigo=P-001`, `P-002`, `P-003` y `?vista=admin` (skill `test-app` o Playwright MCP).
- [ ] **Step 2:** revisar contra la checklist: nada desborda a 390 px (también con nombres largos), los botones y checks miden ≥ 44 px, el foco se ve con Tab, nada se mueve con reduced motion, el contraste es suficiente y el semáforo no depende solo del color.
- [ ] **Step 3:** contar los clics de cada flujo de la tabla de arriba y anotar cualquier diferencia.
- [ ] **Step 4:** si Manolo lo pide, commit y PR a `develop` con `Refs #5 #6`, criterios de aceptación y evidencias (capturas) según el ADR-006.

## Fuera de este plan
- API real, esquema SQL y `docker-compose.yml` (#2, #13). El frontend no entra en el compose hasta que exista su Dockerfile de producción.
- Editar fases, tareas y materiales desde el admin, el login y el router.
- Librería de gráficas (ADR propio) y TypeScript (se usa JavaScript; cambiarlo es renombrar ficheros y añadir `typescript`).
