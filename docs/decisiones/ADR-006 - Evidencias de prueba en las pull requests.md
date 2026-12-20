---
tipo: adr
id: ADR-006
estado: propuesta   # propuesta | aceptada | rechazada | sustituida
fecha: 2026-12-20
decisores: [Joaquín, Rafa]
sustituye: 
sustituida-por: 
tags: [adr, proceso, ci, qa]
---
# ADR-006 · Evidencias de prueba en las pull requests

> [!summary] Decisión en una frase
> Cada PR deja **evidencias de prueba** dentro de la propia PR: el autor marca los **criterios de aceptación** y cuenta qué ejecutó y qué obtuvo; cada persona que aprueba prueba por su cuenta y deja sus **evidencias de revisión** sobre el último commit. Un check del CI (**Evidencias de prueba**) lo exige: 1 aprobación con evidencias para entrar en `develop` y 2 para pasar a `main`.

## Contexto
- El flujo es rama de trabajo → `develop` → `main` ([`CONTRIBUTING.md`](<../../CONTRIBUTING.md>)): 1 aprobación para `develop` y 2 para `main`.
- Una aprobación solo dice «alguien pulsó Aprobar». No dice **qué** se comprobó. Si algo se aprueba mal, no hay forma de reconstruir qué se probó ni por qué se dio por bueno.
- Varias PR ya entraron sin ninguna review registrada (#17, #18, #20).
- Trabajamos con agentes de IA (Claude): bajan la probabilidad de error, pero pueden interpretar mal una instrucción. Justo por eso interesa que quede escrito qué hicieron y qué devolvieron.
- En desarrollo con historias de usuario, lo habitual es que cada historia tenga **criterios de aceptación**, que los pruebe quien desarrolla, después quien revisa, y que ambos lo dejen evidenciado.
- Propuesta de Joaquín, aprobada en el grupo el 20/12. Rafa señaló que lo más importante es la revisión de `develop` a `main`.

## Opciones consideradas
| Opción | A favor | En contra |
|---|---|---|
| **A. Evidencias en la PR + check obligatorio** | Trazabilidad junto al cambio; el CI impide olvidarse; no añade dependencias. | Un poco más de trabajo por PR; el check queda en rojo hasta la última aprobación. |
| B. Evidencias en la PR, sin check | Cero configuración. | Depende de la memoria de cada uno: con prisa, se salta. |
| C. Evidencias en una carpeta del repo (`docs/evidencias/PR-NNN.md`) | Todo en archivos versionados. | Si el revisor sube su archivo, es un commit nuevo y el ruleset **anula todas las aprobaciones** (`dismiss_stale_reviews_on_push`): bucle sin fin. Además, llena el repo de archivos que no son del producto. |
| D. Evidencias solo en `develop` → `main` | Menos trabajo en el día a día. | Los errores se descubren tarde, cuando ya hay varias PR mezcladas en `develop`. |

## Decisión
**A.**
- **Autor**, en la descripción de la PR:
  - `## Criterios de aceptación`: los de la issue, como casillas, todas marcadas.
  - `## Evidencias del autor`: qué ejecutó y qué obtuvo, con los pasos para repetirlo.
- **Cada revisor que aprueba**: una review con `## Evidencias de revisión`, sobre el **último commit**: qué probó y el resultado.
- **Cuántas:** 1 aprobación con evidencias en las PR a `develop`; 2 en `develop` → `main`. La del autor no cuenta.
- **Check:** `.github/workflows/evidencias.yml`, con la lógica en `.github/scripts/evidencias.js`. Lee el script de la rama destino, para que una PR no pueda relajar su propia comprobación. Reutiliza las acciones ya fijadas en el CI (`actions/checkout`, `actions/github-script`): sin dependencias nuevas.
- **Obligatorio:** el check se añade a los rulesets de `develop` y `main` (`.github/rulesets/*.json`). Lo aplica un administrador del repositorio.

Norma completa: [`CONTRIBUTING.md`](<../../CONTRIBUTING.md>) §5 · Detalle técnico: [`docs/ci.md`](<../ci.md>).

## Consecuencias
- Positivas:
  - Cada aprobación cuenta qué se probó: si algo falla después, se sabe dónde mirar.
  - Las pruebas del revisor son independientes de las del autor, no una firma.
  - Los criterios de aceptación de la issue se arrastran hasta la PR, y no se olvidan.
- Negativas / deuda que asumimos:
  - Más trabajo por PR. Se compensa con que el agente redacta las evidencias.
  - Cada push nuevo obliga a volver a revisar el último commit (ya pasaba con las aprobaciones).
  - El check sale en rojo hasta que llega la última aprobación; es lo esperado, no un error.
  - El check comprueba que las evidencias **existen**, no que sean buenas: eso sigue dependiendo de quien revisa.
- Qué tendría que pasar para revisarla:
  - Que el coste supere al beneficio en PR triviales (por ejemplo, erratas): valorar una etiqueta que exima del check.
  - Que el equipo crezca y haga falta un formato más estructurado (plantillas de issue con criterios obligatorios).

## Preguntas que nos pueden hacer en la defensa
> [!question]- ¿No es burocracia, si ya hay que aprobar las PR?
> Al revés: la aprobación sola es la burocracia, porque no dice qué se comprobó. Las evidencias convierten la aprobación en una revisión real y dejan rastro.

> [!question]- Si usáis Claude, ¿para qué revisar a mano?
> Porque un agente también puede malinterpretar algo. Quien aprueba sigue siendo responsable, y sus evidencias muestran qué comprobó él o su agente.

> [!question]- ¿Por qué en la PR y no en archivos del repo?
> Porque un archivo subido por el revisor sería un commit nuevo y anularía las aprobaciones. En la PR quedan guardadas para siempre y junto al cambio.

> [!question]- ¿Cómo sabe el CI que las evidencias son del último commit?
> GitHub guarda en cada review el commit que se revisó. El check solo cuenta las que apuntan al último.

## Relacionado
- Issue #24
- [`CONTRIBUTING.md`](<../../CONTRIBUTING.md>) · [`docs/ci.md`](<../ci.md>) · [Configuración del repo](<../configuracion-repo.md>)
- [Índice de decisiones](Decisiones.md)
