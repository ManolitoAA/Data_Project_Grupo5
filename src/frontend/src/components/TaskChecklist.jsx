const MATERIAL_LABELS = { video: 'Vídeo', pdf: 'PDF', imagen: 'Imagen' }
const CHECKED_STATUSES = ['completada', 'validada']

export function countDoneTasks(tasks) {
  return tasks.filter((task) => CHECKED_STATUSES.includes(task.progressStatus)).length
}

function TaskStatusTag({ task }) {
  if (task.progressStatus === 'validada') {
    return <span className="tag tag--ok">Validada (OK)</span>
  }
  if (task.progressStatus === 'completada' && task.requiresValidation) {
    return <span className="tag tag--wait">Pendiente de validar</span>
  }
  if (task.progressStatus === 'rechazada') {
    return <span className="tag tag--rejected">Rechazada{task.note ? ` · ${task.note}` : ''}</span>
  }
  return null
}

export default function TaskChecklist({ tasks, onToggle, isReadOnly = false }) {
  if (tasks.length === 0) {
    return <p className="empty">Aún no hay tareas en esta fase. Te avisaremos cuando el equipo las añada.</p>
  }
  return (
    <ul className="checklist">
      {tasks.map((task) => {
        const isChecked = CHECKED_STATUSES.includes(task.progressStatus)
        return (
          <li key={task.id} className="task">
            <label className="task__row">
              <input
                type="checkbox"
                className="task__input"
                checked={isChecked}
                disabled={isReadOnly}
                onChange={(event) => onToggle(task.id, event.target.checked)}
              />
              <span className="task__box" aria-hidden="true">
                <svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5" /></svg>
              </span>
              <span className="task__body">
                <span className="task__name">{task.name}</span>
                <span className="task__tags">
                  {!task.isRequired && <span className="tag">Opcional</span>}
                  {task.isExtra && (
                    <span className="tag tag--extra">
                      Pedido adicional{task.extraMessage ? ` · ${task.extraMessage}` : ''}
                    </span>
                  )}
                  {task.isArchived && isChecked && (
                    <span className="tag tag--archived">Ya no es necesaria</span>
                  )}
                  <TaskStatusTag task={task} />
                </span>
              </span>
            </label>
            {task.materials.length > 0 && (
              <div className="task__materials">
                {task.materials.map((material) => (
                  <a
                    key={`${material.type}-${material.title}`}
                    className="chip"
                    href={material.url}
                    target="_blank"
                    rel="noreferrer"
                    title={material.title}
                  >
                    {MATERIAL_LABELS[material.type]}
                    <span className="visually-hidden">: {material.title} (se abre en otra pestaña)</span>
                  </a>
                ))}
              </div>
            )}
          </li>
        )
      })}
    </ul>
  )
}
