# Data Project · Profes Nómadas (Grupo 5) — documentación

Aquí está **qué** construimos, **por qué** lo decidimos así y **qué nos queda**. Si en la defensa nos preguntan "¿por qué X?", la respuesta tiene que estar aquí, en un ADR.

Qué es el proyecto (negocio, glosario, equipo): [PROJECT_INFO.md](../PROJECT_INFO.md). Cómo se trabaja: [AGENTS.md](../AGENTS.md).

## Mapa
| Sección | Qué va | Entrada |
|---|---|---|
| Decisiones | ADRs: stack, tipo de BBDD, Cloud Run, Terraform… | [decisiones/Decisiones.md](decisiones/Decisiones.md) |
| Arquitectura | Modelo de datos (ER), diagramas, API, despliegue | [Diagrama ER vigente](Modelo_Datos/modelo_er.svg) · [Modelo de datos del 17/12](<arquitectura/Modelo de datos.html>) |
| Modelo de datos | Modelo acordado, revisión QA del ER y del seed | [Modelo_Datos/](Modelo_Datos/): [revisión del ER](Modelo_Datos/revision_modelo_er.md) · [QA del seed](Modelo_Datos/qa_seed.md) |
| Pendientes | Decisiones abiertas y preguntas para Sonia | [Decisiones_pendientes.md](Decisiones_pendientes.md) |
| Bitácora | Qué hemos hecho, decidido y aprendido, por fecha | [bitacora.md](bitacora.md) |
| Negocio | Customer journey, perfiles, flujo del lead, MVP | [Customer Journey](Customer_Journey.md) (de lead a `trabajando`), [MVP](Anotaciones_Joaquin/MVP.md) |
| Q&A Sonia | Preguntas a negocio y sus respuestas | [dudas_generales](Anotaciones_Joaquin/dudas_generales.md) |
| Hitos | Fechas y entregables | [Roadmap/Hitos.md](Roadmap/Hitos.md) |
| Guion de la demo | Preparación, guion de 5 minutos, casos de prueba y preguntas probables | [guion-demo.md](guion-demo.md) |
| Repaso primera entrega | Reunión con el tutor del 21/12: páginas para proyectar y para repasar. Son la foto de ese día | [presentacion-tutor.html](presentacion-tutor.html) · [demo-tutor.html](demo-tutor.html) |

## Notas de partida
- Manolo: [Anotaciones_Manolo/](Anotaciones_Manolo/) (flujo, perfiles, stack actual, cosas a desarrollar)
- Joaquín: [Customer_Journey (borrador)](Anotaciones_Joaquin/Customer_Journey.md) · [MVP](Anotaciones_Joaquin/MVP.md) · [UX_Ideas](Anotaciones_Joaquin/UX_Ideas.md) · [dudas_generales](Anotaciones_Joaquin/dudas_generales.md)
- Presentación del reto: [PDF_Edem/](PDF_Edem/)

## Convenciones
- **Formato:** Markdown normal, legible en GitHub y en cualquier editor.
- **Idioma:** español.
- **Enlaces:** relativos de Markdown, `[texto](ruta/nota.md)`. Si la ruta tiene espacios, entre `< >`: `[ADR-001](<decisiones/ADR-001 - Tipo de base de datos.md>)`.
- **Nombres de archivo:** legibles y con espacios (`ADR-001 - Tipo de base de datos.md`, `Acta 2026-12-14 - Kickoff.md`). Sin fechas en el nombre salvo en actas.
- **Plantillas** en [_plantillas/](_plantillas/): `ADR`, `Acta`, `Pregunta Sonia`. Copia la plantilla y rellénala.
- **Cabecera (frontmatter):** `tipo` (adr | acta | qa | arquitectura | negocio), `estado` y `tags`.
- **Etiquetas:** pocas y fijas. Por tipo: `adr`, `acta`, `qa`. Por área: `bbdd`, `backend`, `frontend`, `cloud`, `negocio`.
- **Imágenes y diagramas exportados:** en `_adjuntos/`.
- **Diagramas:** Mermaid dentro de la nota siempre que se pueda; GitHub lo renderiza.
