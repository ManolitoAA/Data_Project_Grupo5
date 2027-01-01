import { formatShortDate, isAwaitingValidation, isTaskDone } from '../journey.js'

export { isTaskDone }

const MATERIAL_LABELS = { video: 'Vídeo', pdf: 'PDF', imagen: 'Imagen' }

export function getTaskStatusLabel(task) {
  if (task.progressStatus === 'validada') return '✓ Validada'
  if (isAwaitingValidation(task)) return 'Pendiente de validar'
  if (task.progressStatus === 'completada') return 'Hecha'
  if (task.progressStatus === 'rechazada') return 'Rechazada'
  return ''
}


export function countDoneTasks(tasks) {
  return tasks.filter(isTaskDone).length
}

function TaskStatusTag({ task, showsDate }) {
  if (task.progressStatus === 'validada') {
    return <span className="tag tag--ok">{getTaskStatusLabel(task)}</span>
  }
  if (isAwaitingValidation(task)) {
    return (
      <span className="tag tag--wait">
        {getTaskStatusLabel(task)}
        {showsDate && task.completedAt ? ` · ${formatShortDate(task.completedAt)}` : ''}
      </span>
    )
  }
  if (task.progressStatus === 'rechazada') {
    return (
      <span className="tag tag--rejected">
        {getTaskStatusLabel(task)}
        {task.note ? ` · ${task.note}` : ''}
      </span>
    )
  }
  return null
}

export default function TaskChecklist({ tasks, onToggle, isReadOnly = false }) {
  const visibleTasks = tasks.filter((task) => !task.isArchived || isTaskDone(task))

  if (visibleTasks.length === 0) {
    return <p className="empty">Aún no hay tareas en esta fase. Te avisaremos cuando el equipo las añada.</p>
  }

  return (
    <ul className="checklist">
      {visibleTasks.map((task) => {
        const isChecked = isTaskDone(task)
        return (
          <li key={task.id} className="task">
            <label className="task__row">
              <input
                type="checkbox"
                className="task__input"
                checked={isChecked}
                disabled={isReadOnly || task.isArchived}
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
                  <TaskStatusTag task={task} showsDate={!isReadOnly} />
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
                    {material.title ? `${material.title} (${MATERIAL_LABELS[material.type]})` : `Ver guía (${MATERIAL_LABELS[material.type]})`}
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
