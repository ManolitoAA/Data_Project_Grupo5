import { useEffect, useRef, useState } from 'react'
import { addExtraTask, getAdminOverview, getAdminTeacher, reviewTask } from './api.js'
import PaceCounts from './components/PaceCounts.jsx'
import TeacherFile from './components/TeacherFile.jsx'
import TeacherList from './components/TeacherList.jsx'
import TeamSummary from './components/TeamSummary.jsx'
import ValidationQueue from './components/ValidationQueue.jsx'
import { ALL_PROGRAMS, findTeachers, inProgram, oldestFirst } from './team.js'
import './team.css'

const VIEWS = [{ id: 'teachers', label: 'Profes' }, { id: 'summary', label: 'Resumen' }]
const PACE_LABELS = { stalled: 'Parado', slow: 'Más lento', on_track: 'Normal' }
const NO_FILTER = { pace: null, phaseId: null }
const NOTICE_MS = 8000
const LOAD_ERROR = 'No hemos podido cargar el panel. Recarga la página en un momento.'
const SAVE_ERROR = 'No hemos podido guardar el cambio. Inténtalo de nuevo.'

function useMediaQuery(query) {
  const [isMatch, setIsMatch] = useState(() => window.matchMedia(query).matches)
  useEffect(() => {
    const media = window.matchMedia(query)
    const update = () => setIsMatch(media.matches)
    media.addEventListener('change', update)
    return () => media.removeEventListener('change', update)
  }, [query])
  return isMatch
}

function ProgramTabs({ programs, selected, onSelect }) {
  return (
    <div className="tabs" role="group" aria-label="Filtrar por programa">
      {[ALL_PROGRAMS, ...programs.map((program) => program.name)].map((name) => (
        <button key={name} type="button" className="tabs__button" aria-pressed={name === selected} onClick={() => onSelect(name)}>
          {name || 'Todos'}
        </button>
      ))}
    </div>
  )
}

function Notice({ notice }) {
  return (
    <div className="toast" role="status">
      {notice && (
        <p className="toast__box">
          {notice.text}
          {notice.onUndo && <button type="button" className="toast__undo" onClick={notice.onUndo}>Deshacer</button>}
        </p>
      )}
    </div>
  )
}

export default function AdminPanel() {
  const [view, setView] = useState('teachers')
  const [program, setProgram] = useState(ALL_PROGRAMS)
  const [filter, setFilter] = useState(NO_FILTER)
  // What the user opened: { teacherCode, isFromQueue }. Without it, wide screens suggest a teacher.
  const [opened, setOpened] = useState(null)
  const [overview, setOverview] = useState(null)
  const [file, setFile] = useState(null)
  // Increased after every change, to read the data again.
  const [version, setVersion] = useState(0)
  const [isSaving, setIsSaving] = useState(false)
  const [errorMessage, setErrorMessage] = useState('')
  const [notice, setNotice] = useState(null)
  const isWide = useMediaQuery('(min-width: 1024px)')
  const lastOpenedCode = useRef(null)

  useEffect(() => {
    let isStale = false
    getAdminOverview()
      .then((loaded) => { if (!isStale) setOverview(loaded) })
      .catch(() => { if (!isStale) setErrorMessage(LOAD_ERROR) })
    return () => { isStale = true }
  }, [version])

  useEffect(() => {
    if (!notice) return undefined
    const timer = setTimeout(() => setNotice(null), NOTICE_MS)
    return () => clearTimeout(timer)
  }, [notice])

  const teachers = inProgram(overview?.teachers ?? [], program)
  const queue = oldestFirst(inProgram(overview?.pendingValidations ?? [], program))
  const isFiltered = Boolean(filter.pace || filter.phaseId)
  const firstPending = isFiltered ? null : queue[0]
  const suggested = isWide
    ? { teacherCode: (firstPending ?? findTeachers(teachers, filter)[0])?.teacherCode, isFromQueue: Boolean(firstPending) }
    : {}
  const { teacherCode, isFromQueue } = opened ?? suggested
  const fileKey = `${teacherCode}:${version}`

  useEffect(() => {
    if (!teacherCode) return undefined
    let isStale = false
    getAdminTeacher(teacherCode)
      .then((teacher) => { if (!isStale) setFile({ key: fileKey, teacher }) })
      .catch(() => { if (!isStale) setErrorMessage(LOAD_ERROR) })
    // A slower answer for a previous teacher must not overwrite the current one.
    return () => { isStale = true }
  }, [teacherCode, fileKey])

  // Phones replace the list with the file: start at its top, and go back to where the user was.
  useEffect(() => {
    if (opened) {
      lastOpenedCode.current = opened.teacherCode
      if (!isWide) window.scrollTo(0, 0)
    } else if (!isWide && lastOpenedCode.current) {
      document.querySelector(`[data-teacher="${lastOpenedCode.current}"]`)?.focus()
    }
  }, [opened, isWide])

  function selectProgram(newProgram) {
    setProgram(newProgram)
    setFilter(NO_FILTER)
    setOpened(null)
  }

  function selectFilter(newFilter) {
    setFilter({ ...NO_FILTER, ...newFilter })
    setOpened(null)
  }

  function showInList(newFilter) {
    selectFilter(newFilter)
    setView('teachers')
    window.scrollTo(0, 0)
  }

  async function save(change) {
    setIsSaving(true)
    setErrorMessage('')
    setNotice(null)
    try {
      await change()
      setVersion((current) => current + 1)
      return true
    } catch {
      setErrorMessage(SAVE_ERROR)
      return false
    } finally {
      setIsSaving(false)
    }
  }

  async function handleReview(task, decision, note) {
    const reviewedCode = file.teacher.teacherCode
    const next = isFromQueue && queue.find((item) => item.progressId !== task.progressId)
    if (!await save(() => reviewTask(task.progressId, decision, note))) return
    setOpened(next ? { teacherCode: next.teacherCode, isFromQueue: true } : { teacherCode: reviewedCode, isFromQueue: false })
    if (decision === 'rechazada') {
      setNotice({ text: 'Rechazada. La profe verá tu nota.' })
      return
    }
    setNotice({
      text: 'Validada. La profe ya ve el OK.',
      onUndo: async () => {
        if (await save(() => reviewTask(task.progressId, 'completada'))) setOpened({ teacherCode: reviewedCode, isFromQueue: true })
      },
    })
  }

  async function handleExtraTask(extraTask) {
    if (await save(() => addExtraTask(file.teacher.teacherCode, extraTask))) setNotice({ text: 'Tarea extra añadida.' })
  }

  const phases = overview?.programs.flatMap((item) => item.phases) ?? []
  const phaseName = phases.find((phase) => phase.id === filter.phaseId)?.name
  const filterLabel = [PACE_LABELS[filter.pace], phaseName].filter(Boolean).join(' · ')
  const isFileOpen = view === 'teachers' && Boolean(opened)

  return (
    <div className="page page--team">
      <header className="app-header app-header--team">
        <p className="brand">Profes <span className="brand__star" aria-hidden="true">★</span> Nómadas</p>
        <nav className="sections" aria-label="Secciones">
          {VIEWS.map(({ id, label }) => (
            <button key={id} type="button" className="sections__button" aria-current={id === view ? 'page' : undefined} onClick={() => setView(id)}>{label}</button>
          ))}
        </nav>
        <p className="app-header__meta">Panel del equipo</p>
      </header>

      {errorMessage && <p className="card notice notice--error" role="alert">{errorMessage}</p>}
      {!overview && !errorMessage && <p className="card notice" role="status">Cargando el panel…</p>}

      {overview && (
        <main className={`team ${isFileOpen ? 'team--file-open' : ''}`}>
          <h1 className="visually-hidden">{view === 'summary' ? 'Resumen' : 'Profes'}</h1>
          <ProgramTabs programs={overview.programs} selected={program} onSelect={selectProgram} />
          {view === 'summary' ? (
            <>
              <PaceCounts teachers={teachers} onSelect={(pace) => showInList({ pace })} />
              <TeamSummary
                programs={overview.programs.filter((item) => program === ALL_PROGRAMS || item.name === program)}
                teachers={teachers}
                onSelect={showInList}
              />
            </>
          ) : (
            <>
              <PaceCounts teachers={teachers} selectedPace={filter.pace} onSelect={(pace) => selectFilter({ pace: pace === filter.pace ? null : pace })} />
              <div className="team__columns">
                <div className="team__list">
                  {isFiltered
                    ? queue.length > 0 && (
                      <button type="button" className="card queue queue--folded" onClick={() => selectFilter(NO_FILTER)}>
                        Pendientes de validar <span className="badge">{queue.length}</span>
                      </button>
                    )
                    : <ValidationQueue items={queue} openTeacherCode={teacherCode} onOpen={(code) => setOpened({ teacherCode: code, isFromQueue: true })} />}
                  <TeacherList
                    key={`${program}-${filter.pace}-${filter.phaseId}`}
                    teachers={teachers}
                    filter={filter}
                    filterLabel={filterLabel}
                    openTeacherCode={teacherCode}
                    onOpen={(code) => setOpened({ teacherCode: code, isFromQueue: false })}
                    onClearFilter={() => selectFilter(NO_FILTER)}
                  />
                </div>
                <div className="team__file">
                  {!teacherCode && <p className="card empty">Elige una profe de la lista.</p>}
                  {teacherCode && file?.teacher && (
                    <TeacherFile
                      teacher={file.teacher}
                      isBusy={isSaving || file.key !== fileKey}
                      hasFocus={Boolean(opened)}
                      onReview={handleReview}
                      onAddExtraTask={handleExtraTask}
                      onClose={() => setOpened(null)}
                    />
                  )}
                  {teacherCode && file && !file.teacher && <p className="card empty">No encontramos a esta profe.</p>}
                </div>
              </div>
            </>
          )}
        </main>
      )}
      <Notice notice={notice} />
    </div>
  )
}
