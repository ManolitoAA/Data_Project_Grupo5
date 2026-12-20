# 🧭 Customer Journey

> **Borrador de partida.** La versión final es [docs/Customer_Journey.md](../Customer_Journey.md).

## Paso a paso

1. **Formulario** de contacto inicial.
2. **Conversación con un agente IA** (Claude) a través del CRM para validar qué quiere el cliente.
3. Se le envían **3 vídeos** que el cliente debe confirmar que vio.
4. Si vio todos, puede pedir una **videollamada**.
5. Durante la llamada, Sonia intenta **cerrar el negocio** pidiéndole el pago.
6. Resultado de la llamada:
   - **6a. Se paga en la llamada** → Sonia le da el alta y le envía las credenciales de ingreso a la plataforma **Alumne**.
   - **6b. No se cierra en la llamada** → se le envía el presupuesto y el monto a cobrar.
7. El cliente confirma que quiere, **transfiere**, y se le da de alta en Alumne y se define su **perfil**.
8. **Alumne es el SaaS a reemplazar.**
   - Tener un perfil **admin** y otro de **usuario**.
   - El *journey* tiene que ser **dinámico** y creable desde la vista de admin.
   - Cada perfil tendrá sus propios vídeos, documentos y elementos que se van configurando.
9. Lo mismo aplica para el **semáforo de DHL**: todo dinámico.

```mermaid
flowchart TD
    A[1. Formulario de contacto] --> B[2. Agente IA vía CRM]
    B --> C[3. Envío de 3 vídeos]
    C --> D{¿Vio los 3?}
    D -- Sí --> E[4. Videollamada]
    E --> F{5. ¿Paga en la llamada?}
    F -- Sí --> G[6a. Alta + credenciales Alumne]
    F -- No --> H[6b. Envío de presupuesto]
    H --> I[7. Confirma y transfiere]
    I --> J[Alta en Alumne + perfil]
```

---

## 💬 Opinión personal

Para mí el foco, más allá de las etapas o pasos que haya, es tener **todo lo más dinámico posible**: si Sonia quiere agregar una etapa más (o quitarla), que se cree de forma "linda" y *ad hoc* con lo previo y, si hace falta, que se genere un semáforo de avance, etc.
