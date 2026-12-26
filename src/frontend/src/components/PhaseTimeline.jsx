import { countDoneTasks, getTaskStatusLabel, isTaskDone } from './TaskChecklist.jsx'

const STATE_LABELS = { done: 'Hecha', current: 'Estás aquí', next: 'Más adelante' }
const TASK_STATUS_LABELS = {
  validada: 'Validada (OK)',
  completada: 'Hecha',
  rechazada: 'Rechazada',
}

function getTaskLabel(task) {
  if (task.progressStatus === 'completada' && task.requiresValidation) {
    return 'Pendiente de validar'
  }
  return TASK_STATUS_LABELS[task.progressStatus] ?? 'Pendiente'
}

export default function PhaseTimeline({ phases, selectedPhaseId, onSelect, onOpenDetail }) {
  return (
    <ol className="timeline">
      {phases.map((phase) => {
        const isExpanded = phase.id === selectedPhaseId
        const tasks = phase.tasks ?? []
        const doneCount = countDoneTasks(tasks)

        return (
          <li
            key={phase.id}
            className={`timeline__step timeline__step--${phase.state} ${isExpanded ? 'timeline__step--expanded' : ''}`}
          >
            <button
              type="button"
              className="timeline__button"
              aria-expanded={isExpanded}
              aria-current={phase.state === 'current' ? 'step' : undefined}
              onClick={() => onSelect(phase.id)}
            >
              <span className="timeline__marker" aria-hidden="true">
                {phase.state === 'done' ? '✓' : phase.order}
              </span>
              <span className="timeline__text">
                <span className="timeline__name">{phase.name}</span>
                <span className="timeline__state">
                  {STATE_LABELS[phase.state]}
                  {tasks.length > 0 ? ` · ${doneCount}/${tasks.length}` : ''}
                  {phase.startedAt ? ` · ${phase.startedAt}` : ''}
                </span>
              </span>
              <span className="timeline__chevron" aria-hidden="true">
                {isExpanded ? '▾' : '▸'}
              </span>
            </button>

            {isExpanded && (
              <ul className="timeline__sublist">
                {tasks.map((task) => {
                  const isDone =
                    task.progressStatus === 'validada' || task.progressStatus === 'completada'
                  return (
                    <li
                      key={task.id}
                      className={`timeline__subitem ${isDone ? 'timeline__subitem--done' : ''}`}
                    >
                      <span className="timeline__dot" aria-hidden="true" />
                      <span className="timeline__subtext">
                        <span className="timeline__subname">{task.name}</span>
                        <span className="timeline__submeta">
                          {phase.state !== 'next' ? getTaskStatusLabel(task) : ''}
                          {task.completedAt ? `${phase.state !== 'next' && getTaskStatusLabel(task) ? ' · ' : ''}${task.completedAt}` : ''}
                      </span>
                      </span>
                    </li>
                  )
                })}

                {phase.lastContact && (
                  <li className="timeline__subitem timeline__subitem--contact">
                    <span className="timeline__dot" aria-hidden="true" />
                    <span className="timeline__subtext">
                      <span className="timeline__subname">
                        Contactado <span className="tag tag--contact">Equipo</span>
                      </span>
                      <span className="timeline__submeta">{phase.lastContact}</span>
                    </span>
                  </li>
                )}

                {phase.supportNote && (
                  <li className="timeline__subitem timeline__subitem--support">
                    <span className="timeline__dot" aria-hidden="true" />
                    <span className="timeline__subtext">
                      <span className="timeline__subname">Ayuda del equipo</span>
                      <span className="timeline__submeta">{phase.supportNote}</span>
                    </span>
                  </li>
                )}

                <li className="timeline__subitem timeline__subitem--action">
                  <div className="timeline__actions">
                    {onOpenDetail && (
                      <button
                        type="button"
                        className="chip timeline__detail-btn"
                        onClick={() => onOpenDetail(phase.id)}
                      >
                        Ver detalle de la fase
                      </button>
                    )}
                    {phase.state === 'current' && import.meta.env.VITE_CONTACT_URL && (
                      <a
                        className="chip timeline__contact-btn"
                        href={import.meta.env.VITE_CONTACT_URL}
                      >
                        Contactar con el equipo
                      </a>
                    )}
                  </div>
                </li>
              </ul>
            )}
          </li>
        )
      })}
    </ol>
  )
}
