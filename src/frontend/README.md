# Frontend · Profes Nómadas (mock del MVP)

React + Vite (ADR-007). Mock navegable de la pantalla de la profe (#5) y del panel del equipo (#6).

## Arrancar

```bash
cd src/frontend
npm install
npm run dev        # http://localhost:5173
npm run build      # genera dist/
```

## Pantallas

| URL | Qué enseña |
|---|---|
| `/?codigo=P-001` (por defecto) | Primaria, al día. La fase «Llegada a Irlanda» no tiene tareas. |
| `/?codigo=P-002` | Crèche, parada 52 días en «Búsqueda». |
| `/?codigo=P-003` | Secundaria, con «Registro aprobado» rechazada y su nota. |
| `/?codigo=P-004` | Primaria, ya trabajando en Irlanda. |
| `/?codigo=P-999` | Código inexistente. |
| `/?vista=admin` | Panel del equipo. |

## Datos

Todo el acceso a datos pasa por `src/api.js`. Con `VITE_API_URL` vacío (ver `.env.example` en la raíz del repo) usa los mocks en memoria de `src/mocks/`; con una URL, llama a la API con `fetch`. Las pantallas no cambian. Los cambios en modo mock se pierden al recargar.
