import { findWorstPhase, plural, summarize } from '../team.js'

const PACE_LABELS = { stalled: 'paradas', slow: 'más lentas', on_track: 'normal', null: 'sin histórico' }

function WorstPhase({ phase, isSingleProgram, onSelect }) {
  if (!phase) return <section className="card headline"><h2 className="headline__title">Ninguna profe está parada</h2></section>
  const isOne = phase.stalled === 1
  return (
    <section className="card headline">
      <div>
        <h2 className="headline__title">Donde más se atascan: {phase.name}</h2>
        <p>
          {!isSingleProgram && `En ${phase.program}, `}
          <strong>{phase.stalled} de {phase.total}</strong> profes de esta fase {isOne ? 'está parada' : 'están paradas'}.
        </p>
      </div>
      <button type="button" className="button" onClick={() => onSelect({ phaseId: phase.id, pace: 'stalled' })}>
        {isOne ? 'Ver su ficha' : `Ver a las ${phase.stalled}`}
      </button>
    </section>
  )
}

function PhaseBar({ phase, longest, onSelect }) {
  return (
    <li>
      <button type="button" className="phase-bar" onClick={() => onSelect({ phaseId: phase.id })}>
        <span className="phase-bar__name">{phase.name}</span>
        <span className="phase-bar__total">{phase.total}</span>
        <span className="phase-bar__track" aria-hidden="true">
          {phase.paces.map(({ pace, count }) => (
            <span key={pace} className={`pace-fill pace-fill--${pace ?? 'unknown'}`} style={{ width: `${(count / longest) * 100}%` }} />
          ))}
        </span>
        <span className="phase-bar__paces">
          {phase.paces.map(({ pace, count }) => (
            <span key={pace}>
              <span className={`pace-dot pace-fill--${pace ?? 'unknown'}`} aria-hidden="true" />
              {count}<span className="visually-hidden"> {PACE_LABELS[pace]}</span>
            </span>
          ))}
        </span>
        <span className="phase-bar__normal">{phase.normalDays === null ? 'Sin histórico' : `Lo normal: ${phase.normalDays} días`}</span>
      </button>
    </li>
  )
}

// Aggregated data only: no names or codes of teachers here.
export default function TeamSummary({ programs, teachers, onSelect }) {
  const summary = summarize(programs, teachers)
  const longest = Math.max(1, ...summary.flatMap((program) => program.phases.map((phase) => phase.total)))
  const unknownCount = teachers.filter((teacher) => teacher.pace === null).length
  return (
    <>
      <WorstPhase phase={findWorstPhase(summary)} isSingleProgram={programs.length === 1} onSelect={onSelect} />
      {unknownCount > 0 && (
        <p className="legend">
          <span className="pace-dot pace-fill--unknown" aria-hidden="true" />
          En gris, {plural(unknownCount, 'profe', 'profes')} en fases sin histórico para comparar.
        </p>
      )}
      <div className={`journeys ${summary.length === 1 ? 'journeys--one' : ''}`}>
        {summary.map((program) => (
          <section key={program.name} className="card">
            <div className="card__head">
              <h2 className="journeys__title">{program.name}</h2>
              <p className="hint">{plural(program.total, 'profe', 'profes')}</p>
            </div>
            <ol className="journeys__phases">
              {program.phases.map((phase) => <PhaseBar key={phase.id} phase={phase} longest={longest} onSelect={onSelect} />)}
            </ol>
          </section>
        ))}
      </div>
    </>
  )
}
