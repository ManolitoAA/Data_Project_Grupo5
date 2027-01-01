import { formatShortDate, isTaskDone } from '../journey.js'
import { countDoneTasks, getTaskStatusLabel } from './TaskChecklist.jsx'

const STATE_LABELS = { done: 'Hecha', current: 'Estás aquí', next: 'Más adelante' }

export default function PhaseTimeline({ phases, awaitingPhases, selectedPhaseId, onSelect, onOpenDetail }) {
  return (
    <ol className="timeline">
      {phases.map((phase) => {
        const isExpanded = phase.id === selectedPhaseId
        const isAwaiting = awaitingPhases.includes(phase)
        const tasks = phase.tasks ?? []
        const doneCount = countDoneTasks(tasks)

        return (
          <li
            key={phase.id}
            className={`timeline__step timeline__step--${phase.state} ${isAwaiting ? 'timeline__step--awaiting' : ''} ${isExpanded ? 'timeline__step--expanded' : ''}`}
          >
            <button
              type="button"
              className="timeline__button"
              aria-expanded={isExpanded}
              aria-current={phase.state === 'current' ? 'step' : undefined}
              onClick={() => onSelect(phase.id)}
            >
              <span className="timeline__marker" aria-hidden="true">
                {phase.state === 'done' || isAwaiting ? '✓' : phase.order}
              </span>
              <span className="timeline__text">
                <span className="timeline__name">{phase.name}</span>
                <span className="timeline__state">
                  {isAwaiting ? 'Lista · por confirmar' : STATE_LABELS[phase.state]}
                  {tasks.length > 0 ? ` · ${doneCount}/${tasks.length}` : ''}
                  {phase.startedAt ? ` · Desde ${formatShortDate(phase.startedAt)}` : ''}
                </span>
              </span>
              <span className="timeline__chevron" aria-hidden="true">
                {isExpanded ? '▾' : '▸'}
              </span>
            </button>

            {isExpanded && (
              <ul className="timeline__sublist">
                {tasks.map((task) => {
                  const isDone = isTaskDone(task)
                  const statusLabel = phase.state !== 'next' ? getTaskStatusLabel(task) : ''
                  const completedLabel = formatShortDate(task.completedAt)
                  return (
                    <li
                      key={task.id}
                      className={`timeline__subitem ${isDone ? 'timeline__subitem--done' : ''}`}
                    >
                      <span className="timeline__dot" aria-hidden="true" />
                      <span className="timeline__subtext">
                        <span className="timeline__subname">{task.name}</span>
                        <span className="timeline__submeta">
                          {statusLabel}
                          {completedLabel ? `${statusLabel ? ' · ' : ''}${completedLabel}` : ''}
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
