---
tipo: negocio
estado: propuesta
tags: [negocio]
---

# Customer Journey · de lead a profe trabajando en Irlanda

El recorrido de una persona con Profes Nómadas: desde que deja sus datos en la web hasta que **empieza a trabajar de profe en Irlanda**. El final no es «llegar a Irlanda»: muchas profes ya viven allí. El caso se cierra con éxito cuando el equipo valida la tarea final «Empieza a trabajar» y el caso pasa a `trabajando` ([ADR-005](<decisiones/ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>)).

Sirve para dos cosas:
- **Entender el proceso de un vistazo**: qué hace la profe, qué hace el equipo y con qué herramienta.
- **Diseñar la app**: cada fase del recorrido es una `fase` con sus `tarea`s, y cada punto de ansiedad 😟 es algo que el semáforo tiene que vigilar.

Términos según el glosario de [PROJECT_INFO.md](../PROJECT_INFO.md): **lead**, **profe**, **programa**, **fase**, **tarea**, **material**. Parte de los apuntes de [Anotaciones_Joaquin/Customer_Journey.md](Anotaciones_Joaquin/Customer_Journey.md).

## El recorrido completo

```mermaid
flowchart TD
    subgraph LEAD["① Antes de pagar · lead (fuera del MVP)"]
        L1["Formulario en la web"] --> L2["Conversación con un agente IA en el CRM"]
        L2 --> L3["Recibe 3 vídeos"]
        L3 --> L4{"¿Vio los 3?"}
        L4 -- "aún no" --> L3
        L4 -- "sí" --> L5["Videollamada con Sonia"]
        L5 --> L6{"¿Paga en la llamada?"}
        L6 -- "no" --> L7["Recibe presupuesto"]
        L7 --> L8{"¿Transfiere?"}
        L8 -- "no" --> L9(["Sigue como lead"])
    end

    L6 -- "sí" --> ALTA
    L8 -- "sí" --> ALTA
    ALTA["Alta en la app en su programa<br/>★ Empieza con nosotras"]
    ALTA --> PRG{"¿Qué programa?"}

    subgraph CRE["② Crèche · primero consigue trabajo, después los papeles"]
        C1["1 · Conoce el proceso 😟"] --> C2["2 · CV y carta"]
        C2 --> C3["3 · Búsqueda 😟"]
        C3 --> C4["4 · Oferta y papeles 😟"]
        C4 --> CQ{"¿Ya vive en Irlanda?"}
        CQ -- "no" --> C5["5 · Mudanza 😟"]
        CQ -- "sí" --> C6["6 · Llegada"]
        C5 --> C6
    end

    subgraph PS["② Primaria y Secundaria · primero el registro en el Teaching Council, después busca centro"]
        S1["1 · Papeles 😟"] --> S2["2 · Solicitud"]
        S2 --> S3["3 · Espera y número 😟"]
        S3 --> S4["4 · CV y formulario"]
        S4 --> S5["5 · Búsqueda 😟"]
        S5 --> SQ{"¿Ya vive en Irlanda?"}
        SQ -- "no: se muda y se da de alta" --> S6["6 · Mudanza y alta"]
        SQ -- "sí: solo el alta en Educación" --> S6
    end

    PRG -- "Crèche" --> C1
    PRG -- "Primaria o Secundaria" --> S1
    C6 -- "valida ★ Empieza a trabajar" --> FIN
    S6 -- "valida ★ Empieza a trabajar" --> FIN
    FIN(["✅ Caso cerrado: trabajando"])
    FIN -.-> OTRO(["¿Quiere otro programa?<br/>Entra como nueva: vuelve a ①"])

    subgraph EST["③ Estado del caso, en paralelo a las fases"]
        direction LR
        EA["activa"] -- "termina el recorrido" --> ET["trabajando ✅"]
        EA <-- "para / vuelve" --> EP["pausada"]
        EA -- "lo deja" --> EB["abandono"]
    end

    classDef lead fill:#f2f2f2,stroke:#999,color:#333
    classDef fin fill:#d9f2d9,stroke:#2e7d32,color:#1b5e20
    classDef cierre fill:#fde2e2,stroke:#c62828,color:#8e0000
    class L1,L2,L3,L4,L5,L6,L7,L8,L9 lead
    class FIN,ET fin
    class EB cierre
    class OTRO lead
```

**Cómo leerlo**
- **①** es el embudo comercial: hoy vive en el CRM y queda **fuera del MVP**.
- **②** es lo que sigue la app: 6 fases por programa, en orden. Primaria y Secundaria comparten las mismas fases (en Secundaria, la profe además elige asignaturas).
- **③** es el estado del caso. Va en paralelo: la profe está en una fase **y** tiene un estado. Las reglas finas están en la tabla de la sección ③, más abajo.
- **★** marca una **tarea hito**: una tarea con fecha en el histórico de Sonia.
- **😟** marca un punto de ansiedad o de atasco (ver [Dónde se atascan](#dónde-se-atascan)).

## ① Antes de pagar · lead

Fuera del MVP: lo documentamos para entender de dónde viene la profe y qué espera al entrar.

| Etapa | Qué hace la persona | Qué hace el equipo | Herramienta hoy |
|---|---|---|---|
| Formulario | Deja sus datos en la web | — | WordPress |
| Agente IA | Cuenta qué quiere (programa, situación) | El agente valida si encaja | GoHighLevel (CRM) |
| 3 vídeos | Los ve y confirma que los ha visto | Mensajes automáticos | GoHighLevel |
| Videollamada | Resuelve dudas | Sonia intenta cerrar y pide el pago | Videollamada |
| Pago o presupuesto | Paga en la llamada, o recibe el presupuesto y transfiere | Envía el presupuesto y confirma el cobro | GoHighLevel · transferencia |
| Alta | Recibe sus credenciales | La da de alta en su programa | Alumne (hoy) → **nuestra app** |

El alta es el puente entre los dos mundos: el lead pasa a ser **profe**, se crea su caso en estado `activa` y se marca la primera tarea hito, «Empieza con nosotras». Quien tiene esa tarea ya ha pagado.

## ② Después de pagar · profe

Las fases son las que Sonia define por programa en su presentación (diapositivas 3 y 4), con la columna «Depende de» que ella misma pone. Son el **punto de partida del MVP**: no son código, son datos (filas de `fase` y `tarea`), y Sonia puede añadir, quitar o renombrar fases y tareas desde el admin.

**Reglas del recorrido**
- Las fases van **en orden**, pero el avance es **flexible**: la profe puede marcar tareas de cualquier fase. El avance de una fase es el % de sus tareas hechas.
- **Fase actual** = la primera fase con alguna tarea obligatoria pendiente.
- Al marcar una tarea se guardan **dos fechas**: el día que la apunta y el día que pasó de verdad.
- Algunas tareas las **valida el equipo** (por ejemplo, la tarea final).

### Crèche · primero consigue trabajo, después los papeles

| Fase | Depende de | Tareas | Qué hace la profe | Qué hace el equipo | Herramienta hoy |
|---|---|---|---|---|---|
| 1 · Conoce el proceso 😟 | la profe | ★ Empieza con nosotras · Ver cómo funciona una crèche y el proceso | Ve los vídeos y materiales del proceso | Le da acceso | Alumne |
| 2 · CV y carta | la profe y el equipo | Redactar CV y carta al estilo irlandés · CV y carta corregidos | Los redacta y los envía | Los corrige | WhatsApp · Drive |
| 3 · Búsqueda 😟 | la profe y la crèche | ★ Primer contacto con crèches · Ensayo de entrevista · ★ Primera entrevista | Escribe a crèches y agenda el ensayo | Hace el ensayo de entrevista | Enlace de agenda · WhatsApp |
| 4 · Oferta y papeles 😟 | la profe y el equipo | ★ Primera oferta · Oferta revisada con el equipo · Garda Vetting | Presenta los papeles a tiempo | Le dice si la oferta es buena | WhatsApp |
| 5 · Mudanza 😟 | la profe y el equipo | Piso revisado con el equipo · ★ Llega a Irlanda | Busca piso | Le dice si el piso es buena opción o una estafa | WhatsApp |
| 6 · Llegada | la administración | PPS · Cuenta bancaria · Contrato firmado · ★ **Empieza a trabajar** (`es_final`) | Saca el número fiscal (PPS), abre cuenta y firma | Valida «Empieza a trabajar» | WhatsApp |

### Primaria y Secundaria · primero el registro en el Teaching Council, después busca centro

| Fase | Depende de | Tareas | Qué hace la profe | Qué hace el equipo | Herramienta hoy |
|---|---|---|---|---|---|
| 1 · Papeles 😟 | la profe, su universidad y el Ministerio | ★ Empieza con nosotras · Título y notas · Guías docentes traducidas · C1 oficial (Secundaria: además, elegir asignaturas) | Pide título, notas y guías; se saca el inglés | Revisa la documentación | Drive · WhatsApp · Alumne |
| 2 · Solicitud | la profe y el equipo | Solicitud revisada · ★ Envía la solicitud al Teaching Council | Rellena la solicitud | La revisa antes de enviarla | Drive · WhatsApp |
| 3 · Espera y número 😟 | el Teaching Council | Garda Vetting · ★ Recibe su número del Teaching Council | Completa el Garda Vetting; aporta papeles si se los piden | La acompaña en la espera | WhatsApp |
| 4 · CV y formulario | la profe y el equipo | CV, carta y formulario redactados · Corregidos por el equipo | Los prepara | Los corrige | WhatsApp · Drive |
| 5 · Búsqueda 😟 | los centros | Candidaturas enviadas · Primera entrevista · ★ Primera oferta | Envía candidaturas y hace entrevistas | Estrategia de búsqueda | WhatsApp |
| 6 · Mudanza y alta | la administración | Llega a Irlanda (no obligatoria) · Alta en Educación · ★ **Empieza a trabajar** (`es_final`) | Se muda (si viene de España) y la dan de alta en Educación | Valida «Empieza a trabajar» | WhatsApp |

«Llega a Irlanda» no es obligatoria: la hace quien viene de España y se la salta quien ya vive allí, que en Primaria y Secundaria es la mayoría. Por eso la fase se llama «Mudanza y alta»: el alta en Educación, imprescindible para cobrar, la hacen todas.

### Qué sustituye nuestra app

| Hoy | Problema | En la app |
|---|---|---|
| Etapas del CRM que el equipo mueve a mano, una a una | No están al día | La profe marca sus tareas y el panel se actualiza solo |
| Alumne: módulos con vídeos y materiales | No dice en qué trámite está cada profe ni avisa si se para | Cada `material` cuelga de su `tarea`, y la profe ve su fase, su avance y qué viene después |
| «Nos acordamos» o buscamos en el chat | No se puede crecer sin sumar personas | Panel del equipo con el semáforo de cada profe |
| Intuición sobre dónde se atascan | No se mide | Duración real de cada fase, calculada con las tareas hito |

WhatsApp sigue siendo el canal del día a día: la app no lo sustituye, pero deja de ser el único sitio donde se sabe cómo va cada profe.

## ③ Estado del caso

Cada inscripción de una profe en un programa es un **caso**. Detalle y ejemplo completo en el [ADR-005](<decisiones/ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>).

| Estado | Qué significa | Quién lo pone | Semáforo |
|---|---|---|---|
| `activa` | Está haciendo su recorrido | Automático, al darse de alta | Sí: normal, lenta o parada |
| `pausada` | Ha parado y lo ha avisado (oposiciones, motivos personales…) | El equipo, cuando ella avisa | No |
| `abandono` | Lo deja o deja de responder. **Cierre sin éxito** | El equipo, a mano, tras intentar contactarla. Nunca automático | No |
| `trabajando` | Ha empezado a trabajar de profe en Irlanda. **Cierre con éxito** | El equipo, al validar «Empieza a trabajar» | No |

Una `pausada` que pasa más de 6 meses sin volver pasa a `abandono`. Si vuelve al mismo programa, se reabre su caso.

## Casos especiales

- **Ya vive en Irlanda:** hace el mismo recorrido y se salta «Llega a Irlanda», que no es obligatoria. En Primaria y Secundaria es la mayoría.
- **Quiere otro programa** (por ejemplo, trabajaba en una crèche y ahora quiere Primaria): **entra como nueva**, desde el principio (①). Las exigencias de cada programa son muy distintas (homologar el título, registrarse en el Teaching Council…), así que para simplificar no aprovechamos nada del caso anterior. Su caso de Crèche se queda como estaba y se abre un caso nuevo en el programa nuevo ([ADR-005](<decisiones/ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>)). La experiencia previa le ayuda, pero no se registra.

## Dónde se atascan

Son los puntos que el semáforo del panel del equipo tiene que vigilar (cómo se calcula: [ADR-005](<decisiones/ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>)). La columna «Depende de» dice **a quién hay que mover** cuando una profe se para: a ella, al equipo o a alguien de fuera.

| Dónde | Programa | Por qué se atascan 😟 | Qué hace la app |
|---|---|---|---|
| Arrancar a buscar | Crèche | Según Sonia, se tarda más en lanzarse que en encontrar: de 3 a 10 semanas hasta el primer CV | Aviso temprano si no avanza en Conoce el proceso o en CV y carta |
| Ensayo de entrevista | Crèche | Lo agenda la profe con un enlace: si no lo agenda, no se hace | Tarea visible con su enlace; el panel muestra quién no lo ha hecho |
| Garda Vetting | Todos | Hay 30 días para completarlo; si caduca, se empieza de nuevo | Tarea con plazo (⏳ fase 2: avisos por fecha) |
| Piso | Crèche | Miedo a las estafas | Tarea «Piso revisado con el equipo» |
| Papeles | Primaria y Secundaria | El paso más largo, unos meses: depende de la universidad, del Ministerio y de que se saque el C1 a tiempo | Ve qué papeles le faltan; el equipo ve quién lleva más de lo normal |
| Espera del número | Primaria y Secundaria | De 2 a 4 meses, y 6 o 7 si piden más papeles. No depende ni de ella ni del equipo | Ver «Estoy aquí» calma la ansiedad; el semáforo separa la espera normal de la que no lo es |
| Búsqueda de centro | Primaria y Secundaria | Depende del calendario escolar | ⏳ Con pocos datos, el semáforo será orientativo |
| Todo el recorrido | Todos | Una profe puede ver todos los vídeos y seguir sin mandar un papel | El avance se mide por tareas hechas, no por vídeos vistos |

## Principio de diseño: todo dinámico

Fases, tareas y materiales se crean, se ordenan y se desactivan desde el admin, sin tocar código. Si Sonia añade una fase o quita una tarea, la pantalla de la profe, el panel del equipo y el semáforo se adaptan solos. Lo mismo para un programa o un país nuevos.

## Pendiente

- **Preguntas a Sonia** sobre el final del recorrido y los estados: S1-S6 en [Decisiones_pendientes.md](Decisiones_pendientes.md).
- **Confirmar con Sonia** las tareas de cada fase (las sacamos del texto de sus diapositivas) y qué herramienta usa hoy en cada una.
- Preguntar si la tarea «Empieza a trabajar» la confirma la profe con algún justificante (contrato, primer día) o basta con su aviso.
