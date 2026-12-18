---
tipo: adr
id: ADR-001
estado: aceptada   # propuesta | aceptada | rechazada | sustituida
fecha: 2026-12-14
decisores: [Manolo]
sustituye: 
sustituida-por: 
tags: [adr, bbdd]
---
# ADR-001 · Tipo de base de datos

> [!summary] Decisión en una frase
> Usamos **PostgreSQL** (relacional, con **JSONB** para lo semiestructurado) como base de datos de la aplicación, porque el dominio son entidades muy relacionadas y lo que Sonia quiere medir son **agregaciones con JOINs** (cuánto dura cada fase, quién está parada), que en NoSQL habría que sacar a otro sitio.

## Contexto
- Profes Nómadas quiere seguir a cada profe "como un paquete de DHL": en qué fase está, qué le falta y cuánto tarda frente al resto. Ver [Modelo de datos](<../arquitectura/Modelo de datos.html>).
- Las fases y tareas tienen que ser **dinámicas**: Sonia las crea y reordena desde un admin, y cada perfil tiene su propio recorrido.
- Lo que Sonia quiere medir (diapositiva 11): duración real de cada fase, dónde se atascan o abandonan, qué se asocia a llegar a Irlanda. Todo son **agregados sobre varias tablas**.
- Requisitos del reto: que cuide la privacidad ("un número en vez del nombre"), fácil de mantener y adaptar, desplegado en GCP con su **coste en euros**.
- Lo que el equipo ya sabe: PostgreSQL, SQL con JOINs y subconsultas, psycopg y Compose con Postgres (apuntes del máster: SQL 1, SQL 2 y Docker 4). NoSQL en GCP llega más adelante en el máster.
- Inclinación inicial de Manolo: NoSQL, por **flexibilidad de esquema** (que cada cambio de Sonia no obligue a migrar).

## Opciones consideradas
| Opción | A favor | En contra |
|---|---|---|
| **A. PostgreSQL (+ JSONB)** · local en Docker, Cloud SQL en GCP | Relaciones con FK e integridad; JOINs, `GROUP BY`, `percentile_cont`, funciones ventana para la analítica; ACID al reordenar fases; JSONB para lo que no tiene forma fija; el equipo ya lo domina; SQLAlchemy/FastAPI muy maduros. | Cambios de estructura (no de contenido) requieren migración; Cloud SQL tiene coste fijo aunque no haya tráfico. |
| **B. Firestore** (documental, serverless) | Sin esquema; serverless y con capa gratuita; tiempo real nativo; encaja con Cloud Run. | Sin JOINs; agregaciones limitadas (count/sum/avg, sin `GROUP BY` ni percentiles): la vista del equipo exigiría desnormalizar o exportar a BigQuery; sin FK, la integridad (progreso que apunta a una tarea borrada) queda en el código; modelar N:M es incómodo. |
| **C. MongoDB** (Atlas) | Documentos flexibles; `$lookup` y pipelines de agregación. | Fuera de GCP nativo; el `$lookup` es un JOIN peor que el de SQL; mismo problema de integridad que B; nadie del equipo lo ha usado en el máster. |
| **D. Híbrido**: Firestore para la app + BigQuery para analítica | Cada pieza en lo suyo. | Dos almacenes y un pipeline de sincronización para un MVP de 5 semanas; más coste de mantenimiento, justo lo que Sonia pide evitar. |

## Decisión
**A. PostgreSQL.** El argumento de la flexibilidad no se sostiene aquí: lo que Sonia cambia (añadir una fase, una tarea, un perfil) son **filas**, no columnas. En el [Modelo de datos](<../arquitectura/Modelo de datos.html>) una fase nueva es un `INSERT INTO fase`, sin migración. La migración solo aparece cuando **nosotros** añadimos funcionalidades, y eso ocurre igual en NoSQL (cambia el código que lee los documentos).

Donde sí hay forma variable (las respuestas del formulario del lead, que cambia sin avisarnos) usamos **JSONB**, que da la flexibilidad documental sin perder lo relacional.

En cambio, lo que en Firestore cuesta mucho aquí es una consulta: "mediana de días por fase" es un `percentile_cont` con `GROUP BY`, y "profes paradas" es un JOIN entre profe, fase actual y esa mediana.

## Consecuencias
- Positivas:
  - Integridad garantizada por la BBDD (FK, `UNIQUE`, `CHECK`), no por el código.
  - La analítica que pide Sonia sale en SQL directo; si crece, se exporta a BigQuery sin rediseñar.
  - Mismo motor en local (Docker, `postgres:17`) y en la nube (Cloud SQL para PostgreSQL).
  - Privacidad por diseño: datos personales en una tabla aparte, con permisos separados.
- Negativas / deuda que asumimos:
  - Los cambios de estructura se aplican con scripts SQL versionados (o la herramienta de migraciones que fije el ADR de stack).
  - Cloud SQL cobra por instancia encendida, incluso sin uso. La instancia más pequeña ronda los 10 €/mes (**verificar en la calculadora de GCP** para el apartado de costes). Alternativas si el coste aprieta: apagar la instancia fuera de demos, o un Postgres gestionado con capa gratuita.
- Qué tendría que pasar para revisarla:
  - Que necesitemos sincronización en tiempo real offline en móvil a gran escala.
  - Que el volumen de eventos (p. ej. tracking de vídeos segundo a segundo) crezca a millones de filas al día. En ese caso, esos eventos irían a BigQuery o Pub/Sub, y el resto seguiría en Postgres.

## Preguntas que nos pueden hacer en la defensa
> [!question]- ¿Por qué no NoSQL, si el journey tiene que ser dinámico?
> Porque lo dinámico es el contenido, no la estructura. Fases y tareas son filas que el admin crea; no hace falta cambiar el esquema. Lo poco que sí es variable (respuestas del formulario) va en una columna JSONB.

> [!question]- ¿Por qué no Firestore, que es serverless y gratis?
> Lo que Sonia quiere medir son agregados entre entidades (duración por fase, abandonos por programa). Firestore no hace JOINs ni percentiles: habría que duplicar datos o montar un pipeline a BigQuery. Para un MVP es más complejidad, no menos.

> [!question]- ¿Cómo garantizáis la privacidad?
> Las profes se identifican por un código; nombre y email viven en una tabla `usuario` separada que la analítica nunca lee. El histórico de Sonia entra sin ninguna persona asociada.

> [!question]- ¿Cuánto cuesta?
> Ver el apartado de costes del proyecto. La BBDD es el componente con coste fijo (Cloud SQL); el resto (Cloud Run) escala a cero.

## Relacionado
- Máster (apuntes de Manolo, fuera del repo): SQL 1, SQL 2, SQL 3, Docker 4
- Proyecto: [00 Data Project](<../00 Data Project.md>) · [Modelo de datos](<../arquitectura/Modelo de datos.html>) · [Decisiones](<Decisiones.md>)
