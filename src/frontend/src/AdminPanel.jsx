import { useEffect, useRef, useState } from 'react'
import { addExtraTask, ApiError, getAdminOverview, getAdminTeacher, getTeacherContacts, reviewTask } from './api.js'
import PaceCounts from './components/PaceCounts.jsx'
import TeacherFile from './components/TeacherFile.jsx'
import TeacherList from './components/TeacherList.jsx'
import TeamSummary from './components/TeamSummary.jsx'
import ValidationQueue from './components/ValidationQueue.jsx'
import { ALL, countryFlag, countryName, findTeachers, inScope, listPrograms } from './team.js'
import './team.css'

const VIEWS = [{ id: 'teachers', label: 'Profes' }, { id: 'summary', label: 'Resumen' }]
const PACE_LABELS = { stalled: 'Parado', slow: 'Más lento', on_track: 'Normal' }
const NO_FILTER = { pace: null, phase: null }
const NOTICE_MS = 8000
const LOAD_ERROR = 'No hemos podido cargar el panel. Recarga la página en un momento.'
const SAVE_ERROR = 'No hemos podido guardar el cambio. Inténtalo de nuevo.'

// Each file has its own link, so it survives a reload and can be shared.
function readOpenedFromUrl() {
  const teacherCode = new URLSearchParams(window.location.search).get('profe')
  return teacherCode ? { teacherCode, isFromQueue: false } : null
}

function writeOpenedToUrl(opened) {
  const params = new URLSearchParams(window.location.search)
  if (opened) params.set('profe', opened.teacherCode)
  else params.delete('profe')
  window.history.replaceState(null, '', `?${params}`)
}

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
      {[{ id: ALL, name: 'Todos' }, ...programs].map(({ id, name }) => (
        <button key={id} type="button" className="tabs__button" aria-pressed={id === selected} onClick={() => onSelect(id)}>
          {name}
        </button>
      ))}
    </div>
  )
}

function CountrySelect({ countries, selected, onSelect }) {
  return (
    <label className="country">
      <span className="field__label">País</span>
      <select className="field__input country__select" value={selected} onChange={(event) => onSelect(event.target.value)}>
        <option value={ALL}>Todos los países</option>
        {countries.map((code) => <option key={code} value={code}>{countryFlag(code)} {countryName(code)}</option>)}
      </select>
    </label>
  )
}

function Notice({ notice, errorMessage, onCloseError }) {
  return (
    <div className="toast">
      {errorMessage && (
        <p className="toast__box toast__box--error" role="alert">
          {errorMessage}
          <button type="button" className="toast__button" onClick={onCloseError}>Cerrar</button>
        </p>
      )}
      <div role="status">
        {notice && (
          <p className="toast__box">
            {notice.text}
            {notice.onUndo && <button type="button" className="toast__button" onClick={notice.onUndo}>Deshacer</button>}
          </p>
        )}
      </div>
    </div>
  )
}

export default function AdminPanel() {
  const [view, setView] = useState('teachers')
  const [country, setCountry] = useState(ALL)
  const [programId, setProgramId] = useState(ALL)
  const [filter, setFilter] = useState(NO_FILTER)
  // What the user opened: { teacherCode, isFromQueue }. Without it, wide screens suggest a teacher.
  const [opened, setOpened] = useState(readOpenedFromUrl)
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
      .then((loaded) => {
        if (!loaded) throw new Error('The API has no overview')
        if (!isStale) setOverview(loaded)
      })
      .catch(() => { if (!isStale) setErrorMessage(LOAD_ERROR) })
    return () => { isStale = true }
  }, [version])

  useEffect(() => {
    if (!notice) return undefined
    const timer = setTimeout(() => setNotice(null), NOTICE_MS)
    return () => clearTimeout(timer)
  }, [notice])

  const scope = { country, programId }
  const teachers = inScope(overview?.teachers ?? [], scope)
  const queue = inScope(overview?.pendingValidations ?? [], scope)
  const isFiltered = Boolean(filter.pace || filter.phase)
  const firstPending = isFiltered ? null : queue[0]
  const suggested = isWide
    ? { teacherCode: (firstPending ?? findTeachers(teachers, filter)[0])?.teacherCode, isFromQueue: Boolean(firstPending) }
    : {}
  const { teacherCode, isFromQueue } = opened ?? suggested
  const fileKey = `${teacherCode}:${version}`

  useEffect(() => {
    if (!teacherCode) return undefined
    let isStale = false
    Promise.all([getAdminTeacher(teacherCode), getTeacherContacts(teacherCode)])
      .then(([teacher, contacts]) => { if (!isStale) setFile({ key: fileKey, teacher: teacher && { ...teacher, contacts } }) })
      .catch((error) => {
        if (isStale) return
        // 422: the link has a badly written code, so there is no such teacher.
        if (error.status === 422) setFile({ key: fileKey, teacher: null })
        else setErrorMessage(LOAD_ERROR)
      })
    // A slower answer for a previous teacher must not overwrite the current one.
    return () => { isStale = true }
  }, [teacherCode, fileKey])

  useEffect(() => writeOpenedToUrl(opened), [opened])

  // Phones replace the list with the file: start at its top, and go back to where the user was.
  useEffect(() => {
    if (opened) {
      lastOpenedCode.current = opened.teacherCode
      if (!isWide) window.scrollTo(0, 0)
    } else if (!isWide && lastOpenedCode.current) {
      document.querySelector(`[data-teacher="${lastOpenedCode.current}"]`)?.focus()
    }
  }, [opened, isWide])

  function selectScope(newCountry, newProgramId) {
    setCountry(newCountry)
    setProgramId(newProgramId)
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
    } catch (error) {
      // 409: a business rule of the API, with a message written for the team.
      setErrorMessage(error instanceof ApiError && error.status === 409 ? error.message : SAVE_ERROR)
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

  const programs = listPrograms(overview?.distribution ?? [])
  const countries = [...new Set(programs.map((program) => program.country))]
  const isMixingCountries = countries.length > 1 && country === ALL
  // Two countries can share a program name, so the country goes next to it when both are on screen.
  const describeProgram = (item) => (isMixingCountries ? `${item.program} (${countryName(item.country)})` : item.program)
  const filterLabel = [PACE_LABELS[filter.pace], filter.phase && `${filter.phase.phaseName} · ${describeProgram(filter.phase)}`].filter(Boolean).join(' · ')
  const isFileOpen = view === 'teachers' && Boolean(opened)

  return (
    <div className="page page--team">
      <header className="app-header app-header--team">
        <p className="brand">Profes <span className="brand__star" aria-hidden="true">★</span> Nómadas</p>
        <nav className="sections" aria-label="Secciones">
          {VIEWS.map(({ id, label }) => (
            <button key={id} type="button" className="sections__button" aria-current={id === view ? 'page' : undefined} onClick={() => setView(id)}>{label}</button>
          ))}
          <a className="sections__button" href="?vista=configuracion">Configuración</a>
        </nav>
        <p className="app-header__meta">Panel del equipo</p>
      </header>

      {errorMessage && !overview && <p className="card notice notice--error" role="alert">{errorMessage}</p>}
      {!overview && !errorMessage && <p className="card notice" role="status">Cargando el panel…</p>}

      {overview && (
        <main className={`team ${isFileOpen ? 'team--file-open' : ''}`}>
          <h1 className="visually-hidden">{view === 'summary' ? 'Resumen' : 'Profes'}</h1>
          <div className="scope">
            {countries.length > 1 && <CountrySelect countries={countries} selected={country} onSelect={(code) => selectScope(code, ALL)} />}
            {!isMixingCountries && (
              <ProgramTabs programs={inScope(programs, { country })} selected={programId} onSelect={(id) => selectScope(country, id)} />
            )}
          </div>
          {view === 'summary' ? (
            <>
              <PaceCounts teachers={teachers} onSelect={(pace) => showInList({ pace })} />
              <TeamSummary
                distribution={inScope(overview.distribution, scope)}
                teachers={teachers}
                describeProgram={describeProgram}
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
                    : <ValidationQueue items={queue} describeProgram={describeProgram} openTeacherCode={teacherCode} onOpen={(code) => setOpened({ teacherCode: code, isFromQueue: true })} />}
                  <TeacherList
                    key={`${country}-${programId}-${filter.pace}-${filter.phase?.programId}-${filter.phase?.order}`}
                    teachers={teachers}
                    describeProgram={describeProgram}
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
                  {teacherCode && file && !file.teacher && (
                    <div className="card file">
                      <button type="button" className="button button--ghost file__back" onClick={() => setOpened(null)}>← Volver a la lista</button>
                      <p className="empty">No encontramos a esta profe.</p>
                    </div>
                  )}
                </div>
              </div>
            </>
          )}
        </main>
      )}
      <Notice notice={notice} errorMessage={overview && errorMessage} onCloseError={() => setErrorMessage('')} />
    </div>
  )
}
