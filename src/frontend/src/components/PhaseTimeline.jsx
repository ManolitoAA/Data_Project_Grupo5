const STATE_LABELS = { done: 'Hecha', current: 'Estás aquí', next: 'Más adelante' }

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
              <span className="timeline__state">{STATE_LABELS[phase.state]}</span>
            </span>
          </button>
        </li>
      ))}
    </ol>
  )
}
