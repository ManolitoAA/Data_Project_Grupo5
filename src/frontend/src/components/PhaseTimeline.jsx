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
        const doneCount = tasks.filter(
          (t) => t.progressStatus === 'validada' || t.progressStatus === 'completada'
        ).length
        const contactMessage =
          phase.lastContact ??
          (phase.state === 'current'
            ? 'Te contactamos hace 2 días para revisar cómo vas.'
            : null)

        return (
          <li
            key={phase.id}
            className={`timeline__step timeline__step--${phase.state} ${isExpanded ? 'timeline__step--expanded' : ''}`}
          >
            <button
              type="button"
              className="timeline__button"
              aria-expanded={isExpanded}
              aria-pressed={isExpanded}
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
                  {phase.date ? ` · ${phase.date}` : ''}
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
                          {getTaskLabel(task)}
                          {task.date ? ` · ${task.date}` : ''}
                        </span>
                      </span>
                    </li>
                  )
                })}

                {contactMessage && (
                  <li className="timeline__subitem timeline__subitem--contact">
                    <span className="timeline__dot" aria-hidden="true" />
                    <span className="timeline__subtext">
                      <span className="timeline__subname">
                        Contactado <span className="tag tag--contact">Equipo</span>
                      </span>
                      <span className="timeline__submeta">{contactMessage}</span>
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
                    {phase.state === 'current' && (
                      <a
                        className="chip timeline__contact-btn"
                        href={
                          phase.contactUrl ??
                          'mailto:hola@profesnomadas.com?subject=Duda%20sobre%20mi%20recorrido'
                        }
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
