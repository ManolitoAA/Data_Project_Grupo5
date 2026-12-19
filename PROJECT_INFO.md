# PROJECT_INFO.md — Profes Nómadas · Data Project Grupo 5

> **Qué es el proyecto** (negocio, glosario, hitos, equipo, enlaces).
> **Cómo se trabaja** (stack, estructura, comandos, convenciones, reglas) está en `AGENTS.md`.
> Cada dato vive en un solo fichero: no copies nada de uno a otro, enlaza.

---

## 1. Qué es el proyecto

**Cliente:** [Profes Nómadas](https://www.profesnomadas.com) (Sonia) — ayuda a profesores españoles a trabajar en Irlanda en tres programas: **Crèche** (0-5 años), **Primaria** y **Secundaria**.

**Problema:** hoy todo es manual y está repartido (WhatsApp, GoHighLevel, Drive, Alumne, Notion, WordPress). Para saber cómo va una profe hay que mirar en varios sitios, y Alumne (el aula virtual actual) no dice en qué trámite está cada una ni avisa si se para.

**Reto:** seguir el proceso de cada profe **como un paquete de DHL**:

1. **Pantalla de la profe** — ve sus fases, marca en cuál está y qué viene después (checklist + progreso). Objetivo UX: *calmar la ansiedad*.
2. **Panel del equipo (admin)** — por dónde va cada profe y quién se ha quedado parada (*estado agregado*, semáforo).
3. **Los datos detrás** — ordenar el histórico y calcular cuánto dura cada fase, dónde se atascan, qué se asocia a "llegar a Irlanda".

Requisitos del cliente: funcionar con un enlace, fácil de mantener, **adaptable** (fases, tareas y materiales se crean desde el admin, no en código) y que **cuide la privacidad**. La IA conversacional queda para otra fase.

### Glosario (usar siempre estos términos)
| Término | Significado |
|---|---|
| **profe** | La clienta/alumna. Se identifica por un `codigo` anónimo, nunca por nombre fuera de `usuario`. |
| **programa** | Crèche, Primaria o Secundaria (de un país: hoy solo Irlanda). Tiene su recorrido de fases. |
| **perfil** | Programa + situación (p. ej. *Primaria · vivo en España*). **Fuera del MVP**: hoy el recorrido depende solo del programa. |
| **fase** | Lo que Sonia llama "paso" en sus diapositivas (Papeles, Solicitud, Espera…). Dinámica, por programa. |
| **tarea** | Check dentro de una fase. |
| **material** | Vídeo, PDF o imagen de una tarea (cuelga de la tarea, no hay "módulos"). |
| **lead** | Persona antes de pagar (formulario → CRM → 3 vídeos → llamada). **Fuera del MVP.** |

Detalle: `docs/arquitectura/Modelo de datos.html`, `docs/Anotaciones_Joaquin/Customer_Journey.md`, `docs/Anotaciones_Joaquin/MVP.md`.

---

## 2. Hitos

| Fecha | Entregable |
|---|---|
| **21/12** | Modelo de datos (ER) + Customer Journey · BBDD en local con Docker y datos simulados |
| **31/12** | Estado de la profe: **frontend + backend (API)** |
| **14/01** | Despliegue en **GCP** + vista agregada + Terraform. ⚠️ Último contacto con Sonia |
| **20/01** | Login, perfiles, entrega final desplegada |

Requisitos del máster: GitHub, GitHub Actions, CI/CD, Pull Requests, **coste de la app en €**, Sonia y Pedro como colaboradores, un `AGENTS.md` bien configurado. Fuente: `docs/Roadmap/Hitos.md`.

---

## 3. Equipo

| Persona | Rol |
|---|---|
| Manolo | ⏳ |
| Joaquín | ⏳ |
| Rafa | ⏳ |
| Javier | ⏳ |
| Laura | ⏳ |

Colaboradores externos: **Sonia** (Profes Nómadas, cliente) y **Pedro** (EDEM).

---

## 4. Enlaces

| Qué | Dónde |
|---|---|
| Web del cliente | https://www.profesnomadas.com |
| Repositorio | https://github.com/ManolitoAA/Data_Project_Grupo5 |
| Presentación del reto | `docs/PDF_Edem/Presentación Profes Nómadas - Reto EDEM.pptx` |
| Índice de documentación | `docs/00 Data Project.md` |
| Decisiones (ADRs) | `docs/decisiones/Decisiones.md` |
| Preguntas a Sonia | `docs/qa-sonia/Q&A Sonia.md` |
| Proyecto GCP | ⏳ |
| URL desplegada | ⏳ (14/01) |
