import { useEffect, useState } from 'react'
import { getAdminOverview, reviewTask } from './api.js'
import TrafficLight from './components/TrafficLight.jsx'
import PaceBars from './components/PaceBars.jsx'
import ReviewPanel from './components/ReviewPanel.jsx'

const ALL_PROGRAMS = ''
const PACE_ORDER = { stalled: 0, slow: 1, on_track: 2 }
const COUNT_LABELS = [
  { pace: 'on_track', label: 'Normal' },
  { pace: 'slow', label: 'Más lento' },
  { pace: 'stalled', label: 'Parado' },
]
const LOAD_ERROR = 'No hemos podido cargar el panel. Recarga la página en un momento.'
const REVIEW_ERROR = 'No hemos podido guardar la revisión. Inténtalo de nuevo.'

function byUrgency(a, b) {
  return PACE_ORDER[a.pace] - PACE_ORDER[b.pace] || b.daysInPhase - a.daysInPhase
}

function formatDate(isoDate) {
  return new Date(isoDate).toLocaleDateString('es-ES', { day: 'numeric', month: 'short' })
}

function ProgramTabs({ programs, selected, onSelect }) {
  const tabs = [{ value: ALL_PROGRAMS, label: 'Todos' }, ...programs.map((program) => ({ value: program, label: program }))]
  return (
    <div className="tabs" role="group" aria-label="Filtrar por programa">
      {tabs.map((tab) => (
        <button
          key={tab.label}
          type="button"
          className="tabs__button"
          aria-pressed={tab.value === selected}
          onClick={() => onSelect(tab.value)}
        >
          {tab.label}
        </button>
      ))}
    </div>
  )
}

function ValidationItem({ item, onOpen }) {
  return (
    <li className="validation">
      <span className="validation__info">
        <span className="validation__title"><strong>{item.teacherCode}</strong> · {item.taskName}</span>
        <span className="validation__meta">{item.phaseName} · enviada el {formatDate(item.submittedAt)}</span>
      </span>
      <div className="validation__actions">
        <button type="button" className="button" onClick={() => onOpen(item)}>Revisar documento</button>
      </div>
    </li>
  )
}

// shortcut: the mock shows the first page only; with the real API the queue must be paginated server-side.
const QUEUE_PAGE_SIZE = 5

function ValidationQueue({ items, onOpen }) {
  const [isShowingAll, setIsShowingAll] = useState(false)
  const oldestFirst = [...items].sort((a, b) => a.submittedAt.localeCompare(b.submittedAt))
  const visible = isShowingAll ? oldestFirst : oldestFirst.slice(0, QUEUE_PAGE_SIZE)
  const hiddenCount = oldestFirst.length - visible.length
  return (
    <section className="card" aria-labelledby="queue-title">
      <div className="card__head">
        <h2 id="queue-title" className="eyebrow">Pendientes de validar</h2>
        {items.length > 0 && <span className="badge">{items.length}</span>}
      </div>
      {items.length === 0
        ? <p className="empty">No hay tareas pendientes. Todo al día.</p>
        : (
          <>
            <p className="validation__hint">Las más antiguas primero.</p>
            <ul className="validation-list">
              {visible.map((item) => <ValidationItem key={item.progressId} item={item} onOpen={onOpen} />)}
            </ul>
            {(hiddenCount > 0 || isShowingAll) && items.length > QUEUE_PAGE_SIZE && (
              <button type="button" className="button button--ghost queue__more" onClick={() => setIsShowingAll(!isShowingAll)}>
                {isShowingAll ? 'Ver menos' : `Ver las ${hiddenCount} restantes`}
              </button>
            )}
          </>
        )}
    </section>
  )
}

function matchesFocus(teacher, focus) {
  return (!focus.pace || teacher.pace === focus.pace)
    && (!focus.program || teacher.program === focus.program)
    && (!focus.phaseName || teacher.phaseName === focus.phaseName)
}

const FOCUS_LABELS = { on_track: 'profes en «Normal»', slow: 'profes en «Más lento»', stalled: 'profes en «Parado»' }

function describeFocus(focus) {
  return [FOCUS_LABELS[focus.pace] ?? 'profes', focus.program, focus.phaseName].filter(Boolean).join(' · ')
}

function FocusBar({ focus, count, onClear }) {
  return (
    <div className="focus-bar">
      <p className="focus-bar__text" role="status">
        Mostrando <strong>{describeFocus(focus)}</strong> ({count})
      </p>
      <button type="button" className="focus-bar__clear" onClick={onClear} aria-label="Quitar filtro">✕</button>
      <div className="focus-bar__contact">
        <button type="button" className="button button--ghost" disabled aria-describedby="contact-note">Contactar a estas profes</button>
        <p id="contact-note" className="focus-bar__note">Próximamente: se decide en la reunión si se abre en GoHighLevel o por WhatsApp.</p>
      </div>
    </div>
  )
}

function phaseRows(distribution) {
  return [...distribution].sort((a, b) => a.order - b.order).map((row) => ({ ...row, key: `${row.program}-${row.phaseName}`, label: row.phaseName }))
}

function programRows(summary) {
  return summary.map((row) => ({ ...row, key: row.program, label: row.program }))
}

export default function AdminPanel() {
  const [program, setProgram] = useState(ALL_PROGRAMS)
  const [programs, setPrograms] = useState([])
  const [overview, setOverview] = useState(null)
  const [errorMessage, setErrorMessage] = useState('')
  const [reviewing, setReviewing] = useState(null)
  const [focus, setFocus] = useState(null)
  const [search, setSearch] = useState('')

  useEffect(() => {
    let isStale = false
    getAdminOverview(program || undefined)
      .then((loaded) => {
        if (isStale) return
        setOverview(loaded)
        if (!program) {
          setPrograms([...new Set(loaded.teachers.map((teacher) => teacher.program))].sort((a, b) => a.localeCompare(b, 'es')))
        }
      })
      .catch(() => { if (!isStale) setErrorMessage(LOAD_ERROR) })
    // A slower answer for a previous filter must not overwrite the current one.
    return () => { isStale = true }
  }, [program])

  function selectProgram(newProgram) {
    setFocus(null)
    setProgram(newProgram)
  }

  function showInList(newFocus) {
    setFocus(newFocus)
    const isReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    document.getElementById('teachers-title').scrollIntoView({ behavior: isReducedMotion ? 'auto' : 'smooth', block: 'start' })
  }

  async function handleReview(progressId, decision, note) {
    const previous = overview
    setReviewing(null)
    setErrorMessage('')
    setOverview({ ...overview, pendingValidations: overview.pendingValidations.filter((item) => item.progressId !== progressId) })
    try {
      await reviewTask(progressId, decision, note)
    } catch {
      setOverview(previous)
      setErrorMessage(REVIEW_ERROR)
    }
  }

  // shortcut: matches the code only, because the mock has no names; with the API it searches by name (from `usuario`).
  const searchText = search.trim().toLowerCase()
  const visibleTeachers = (overview?.teachers ?? [])
    .filter((teacher) => !focus || matchesFocus(teacher, focus))
    .filter((teacher) => !searchText || teacher.teacherCode.toLowerCase().includes(searchText))
    .sort(byUrgency)

  return (
    <div className="page page--wide">
      <header className="app-header">
        <p className="brand">Profes <span className="brand__star" aria-hidden="true">★</span> Nómadas</p>
        <p className="app-header__meta">Panel del equipo</p>
      </header>

      {!overview ? (
        errorMessage
          ? <p className="card notice notice--error" role="alert">{errorMessage}</p>
          : <p className="card notice" role="status">Cargando el panel…</p>
      ) : (
        <main className="admin-layout">
          <h1 className="visually-hidden">Panel del equipo</h1>
          <ProgramTabs programs={programs} selected={program} onSelect={selectProgram} />

          <section className="counts" aria-label="Resumen del ritmo">
            {COUNT_LABELS.map(({ pace, label }) => (
              <button
                key={pace}
                type="button"
                className="card count"
                aria-pressed={focus?.pace === pace && !focus.phaseName && !focus.program}
                onClick={() => setFocus({ pace })}
              >
                <span className={`count__number count__number--${pace}`}>{overview.counts[pace]}</span>
                <span className={`traffic traffic--${pace}`}>
                  <span className="traffic__dot" aria-hidden="true" />
                  {label}
                </span>
              </button>
            ))}
          </section>

          {errorMessage && <p className="card notice notice--error" role="alert">{errorMessage}</p>}

          <div className="admin-layout__columns">
            <section className="card" aria-labelledby="teachers-title">
              <div className="card__head">
                <h2 id="teachers-title" className="eyebrow">Profes</h2>
                <div className="search">
                  <label htmlFor="teacher-search" className="visually-hidden">Buscar profe por nombre o código</label>
                  <input
                    id="teacher-search"
                    type="search"
                    className="field__input search__input"
                    placeholder="Buscar profe…"
                    value={search}
                    onChange={(event) => setSearch(event.target.value)}
                  />
                </div>
              </div>
              {focus && (
                <FocusBar focus={focus} count={overview.teachers.filter((teacher) => matchesFocus(teacher, focus)).length} onClear={() => setFocus(null)} />
              )}
              <ul className="teacher-list">
                {visibleTeachers.length === 0 && <li className="empty">Ninguna profe coincide con «{search}».</li>}
                {visibleTeachers.map((teacher) => (
                  <li key={teacher.teacherCode} className="teacher-row">
                    <a className="teacher-row__code" href={`?codigo=${teacher.teacherCode}&vista=equipo`}>{teacher.teacherCode}</a>
                    <span className="teacher-row__phase">{teacher.program} · {teacher.phaseName}</span>
                    <span className="teacher-row__days" title={`Lo normal en esta fase: hasta ${teacher.normalDays} días`}>{teacher.daysInPhase} d</span>
                    <TrafficLight pace={teacher.pace} />
                  </li>
                ))}
              </ul>
            </section>

            <div className="admin-layout__side">
              <section className="card" aria-labelledby="distribution-title">
                <h2 id="distribution-title" className="eyebrow">{overview.programSummary ? 'Profes por programa' : `${program} · profes por fase`}</h2>
                {overview.programSummary
                  ? (
                    <PaceBars
                      rows={programRows(overview.programSummary)}
                      onSelectRow={(row) => selectProgram(row.program)}
                      onSelectSegment={(row, pace) => showInList({ program: row.program, pace })}
                    />
                  )
                  : (
                    <PaceBars
                      rows={phaseRows(overview.distribution)}
                      onSelectSegment={(row, pace) => showInList({ phaseName: row.phaseName, pace })}
                    />
                  )}
              </section>
              <ValidationQueue items={overview.pendingValidations} onOpen={setReviewing} />

            </div>
          </div>
        </main>
      )}

      {reviewing && (
        <ReviewPanel
          item={reviewing}
          submittedLabel={`enviada el ${formatDate(reviewing.submittedAt)}`}
          onReview={handleReview}
          onClose={() => setReviewing(null)}
        />
      )}
    </div>
  )
}
