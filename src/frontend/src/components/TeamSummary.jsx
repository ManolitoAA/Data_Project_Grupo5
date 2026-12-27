import { findWorstPhase, plural, summarize } from '../team.js'

const PACE_LABELS = { stalled: 'paradas', slow: 'más lentas', on_track: 'normal', null: 'sin semáforo' }

function WorstPhase({ phase, isSingleProgram, describeProgram, onSelect }) {
  if (!phase) return <section className="card headline"><h2 className="headline__title">Ninguna profe está parada</h2></section>
  const isOne = phase.counts.stalled === 1
  return (
    <section className="card headline">
      <div>
        <h2 className="headline__title">Donde más se atascan: {phase.phaseName}</h2>
        <p>
          {!isSingleProgram && `En ${describeProgram(phase)}, `}
          <strong>{phase.counts.stalled} de {phase.teachers}</strong> profes de esta fase {isOne ? 'está parada' : 'están paradas'}.
        </p>
      </div>
      <button type="button" className="button" onClick={() => onSelect({ phase, pace: 'stalled' })}>
        {isOne ? 'Ver su ficha' : `Ver a las ${phase.counts.stalled}`}
      </button>
    </section>
  )
}

function PhaseBar({ phase, longest, onSelect }) {
  return (
    <li>
      <button type="button" className="phase-bar" onClick={() => onSelect({ phase })}>
        <span className="phase-bar__name">{phase.phaseName}</span>
        <span className="phase-bar__total">{phase.teachers}</span>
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
      </button>
    </li>
  )
}

// Aggregated data only: no names or codes of teachers here.
export default function TeamSummary({ distribution, teachers, describeProgram, onSelect }) {
  const summary = summarize(distribution)
  const longest = Math.max(1, ...summary.flatMap((program) => program.phases.map((phase) => phase.teachers)))
  const unknownCount = teachers.filter((teacher) => teacher.pace === null).length
  return (
    <>
      <WorstPhase phase={findWorstPhase(distribution)} isSingleProgram={summary.length === 1} describeProgram={describeProgram} onSelect={onSelect} />
      {unknownCount > 0 && (
        <p className="legend">
          <span className="pace-dot pace-fill--unknown" aria-hidden="true" />
          En gris, {plural(unknownCount, 'profe', 'profes')} sin semáforo: en pausa o sin histórico para comparar.
        </p>
      )}
      <div className={`journeys ${summary.length === 1 ? 'journeys--one' : ''}`}>
        {summary.map((program) => (
          <section key={program.id} className="card">
            <div className="card__head">
              <h2 className="journeys__title">{describeProgram({ program: program.name, country: program.country })}</h2>
              <p className="hint">{plural(program.total, 'profe', 'profes')}</p>
            </div>
            <ol className="journeys__phases">
              {program.phases.map((phase) => <PhaseBar key={phase.order} phase={phase} longest={longest} onSelect={onSelect} />)}
            </ol>
          </section>
        ))}
      </div>
    </>
  )
}
