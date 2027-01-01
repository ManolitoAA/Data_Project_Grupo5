import { useEffect, useState } from 'react'
import { getTeacherJourney, setTaskCompleted, getTeacherNews, markNewsAsRead } from './api.js'
import { findTasksToCorrect, formatShortDate, getHandedInDate, isPhaseAwaitingConfirmation } from './journey.js'
import { plural } from './team.js'
import TrafficLight from './components/TrafficLight.jsx'
import ProgressBar from './components/ProgressBar.jsx'
import PhaseTimeline from './components/PhaseTimeline.jsx'
import TaskChecklist, { countDoneTasks } from './components/TaskChecklist.jsx'

const CONTACT_URL = import.meta.env.VITE_CONTACT_URL
const PACE_MESSAGES = {
  on_track: 'Vas al ritmo de la mayoría',
  slow: 'Esta fase suele llevar algo más; sigue así',
  // Without the link there is no contact button, so the message must not ask her to use it.
  stalled: `Esta fase te está llevando más de lo habitual.${CONTACT_URL ? ' Si te has atascado y necesitas ayuda, contáctanos y nuestro equipo te ayudará.' : ''}`,
  unknown: 'Aún no tenemos datos para comparar esta fase',
}

// shortcut: the next step is decided here from the mock; with the API this rule lives in the backend.
function getTeamNextStep(journey, phase) {
  const hasRejected = phase.tasks.some((task) => task.progressStatus === 'rechazada')
  const dependsOnTeacher = /\bde ti\b/.test(phase.dependsOn ?? '')
  if (journey.pace === 'stalled') return 'Escríbele para saber si se ha atascado'
  if (journey.pace === 'on_track') return hasRejected ? 'Recuérdale la tarea rechazada' : 'Nada que hacer por ahora'
  if (hasRejected) return 'Recuérdale la tarea rechazada'
  if (dependsOnTeacher) return 'Recuérdale lo que tiene pendiente'
  return 'Espera externa: no depende de ella'
}

function describeThreshold(journey, phase) {
  if (journey.pace === 'stalled') return `9 de cada 10 profes la acaban en ${phase.stalledDays}`
  return `3 de cada 4 profes la acaban en ${phase.normalDays}`
}

function TaskSummary({ phase }) {
  const rejected = phase.tasks.filter((task) => task.progressStatus === 'rechazada').length
  const waiting = phase.tasks.filter((task) => task.progressStatus === 'completada' && task.requiresValidation).length
  if (!rejected && !waiting) return null
  return (
    <p className="status__summary">
      {rejected > 0 && <span className="tag tag--rejected">{rejected} rechazada{rejected > 1 ? 's' : ''}</span>}
      {waiting > 0 && <span className="tag tag--wait">{waiting} pendiente{waiting > 1 ? 's' : ''} de validar</span>}
    </p>
  )
}

const SAVE_ERROR = 'No hemos podido guardar el cambio. Inténtalo de nuevo.'
const LOAD_ERROR = 'No hemos podido cargar tu proceso. Recarga la página en un momento.'

function withTaskStatus(journey, taskId, isCompleted) {
  const phases = journey.phases.map((phase) => ({
    ...phase,
    tasks: phase.tasks.map((task) =>
      task.id === taskId ? { ...task, progressStatus: isCompleted ? 'completada' : null, completedAt: null, note: null } : task,
    ),
  }))
  return { ...journey, phases }
}

function Header({ program, country }) {
  const meta = [program, country].filter(Boolean).join(' · ')
  return (
    <header className="app-header">
      <p className="brand">Profes <span className="brand__star" aria-hidden="true">★</span> Nómadas</p>
      {meta && <p className="app-header__meta">{meta}</p>}
    </header>
  )
}

function ContactLink() {
  if (!CONTACT_URL) return null
  return (
    <a className="chip chip--outline" href={CONTACT_URL}>
      <svg className="chip__icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h16v11H10l-4 4v-4H4z" /></svg>
      Contactar con el equipo
    </a>
  )
}

function CorrectionNotice({ tasks }) {
  if (!tasks.length) return null
  const isSingle = tasks.length === 1
  return (
    <section className="card callout callout--correct" aria-labelledby="correction-title">
      <h2 id="correction-title" className="callout__title">
        {isSingle ? `El equipo te pide corregir “${tasks[0].name}”` : `El equipo te pide corregir ${tasks.length} tareas`}
      </h2>
      <ul className="callout__list">
        {tasks.map((task) => (
          <li key={task.id}>
            {!isSingle && <p className="callout__name">{task.name}</p>}
            {task.note && <p>{task.note}</p>}
            <p className="callout__hint">Cuando esté corregida, vuelve a marcarla en {task.phaseName}.</p>
          </li>
        ))}
      </ul>
    </section>
  )
}

function AwaitingNotice({ phases }) {
  if (!phases.length) return null
  return (
    <ul className="card callout callout--awaiting callout__list">
      {phases.map((phase) => {
        const handedInDate = formatShortDate(getHandedInDate(phase))
        return (
          <li key={phase.id}>
            <h2 className="callout__title">Fase {phase.name} lista <span aria-hidden="true">✓</span></h2>
            <p>{handedInDate && `La entregaste el ${handedInDate}. `}Falta que el equipo la confirme.</p>
          </li>
        )
      })}
    </ul>
  )
}

function StatusCard({ journey, currentPhase, isTeamView }) {
  const [showPace, setShowPace] = useState(false)
  const pace = journey.pace ?? 'unknown'
  if (journey.status === 'trabajando') {
    return (
      <section className="card card--hero" aria-labelledby="status-title">
        <h1 id="status-title" className="status__title">{isTeamView ? `Ya trabaja en ${journey.countryName}` : `¡Ya estás trabajando en ${journey.countryName}!`}</h1>
        <p className="status__pace status__pace--on_track">{isTeamView ? 'Recorrido completado.' : 'Has completado todo el recorrido. Enhorabuena.'}</p>
        <ProgressBar percent={journey.progressPercent} />
      </section>
    )
  }
  if (journey.status === 'pausada') {
    return (
      <section className="card card--hero" aria-labelledby="status-title">
        <h1 id="status-title" className="status__title">{isTeamView ? 'Proceso en pausa' : 'Tu proceso está en pausa'}</h1>
        <p className="status__day">
          {isTeamView ? 'Lo dejó en ' : 'Lo dejaste en '}<strong>{currentPhase.name}</strong>.
          {isTeamView ? ' Sin semáforo mientras esté pausada.' : ' Cuando quieras retomarlo, escríbenos y lo reactivamos.'}
        </p>
        <ProgressBar percent={journey.progressPercent} />
        {!isTeamView && <div className="status__actions"><ContactLink /></div>}
      </section>
    )
  }
  if (isTeamView) {
    return (
      <section className="card card--hero" aria-labelledby="status-title">
        <h1 id="status-title" className="status__title">Está en <strong>{currentPhase.name}</strong></h1>
        <TrafficLight pace={journey.pace} />
        <p className="status__day">
          {journey.daysInCurrentPhase} días en {currentPhase.name}
          <span className="status__normal"> · {describeThreshold(journey, currentPhase)}</span>
        </p>
        <TaskSummary phase={currentPhase} />
        <p className="status__next"><strong>Siguiente paso:</strong> {getTeamNextStep(journey, currentPhase)}</p>
        <ProgressBar percent={journey.progressPercent} />
      </section>
    )
  }
  return (
    <section className="card card--hero" aria-labelledby="status-title">
      <h1 id="status-title" className="status__title">
        Estás en <strong>{currentPhase.name}</strong>
      </h1>
      {currentPhase.dependsOn && (
        <p className="status__depends">Ahora depende <strong>{currentPhase.dependsOn}</strong></p>
      )}
      <ProgressBar percent={journey.progressPercent} />
      <div className="status__actions">
        <button
          type="button"
          className="chip"
          aria-expanded={showPace}
          onClick={() => setShowPace((prev) => !prev)}
        >
          ¿Cómo voy? <span aria-hidden="true">{showPace ? '▾' : '▸'}</span>
        </button>
        <ContactLink />
      </div>
      {showPace && (
        <div className="status__pace-panel">
          <p className={`status__pace status__pace--${pace} status__pace--panel`}>
            {PACE_MESSAGES[pace]}
          </p>
          <p className="status__day">
            {plural(journey.daysInCurrentPhase, 'día', 'días')} en esta fase
            {currentPhase.normalDays && (
              <span className="status__normal"> · habitual hasta {currentPhase.normalDays} días</span>
            )}
          </p>
        </div>
      )}

    </section>
  )
}

const NEWS_LABELS = {
  alta: 'Nueva tarea',
  archivo: 'Tarea archivada',
  extraordinaria: 'Pedido adicional',
}

function formatNewsDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleDateString('es-ES', { day: 'numeric', month: 'short' })
}

function NewsCard({ news, onDismiss, isReadOnly }) {
  if (!news.length) return null
  const sorted = [...news].sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt))
  return (
    <section className="card" aria-labelledby="news-title">
      <h2 id="news-title" className="eyebrow">Novedades del recorrido</h2>
      <ul className="news-list">
        {sorted.map((item) => (
          <li key={item.id} className="news-item">
            <div className="news-item__meta">
              <span className="tag">{NEWS_LABELS[item.type] ?? 'Novedad'}</span>
              {item.createdAt && <span className="news-item__date">{formatNewsDate(item.createdAt)}</span>}
            </div>
            {(item.phaseName || item.taskName) && (
              <p className="news-item__context">
                {[item.phaseName, item.taskName].filter(Boolean).join(' · ')}
              </p>
            )}
            <p className="news-item__message">{item.message}</p>
            {!isReadOnly && (
              <button
                type="button"
                className="chip news-item__btn"
                onClick={() => onDismiss(item.id)}
              >
                Entendido
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}

export default function TeacherProgress({ teacherCode, isTeamView = false }) {
  const [journey, setJourney] = useState(undefined)
  const [expandedPhaseId, setExpandedPhaseId] = useState(null)
  const [activePhaseId, setActivePhaseId] = useState(null)
  const [errorMessage, setErrorMessage] = useState('')
  const [news, setNews] = useState([])

  useEffect(() => {
  getTeacherJourney(teacherCode)
    .then((loaded) => {
      setJourney(loaded)
      setExpandedPhaseId(loaded?.currentPhaseId ?? null)
      setActivePhaseId(null)
    })
    .catch(() => setErrorMessage(LOAD_ERROR))

  getTeacherNews(teacherCode)
    .then((items) => setNews(items ?? []))
    .catch(() => setNews([]))
}, [teacherCode])

  async function handleToggle(taskId, isCompleted) {
    const previous = journey
    setErrorMessage('')
    setJourney(withTaskStatus(journey, taskId, isCompleted))
    try {
      setJourney(await setTaskCompleted(teacherCode, taskId, isCompleted))
    } catch {
      setJourney(previous)
      setErrorMessage(SAVE_ERROR)
    }
  }
  async function handleDismissNews(newsId) {
    const previous = news
    setNews((prev) => prev.filter((item) => item.id !== newsId))
    try {
      await markNewsAsRead(teacherCode, newsId)
    } catch {
      setNews(previous)
      setErrorMessage(SAVE_ERROR)
    }
  }

  if (journey === undefined) {
    return (
      <div className="page teacher-page">
        <Header />
        {errorMessage
          ? <p className="card notice notice--error" role="alert">{errorMessage}</p>
          : <p className="card notice" role="status">{isTeamView ? 'Cargando el proceso…' : 'Cargando tu proceso…'}</p>}
      </div>
    )
  }

  if (journey === null) {
    return (
      <div className="page teacher-page">
        <Header />
        <section className="card notice" role="alert">
          <h1 className="status__title">No encontramos ese código</h1>
          <p>Revisa el enlace que te enviamos o escríbenos y te ayudamos.</p>
        </section>
      </div>
    )
  }

  const phases = [...journey.phases].sort((a, b) => a.order - b.order)
  const currentPhase = phases.find((phase) => phase.id === journey.currentPhaseId)
  const activePhase = phases.find((phase) => phase.id === activePhaseId) ?? null
  const isWorking = journey.status === 'trabajando'
  const isCaseOpen = ['activa', 'pausada'].includes(journey.status)
  const awaitingPhases = isCaseOpen && !isTeamView ? phases.filter(isPhaseAwaitingConfirmation) : []

  return (
    <div className="page teacher-page">
      <Header program={journey.program} country={journey.countryName} />
      {isTeamView && (
        <div className="team-banner" role="note">
          <a className="team-banner__back" href="?vista=admin">← Volver al panel</a>
          <p className="team-banner__text">Vista del equipo · <strong>{journey.teacherCode}</strong> · solo lectura</p>
        </div>
      )}

      <main className="teacher-layout teacher-layout--centered">
        {!activePhase ? (
          <>
            {!isTeamView && <CorrectionNotice tasks={findTasksToCorrect(journey)} />}
            <StatusCard journey={journey} currentPhase={currentPhase} isTeamView={isTeamView} />
            {/* Always mounted, so screen readers announce it when she hands in her last task. */}
            <div className="live-region" role="status">
              {journey.status === 'activa' && <AwaitingNotice phases={awaitingPhases} />}
            </div>
            <NewsCard news={news} onDismiss={handleDismissNews} isReadOnly={isTeamView} />

            {!isWorking && currentPhase && currentPhase.tasks.length > 0 && (
              <section className="card" aria-labelledby="current-tasks-title">
                <div className="card__head">
                  <h2 id="current-tasks-title" className="eyebrow">Tareas de esta fase</h2>
                  <span
                    className="task-count"
                    aria-label={`${countDoneTasks(currentPhase.tasks)} de ${currentPhase.tasks.length} tareas hechas`}
                  >
                    {countDoneTasks(currentPhase.tasks)}/{currentPhase.tasks.length}
                  </span>
                </div>
                {errorMessage && <p className="notice notice--error" role="alert">{errorMessage}</p>}
                <TaskChecklist tasks={currentPhase.tasks} onToggle={handleToggle} isReadOnly={isTeamView} />
              </section>
            )}

            <nav className="card" aria-labelledby="journey-title">
              <h2 id="journey-title" className="eyebrow">{isTeamView ? 'Recorrido' : 'Tu recorrido'}</h2>
              <PhaseTimeline
                phases={phases}
                awaitingPhases={awaitingPhases}
                selectedPhaseId={expandedPhaseId}
                onSelect={(phaseId) =>
                  setExpandedPhaseId((prev) => (prev === phaseId ? null : phaseId))
                }
                onOpenDetail={setActivePhaseId}
              />
            </nav>
          </>
        ) : (
          <>
            <div className="phase-back-bar">
              <button
                type="button"
                className="team-banner__back"
                onClick={() => setActivePhaseId(null)}
              >
                {isTeamView ? '← Volver al recorrido' : '← Volver a mi recorrido'}
              </button>
            </div>

            <section className="card card--hero" aria-labelledby="phase-detail-title">
              <p className="eyebrow">Fase {activePhase.order}</p>
              <h1 id="phase-detail-title" className="status__title">{activePhase.name}</h1>
              {activePhase.id === currentPhase?.id && activePhase.dependsOn && (
                <p className="status__depends">ⓘ Ahora depende <strong>{activePhase.dependsOn}</strong></p>
              )}

            </section>

            <section className="card" aria-labelledby="tasks-title">
              <div className="card__head">
                <h2 id="tasks-title" className="eyebrow">
                  {activePhase.id === currentPhase?.id && !isWorking
                    ? 'Tareas de esta fase'
                    : `Tareas de ${activePhase.name}`}
                </h2>
                {activePhase.tasks.length > 0 && (
                  <span
                    className="task-count"
                    aria-label={`${countDoneTasks(activePhase.tasks)} de ${activePhase.tasks.length} tareas hechas`}
                  >
                    {countDoneTasks(activePhase.tasks)}/{activePhase.tasks.length}
                  </span>
                )}
              </div>
              {errorMessage && <p className="notice notice--error" role="alert">{errorMessage}</p>}
              <TaskChecklist tasks={activePhase.tasks} onToggle={handleToggle} isReadOnly={isTeamView} />
            </section>
          </>
        )}
      </main>
    </div>
  )
}
