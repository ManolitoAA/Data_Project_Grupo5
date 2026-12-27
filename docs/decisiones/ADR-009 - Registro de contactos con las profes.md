---
tipo: adr
id: ADR-009
estado: propuesta   # propuesta | aceptada | rechazada | sustituida
fecha: 2026-12-24
decisores: [Rafa]
sustituye: 
sustituida-por: 
tags: [adr, modelo-datos, contacto, crm, privacidad]
---
# Registro de contactos con las profes: manual ahora, CRM después

> [!summary] Decisión en una frase
> Guardamos los contactos del equipo con cada profe en una tabla nueva, `contacto`, que **el equipo rellena a mano** y que ya admite contactos traídos de **GoHighLevel** (`origen` = `manual` o `crm`), porque así funciona sin depender del acceso al CRM y no hay que rehacer la tabla si llega.

## Contexto
- La ficha de la profe (#41) tiene que enseñar sus contactos y cuál fue el último. En la línea temporal son los puntos finos (issue #38).
- El equipo habla con las profes sobre todo por WhatsApp. Sonia tiene GoHighLevel (GHL) vinculado a WhatsApp. El CRM no se modifica, solo se usa su API (`AGENTS.md`, §1).
- Restricciones:
  - **Plazo:** el último contacto con Sonia es el 14/01 y todavía no tenemos acceso a su cuenta.
  - **Privacidad:** nunca se guarda el contenido de las conversaciones. Solo fecha, canal, quién y una nota corta.
  - **Sin sobreingeniería:** se construye lo que pide el hito, no una integración que quizá no haga falta.

### Qué da la API de GoHighLevel
Sale de su documentación. **No la hemos probado con la cuenta de Sonia.**

| Tema | Qué hay |
|---|---|
| Mensajes | Fecha, canal (incluye WhatsApp, email y llamada), dirección y texto. Se pueden pedir por contacto y entre dos fechas. |
| Enlace con la profe | Se puede buscar el contacto por email. |
| Autenticación | Token privado, con permisos de solo lectura: `contacts.readonly` y `conversations/message.readonly`. |
| Límites | 100 peticiones cada 10 segundos y 200.000 al día. |
| Plan | Según la ayuda de GHL, los planes Starter y Unlimited tienen acceso básico a la API. Falta saber cuál tiene Sonia. |

Lo que **no** resuelve:
- **Quién escribió.** La documentación avisa de que el usuario del mensaje no indica con seguridad quién lo envió.
- **De qué se habló.** Da el texto completo, no una nota corta. Además, el texto viene siempre en la respuesta, así que habría que descartarlo nosotros.
- **Lo que pasa fuera del CRM**, por ejemplo un WhatsApp desde un móvil que no esté conectado.
- **El ruido.** Una conversación son muchos mensajes: habría que agruparlos, por ejemplo uno por día y canal.

### El agente IA de Sonia
La API distingue los mensajes salientes creados por IA y permite consultar los agentes configurados. No sabemos si el de Sonia sigue activo después del pago ni qué registra, así que no contamos con él para apuntar contactos.

## Opciones consideradas
| Opción | A favor | En contra | Coste | Cuándo |
|---|---|---|---|---|
| A. Solo registro manual | No depende de nadie. Se sabe quién y de qué se habló. No se lee ninguna conversación. | El equipo tiene que apuntarlo; si se olvida, el «último contacto» no es real. | Sin cuotas nuevas | Cabe ya |
| B. Solo lectura desde el CRM | Nadie apunta nada. Fechas y canales exactos. | Depende del acceso, del plan y de que hablen por el WhatsApp conectado. No dice bien quién ni de qué. El texto pasa por nuestro sistema. | ⏳ Depende del plan de Sonia | Solo si hay acceso antes del 14/01 |
| **C. Híbrida: una tabla con `origen`, empezando por lo manual** (elegida) | Funciona desde el primer día, como A. Si llega el acceso, se añade la lectura sin rehacer la tabla. | Hasta entonces tiene la misma pega que A. Si se juntan los dos orígenes, habrá que evitar duplicados. | Sin cuotas nuevas para la parte manual | Lo manual, ya; el CRM, si se confirma |

## Alternativa sin dependencia
La decisión no añade ninguna dependencia: es una tabla de PostgreSQL ([ADR-001](<ADR-001 - Tipo de base de datos.md>)). La lectura del CRM, si se hace, tendrá que justificar en su PR cómo llama a la API.

## Decisión
Opción **C**. Ahora se construye **solo la parte manual**; la lectura del CRM queda para cuando Sonia confirme el acceso y que merece la pena.

### Tabla `contacto`
El modelo pasa de 10 a **11 tablas** (las 8 del ADR-003, las 2 del [ADR-010](<ADR-010 - Versiones del recorrido.md>) y esta). Amplía el [ADR-003](<ADR-003 - Modelo entidad-relación del MVP.md>) y el [ADR-005](<ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>), que siguen vigentes.

| Campo | Regla | Por qué |
|---|---|---|
| `profesor_id` | Obligatorio | Cuelga del caso y no de la persona, como `progreso`: si cambia de programa, cada contacto queda en el suyo. |
| `fecha` | Obligatoria | El día del contacto. `creado_en` es cuándo se apuntó, que puede ser después. |
| `canal` | `llamada`, `whatsapp` o `email` | Los canales que pide la issue. |
| `registrado_por` | Obligatorio si es `manual`; puede ir vacío si es `crm` | El CRM no dice con seguridad quién fue, y preferimos vacío a inventado. Lo asegura un `CHECK`. |
| `nota` | Opcional, máximo 200 caracteres | Resume de qué se habló. El límite dificulta pegar una conversación. |
| `origen` | `manual` o `crm`; por defecto `manual` | Permite añadir el CRM sin cambiar la tabla. |

- **El último contacto se calcula, no se guarda**: es el de fecha más reciente. Así no puede quedar desfasado.
- **No se une a `fase` ni a `tarea`**: la línea temporal lo coloca por su fecha.
- **No se puede borrar** una profe ni un usuario que tenga contactos (`ON DELETE RESTRICT`), como en el resto del modelo.

### Reglas para la API
La base de datos no las comprueba; lo hace la API ([contrato](<../arquitectura/Contrato API.md>)):
- Quien registra tiene que ser del equipo (`rol = 'staff'`). Hasta que haya login (20/01), firma el usuario staff de demo, como en las validaciones.
- La fecha no puede ser futura.
- Hacen falta dos operaciones: leer los contactos de una profe y **registrar uno a mano**. La segunda no estaba en la issue, pero sin ella no hay registro manual.
- Los endpoints son `GET` y `POST /admin/teachers/{code}/contacts`, con las mismas rutas que la vista del equipo (#41).
- Propuesta para la vista de la profe (#40): enseñar solo fecha y canal. La nota es interna del equipo.

## Consecuencias
- Positivas:
  - La #38 no se bloquea si Sonia no puede dar acceso al CRM.
  - Ninguna conversación entra en nuestro sistema.
  - Se puede ver qué profes llevan tiempo sin contacto.
- Negativas / deuda que asumimos:
  - El dato vale lo que apunte el equipo. Si no se registra, parecerá que nadie ha hablado con la profe.
  - La nota es texto libre: el límite no impide escribir datos personales. El formulario (#41) tiene que avisarlo, y al anonimizar a una profe (ADR-005) hay que vaciar también sus notas.
  - No se distingue un intento sin respuesta de una conversación; de momento se apunta en la nota («No contesta»).
  - La tabla admite `crm`, pero todavía nada lo rellena. En los datos simulados hay algunos de ejemplo.
- Qué tendría que pasar para revisarla:
  - Sonia da acceso al CRM y confirma que habla con las profes por ahí después del pago: se añade la lectura.
  - El equipo no apunta los contactos: el registro manual no sirve y hay que automatizarlo.
  - Sonia confirma la regla de los intentos antes de `abandono` (S6 en [Decisiones pendientes](<../Decisiones_pendientes.md>)): haría falta un campo para contarlos.

## Pendiente de validar con Sonia
- ¿Desde qué número y aplicación habláis con las profes después del pago? ¿Pasa por el CRM?
- ¿Qué plan de GoHighLevel tenéis y nos daríais un token de solo lectura?
- ¿El email del CRM es el mismo que usará la profe en la app?
- ¿El agente IA sigue activo después del pago? ¿Qué registra?
- ¿Apuntaríais a mano las llamadas y los contactos importantes?

## Preguntas que nos pueden hacer en la defensa
> [!question]- ¿Por qué no leéis los contactos del CRM directamente?
> Porque depende de un acceso que aún no tenemos y no da todo lo que hace falta: ni quién escribió con seguridad ni un resumen. La tabla está preparada para añadirlo.

> [!question]- ¿Por qué `origen` si hoy todo es manual?
> Porque la opción elegida es híbrida y dice de dónde sale cada dato. También decide una regla: un contacto manual exige autor y uno del CRM no.

> [!question]- ¿Cómo protegéis la privacidad?
> No guardamos conversaciones: solo fecha, canal, quién y una nota de 200 caracteres como máximo. Si se lee el CRM, el texto se descarta y no se guarda.

> [!question]- ¿Por qué no guardáis el último contacto en `profesor`?
> Porque se saca de `contacto`. Guardarlo dos veces permite que no coincidan.

## Fuentes
- [Especificación oficial de la API de GoHighLevel](https://github.com/GoHighLevel/highlevel-api-docs)
- [Límites de uso](https://marketplace.gohighlevel.com/docs/other/rate-limits)
- [Planes y acceso a la API](https://help.gohighlevel.com/support/solutions/articles/48001060529-highlevel-api-documentation)

## Relacionado
- [ADR-001 - Tipo de base de datos](<ADR-001 - Tipo de base de datos.md>)
- [ADR-003 - Modelo entidad-relación del MVP](<ADR-003 - Modelo entidad-relación del MVP.md>)
- [ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA](<ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>)
- [Diagrama ER](<../Modelo_Datos/modelo_er.svg>)
- [Índice de decisiones](Decisiones.md)
