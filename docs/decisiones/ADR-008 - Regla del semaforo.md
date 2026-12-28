---
tipo: adr
id: ADR-008
estado: sustituida   # propuesta | aceptada | rechazada | sustituida
fecha: 2026-12-21
decisores: []
sustituye: 
sustituida-por: ADR-012
tags: [adr, semaforo, analitica]
---
# Regla del semáforo: percentiles p75 y p90 por fase

> [!summary] Decisión en una frase
> Una profe `activa` sale **Normal**, **Más lento** o **Parado** comparando los días que lleva en su fase con el **p75 y el p90 de lo que tardaron las profes que ya terminaron esa fase**, porque los tiempos de cada fase son muy desiguales y así los umbrales salen de los datos y se ajustan solos.

## Contexto
- El panel del equipo tiene que decir quién se ha quedado parada (*estado agregado*, semáforo). Es el centro del reto «seguimiento tipo DHL».
- El [ADR-003](<ADR-003 - Modelo entidad-relación del MVP.md>) ya fijó «normal, lenta (>p75) o parada (>p90)» y el [ADR-005](<ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>) cómo se aplica (solo a `activa`, calculado cada día, mínimo de 20 casos). Pero ninguno explica **por qué esa regla y no otra**. Este ADR lo explica y compara las alternativas.
- Los nombres de los tres colores son los de la presentación de Sonia: **Normal, Más lento, Parado**.
- Restricciones:
  - Las duraciones son muy desiguales. Hay esperas que no dependen de la profe: el número del Teaching Council tarda de 2 a 4 meses, y 6 o 7 si piden más papeles. Una sola profe atípica puede mover mucho una media.
  - Fases y programas son dinámicos: Sonia los crea desde el admin. Una regla con días escritos a mano se queda vieja en cuanto cambia el recorrido.
  - Pocos datos: en el CSV solo 13 profes llegan a «Empieza a trabajar», y hay 43 filas con fiabilidad baja o media ([Decisiones pendientes](<../Decisiones_pendientes.md>), punto 5).
  - Privacidad: el cálculo solo usa `progreso` y la plantilla del recorrido, nunca `usuario`.

## Cómo se calcula
1. **Duración de una fase terminada** = fecha del hito que cierra la fase − fecha del hito que la abre (`progreso.fecha_real`), por profe.
2. **Umbrales por programa y fase**: `p75` y `p90` de esas duraciones, con `percentile_cont` en PostgreSQL. Entran el histórico de Sonia y las profes de la app que ya han cerrado la fase.
3. **Profe actual** (`profesor.estado = 'activa'`): días en la fase = hoy − fecha en que la empezó.
   - Hasta el p75: **Normal**.
   - Por encima del p75 y hasta el p90: **Más lento**.
   - Por encima del p90: **Parado**.
4. **Mínimo de 20 casos** por fase (ADR-005). Por debajo, la fase no se pinta de color.
5. `pausada`, `abandono` y `trabajando` no llevan semáforo (ADR-005).

En pantalla se cuenta sin estadística: «3 de cada 4 profes la acaban en 60 días» (p75) y «9 de cada 10 la acaban en 90» (p90).

## Opciones consideradas
| Opción | A favor | En contra |
|---|---|---|
| **A. Percentiles p75 / p90 por fase** (elegida) | Salen de los datos y se ajustan solos a cada fase y a fases nuevas. Resisten a los casos atípicos. Se explican fácil («más que 9 de cada 10»). PostgreSQL los calcula nativo. | Hacen falta suficientes casos por fase. Siempre habrá un 25 % «Más lento» por definición, aunque el proceso vaya bien. |
| B. Media ± desviación típica por fase | Conocida. | Una profe que esperó 7 meses dispara la media y la desviación: el umbral sube y deja de avisar. Supone una distribución simétrica que estas esperas no tienen. |
| C. Días fijos por fase, puestos por Sonia | Lo entiende cualquiera. Funciona sin datos. | Alguien tiene que mantenerlos a mano para cada fase y programa. Reflejan la intuición, no lo medido (y medir es parte del reto). Se quedan viejos. |
| D. Días sin avanzar (sin marcar ninguna tarea) | Muy simple. No necesita histórico. | Mezcla fases muy distintas: 30 días sin novedad es normal en la espera del número y alarmante en el CV. Daría muchas falsas alarmas. |
| E. Mediana (p50) y p90 | La mediana es la referencia más estable. | Con el p50, la mitad de las profes sale «Más lento» siempre. Demasiado ruido para un equipo pequeño. |

## Alternativa sin dependencia
No añade ninguna dependencia: `percentile_cont` es nativo de PostgreSQL ([ADR-001](<ADR-001 - Tipo de base de datos.md>)). El cálculo vive en una consulta SQL o en la API, en un solo sitio (regla de AGENTS.md: cada regla de negocio en un único lugar).

## Decisión
Opción **A**, porque:
- se adapta sola a cada fase y a lo que Sonia cambie;
- no la tumba un caso atípico;
- separa dos niveles de aviso con sentido: el p75 es «vigila» (pasa 1 de cada 4) y el p90 es «actúa» (solo 1 de cada 10), así el equipo se centra en pocas profes;
- se explica en una frase.

Los porcentajes 75 y 90 se guardan como **constantes con nombre en un único sitio**, para poder ajustarlos tras validarlos con Sonia sin tocar nada más.

## Consecuencias
- Positivas:
  - El semáforo mide, no opina: con más datos, mejor criterio.
  - Mismo cálculo para todos los programas y para fases nuevas.
  - Da la base para la otra pregunta del reto: cuánto dura de verdad cada fase.
- Negativas / deuda que asumimos:
  - Al principio muchas fases no tendrán 20 casos y saldrán sin color. Mientras tanto, ⏳ falta decidir si se usa el dato de todo el programa (ADR-005 lo deja abierto).
  - Si el proceso real empeora para todas, los umbrales suben con él: el semáforo compara con las demás profes, no con un objetivo.
  - Depende de que los hitos tengan fecha fiable. Las filas dudosas del CSV (punto 5 de Decisiones pendientes) pueden mover los percentiles.
- Qué tendría que pasar para revisarla:
  - Sonia dice que los avisos no cuadran con su experiencia (demasiadas o pocas alertas).
  - Una fase con estacionalidad clara (búsqueda de centro según el calendario escolar) necesita umbrales por época del año.

## Pendiente de validar con Sonia
- ¿Los nombres «Normal, Más lento, Parado» le valen para el equipo?
- ¿Le cuadra que una profe salga «Parado» al pasar lo que tardan 9 de cada 10? ¿Prefiere más o menos avisos?
- ¿Hay fases en las que sabe que la espera es larga y no quiere aviso (por ejemplo, la espera del número)?

## Preguntas que nos pueden hacer en la defensa
> [!question]- ¿Por qué percentiles y no la media?
> Porque las esperas son muy desiguales. Una profe que tardó 7 meses en recibir su número sube mucho la media y apenas mueve el p75. La media dejaría de avisar justo cuando hace falta.

> [!question]- ¿Por qué el 75 y el 90 y no otros?
> Son dos niveles de aviso: «vigila» y «actúa». Con el 50, la mitad de las profes saldría en ámbar siempre. Con el 95, casi nadie saldría en rojo con los pocos datos que hay. Están en constantes y se ajustan tras hablar con Sonia.

> [!question]- ¿Por qué no que Sonia ponga los días de cada fase?
> Porque el reto es medir, no repetir la intuición. Y porque las fases son dinámicas: unos días escritos a mano habría que mantenerlos fase a fase y se quedarían viejos.

> [!question]- ¿Y si una fase tiene pocos datos?
> Con menos de 20 profes que la hayan terminado, no se pinta color (ADR-005). Preferimos no avisar a avisar mal.

> [!question]- ¿Siempre va a haber un 25 % en «Más lento»?
> Sí, de las que ya terminaron. Pero las que están activas ahora pueden ir todas bien: se comparan con el histórico, no entre ellas. Por eso el aviso fuerte es el p90.

## Relacionado
- [ADR-001 - Tipo de base de datos](<ADR-001 - Tipo de base de datos.md>)
- [ADR-003 - Modelo entidad-relación del MVP](<ADR-003 - Modelo entidad-relación del MVP.md>)
- [ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA](<ADR-005 - Ajustes al modelo entidad-relación tras la revisión QA.md>)
- [Decisiones pendientes](<../Decisiones_pendientes.md>)
- [Índice de decisiones](Decisiones.md)
