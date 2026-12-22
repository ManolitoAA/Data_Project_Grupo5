---
tipo: adr
id: ADR-007
estado: propuesta   # propuesta | aceptada | rechazada | sustituida
fecha: 2026-12-21
decisores: [Manolo]
sustituye: 
sustituida-por: 
tags: [adr, stack, frontend]
---
# ADR-007 · Tecnología de frontend

> [!summary] Decisión en una frase
> Usamos **React con Vite, en su versión mínima** (CSS propio, `fetch` nativo, sin librerías de UI ni gestor de estado), para la pantalla de la profe y el panel del equipo. El panel tiene que permitir editar fases, tareas y materiales, y lo heredará alguien que con toda probabilidad conoce React.

## Contexto
- Hito **31/12**: pantalla de la profe, con frontend y API FastAPI (#5). Hito **14/01**: panel del equipo con estado agregado y semáforo (#6). Hito **20/01**: login.
- La pantalla de la profe es sencilla: ver fases, marcar tareas y ver el progreso. Se abre desde un enlace, casi siempre en el móvil (mobile-first). Objetivo UX: *calmar la ansiedad*.
- El panel del equipo es más interactivo. Requisito del cliente ([`PROJECT_INFO.md`](<../../PROJECT_INFO.md>) §1): las fases, tareas y materiales **se crean desde el admin, no en código**. Eso supone formularios, listas que se editan, validar y rechazar tareas, y filtros, todo con estado en el cliente.
- Sonia no programa. Quien mantenga el producto después del máster será alguien externo.
- Regla del proyecto ([`AGENTS.md`](<../../AGENTS.md>) §4): mínimas dependencias y nada de frameworks por tenerlos.
- La API (FastAPI) está decidida. El frontend solo hace `fetch` a sus endpoints.
- Propuesta de partida, con Astro: [`docs/Anotaciones_Manolo/stack-opciones.html`](<../Anotaciones_Manolo/stack-opciones.html>).

## Opciones consideradas
| Opción | A favor | En contra |
|---|---|---|
| **HTML + CSS + JS sin herramientas** | Cero dependencias y cero build. | El layout se copia en cada página. El admin editable obliga a escribir a mano el render y el estado de listas y formularios. |
| **Astro (estático)** | Escribe HTML normal y envía 0 KB de framework. Ideal para la pantalla de la profe. | El admin editable acabaría en JS a mano o en islas de React, con dos modelos mentales en el mismo proyecto. Mucha menos gente lo conoce para mantenerlo. |
| **React + Vite, mínimo** | Componentes y estado para el admin. Es el estándar del mercado, así que quien lo herede lo conoce. Vite da un build simple y rápido. Genera estáticos. | Unos 45 KB comprimidos de framework, que no se notan en el móvil a esta escala. Añade Node y un paso de build. |
| **React + Tailwind + shadcn/ui + Recharts** | Muy rápido para prototipar. | Cuatro dependencias para problemas que no tenemos. Más código que leer y más peso. |
| **Next.js** | Todo integrado. | Servidor de Node propio, routing y SSR que no necesitamos: ya tenemos la API en FastAPI. |

## Alternativa sin dependencia
- **¿Se puede con lo nativo?** La pantalla de la profe, sí: HTML, CSS y `fetch`.
- **¿Por qué no basta?** El admin editable (crear y ordenar fases, tareas y materiales, validar tareas) es justo el caso para el que existe React. Hacerlo a mano sería escribir un mini framework propio, que es peor de mantener que React.
- **Coste de meterla:** `react`, `react-dom` y `vite` (este último solo para desarrollo), con lockfile. Un `npm run build` en el CI y en la imagen. No hay lock-in en el despliegue: el build genera estáticos.

## Decisión
**React + Vite, en versión mínima.** Ganó a Astro por el admin editable y por el mantenimiento a largo plazo. Ganó a HTML sin herramientas porque evita reescribir a mano lo que React ya resuelve. Límites que nos ponemos:

- **CSS propio**: sin Tailwind ni librerías de componentes.
- **`fetch` nativo**: sin axios ni React Query.
- **Estado con `useState`/`useReducer`**: sin Redux ni Zustand.
- **Pantalla de la profe sin librería de gráficas**: la barra de progreso es CSS.
- Router: solo cuando haya más de una pantalla que lo pida. Si llega, va con su justificación en la PR.
- La librería de gráficas del panel del equipo queda **fuera de este ADR** (propuesta: ECharts) y va en un ADR propio.

## Consecuencias
- Positivas: estándar del mercado, fácil de heredar, preparado para el admin editable, y un build estático que se puede servir desde Cloud Run o desde un bucket.
- Negativas / deuda que asumimos: Node entra en el proyecto para el build. La pantalla de la profe pesa algo más que con Astro. Falta decidir cómo se sirve el estático en GCP, que irá en el ADR de despliegue.
- Qué tendría que pasar para revisarla: que el peso o el tiempo de carga en el móvil se midan como un problema real para las profes.

## Preguntas que nos pueden hacer en la defensa
> [!question]- Si queríais mínimas dependencias, ¿por qué no Astro o HTML?
> Porque el cliente pide crear fases, tareas y materiales desde el admin, y eso es estado en el cliente. Lo valoramos (ver `stack-opciones.html`): Astro era mejor para la pantalla de la profe, pero nos obligaba a mezclar dos modelos o a escribir JS a mano para el admin.

> [!question]- ¿Por qué no Next.js?
> Ya tenemos la API en FastAPI. Next añadiría un servidor de Node, routing y SSR que no necesitamos.

> [!question]- ¿No es React demasiado para una pantalla tan sencilla?
> Para la pantalla de la profe sí sería suficiente algo más ligero, pero la diferencia (unos 45 KB) no se nota en el móvil. Lo compensamos con límites explícitos: sin librerías de UI, sin gestor de estado y sin librería de gráficas en esa pantalla.

## Relacionado
- [Índice de decisiones](Decisiones.md)
- Issues #5 (vista de la profe) y #6 (panel admin)
- [`stack-opciones.html`](<../Anotaciones_Manolo/stack-opciones.html>)
