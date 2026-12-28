# Bitácora del proyecto · Profes Nómadas (Grupo 5)

Qué hemos hecho, qué decidimos y por qué, qué problemas tuvimos y qué queda pendiente. Lo más reciente, arriba.

## 28/12/2026 · Preparar la demo para el tutor (#57)

### PR 3 · Arranque y guion

**Hecho**
- README: una sola sección «Cómo arrancarlo», con los requisitos, 5 pasos para PowerShell y Git Bash y una tabla de «Si algo falla». Hasta ahora decía que faltaban la API y el frontend.
- `.env.example`: apunta a la API real (`VITE_API_URL=http://localhost:8000`) e incluye `VITE_CONTACT_URL`. Se borra `src/frontend/.env.example`.
- [Guion de la demo](guion-demo.md): preparación, guion de 5 minutos, profes de ejemplo, preguntas probables y casos de prueba.
- `AGENTS.md`, `docs/ci.md` y el README del frontend, al día. `demo-tutor.html` avisa de que es del 21/12.

**Decisiones y porqué**
- El `.env` de ejemplo usa la API y no los mocks: con la variable vacía, el frontend funcionaba con datos inventados sin avisar.
- El `db/seed.sql` que se genera para la demo no se sube: caduca al día siguiente.
- El botón de contacto lleva a la web hasta que Sonia nos dé el WhatsApp de empresa.

**Problemas y cómo los resolvimos**
- Vite lee el `.env` de la raíz (`envDir`), así que el de `src/frontend/` no servía para nada y confundía.
- Si el puerto 5173 está ocupado, Vite usa el 5174 y la API lo rechaza por CORS. Está en «Si algo falla».

## 27/12/2026 · Copiar, retirar y tareas extraordinarias (#42, prioridad 3, PR 3c)

**Hecho**
- API: copiar una versión o empezarla vacía, crear un programa a partir de otro y retirarlo o reactivarlo (`journey_config.py`); tareas extraordinarias a una profe, a un programa, a un país o a todas, con la lista de envíos y «Deshacer» (`extra_tasks.py`).
- Esquema: `tarea.envio_id`, que une las tareas de un mismo envío. Hay que recrear la BBDD local.
- Pantalla: punto de partida al crear un programa, «Empezar con una versión vacía», «Retirar programa» con cuántas profes siguen en curso, «Enviar tarea a varias profes» y la lista de tareas enviadas. Tras la revisión de UX, «Retirar programa» va al final de la página, para que en el móvil las fases se vean antes.
- Segunda revisión de UX: el país sale en el título y al retirar (puede haber dos «Primaria»), el botón de enviar dice a cuántas profes, la lista de envíos dice a qué programas, un programa copiado avisa de revisar los textos del original y una versión vacía ya no marca reglas como cumplidas.
- Antes de recuperar una fase o una tarea, la pantalla dice a cuántas profes se avisará y a cuántas les llegará como tarea extra (`recovery-impact`). Usa el mismo cálculo que la recuperación, para que el número coincida.
- Recuperar un material avisa a las profes que aún no han hecho esa tarea, igual que un material nuevo. Lo pide la #42; archivarlo sigue sin aviso.
- `GET /teachers/{code}/journey` manda también el nombre del país (`countryName`, como en la configuración; `country` queda para el código, que llega con la #51): la vista de la profe escribía «Irlanda» aunque el programa fuera de Finlandia.
- 38 tests nuevos (10 sin BBDD y 28 con el seed), incluido el cruce con lo archivado y lo recuperado. Probamos en el navegador, contra la API real y con los datos de prueba: crear Finlandia, copiar Primaria de Irlanda y publicarla; versión vacía; retirar y reactivar; enviar una tarea a 60 profes y deshacerla.

**Decisiones y porqué**
- Un envío se puede deshacer: es fácil equivocarse de alcance y llega a muchas profes a la vez. Quien ya hizo la tarea la conserva.
- `envio_id` apunta a la primera tarea del envío, así no hace falta otra tabla.
- Retirar un programa no lo congela: sus profes en curso siguen, así que se puede corregir, archivar y enviarles tareas. Solo se bloquea copiarlo y publicarlo.
- Un programa creado a partir de otro no comparte estadísticas con él: es otro recorrido, aunque empiece igual.

**Problemas y cómo los resolvimos**
- El mensaje previsto para un programa retirado decía «reactívalo antes de cambiarlo», pero sí se puede cambiar. Ahora dice «antes de copiarlo o publicarlo».
- Un texto con el carácter nulo daba un error 500, porque PostgreSQL no lo admite. Ahora la API responde `422`, con una sola comprobación en `ApiModel` que vale para todos los datos que recibe en el cuerpo de una petición.

**Pendiente**
- Botón de la tarea extraordinaria para una sola profe, en su ficha (#41).
- La vista de la profe tiene que usar `countryName` en vez del texto fijo «Irlanda» (#40).
- Quien haga el alta de profes tiene que comprobar que el programa no está retirado.
- El diagrama ER se actualiza después de mergear la #45.

## 27/12/2026 · Archivar, recuperar y novedades (#42, prioridad 2, PR 3b)

**Hecho**
- Esquema: `novedad.leida_en` (cuándo pulsó la profe «Entendido»). En los datos simulados, una de cada tres novedades de archivo ya está leída. Hay que recrear la BBDD local.
- API: archivar y recuperar fases, tareas y materiales (`journey_changes.py`), novedades de la profe (`news.py`) y añadir materiales a una versión publicada, con aviso a quien no ha hecho la tarea.
- Pantalla: «Archivar» con motivo en las versiones publicadas y reemplazadas, desplegable para elegir la nueva tarea final, «Avisadas N profes» al terminar y lo archivado plegado en gris con «Recuperar».
- Revisión de UX: antes de archivar se ve a cuántas profes afecta, «La valida el equipo» se puede cambiar en una versión publicada (con aviso de cuántas entran o salen de la cola), etiqueta «Opcional», lápiz junto al título, «Eliminar» con palabra y el rojo solo para errores.
- 54 tests nuevos (5 sin BBDD y 49 con el seed). Probamos la pantalla en el navegador contra la API real, en escritorio y en móvil, y también con los datos de prueba.

**Decisiones y porqué**
- Lo hecho se conserva y lo pendiente desaparece: la profe no pierde su historial ni ve trámites que ya no hacen falta.
- Los días de la fase nueva cuentan desde que se archivó lo que la frenaba; si no, aparecería como parada desde hace semanas nada más entrar.
- Al recuperar algo obligatorio, quien ya pasó de esa fase lo recibe como tarea extraordinaria en su fase actual, sin volver atrás. Lo opcional no le llega, y a quien ya trabaja no le aparece nada: lo anterior a su situación actual ya no le hace falta.
- «La valida el equipo» deja de estar bloqueada en las versiones publicadas: es una herramienta de trabajo del equipo y cambiarla no mueve a nadie de fase.
- La nueva tarea final se elige en el mismo paso y solo entre las que ninguna profe en curso ha hecho. En Crèche hoy no hay ninguna: la pantalla propone crear una versión nueva.

**Problemas y cómo los resolvimos**
- Al recuperar una fase, los días de la fase actual daban un salto porque se perdía la fecha de archivo. Ahora esa fecha sale de la novedad que recibió la profe.
- Archivar y recuperar dos veces duplicaba la tarea a quien ya había hecho su copia. Ahora hacer la copia cuenta como hacer la original.
- Un material recuperado no llegaba a las copias creadas mientras estaba archivado. Ahora se añade también a ellas.

**Pendiente**
- PR 3c (copiar versión, retirar programa y tareas extraordinarias).
- Enseñar las novedades en la vista de la profe (#40) y lo archivado en la del equipo (#41).
- El diagrama ER sigue sin las tablas de la #42: se actualiza después de mergear la #45.

## 27/12/2026 · Editar, ordenar y eliminar en la configuración del recorrido (#42, prioridad 2, PR 3a)

**Hecho**
- API (`src/backend/app/journey_edit.py`): editar países, programas, fases, tareas y materiales (`PATCH`), eliminar de un borrador (`DELETE`) y ordenar fases y tareas (`PUT`). CORS admite `PATCH` y `DELETE`; sin eso el navegador los bloqueaba.
- Pantalla: lápiz para editar, flechas para ordenar y «Eliminar» con confirmación. En una versión publicada solo se corrigen textos y materiales, y las casillas salen bloqueadas. Se puede desactivar un país y cambiar el nombre de un programa.
- `api.js`: acepta respuestas sin contenido (`204`) y trata como error un `404` al guardar (antes la pantalla lo daba por guardado).
- 38 tests nuevos (12 sin BBDD y 26 con el seed). Probamos la pantalla en el navegador contra la API real, en escritorio y en móvil, y también con los datos de prueba.

**Decisiones y porqué**
- Partimos las prioridades 2 y 3 en tres PR (3a, 3b y 3c): una sola era demasiado grande para revisarla bien. La #42 queda en 6 PR.
- Un `PATCH` con un campo que no se puede editar da `422` en vez de ignorarlo, para que nadie crea que ha cambiado algo.
- Al ordenar se envía la lista completa: si otra persona ha añadido o quitado algo mientras tanto, la API avisa en vez de guardar un orden a medias.
- Ordenamos con flechas y no arrastrando: funciona igual en el móvil y con teclado, y no necesita librerías.

**Problemas y cómo los resolvimos**
- La posición es única en la BBDD y numerar directamente chocaba con las posiciones ocupadas. Primero movemos todo detrás de la última y luego numeramos 1, 2, 3…
- El seed no tiene materiales copiados entre versiones: el test que comprueba que corregir un material solo cambia su versión los crea él mismo.

**Pendiente**
- PR 3b (archivar y novedades). Hasta entonces, lo archivado se sigue viendo en la pantalla como una tarea más, sin botones para editarlo.
- PR 3c (copiar versión, retirar programa y tareas extraordinarias).

## 26/12/2026 · API de configuración del recorrido `/admin` (#42, prioridad 1, PR 2)

**Hecho**
- Endpoints del contrato `docs/api/contrato-admin.md` en `src/backend/app/journey_config.py`, con sus modelos Pydantic en `config_schemas.py`: países, programas (con su v1 en borrador), fases, tareas y materiales de un borrador, árbol de una versión con `publishIssues` y publicar.
- Publicar comprueba todo y devuelve todos los problemas a la vez (`409`). Si todo está bien, en una sola transacción la versión publicada anterior pasa a `reemplazada`.
- 36 tests nuevos (20 unitarios y 16 de integración): reglas de publicar y validaciones sin BBDD (los que pasa el CI) y el recorrido completo contra la BBDD de Docker con el seed (crear Finlandia, montar un programa y publicarlo; publicar Crèche v2; errores `409` y `404`).
- Probamos la pantalla de la PR #49 contra la API real: carga países, programas y el árbol de Crèche v2 desde la BBDD, y muestra el error de país duplicado.
- ADR-010: añadimos cómo partimos la #42 en 4 PR y para qué sirve cada una.
- Revisión de tech lead antes del commit (sin bloqueantes). Aplicamos sus arreglos: añadir a un borrador espera a que termine una publicación en curso (bloqueo `FOR SHARE` frente al `FOR UPDATE` de publicar), no se puede añadir dentro de algo archivado (`404`), mensaje propio al publicar una versión `reemplazada`, y tests de versión publicada, reemplazada, lo archivado y las tareas extraordinarias.

**Decisiones y porqué**
- Lo archivado cuenta como si no existiera: no suma en los recuentos ni en las reglas de publicar. Se archiva para no perder el histórico y poder deshacer, no para que siga en el recorrido.
- Las posiciones ocupadas (`order_taken`) se comprueban antes de guardar: el mensaje sale siempre claro. La restricción de la BBDD sigue como red de seguridad.
- La rama sale de la PR 1 (#49) con la base de la API de la #48 mergeada. Así trabajamos ya sobre su código sin esperar al merge; cuando entren las dos en `develop`, la PR solo enseña lo nuestro.
- Router y modelos en ficheros propios (`journey_config.py`, `config_schemas.py`) para no chocar con los de la #48 (`admin.py`, `schemas.py`) mientras sigue en revisión.
- Las prioridades 2 y 3 irán juntas en una sola PR: 4 PR en total para la #42.
- Dejamos para el equipo: alias en inglés en el SQL (`AGENTS.md` dice que no, pero la #48 ya los usa), `isMandatory` aquí frente a `isRequired` en la #48, y pasar a `409` los choques de dos peticiones a la vez (hoy dan `500`, caso muy raro).

**Problemas y cómo los resolvimos**
- Al entrar la #47, la #48 y la #49 en `develop` (squash), mergeamos `develop` en la rama: los conflictos eran copias antiguas de sus ficheros, y nos quedamos con las de `develop` más nuestros añadidos (router en `main.py`, README del backend, bitácora).
- Ruff 0.17.7 (la versión del CI) marcaba como mutables las listas por defecto de los modelos que heredan de `ApiModel` en otro fichero: usamos `Field(default_factory=list)`.
- El puerto 5173 estaba ocupado por otro servidor del frontend: probamos la pantalla con una build servida en el 5174 y ese origen añadido a `CORS_ORIGINS`.

**Pendiente**
- PR 3: prioridades 2 y 3 de la #42.

## 26/12/2026 · Pantalla de configuración del recorrido y contrato `/admin` (#42, prioridad 1)

**Hecho**
- Contrato de la API de configuración en `docs/api/contrato-admin.md`: países, programas, fases, tareas, materiales, árbol de una versión y publicar. Rutas y campos en inglés, valores de la BBDD en español. Lo enlazamos en la #13 para que lo implemente sobre su base.
- Pantalla de configuración en `?vista=configuracion` (React, datos simulados mientras no hay API):
  - Países y programas, con un resumen por programa («6 fases · 16 tareas · publicada el…») y una guía de cómo funcionan las versiones.
  - Árbol de una versión con sus fases, tareas y materiales; pestañas para cada versión y «Crear versión nueva (copia de esta)».
  - Las tareas añadidas en una versión nueva se marcan con «✨ Nueva».
  - Lista «Antes de publicar» que se actualiza sola y confirmación antes de publicar; en el móvil, una barra fija con lo que falta.
- Datos simulados con los 3 programas reales de Irlanda (Crèche, Primaria y Secundaria, con sus 6 fases) y un borrador de Crèche v2.
- Demo navegable para que el equipo validara el diseño y la navegación antes de abrir la PR.

**Decisiones y porqué**
- Los errores de negocio vuelven como `409` con una lista `[{code, message}]` y todos a la vez, con mensajes que dicen qué hacer. Sonia no es técnica y tiene que poder arreglarlo sola.
- La regla de publicar vive solo en la API: el árbol trae `publishIssues` y la pantalla solo lo pinta. Así no hay dos versiones de la regla.
- La tarea final del recorrido es la que confirma que la profe ha empezado a trabajar, así que siempre es un hito que valida el equipo: al marcarla, la pantalla marca y bloquea esas dos casillas.
- Hasta el login (20/01), los materiales se guardan como subidos por el usuario del equipo de demo.
- Estilos en su propio fichero (`config.css`) para no chocar con las PR #43 y #44, que tocan `styles.css`.

**Problemas y cómo los resolvimos**
- Nuestra rama salió de la PR #46 antes de su squash. Mergeamos `develop` en la rama; el contenido era idéntico y la PR solo muestra nuestros cambios.
- En pantallas estrechas el resumen del programa partía la fecha en dos líneas: ahora cada trozo baja entero a la línea siguiente.

**Pendiente**
- Endpoints `/admin` con Pydantic y tests de las reglas de publicar, sobre la base de la API de la #13 (PR #47), en una PR 2.
- Comprobar con la API real que una profe nueva de un programa publicado lo ve en su vista (#40).
- Prioridades 2 y 3 de la #42: cambiar, archivar, tareas extraordinarias y copiar versión en la API.

## 24/12/2026 · Versiones del recorrido: esquema y datos simulados (#42, prioridad 0)

**Hecho**
- Reescribimos la issue #42 partiendo de la necesidad de Sonia (situación actual, objetivo, historias de usuario, reglas de negocio, endpoints, criterios de aceptación y alcance por prioridades). Tras una revisión externa, ajustamos las issues #13, #39, #40, #41 y #38 para que encajen con ella.
- ADR-010 «Versiones del recorrido». Lo numeramos 010 porque el 009 es el de contactos (#38, PR #45).
- `db/schema.sql` pasa de 8 a 10 tablas:
  - `programa_version` (`borrador` → `publicada` → `reemplazada`, como mucho un borrador y una publicada por programa) y `novedad`.
  - `fase` cuelga de la versión, y `profesor` guarda la suya, que tiene que ser de su mismo programa.
  - `tarea.profesor_id` para las tareas extraordinarias y `tarea.origen_id` para no partir la historia de una tarea al copiar una versión.
  - `archivado_en` y `motivo_archivo` en `fase`, `tarea` y `material`, en lugar de `activo`.
  - `profesor.codigo`: un código anónimo y no correlativo (`PN-XXXXXX`) con el que la API identifica el caso.
- El seed pasa a las 6 fases de cada programa del Customer Journey, con «Llega a Irlanda» no obligatoria. Incluye la versión 1 publicada de cada programa, un borrador de Crèche v2, una tarea archivada, tareas extraordinarias y novedades. Los materiales guardan un enlace.

**Decisiones y porqué**
- Los cambios estructurales de un programa valen para las profes que empiezan después; a las que ya están dentro solo les llega lo que Sonia decida, como tarea extraordinaria con su novedad. Así cuidamos la ansiedad de la profe y Sonia puede ir mejorando los programas jóvenes (Finlandia, en enero).
- Archivar en vez de borrar, para conservar el historial y poder explicar a cada profe qué cambió.
- Una tarea extraordinaria aparece en la fase actual de la profe y nunca reabre una fase cerrada. Una tarea sin historia no tiene color en el semáforo (lo decide el ADR de la #39).
- Lo que la BBDD no puede comprobar sin triggers (una sola tarea final por versión, qué se puede tocar en una versión publicada) lo comprueba la API en un solo sitio.
- El código del caso es aleatorio para que no se pueda adivinar el de otra profe. La seguridad de verdad llega con el login (20/01).
- «Primera entrevista» y «Primer contacto con crèches» siguen sin validación: la profe las marca con su fecha.

**Problemas y cómo los resolvimos**
- El diagrama ER también lo cambia la PR #45 (contactos), y un SVG no se puede fusionar a mano. Lo actualizaremos en una PR aparte, después de la #45, con las tablas de las dos.
- Con 6 fases, algunas profes `trabajando` no llegaban a la tarea final antes de hoy. Ajustamos sus fechas para que siempre la tengan validada.

**Pendiente**
- PR del diagrama ER con `contacto`, `programa_version` y `novedad`.
- Endpoints `/admin` (prioridad 1-3) sobre la base de la API de la #13, y la pantalla de configuración.
- Pasar a inglés los endpoints del texto de la #42 (`/admin/countries`, `/admin/programs`…).
- Dudas de GCS en `docs/Anotaciones_Joaquin/dudas_generales.md`.

## 21/12/2026 · Customer Journey final (#12)

**Hecho**
- Escribimos `docs/Customer_Journey.md`, el recorrido completo de una profe: lead → pago → las 6 fases de su programa → «Empieza a trabajar». Lo enlazamos desde el índice `00 Data Project.md` y desde `PROJECT_INFO.md`, y en los apuntes de partida dejamos un aviso que apunta a la versión final.
- Un solo diagrama Mermaid con tres bloques: antes de pagar (lead), las fases de Crèche y las de Primaria y Secundaria, y el estado del caso (`activa`, `pausada`, `abandono`, `trabajando`).
- Una tabla por programa con, para cada fase, de quién depende, sus tareas, qué hace la profe, qué hace el equipo y qué herramienta se usa hoy. Añadimos qué sustituye la app y los puntos de ansiedad que tiene que vigilar el semáforo.

**Decisiones y porqué**
- El recorrido termina en «Empieza a trabajar» (estado `trabajando`) y no en «Llega a Irlanda», como dice el ADR-005: muchas profes ya viven en Irlanda.
- Usamos las 6 fases por programa de la presentación de Sonia (diapositivas 3 y 4), con 2-4 tareas cada una, sacadas del texto de sus diapositivas. Es el punto de partida del MVP: son datos y Sonia los cambia desde el admin.
- «Llega a Irlanda» no es obligatoria: la hace quien viene de España. En Primaria y Secundaria la fase se llama «Mudanza y alta» porque el alta en Educación la hacen todas.
- La primera fase de Crèche se llama «Conoce el proceso» (Sonia la llama «Punto de partida»): dice lo que pasa en ella y es donde más se atasca la profe, que tarda de 3 a 10 semanas en mandar el primer CV.
- Quien quiere cambiar de programa (por ejemplo, de Crèche a Primaria) entra como nueva, desde el principio: las exigencias de cada programa son muy distintas. Se abre un caso nuevo y el anterior se queda como estaba.
- En el documento no explicamos cómo se calcula el semáforo: está en el ADR-005. Aquí solo van los puntos de atasco que tiene que vigilar.
- Un solo diagrama, para ver el recorrido entero de un vistazo. Los apuntes de `Anotaciones_Joaquin/Customer_Journey.md` se quedan como borrador de partida.

**Pendiente**
- Confirmar con Sonia las tareas de cada fase y la herramienta que usa hoy en cada una.
- Comprobar en GitHub que el diagrama se dibuja bien.

## 20/12/2026 · Estados del caso, revisión externa y evidencias de prueba en las PR

**Hecho**
- Creamos la issue #24 (`ci: require test evidence from author and reviewers in pull requests`), a raíz de una propuesta aprobada en el grupo, y la #25 (`docs: refine ER model and add QA reviews`) para los ADR y las revisiones QA.
- Preparamos el check «Evidencias de prueba» (ADR-006):
  - `.github/workflows/evidencias.yml` y `.github/scripts/evidencias.js`.
  - Plantilla de PR con `## Criterios de aceptación` y `## Evidencias del autor`.
  - `CONTRIBUTING.md` (§5 Evidencias de prueba), `AGENTS.md` (regla 10 y resumen de Git) y `docs/ci.md`.
  - El check, añadido a `.github/rulesets/develop.json` y `main.json`. Falta que un administrador los vuelva a aplicar.
- Probamos la lógica del check con 17 casos (PR completa, criterios sin marcar, autor que se aprueba, aprobación sobre un commit anterior, anulada, `main` con 1 y 2 revisores…): todos superados.
- Abrimos la PR #26 (`chore/24-test-evidence-check` → `develop`): 2 commits, el check y sus 16 tests. CI en verde, incluido `actionlint`. El check «Evidencias de prueba» se omitió con aviso, como estaba previsto, porque `develop` aún no tiene el script.
- Preparamos la PR del #25 en la rama `docs/25-refine-er-model-qa-reviews`, creada desde `develop` y sin los commits de la PR #26. Lleva los ADR-003 y ADR-005, `docs/Modelo_Datos/` (modelo del 17/12, revisión QA del ER, QA del seed y diagrama), `Decisiones_pendientes.md`, esta bitácora y las filas de los ADR-003, 004 y 005 en el índice.
- Enlazamos el diagrama `modelo_er.svg` y el whiteboard de discovery desde los ADR-003 y ADR-005, y comprobamos que todos los enlaces apuntan a archivos que existen.
- Redefinimos los estados del caso (ADR-005, opción 3.B): `activa`, `pausada`, `abandono` y `trabajando`. El éxito pasa a ser «Empieza a trabajar» en vez de «llegó». El ADR tiene una tabla que define cada estado y el ejemplo de una profe de principio a fin.
- Pedimos una revisión externa de todo el proyecto a un tech lead (simulado con un agente de IA). Con sus hallazgos:
  - ADR-005: `estado_desde` obligatorio y sin valor por defecto, `consentimiento_en` admite vacío, usuario técnico «Carga histórico», `tarea.es_final` para reconocer la tarea de éxito sin depender de su nombre, mínimo de 20 casos para el semáforo y la pérdida de abandonos reabiertos como consecuencia. Lo pasamos a `aceptada`, con el grupo como decisores.
  - `AGENTS.md` toma como referencia de nombres el diagrama ER y el ADR-005 (antes, el HTML del 17/12). El HTML del modelo lleva un aviso arriba y la lista de estados nueva.
  - Corregimos contradicciones: el UNIQUE parcial («un caso abierto», no solo `activa`) en la revisión del ER, la consulta de QA (por `es_final`, no por el nombre) y la pendiente #1.
  - Quitamos una ruta local del documento del 17/12 y le añadimos un aviso de documento histórico.
  - El índice `00 Data Project.md` enlaza ahora el diagrama, `Modelo_Datos/`, las decisiones pendientes y esta bitácora.
- Ajustamos el diagrama, `revision_modelo_er.md` (punto 5, con su consulta de QA), `qa_seed.md` (punto 8) y `Decisiones_pendientes.md` (#2, #3, #6 nueva y seis preguntas para Sonia, S1-S6).
- La PR #27 (`Closes #25`) entró en `develop` (a198135), aprobada por Rafa con sus evidencias de revisión sobre el commit que resolvía el conflicto de `Decisiones.md`.

**Decisiones y porqué**
- Estado de éxito `trabajando` y no `llegó`: en el CSV de Sonia, «Llega a Irlanda» y «Empieza a trabajar» son hitos distintos, y hay profes que ya viven en Irlanda y contratan para cambiar de programa. Se guarda como estado (y no en una vista) para que el caso diga si está abierto o cerrado y cómo terminó; la API solo lo permite con la tarea de éxito validada.
- `estado_desde` sin valor por defecto: preferimos que la carga falle a que el histórico tenga fechas falsas. El seed se regenera en segundos, así que se corrige el seed y no el modelo.
- La tarea de éxito se marca con `es_final` y no se busca por su nombre ni por su posición: Sonia puede renombrar o reordenar tareas desde el admin sin romper la regla (ADR-005, opción 7.C).
- Los hitos del CSV son tareas hito dentro de fases. Nuestro recorrido no tiene que copiar los nombres de Sonia: basta con una tabla de equivalencias para cargar el histórico.
- El check de evidencias será obligatorio desde ya, aunque el revisor externo sugería esperar al 21/12: todo el equipo usa Claude y lo vemos en la reunión del 21/12, antes de presentar el martes.
- El ADR-005 queda `aceptado` en la propia PR: la revisión de la PR es donde el grupo lo discute. Lo que dependa de Sonia va como propuesta con su supuesto, no como pregunta abierta.
- Flujo: rama de trabajo desde `develop` → PR a `develop` → `main`.
- Las evidencias van **en la propia PR** (descripción y reviews), no en una carpeta: un commit del revisor anularía las aprobaciones (`dismiss_stale_reviews_on_push`).
- El script del check se lee de la rama destino, para que una PR no pueda relajar su propia comprobación.
- Sin dependencias nuevas: reutiliza `actions/checkout` y `actions/github-script`, ya fijados por SHA en el CI.

**Problemas y cómo se resolvieron**
- Dijimos por error que la PR #22 entró sin revisión: tenía 3 aprobaciones (Manolo, Laura y Rafa). Las que entraron sin review fueron la #17 (a `main`) y las de configuración #18 y #20.
- `AGENTS.md` apuntaba al HTML del 17/12 como fuente de los nombres, y ese HTML no recogía la revisión QA: quien construyese el esquema habría usado el modelo viejo. Lo resolvimos cambiando la referencia al diagrama y al ADR-005.
- Al traer `develop` a la rama del #25, `Decisiones.md` dio conflicto con la PR #26, que ya había entrado. Nos quedamos con los cambios de las dos («Accept both» en GitHub Desktop).

**Pendiente**
- Mandar al grupo: a Javier (#2), la tabla «Decisión» del ADR-005 como lista de comprobación; a Laura (#9), los cambios del seed (`qa_seed.md`) y la tabla «hito del CSV → fase y tarea»; a Manolo, que aplique ya los rulesets con el check de evidencias obligatorio.
- Validar con Sonia las preguntas S1-S6 de `Decisiones_pendientes.md`.
- Construir nuestra propia versión de la BBDD (#2) desde cero para compararla con la de Javier.
- Customer Journey (#12), para el 21/12.
- PR #26 (`Closes #24`): falta la revisión de otra persona. Ojo: el repo borra la rama de origen al mergear. Si entra antes que la del #25, `Decisiones.md` y `AGENTS.md` pueden dar conflicto: en `Decisiones.md`, dejar las filas ADR-003 a 006 en orden.
- Actualizar las issues #25 y #12, que aún hablan de «llegó».

## 18/12/2026 · Merge de main y QA del seed

**Hecho**
- Trajimos `main` a la rama de trabajo: llegaron `AGENTS.md`, `PROJECT_INFO.md`, los ADR-001/002, `Decisiones_pendientes.md` y el seed del #9.
- Añadimos ADR-003, ADR-004 (seed) y ADR-005 al índice `docs/decisiones/Decisiones.md`.
- Actualizamos `docs/Decisiones_pendientes.md`: relación 1–0..N en la #1, «llegó» calculado en la #3 y 43 filas dudosas (6 baja + 37 media) en la #5.
- Revisamos el seed como QA: `docs/Modelo_Datos/qa_seed.md` (4 bloqueantes y 5 mejoras; tras la PR #22 quedaron en 2 y 6, y el 20/12 se amplió el punto 8).

**Decisiones y porqué**
- El ADR de la revisión QA pasa de 004 a **005**: el seed llegó a `main` con su propio ADR-004.
- No tocamos el código del seed: es de otra compañera; le pasamos los hallazgos.

**Problemas y cómo se resolvieron**
- Choque de numeración de ADR al hacer el merge → renumeramos el nuestro.

**Pendiente**
- Pasar `qa_seed.md` a quien hizo el seed y a Javier (#2).
- Issue #12 (customer journey), para el 21/12.

## 17/12/2026 · Revisión QA del modelo entidad-relación

**Hecho**
- Añadimos al repo el documento del modelo de datos acordado: `docs/Modelo_Datos/2026-12-17-modelo-datos-profes-nomadas.md`.
- Revisamos el modelo como QA y anotamos 12 huecos con su propuesta en `docs/Modelo_Datos/revision_modelo_er.md`.

**Decisiones y porqué**
- La BBDD y el Docker del Hito 1 (21/12) los construye un compañero; nosotros validamos como QA. Así repartimos el trabajo y revisamos con ojos frescos.
- Acordados: 3 UNIQUE contra duplicados, coherencia de validación en Progreso, regla rol ↔ ficha de Profesor, emails sin distinguir mayúsculas y `fecha_real` obligatoria.
- Más tarde el mismo día acordamos también: `activo` en Fase y Tarea, «llegó» calculado desde la tarea hito validada (cambiado el 20/12 por el estado `trabajando`) y `creado_en` en Progreso. `Evento` queda para la fase 2.
- Después: Profesor como inscripción (Usuario 1 – 0..N Profesor, un caso activo a la vez) y las medidas de RGPD. Las comprobaciones de coherencia (tarea del programa de la profe, rol ↔ ficha, validador staff) las hará la API cuando se construya.
- Guardamos el diagrama ER en `docs/Modelo_Datos/modelo_er.svg`.
- Redactamos dos ADR con el formato de los de `main` (opciones, decisión, consecuencias y preguntas de la defensa):
  - ADR-003, el modelo entidad-relación tal como se acordó en la reunión, con el proceso seguido (del UML de Manolo a definir primero las entidades en el whiteboard, feedback de un agente y, al final, las relaciones). Estado `aceptada`.
  - ADR-005, los ajustes de la revisión QA (iba a ser el 004, pero ese número lo tomó el ADR del seed).

**Problemas y cómo se resolvieron**
- Las cifras de fiabilidad no coincidían entre documentos (43 frente a 6). Lo comprobamos en el CSV: 37 filas media y 6 baja. Las dos eran ciertas porque contaban cosas distintas.

**Pendiente**
- Llevar a la API las comprobaciones marcadas con 🔧.
- Que el ETL del histórico respete la regla «tarea del programa de la profe».
- Convertir la revisión en una checklist de pruebas QA.
