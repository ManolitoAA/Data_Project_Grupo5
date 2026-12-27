import { useEffect, useRef, useState } from 'react'
import {
  addMaterial, addPhase, addTask, copyVersion, createCountry, createProgram,
  getCountries, getPrograms, getVersion, publishVersion,
} from './api.js'
import './config.css'

const STATUS_LABELS = {
  borrador: 'Borrador · solo lo ve el equipo',
  publicada: 'Publicada · la siguen las profes',
  reemplazada: 'Reemplazada · la siguen las profes que empezaron con ella',
}
const VERSION_STATUS_SHORT = { borrador: 'en borrador', publicada: 'publicada', reemplazada: 'reemplazada' }
const DATE_FORMAT = { day: '2-digit', month: '2-digit', year: 'numeric' }
const VERSION_STEPS = [
  { title: 'Preparas un borrador', text: 'Montas fases, tareas y materiales. Solo lo ve el equipo.' },
  { title: 'Lo publicas', text: 'Lo siguen las profes que empiezan desde ese día.' },
  { title: 'Para cambiarlo, creas una versión nueva', text: 'Copia de la publicada. Las profes que ya están siguen con la suya.' },
]
const MATERIAL_TYPES = [
  { value: 'video', label: 'Vídeo' },
  { value: 'pdf', label: 'PDF' },
  { value: 'imagen', label: 'Imagen' },
]
// One line per publish rule; the API decides which ones fail (publishIssues).
const PUBLISH_CHECKS = [
  { label: 'Al menos una fase', codes: ['no_phases'] },
  { label: 'Todas las fases tienen tareas', codes: ['empty_phase'] },
  { label: 'Una tarea final del recorrido', codes: ['missing_final_task', 'multiple_final_tasks'] },
]
const NOT_FOUND_MESSAGE = 'No encontrado.'

function readVersionIdFromUrl() {
  const value = new URLSearchParams(window.location.search).get('version')
  return value ? Number(value) : null
}

function writeVersionIdToUrl(versionId) {
  const params = new URLSearchParams(window.location.search)
  if (versionId) params.set('version', versionId)
  else params.delete('version')
  window.history.replaceState(null, '', `?${params}`)
}

function problemsOf(error) {
  return error.problems ?? [{ code: 'unexpected', message: error.message }]
}

function nextOrder(items) {
  return items.reduce((max, item) => Math.max(max, item.order), 0) + 1
}

export default function ConfigScreen() {
  const [versionId, setVersionId] = useState(readVersionIdFromUrl)

  function openVersion(id) {
    writeVersionIdToUrl(id)
    setVersionId(id)
  }

  return (
    <div className="page page--wide">
      <header className="app-header">
        <p className="brand">Profes <span className="brand__star" aria-hidden="true">★</span> Nómadas</p>
        <a className="config-back" href="?vista=admin">← Panel del equipo</a>
        <p className="app-header__meta">Configuración del recorrido</p>
      </header>
      <main className="config">
        {versionId
          ? <VersionView versionId={versionId} onBack={() => openVersion(null)} onOpenVersion={openVersion} />
          : <ProgramsHome onOpenVersion={openVersion} />}
      </main>
    </div>
  )
}

// ---------- Level 1: countries and programs ----------

function ProgramsHome({ onOpenVersion }) {
  const [countries, setCountries] = useState(null)
  const [programs, setPrograms] = useState([])
  const [errorMessage, setErrorMessage] = useState('')
  const [panel, setPanel] = useState(null)

  async function load() {
    try {
      const [loadedCountries, loadedPrograms] = await Promise.all([getCountries(), getPrograms()])
      setCountries(loadedCountries)
      setPrograms(loadedPrograms)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  useEffect(() => { load() }, [])

  if (!countries) {
    return errorMessage
      ? <p className="card notice notice--error" role="alert">{errorMessage}</p>
      : <p className="card notice" role="status">Cargando la configuración…</p>
  }

  return (
    <>
      <div className="config__head">
        <h1 className="config__title">Países y programas</h1>
        <button type="button" className="button button--ghost" onClick={() => setPanel({ type: 'country' })}>
          + Añadir país
        </button>
      </div>

      {countries.map((country) => (
        <CountryCard
          key={country.id}
          country={country}
          programs={programs.filter((program) => program.countryId === country.id)}
          onOpenVersion={onOpenVersion}
          onCreateProgram={() => setPanel({ type: 'program', country })}
        />
      ))}

      <VersionGuide />

      {panel?.type === 'country' && (
        <Panel title="Añadir país" onClose={() => setPanel(null)}>
          <CountryForm onSaved={() => { setPanel(null); load() }} />
        </Panel>
      )}
      {panel?.type === 'program' && (
        <Panel title={`Crear programa en ${panel.country.name}`} onClose={() => setPanel(null)}>
          <ProgramForm country={panel.country} onSaved={(program) => onOpenVersion(program.draftVersionId)} />
        </Panel>
      )}
    </>
  )
}

function CountryCard({ country, programs, onOpenVersion, onCreateProgram }) {
  return (
    <section className="card config-country" aria-labelledby={`country-${country.id}`}>
      <div className="card__head">
        <h2 id={`country-${country.id}`} className="config-country__name">
          {country.name} <span className="tag">{country.code}</span>
        </h2>
        <button type="button" className="button button--ghost" onClick={onCreateProgram}>+ Crear programa</button>
      </div>
      {programs.length === 0 ? (
        <p className="empty">Todavía no hay programas en {country.name}.</p>
      ) : (
        <ul className="config-list">
          {programs.map((program) => <ProgramRow key={program.id} program={program} onOpenVersion={onOpenVersion} />)}
        </ul>
      )}
    </section>
  )
}

function ProgramRow({ program, onOpenVersion }) {
  const versionId = program.draftVersionId ?? program.publishedVersionId
  const visibleVersions = program.versions.filter((version) => version.status !== 'reemplazada')
  return (
    <li>
      <button type="button" className="config-list__row config-program" onClick={() => onOpenVersion(versionId)}>
      <span className="config-list__name">
        {program.name}
        <span className="config-program__summary">
          {programSummary(program.versions).map((part, index, parts) => (
            <span key={part} className="config-program__part">{part}{index < parts.length - 1 && ' ·'}</span>
          ))}
        </span>
      </span>
      <span className="config-task__meta">
        {visibleVersions.map((version) => (
          <span key={version.id} className={`tag config-status config-status--${version.status}`}>
            v{version.number} {VERSION_STATUS_SHORT[version.status]}
          </span>
        ))}
      </span>
      <span className="config-program__arrow" aria-hidden="true">›</span>
      </button>
    </li>
  )
}

function pluralize(count, singular, plural) {
  return `${count} ${count === 1 ? singular : plural}`
}

// Summary of the version teachers follow today, or of the draft if nothing is published yet.
function programSummary(versions) {
  const published = versions.find((version) => version.status === 'publicada')
  const version = published ?? versions.find((candidate) => candidate.status === 'borrador')
  if (!version) return []
  const counts = [pluralize(version.phaseCount, 'fase', 'fases'), pluralize(version.taskCount, 'tarea', 'tareas')]
  if (!published) return [...counts, 'sin publicar todavía']
  return [...counts, `publicada el ${new Date(published.publishedAt).toLocaleDateString('es-ES', DATE_FORMAT)}`]
}

function VersionGuide() {
  return (
    <section className="card config-guide" aria-labelledby="guide-title">
      <h2 id="guide-title" className="eyebrow">Cómo funcionan las versiones</h2>
      <ol className="config-guide__steps">
        {VERSION_STEPS.map((step, index) => (
          <li key={step.title} className="config-guide__step">
            <span className="config-phase__number" aria-hidden="true">{index + 1}</span>
            <span>
              <strong className="config-guide__title">{step.title}</strong>
              <span className="config-hint">{step.text}</span>
            </span>
          </li>
        ))}
      </ol>
    </section>
  )
}

function StatusTag({ status }) {
  return <span className={`tag config-status config-status--${status}`}>{STATUS_LABELS[status]}</span>
}

// ---------- Level 2: one version of a program ----------

function VersionView({ versionId, onBack, onOpenVersion }) {
  const [version, setVersion] = useState(undefined)
  const [errorMessage, setErrorMessage] = useState('')
  const [panel, setPanel] = useState(null)

  async function load() {
    try {
      setVersion(await getVersion(versionId))
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  useEffect(() => { load() }, [versionId])

  function closeAndReload() {
    setPanel(null)
    load()
  }

  if (version === undefined) {
    return errorMessage
      ? <p className="card notice notice--error" role="alert">{errorMessage}</p>
      : <p className="card notice" role="status">Cargando el programa…</p>
  }
  if (version === null) return <NotFound onBack={onBack} />

  const isDraft = version.status === 'borrador'
  const phases = [...version.phases].sort((a, b) => a.order - b.order)
  const selectedTask = panel?.type === 'task'
    ? phases.flatMap((phase) => phase.tasks).find((task) => task.id === panel.taskId)
    : null

  return (
    <>
      <Breadcrumb version={version} onBack={onBack} />
      <div className="config__head config__head--version">
        <h1 className="config__title">{version.programName} · versión {version.number}</h1>
        <StatusTag status={version.status} />
      </div>
      <VersionTabs versions={version.versions} currentId={version.id} onSelect={onOpenVersion} />
      {phases.some((phase) => phase.tasks.some((task) => task.isNew)) && (
        <p className="config-hint">Las tareas marcadas con <span className="tag config-new">✨ Nueva</span> no estaban en la versión {version.number - 1}.</p>
      )}
      {!isDraft && <NewVersionBox version={version} onOpenVersion={onOpenVersion} />}

      <div className={isDraft ? 'config-version config-version--draft' : 'config-version'}>
        <div className="config-phases">
          {phases.length === 0 && <p className="empty">Este programa aún no tiene fases. Empieza añadiendo la primera.</p>}
          {phases.map((phase, index) => (
            <PhaseCard
              key={phase.id}
              phase={phase}
              position={index + 1}
              isDraft={isDraft}
              onAddTask={() => setPanel({ type: 'newTask', phase })}
              onOpenTask={(task) => setPanel({ type: 'task', taskId: task.id })}
            />
          ))}
          {isDraft && (
            <button type="button" className="button button--ghost config-add" onClick={() => setPanel({ type: 'phase' })}>
              + Añadir fase
            </button>
          )}
        </div>
        {isDraft && <PublishCard version={version} onPublished={load} />}
      </div>

      {panel?.type === 'phase' && (
        <Panel title="Añadir fase" onClose={() => setPanel(null)}>
          <PhaseForm versionId={version.id} order={nextOrder(version.phases)} onSaved={closeAndReload} />
        </Panel>
      )}
      {panel?.type === 'newTask' && (
        <Panel title={`Añadir tarea a «${panel.phase.name}»`} onClose={() => setPanel(null)}>
          <TaskForm phase={panel.phase} onSaved={closeAndReload} />
        </Panel>
      )}
      {selectedTask && (
        <Panel title={selectedTask.name} onClose={() => setPanel(null)}>
          <TaskDetail task={selectedTask} isDraft={isDraft} onMaterialAdded={load} />
        </Panel>
      )}
    </>
  )
}

function VersionTabs({ versions, currentId, onSelect }) {
  if (versions.length < 2) return null
  return (
    <nav className="config-versions" aria-label="Versiones del programa">
      {versions.map((version) => (
        <button
          key={version.id}
          type="button"
          className="config-versions__tab"
          aria-current={version.id === currentId ? 'page' : undefined}
          onClick={() => onSelect(version.id)}
        >
          Versión {version.number} · {VERSION_STATUS_SHORT[version.status]}
        </button>
      ))}
    </nav>
  )
}

// A published version is frozen: changes go into a new draft copied from it (ADR-010).
function NewVersionBox({ version, onOpenVersion }) {
  const [problems, setProblems] = useState([])
  const draft = version.versions.find((candidate) => candidate.status === 'borrador')

  async function createCopy() {
    try {
      const copy = await copyVersion(version.id)
      onOpenVersion(copy.id)
    } catch (error) {
      setProblems(problemsOf(error))
    }
  }

  return (
    <div className="card config-new-version">
      <p>
        Esta versión ya no se puede cambiar: las profes que empezaron con ella la siguen tal cual.
        Para hacer cambios, crea una versión nueva: la siguen las profes que empiecen después de publicarla.
      </p>
      {draft ? (
        <button type="button" className="button button--ghost" onClick={() => onOpenVersion(draft.id)}>
          Seguir con la versión {draft.number} en borrador
        </button>
      ) : (
        <button type="button" className="button" onClick={createCopy}>Crear versión nueva (copia de esta)</button>
      )}
      <Problems problems={problems} />
    </div>
  )
}

function Breadcrumb({ version, onBack }) {
  return (
    <nav className="config-breadcrumb" aria-label="Estás en">
      <button type="button" className="config-breadcrumb__link" onClick={onBack}>Países y programas</button>
      <span aria-hidden="true">›</span>
      <span>{version.countryName}</span>
      <span aria-hidden="true">›</span>
      <span aria-current="page">{version.programName}</span>
    </nav>
  )
}

function NotFound({ onBack }) {
  return (
    <div className="card notice notice--error" role="alert">
      <p>{NOT_FOUND_MESSAGE}</p>
      <button type="button" className="button button--ghost" onClick={onBack}>Volver a países y programas</button>
    </div>
  )
}

function PhaseCard({ phase, position, isDraft, onAddTask, onOpenTask }) {
  const tasks = [...phase.tasks].sort((a, b) => a.order - b.order)
  return (
    <section className="card config-phase" aria-labelledby={`phase-${phase.id}`}>
      <h2 id={`phase-${phase.id}`} className="config-phase__title">
        <span className="config-phase__number" aria-hidden="true">{position}</span>
        {phase.name}
      </h2>
      {tasks.length === 0 ? (
        <p className="config-problem"><span aria-hidden="true">⚠</span> Esta fase no tiene tareas. Añade al menos una antes de publicar.</p>
      ) : (
        <ul className="config-tasks">
          {tasks.map((task) => (
            <li key={task.id}>
              <button type="button" className="config-task" onClick={() => onOpenTask(task)}>
                <span className="config-task__name">
                  {task.isFinal && <span aria-hidden="true">🏁 </span>}
                  {task.name}
                </span>
                <span className="config-task__meta">
                  {task.isNew && <span className="tag config-new">✨ Nueva</span>}
                  {task.isFinal && <span className="tag config-final">Final del recorrido</span>}
                  {task.requiresValidation && !task.isFinal && <span className="tag">La valida el equipo</span>}
                  {task.materials.length > 0 && (
                    <span className="tag">{task.materials.length} {task.materials.length === 1 ? 'material' : 'materiales'}</span>
                  )}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {isDraft && (
        <button type="button" className="button button--ghost config-add" onClick={onAddTask}>+ Añadir tarea</button>
      )}
    </section>
  )
}

function PublishCard({ version, onPublished }) {
  const [isConfirming, setIsConfirming] = useState(false)
  const [problems, setProblems] = useState([])
  const failingCodes = new Set(version.publishIssues.map((issue) => issue.code))
  const canPublish = failingCodes.size === 0
  const pendingCount = PUBLISH_CHECKS.filter((check) => check.codes.some((code) => failingCodes.has(code))).length

  async function publish() {
    try {
      await publishVersion(version.id)
      setIsConfirming(false)
      onPublished()
    } catch (error) {
      setIsConfirming(false)
      setProblems(problemsOf(error))
    }
  }

  return (
    <aside id="publish-card" className="card config-publish" aria-labelledby="publish-title">
      <h2 id="publish-title" className="eyebrow">Antes de publicar</h2>
      <ul className="config-checks">
        {PUBLISH_CHECKS.map((check) => {
          const isOk = !check.codes.some((code) => failingCodes.has(code))
          return (
            <li key={check.label} className={isOk ? 'config-check config-check--ok' : 'config-check'}>
              <span aria-hidden="true">{isOk ? '✓' : '✗'}</span>
              <span>{check.label}<span className="visually-hidden">{isOk ? ': cumplido' : ': pendiente'}</span></span>
            </li>
          )
        })}
      </ul>
      {version.publishIssues.some((issue) => issue.code === 'multiple_final_tasks') && (
        <Problems problems={version.publishIssues.filter((issue) => issue.code === 'multiple_final_tasks')} />
      )}
      <Problems problems={problems} />
      <button type="button" className="button" disabled={!canPublish} onClick={() => setIsConfirming(true)}>
        Publicar
      </button>
      {!canPublish && <p className="config-hint">Completa la lista para poder publicar.</p>}
      <MobilePublishBar pendingCount={pendingCount} onPublish={() => setIsConfirming(true)} />

      {isConfirming && (
        <Panel title="¿Publicar esta versión?" onClose={() => setIsConfirming(false)} isCentered>
          <p>Al publicar, las profes que empiecen desde hoy seguirán este recorrido. Después ya no podrás cambiar su estructura.</p>
          <div className="config-actions">
            <button type="button" className="button" onClick={publish}>Publicar</button>
            <button type="button" className="button button--ghost" onClick={() => setIsConfirming(false)}>Seguir editando</button>
          </div>
        </Panel>
      )}
    </aside>
  )
}

// Mobile only: the checklist sits below the phases, so this bar keeps it in sight.
function MobilePublishBar({ pendingCount, onPublish }) {
  function showChecklist() {
    document.getElementById('publish-card').scrollIntoView({ block: 'center' })
  }

  return (
    <div className="config-mobile-bar">
      {pendingCount > 0 ? (
        <button type="button" className="config-mobile-bar__pending" onClick={showChecklist}>
          <span aria-hidden="true">⚠</span> Faltan {pendingCount} {pendingCount === 1 ? 'cosa' : 'cosas'} para publicar · <u>Ver</u>
        </button>
      ) : (
        <button type="button" className="button" onClick={onPublish}>Publicar</button>
      )}
    </div>
  )
}

// ---------- Level 3: panels and forms ----------

function Panel({ title, onClose, children, isCentered = false }) {
  const dialogRef = useRef(null)

  useEffect(() => {
    const dialog = dialogRef.current
    dialog.showModal()
    // Start on the first field, not on the close button, so typing goes straight into the form.
    dialog.querySelector('input, select, textarea')?.focus()
    return () => dialog.close()
  }, [])

  return (
    <dialog ref={dialogRef} className={isCentered ? 'config-panel config-panel--centered' : 'config-panel'} aria-labelledby="panel-title" onCancel={onClose}>
      <div className="config-panel__head">
        <h2 id="panel-title" className="config-panel__title">{title}</h2>
        <button type="button" className="config-panel__close" onClick={onClose} aria-label="Cerrar">✕</button>
      </div>
      {children}
    </dialog>
  )
}

function Problems({ problems }) {
  if (problems.length === 0) return null
  return (
    <ul className="config-problems" role="alert">
      {problems.map((problem) => (
        <li key={problem.message} className="config-problem"><span aria-hidden="true">⚠</span> {problem.message}</li>
      ))}
    </ul>
  )
}

// Shared submit flow: shows the API problems next to the form instead of losing them.
function useSubmit(save, onSaved) {
  const [problems, setProblems] = useState([])
  const [isSaving, setIsSaving] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    setIsSaving(true)
    setProblems([])
    try {
      onSaved(await save())
    } catch (error) {
      setProblems(problemsOf(error))
    } finally {
      setIsSaving(false)
    }
  }

  return { problems, isSaving, handleSubmit }
}

function TextField({ id, label, hint, value, onChange, ...inputProps }) {
  return (
    <div className="field">
      <label htmlFor={id} className="field__label">{label}</label>
      <input id={id} className="field__input" value={value} onChange={(event) => onChange(event.target.value)} {...inputProps} />
      {hint && <p className="config-hint">{hint}</p>}
    </div>
  )
}

// A locked field keeps its checked look (a greyed-out box reads as unchecked) but ignores changes.
function CheckField({ id, label, hint, checked, onChange, isLocked = false }) {
  return (
    <div className="config-check-field">
      <input
        id={id} type="checkbox" checked={checked} aria-disabled={isLocked}
        onChange={(event) => { if (!isLocked) onChange(event.target.checked) }}
      />
      <label htmlFor={id}>
        <span className="field__label">{label}{isLocked && <span aria-hidden="true"> 🔒</span>}</span>
        <span className="config-hint">{hint}</span>
      </label>
    </div>
  )
}

function SaveButton({ isSaving, label }) {
  return <button type="submit" className="button" disabled={isSaving}>{isSaving ? 'Guardando…' : label}</button>
}

function CountryForm({ onSaved }) {
  const [code, setCode] = useState('')
  const [name, setName] = useState('')
  const { problems, isSaving, handleSubmit } = useSubmit(() => createCountry({ code, name: name.trim() }), onSaved)

  return (
    <form className="config-form" onSubmit={handleSubmit}>
      <TextField id="country-name" label="Nombre del país" value={name} onChange={setName} required maxLength={100} placeholder="Ej.: Finlandia" />
      <TextField
        id="country-code" label="Código del país" hint="2 letras, por ejemplo FI." value={code}
        onChange={(value) => setCode(value.toUpperCase())} required minLength={2} maxLength={2} pattern="[A-Za-z]{2}" placeholder="Ej.: FI"
      />
      <Problems problems={problems} />
      <SaveButton isSaving={isSaving} label="Añadir país" />
    </form>
  )
}

function ProgramForm({ country, onSaved }) {
  const [name, setName] = useState('')
  const { problems, isSaving, handleSubmit } = useSubmit(
    () => createProgram({ countryId: country.id, name: name.trim() }), onSaved,
  )

  return (
    <form className="config-form" onSubmit={handleSubmit}>
      <TextField id="program-name" label="Nombre del programa" value={name} onChange={setName} required maxLength={100} placeholder="Ej.: Primaria" />
      <p className="config-hint">Se crea en borrador: ninguna profe lo verá hasta que lo publiques.</p>
      <Problems problems={problems} />
      <SaveButton isSaving={isSaving} label="Crear programa" />
    </form>
  )
}

function PhaseForm({ versionId, order, onSaved }) {
  const [name, setName] = useState('')
  const { problems, isSaving, handleSubmit } = useSubmit(() => addPhase(versionId, { name: name.trim(), order }), onSaved)

  return (
    <form className="config-form" onSubmit={handleSubmit}>
      <TextField id="phase-name" label="Nombre de la fase" hint="Se añade al final del recorrido." value={name} onChange={setName} required maxLength={150} placeholder="Ej.: Papeles" />
      <Problems problems={problems} />
      <SaveButton isSaving={isSaving} label="Añadir fase" />
    </form>
  )
}

function TaskForm({ phase, onSaved }) {
  const [task, setTask] = useState({
    name: '', description: '', isMilestone: false, isMandatory: true, requiresValidation: false, isFinal: false,
  })
  const { problems, isSaving, handleSubmit } = useSubmit(
    () => addTask(phase.id, {
      ...task, name: task.name.trim(), description: task.description.trim() || null, order: nextOrder(phase.tasks),
    }),
    onSaved,
  )

  function update(field, value) {
    setTask((current) => ({ ...current, [field]: value }))
  }

  function updateIsFinal(isFinal) {
    // The final task is always a milestone the team validates (ADR-005).
    setTask((current) => ({ ...current, isFinal, ...(isFinal && { isMilestone: true, requiresValidation: true }) }))
  }

  return (
    <form className="config-form" onSubmit={handleSubmit}>
      <TextField id="task-name" label="Nombre de la tarea" value={task.name} onChange={(value) => update('name', value)} required maxLength={150} placeholder="Ej.: Pedir el certificado de antecedentes" />
      <div className="field">
        <label htmlFor="task-description" className="field__label">Descripción (opcional)</label>
        <textarea id="task-description" className="field__input" rows={3} value={task.description} onChange={(event) => update('description', event.target.value)} />
      </div>
      <CheckField id="task-mandatory" label="Obligatoria" hint="Si no lo es, no cuenta como retraso cuando la profe no la hace." checked={task.isMandatory} onChange={(value) => update('isMandatory', value)} />
      <CheckField id="task-milestone" label="Hito" hint={task.isFinal ? 'Se marca sola en la tarea final del recorrido.' : 'Un paso clave del proceso: sirve para medir cuánto dura cada parte.'} checked={task.isMilestone} isLocked={task.isFinal} onChange={(value) => update('isMilestone', value)} />
      <CheckField id="task-validation" label="La valida el equipo" hint={task.isFinal ? 'Se marca sola en la tarea final del recorrido.' : 'La profe la marca como hecha y el equipo confirma que está bien.'} checked={task.requiresValidation} isLocked={task.isFinal} onChange={(value) => update('requiresValidation', value)} />
      <div className="config-final-box">
        <CheckField id="task-final" label="Tarea final del recorrido" hint="La última del proceso: confirma que la profe ha empezado a trabajar. Solo puede haber una." checked={task.isFinal} onChange={updateIsFinal} />
      </div>
      <Problems problems={problems} />
      <SaveButton isSaving={isSaving} label="Añadir tarea" />
    </form>
  )
}

function TaskDetail({ task, isDraft, onMaterialAdded }) {
  const flags = [
    task.isMandatory ? 'Obligatoria' : 'Opcional',
    task.isMilestone && 'Hito',
    task.requiresValidation && 'La valida el equipo',
    task.isFinal && '🏁 Final del recorrido',
  ].filter(Boolean)

  return (
    <div className="config-form">
      {task.description && <p>{task.description}</p>}
      <p className="config-task__meta">{flags.map((flag) => <span key={flag} className="tag">{flag}</span>)}</p>
      <h3 className="eyebrow">Materiales</h3>
      {task.materials.length === 0 ? (
        <p className="empty">Esta tarea no tiene materiales.</p>
      ) : (
        <ul className="config-list">
          {task.materials.map((material) => (
            <li key={material.id} className="config-list__row">
              <a href={material.url} target="_blank" rel="noreferrer">{material.title}</a>
              <span className="tag">{MATERIAL_TYPES.find((type) => type.value === material.type)?.label}</span>
            </li>
          ))}
        </ul>
      )}
      {isDraft && <MaterialForm taskId={task.id} onSaved={onMaterialAdded} />}
    </div>
  )
}

function inferMaterialType(url) {
  const address = url.toLowerCase().split('?')[0]
  if (address.endsWith('.pdf')) return 'pdf'
  if (/\.(jpe?g|png|gif|webp)$/.test(address)) return 'imagen'
  if (/youtube\.com|youtu\.be|vimeo\.com/.test(address)) return 'video'
  return null
}

function MaterialForm({ taskId, onSaved }) {
  const [material, setMaterial] = useState({ title: '', type: 'video', url: '' })
  const [isTypeChosen, setIsTypeChosen] = useState(false)
  const { problems, isSaving, handleSubmit } = useSubmit(
    () => addMaterial(taskId, { ...material, title: material.title.trim() }),
    () => { setMaterial({ title: '', type: 'video', url: '' }); setIsTypeChosen(false); onSaved() },
  )

  function update(field, value) {
    setMaterial((current) => ({ ...current, [field]: value }))
  }

  function updateUrl(url) {
    // Guess the type from the link until Sonia picks one herself.
    const inferredType = isTypeChosen ? null : inferMaterialType(url)
    setMaterial((current) => ({ ...current, url, ...(inferredType && { type: inferredType }) }))
  }

  function chooseType(type) {
    setIsTypeChosen(true)
    update('type', type)
  }

  return (
    <form className="config-form config-form--nested" onSubmit={handleSubmit}>
      <h3 className="eyebrow">Añadir material</h3>
      <TextField id="material-title" label="Título" value={material.title} onChange={(value) => update('title', value)} required maxLength={200} placeholder="Ej.: Guía paso a paso" />
      <div className="field">
        <label htmlFor="material-type" className="field__label">Tipo</label>
        <select id="material-type" className="field__input" value={material.type} onChange={(event) => chooseType(event.target.value)}>
          {MATERIAL_TYPES.map((type) => <option key={type.value} value={type.value}>{type.label}</option>)}
        </select>
      </div>
      <TextField id="material-url" label="Enlace" type="url" value={material.url} onChange={updateUrl} required maxLength={500} placeholder="Pega el enlace de Drive o YouTube" />
      <Problems problems={problems} />
      <SaveButton isSaving={isSaving} label="Añadir material" />
    </form>
  )
}
