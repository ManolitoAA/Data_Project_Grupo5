# Guion de la demo · estado de la profe

Demo de 5 minutos para el tutor (lunes 04/01 o martes 05/01), con el frontend, la API y la base de datos unidos. Issue [#57](https://github.com/ManolitoAA/Data_Project_Grupo5/issues/57).

## 1. Preparación (el mismo día)

1. Sigue los 5 pasos de [Cómo arrancarlo](../README.md#cómo-arrancarlo). **No te saltes el paso 2** (generar los datos): con datos de otro día cambian los colores y los días.
2. Haz los casos de prueba 1 a 4 de la [sección 5](#5-casos-de-prueba).
3. **Si ensayas la demo ese día, repite el paso 3 del README** después: el ensayo cambia los datos.
4. Deja abiertas dos pestañas:
   - La profe: <http://localhost:5173/>
   - El equipo: <http://localhost:5173/?vista=admin>

El `db/seed.sql` que generas ese día se queda en tu ordenador: no hace falta subirlo.

**Plan B:** si falla el ordenador de la demo, se usa el del ensayo, ya preparado.

## 2. Guion de 5 minutos

| Tiempo | Qué se enseña | Qué se cuenta |
|---|---|---|
| 0:00 – 1:00 | **La profe** `PN-6LJFWD`: su recorrido y «¿Cómo voy?» | Como un paquete de DHL: dónde estoy, qué falta y si voy bien |
| 1:00 – 2:30 | **El ciclo de validación** (pasos abajo) | Lo que pidió Pedro: la profe marca, el equipo revisa y ella se entera |
| 2:30 – 3:30 | **El equipo**: «Resumen» y la ficha de `PN-BY6VCH` | Dónde se atascan, qué tarea va lenta y cuándo hablamos con ella |
| 3:30 – 4:30 | **Configuración**: un país nuevo a partir de Irlanda (pasos abajo) | Sonia abre un país sin tocar código |
| 4:30 – 5:00 | Cierre | Lo siguiente: despliegue (14/01) y login (20/01) |

**Ciclo de validación, paso a paso**

1. Pestaña de la profe: marca «Solicitud revisada». Pasa a «Pendiente de validar».
2. Pestaña del equipo: recarga. En «Pendientes de validar», pulsa «Ver las 2 restantes»: la suya es la última, por ser la más reciente.
3. Ábrela, pulsa «Rechazar» y escribe el motivo, por ejemplo «Falta la firma en la página 2».
4. Pestaña de la profe: recarga. Arriba sale el aviso con el motivo.
5. Vuelve a marcar la tarea.
6. Pestaña del equipo: recarga, ábrela y pulsa «Validar».
7. Pestaña de la profe: recarga. La tarea sale como «✓ Validada».

**País nuevo, paso a paso**

1. En el panel del equipo, pulsa «Configuración» y después «+ Añadir país»: Finlandia, código `FI`.
2. En Finlandia, «+ Crear programa»: nombre «Primaria» y, en «Punto de partida», «Irlanda · Primaria · v1».
3. Se abre el borrador con las fases y las tareas copiadas. Pulsa «Publicar» y confirma.

**No pulsar durante la demo**
- Los materiales de las tareas: sus enlaces son ficticios y no abren.
- «Validar» en la tarea final de una profe que va a medias: su recorrido pasaría al 100 %.

## 3. Las profes de la demo

Los códigos no cambian al regenerar los datos. Los días valen para datos generados ese mismo día.

| Para qué | Código | Programa y fase | Cómo está |
|---|---|---|---|
| **Protagonista** y página de inicio | `PN-6LJFWD` | Primaria · Solicitud | Al ritmo normal, 7 días, 21 %, dos tareas por hacer |
| Con una tarea rechazada | `PN-9MSH64` | Secundaria · Papeles | «Guías docentes traducidas» rechazada, con nota |
| Pendiente de validar | `PN-T3MLW9` | Secundaria · Papeles | «Título y notas» |
| Pendiente de validar | `PN-BHYSQJ` | Primaria · Solicitud | «Solicitud revisada» |
| Pendiente de validar | `PN-PJMNS9` | Primaria · Espera y número | «Garda Vetting» |
| Pendiente de validar | `PN-CLF2VJ` | Crèche · Oferta y papeles | «Primera oferta» |
| Pendiente, y es la última de su fase | `PN-FSPZUH` | Primaria · pasa de Papeles a Solicitud | «C1 oficial»: Papeles sale como «Lista · por confirmar» |
| Parada | `PN-BY6VCH` | Crèche · Búsqueda | 40 días, tarea lenta «Primera entrevista», 4 contactos |
| «¿Cómo voy?» sin histórico | `PN-2GXUYJ` | Crèche · Oferta y papeles | Sin color, 8 días, 53 % |
| Recién empezada | `PN-8DF94V` | Crèche · Conoce el proceso | 17 días, 7 % |
| En pausa | `PN-5HGD74` | Primaria · Papeles | 14 % |
| Ya trabajando | `PN-NP6WLB` | Crèche | 100 % |
| Abandono | `PN-E48GU5` | Crèche | Caso cerrado |

Para abrir una: `http://localhost:5173/?codigo=PN-…` (como la ve ella) o `http://localhost:5173/?vista=admin&profe=PN-…` (su ficha del equipo).

## 4. Preguntas probables

- **¿Por qué hay tantas «Parado»?** Son datos simulados, con bastantes profes lentas a propósito para probar el semáforo. Con datos reales cambiará.
- **¿Una profe sale del rojo solo con marcar la tarea?** Sí: ella ya ha entregado y ahora le toca al equipo. Lo ve como «por confirmar» y, si se rechaza, los días vuelven a contar. Lo confirmaremos con Sonia en enero.
- **¿Cómo entra una profe nueva?** Todavía no se puede desde la aplicación. Está previsto para la semana 3.
- **¿Puede terminar sin hacer todos los pasos?** Sí, si el equipo valida que ya trabaja. Lo confirmaremos con Sonia en enero.
- **¿Qué pasa con las profes que ya van a medias si cambia un programa?** Nada: cada una sigue la versión con la que empezó. Los cambios valen para las que empiecen después ([ADR-010](<decisiones/ADR-010 - Versiones del recorrido.md>)).
- **¿Se ven datos personales?** No. Cada profe es un código, los datos son simulados y la API no devuelve ni nombres ni emails de las profes.

## 5. Casos de prueba

Contra la API, sin mocks y **en este orden**, con los datos recién generados y la base de datos recreada.

| # | Paso | Resultado esperado |
|---|---|---|
| 1 | Arrancar siguiendo el README | <http://localhost:8000/health> responde `{"status":"ok"}` y el frontend abre |
| 2 | Abrir `/` | `PN-6LJFWD` en Solicitud, con 21 % |
| 3 | Pulsar «¿Cómo voy?» con `PN-6LJFWD`, `PN-BY6VCH` y `PN-2GXUYJ` | «Vas al ritmo de la mayoría»; un mensaje neutro con botón de contacto; «Aún no tenemos datos para comparar esta fase» |
| 4 | Abrir `/?vista=admin` | 5 tareas en la cola (se ven 4 y «Ver las 1 restantes») y el semáforo con los tres colores |
| 5 | `PN-6LJFWD` marca «Solicitud revisada» y recarga | «Pendiente de validar» y 29 % |
| 6 | Recargar el panel del equipo | 6 tareas en la cola. La suya es la última: pulsar «Ver las 2 restantes» |
| 7 | El equipo la rechaza sin motivo y luego con motivo | Sin motivo no deja; con motivo, sale de la cola |
| 8 | La profe recarga | Aviso arriba con el motivo, y 21 % |
| 9 | La profe la vuelve a marcar y el equipo la valida | El aviso desaparece; al recargar, «✓ Validada» |
| 10 | Abrir `PN-FSPZUH`; el equipo le rechaza «C1 oficial» y ella recarga | Antes, Papeles sale «Lista · por confirmar». Después, está en Papeles y el aviso explica por qué |
| 11 | Abrir la ficha de `PN-BY6VCH` | «Tarea lenta: Primera entrevista» y 4 contactos en el recorrido |
| 12 | Abrir `PN-5HGD74` y `PN-NP6WLB` | «Tu proceso está en pausa» y «¡Ya estás trabajando en Irlanda!» |
| 13 | Configuración: crear Finlandia, copiar Primaria y publicar | Se publica, y `PN-6LJFWD` no cambia |
| 14 | `docker compose stop api` y recargar las 3 pantallas | Un mensaje de error en cada una, ninguna en blanco. Después, `docker compose start api` |
| 15 | Vista de la profe a 375 px de ancho | Se lee y se usa sin desplazamiento lateral |

El ensayo se hace en un ordenador distinto de los usados para programar la demo. Quien lo haga cierra la #57 con un comentario: ordenador, fecha, commit y resultado de cada caso.
