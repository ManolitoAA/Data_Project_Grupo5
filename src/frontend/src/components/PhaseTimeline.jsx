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

export default function PhaseTimeline({ phases, selectedPhaseId, onSelect }) {
  return (
    <ol className="timeline">
      {phases.map((phase) => (
        <li key={phase.id} className={`timeline__step timeline__step--${phase.state}`}>
          <button
            type="button"
            className="timeline__button"
            aria-pressed={phase.id === selectedPhaseId}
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
                {phase.date ? ` · ${phase.date}` : ''}
              </span>
            </span>
          </button>

          {phase.tasks && phase.tasks.length > 0 && (
            <ul className="timeline__sublist">
              {phase.tasks.map((task) => {
                const isDone = task.progressStatus === 'validada' || task.progressStatus === 'completada'
                return (
                  <li key={task.id} className={`timeline__subitem ${isDone ? 'timeline__subitem--done' : ''}`}>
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
            </ul>
          )}
        </li>
      ))}
    </ol>
  )
}
