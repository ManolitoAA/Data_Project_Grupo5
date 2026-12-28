import { useEffect, useRef, useState } from 'react'
import {
  addMaterial, addPhase, addTask, archiveMaterial, archivePhase, archiveTask, copyVersion, countAudience, createCountry,
  createEmptyVersion, createProgram, deleteMaterial, deletePhase, deleteTask, getCountries, getExtraTaskSends,
  getFinalTaskCandidates, getPhaseImpact, getPhaseRecoveryImpact, getPrograms, getTaskImpact, getTaskRecoveryImpact,
  getVersion, publishVersion, reactivateProgram, reorderPhases, reorderTasks, retireProgram, sendExtraTask, unarchiveMaterial, unarchivePhase, unarchiveTask, undoExtraTaskSend,
  updateCountry, updateMaterial, updatePhase, updateProgram, updateTask,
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
  { title: 'Para cambiarlo, creas una versión nueva', text: 'Copia de la publicada o vacía. Las profes que ya están siguen con la suya.' },
]
const MATERIAL_TYPES = [
  { value: 'video', label: 'Vídeo' },
  { value: 'pdf', label: 'PDF' },
  { value: 'imagen', label: 'Imagen' },
]
// One line per publish rule; the API decides which ones fail (publishIssues). Without phases, none is met.
const PUBLISH_CHECKS = [
  { label: 'Al menos una fase', codes: ['no_phases'] },
  { label: 'Todas las fases tienen tareas', codes: ['no_phases', 'empty_phase'] },
  { label: 'Una tarea final del recorrido', codes: ['no_phases', 'missing_final_task', 'multiple_final_tasks'] },
]
const LIVE_TEXT_HINT = 'El cambio lo ven también las profes que ya siguen esta versión.'
const RETIRED_HINT = 'Este programa está retirado. Para crear o publicar versiones, reactívalo.'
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

function sortByOrder(items) {
  return [...items].sort((a, b) => a.order - b.order)
}

// Ids in their new order after moving one item a place up (-1) or down (+1). Archived items have no place.
function idsAfterMove(items, itemId, offset) {
  const ids = sortByOrder(items).filter(isLive).map((item) => item.id)
  const index = ids.indexOf(itemId)
  ids.splice(index, 1)
  ids.splice(index + offset, 0, itemId)
  return ids
}

function isLive(item) {
  return !item.archivedAt
}

function isArchived(item) {
  return Boolean(item.archivedAt)
}

function nextOrder(items) {
  return items.reduce((max, item) => Math.max(max, item.order), 0) + 1
}

export default function ConfigScreen() {
  const [versionId, setVersionId] = useState(readVersionIdFromUrl)
  const [copiedFrom, setCopiedFrom] = useState(null)

  // copiedFromLabel: only right after creating a program from another one.
  function openVersion(id, copiedFromLabel = null) {
    writeVersionIdToUrl(id)
    setCopiedFrom(copiedFromLabel)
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
          ? <VersionView versionId={versionId} copiedFrom={copiedFrom} onBack={() => openVersion(null)} onOpenVersion={openVersion} />
          : <ProgramsHome onOpenVersion={openVersion} />}
      </main>
    </div>
  )
}

// ---------- Level 1: countries and programs ----------

function ProgramsHome({ onOpenVersion }) {
  const [countries, setCountries] = useState(null)
  const [programs, setPrograms] = useState([])
  const [sends, setSends] = useState([])
  const [errorMessage, setErrorMessage] = useState('')
  const [panel, setPanel] = useState(null)

  async function load() {
    try {
      const [loadedCountries, loadedPrograms, loadedSends] = await Promise.all([
        getCountries(), getPrograms(), getExtraTaskSends(),
      ])
      setCountries(loadedCountries)
      setPrograms(loadedPrograms)
      setSends(loadedSends)
    } catch (error) {
      setErrorMessage(error.message)
    }
  }

  useEffect(() => { load() }, [])

  function showSendResult(message) {
    setPanel({ type: 'sendDone', message })
    load()
  }

  if (!countries) {
    return errorMessage
      ? <p className="card notice notice--error" role="alert">{errorMessage}</p>
      : <p className="card notice" role="status">Cargando la configuración…</p>
  }

  return (
    <>
      <div className="config__head">
        <h1 className="config__title">Países y programas</h1>
        <div className="config-actions">
          <button type="button" className="button button--ghost" onClick={() => setPanel({ type: 'sendTask' })}>
            Enviar tarea a varias profes
          </button>
          <button type="button" className="button button--ghost" onClick={() => setPanel({ type: 'country' })}>
            + Añadir país
          </button>
        </div>
      </div>

      {countries.map((country) => (
        <CountryCard
          key={country.id}
          country={country}
          programs={programs.filter((program) => program.countryId === country.id)}
          onOpenVersion={onOpenVersion}
          onCreateProgram={() => setPanel({ type: 'program', country })}
          onEdit={() => setPanel({ type: 'editCountry', country })}
        />
      ))}

      <SentTasks sends={sends} onUndo={(send) => setPanel({ type: 'undoSend', send })} />
      <VersionGuide />

      {panel?.type === 'country' && (
        <Panel title="Añadir país" onClose={() => setPanel(null)}>
          <CountryForm onSaved={() => { setPanel(null); load() }} />
        </Panel>
      )}
      {panel?.type === 'editCountry' && (
        <Panel title={`Editar ${panel.country.name}`} onClose={() => setPanel(null)}>
          <CountryEditForm country={panel.country} onSaved={() => { setPanel(null); load() }} />
        </Panel>
      )}
      {panel?.type === 'program' && (
        <Panel title={`Crear programa en ${panel.country.name}`} onClose={() => setPanel(null)}>
          <ProgramForm
            country={panel.country} programs={programs}
            onSaved={onOpenVersion}
          />
        </Panel>
      )}
      {panel?.type === 'sendTask' && (
        <Panel title="Enviar tarea a varias profes" onClose={() => setPanel(null)}>
          <SendTaskForm
            countries={countries} programs={programs}
            onSent={showSendResult}
          />
        </Panel>
      )}
      {panel?.type === 'undoSend' && (
        <Panel title={`¿Deshacer el envío de «${panel.send.name}»?`} onClose={() => setPanel(null)} isCentered>
          <UndoSendForm
            send={panel.send} onClose={() => setPanel(null)}
            onUndone={({ teacherCount }) => showSendResult(`Envío deshecho. ${notifiedText(teacherCount)}`)}
          />
        </Panel>
      )}
      {panel?.type === 'sendDone' && (
        <Panel title="Hecho" onClose={() => setPanel(null)} isCentered>
          <p role="status">{panel.message}</p>
          <div className="config-actions">
            <button type="button" className="button" onClick={() => setPanel(null)}>Entendido</button>
          </div>
        </Panel>
      )}
    </>
  )
}

function CountryCard({ country, programs, onOpenVersion, onCreateProgram, onEdit }) {
  return (
    <section className="card config-country" aria-labelledby={`country-${country.id}`}>
      <div className="card__head">
        <div className="config-country__head">
          <h2 id={`country-${country.id}`} className="config-country__name">
            {country.name} <span className="tag">{country.code}</span>
          </h2>
          {!country.isActive && <span className="tag">Desactivado</span>}
          <IconButton icon="✎" label={`Editar ${country.name}`} onClick={onEdit} />
        </div>
        {country.isActive && (
          <button type="button" className="button button--ghost" onClick={onCreateProgram}>+ Crear programa</button>
        )}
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
        {!program.isActive && <RetiredTag />}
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

function RetiredTag() {
  return <span className="tag config-retired">Retirado</span>
}

function SentTasks({ sends, onUndo }) {
  if (sends.length === 0) return null
  return (
    <section className="card config-country" aria-labelledby="sends-title">
      <h2 id="sends-title" className="eyebrow">Tareas enviadas a varias profes</h2>
      <ul className="config-list">
        {sends.map((send) => (
          <li key={send.id} className="config-list__row">
            <span className="config-list__name">
              {send.name}
              <span className="config-program__summary">{sendSummary(send)}</span>
            </span>
            {send.undoneAt
              ? <span className="tag config-retired">Deshecho el {formatDate(send.undoneAt)}</span>
              : (
                <button type="button" className="button button--ghost" aria-label={`Deshacer el envío de «${send.name}»`} onClick={() => onUndo(send)}>
                  Deshacer
                </button>
              )}
          </li>
        ))}
      </ul>
    </section>
  )
}

function sendSummary({ createdAt, teacherCount, doneCount, programs }) {
  const done = doneCount === 1 ? '1 la ha hecho' : `${doneCount} la han hecho`
  return `Enviada el ${formatDate(createdAt)} a ${pluralize(teacherCount, 'profe', 'profes')} de ${programs.join(', ')} · ${done}`
}

function formatDate(value) {
  return new Date(value).toLocaleDateString('es-ES', DATE_FORMAT)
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

function IconButton({ icon, label, onClick, isDisabled = false }) {
  return (
    <button type="button" className="config-icon-button" aria-label={label} title={label} disabled={isDisabled} onClick={onClick}>
      <span aria-hidden="true">{icon}</span>
    </button>
  )
}

function MoveButtons({ name, isFirst, isLast, onMove }) {
  return (
    <>
      <IconButton icon="↑" label={`Subir «${name}»`} isDisabled={isFirst} onClick={() => onMove(-1)} />
      <IconButton icon="↓" label={`Bajar «${name}»`} isDisabled={isLast} onClick={() => onMove(1)} />
    </>
  )
}

// Two countries can have a program with the same name.
function programLabel({ programName, countryName }) {
  return `${programName} de ${countryName}`
}

function StatusTag({ status }) {
  return <span className={`tag config-status config-status--${status}`}>{STATUS_LABELS[status]}</span>
}

// ---------- Level 2: one version of a program ----------

function VersionView({ versionId, copiedFrom, onBack, onOpenVersion }) {
  const [version, setVersion] = useState(undefined)
  const [errorMessage, setErrorMessage] = useState('')
  const [panel, setPanel] = useState(null)
  const isMoving = useRef(false)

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

  // Materials are edited from their task, so saving goes back to it.
  function reloadAndOpenTask(taskId) {
    setPanel({ type: 'task', taskId })
    load()
  }

  function showChangeResult(message, result) {
    setVersion(result.version)
    setPanel({ type: 'changeDone', message, notifiedTeachers: result.notifiedTeachers })
  }

  // One move at a time: a second one would send an order based on the old tree.
  async function move(saveOrder) {
    if (isMoving.current) return
    isMoving.current = true
    try {
      setVersion(await saveOrder())
    } catch (error) {
      setPanel({ type: 'orderProblems', problems: problemsOf(error) })
    } finally {
      isMoving.current = false
    }
  }

  if (version === undefined) {
    return errorMessage
      ? <p className="card notice notice--error" role="alert">{errorMessage}</p>
      : <p className="card notice" role="status">Cargando el programa…</p>
  }
  if (version === null) return <NotFound onBack={onBack} />

  const isDraft = version.status === 'borrador'
  const phases = sortByOrder(version.phases).filter(isLive)
  const archivedPhases = sortByOrder(version.phases).filter(isArchived)
  const selectedTask = panel?.type === 'task'
    ? phases.flatMap((phase) => phase.tasks).find((task) => task.id === panel.taskId)
    : null

  return (
    <>
      <Breadcrumb version={version} onBack={onBack} />
      <div className="config__head config__head--version">
        <div className="config__title-row">
          <h1 className="config__title">{programLabel(version)} · versión {version.number}</h1>
          <IconButton icon="✎" label="Cambiar nombre del programa" onClick={() => setPanel({ type: 'editProgram' })} />
        </div>
        <StatusTag status={version.status} />
        {!version.isProgramActive && (
          <>
            <RetiredTag />
            <button type="button" className="button button--ghost" onClick={() => setPanel({ type: 'programState' })}>Reactivar programa</button>
          </>
        )}
      </div>
      <VersionTabs versions={version.versions} currentId={version.id} onSelect={onOpenVersion} />
      {phases.some((phase) => phase.tasks.some((task) => task.isNew && isLive(task))) && (
        <p className="config-hint">Las tareas marcadas con <span className="tag config-new">✨ Nueva</span> no estaban en la versión {version.number - 1}.</p>
      )}
      {isDraft && copiedFrom && (
        <p className="config-notice" role="status">Copiado de {copiedFrom}. Antes de publicar, revisa los nombres y los materiales: pueden hablar del programa original.</p>
      )}
      {!isDraft && <NewVersionBox version={version} onOpenVersion={onOpenVersion} />}

      <div className={isDraft ? 'config-version config-version--draft' : 'config-version'}>
        <div className="config-phases">
          {phases.length === 0 && <p className="empty">Esta versión aún no tiene fases. Empieza añadiendo la primera.</p>}
          {phases.map((phase, index) => (
            <PhaseCard
              key={phase.id}
              phase={phase}
              position={index + 1}
              isLast={index === phases.length - 1}
              isDraft={isDraft}
              onAddTask={() => setPanel({ type: 'newTask', phase })}
              onOpenTask={(task) => setPanel({ type: 'task', taskId: task.id })}
              onEdit={() => setPanel({ type: 'editPhase', phase })}
              onDelete={() => setPanel({ type: 'deletePhase', phase })}
              onArchive={() => setPanel({ type: 'archivePhase', phase })}
              onRecoverTask={(task) => setPanel({ type: 'recoverTask', task })}
              onMove={(offset) => move(() => reorderPhases(version.id, idsAfterMove(phases, phase.id, offset)))}
              onMoveTask={(task, offset) => move(() => reorderTasks(phase.id, idsAfterMove(phase.tasks, task.id, offset)))}
            />
          ))}
          {isDraft && (
            <button type="button" className="button button--ghost config-add" onClick={() => setPanel({ type: 'phase' })}>
              + Añadir fase
            </button>
          )}
          <ArchivedItems
            title="Fases archivadas" items={archivedPhases}
            detailOf={(phase) => pluralize(phase.tasks.length, 'tarea', 'tareas')}
            onRecover={(phase) => setPanel({ type: 'recoverPhase', phase })}
          />
        </div>
        {isDraft && <PublishCard version={version} onPublished={load} />}
      </div>
      {version.isProgramActive && (
        <div className="config-retire">
          <button type="button" className="button button--ghost" onClick={() => setPanel({ type: 'programState' })}>Retirar programa</button>
        </div>
      )}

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
          <TaskDetail
            task={selectedTask}
            isDraft={isDraft}
            onMaterialAdded={load}
            onEdit={() => setPanel({ type: 'editTask', task: selectedTask })}
            onDelete={() => setPanel({ type: 'deleteTask', task: selectedTask })}
            onArchive={() => setPanel({ type: 'archiveTask', task: selectedTask })}
            onEditMaterial={(material) => setPanel({ type: 'editMaterial', task: selectedTask, material })}
            onDeleteMaterial={(material) => setPanel({ type: 'deleteMaterial', task: selectedTask, material })}
            onArchiveMaterial={(material) => setPanel({ type: 'archiveMaterial', task: selectedTask, material })}
            onRecoverMaterial={(material) => setPanel({ type: 'recoverMaterial', task: selectedTask, material })}
          />
        </Panel>
      )}
      <ArchivePanels
        panel={panel}
        version={version}
        onClose={() => setPanel(null)}
        onChanged={showChangeResult}
        onBackToTask={(taskId) => setPanel({ type: 'task', taskId })}
        onTaskChanged={reloadAndOpenTask}
      />
      <EditPanels
        panel={panel}
        version={version}
        onClose={() => setPanel(null)}
        onSaved={closeAndReload}
        onBackToTask={(taskId) => setPanel({ type: 'task', taskId })}
        onTaskChanged={reloadAndOpenTask}
      />
    </>
  )
}

// Panels that change something the version already has. Those of a task go back to it when they finish.
function EditPanels({ panel, version, onClose, onSaved, onBackToTask, onTaskChanged }) {
  const isDraft = version.status === 'borrador'
  switch (panel?.type) {
    case 'editProgram':
      return (
        <Panel title="Cambiar nombre del programa" onClose={onClose}>
          <NameForm
            label="Nombre del programa" hint="Cambia en todas las versiones del programa." initialName={version.programName} maxLength={100}
            save={(name) => updateProgram(version.programId, { name })} onSaved={onSaved}
          />
        </Panel>
      )
    case 'programState':
      return version.isProgramActive
        ? <RetirePanel version={version} onSaved={onSaved} onClose={onClose} />
        : <ReactivatePanel version={version} onSaved={onSaved} onClose={onClose} />
    case 'editPhase':
      return (
        <Panel title={`Editar «${panel.phase.name}»`} onClose={onClose}>
          <NameForm
            label="Nombre de la fase" hint={isDraft ? undefined : LIVE_TEXT_HINT} initialName={panel.phase.name} maxLength={150}
            save={(name) => updatePhase(panel.phase.id, { name })} onSaved={onSaved}
          />
        </Panel>
      )
    case 'editTask':
      return (
        <Panel title={`Editar «${panel.task.name}»`} onClose={() => onBackToTask(panel.task.id)}>
          <TaskForm task={panel.task} isStructureLocked={!isDraft} onSaved={() => onTaskChanged(panel.task.id)} />
        </Panel>
      )
    case 'editMaterial':
      return (
        <Panel title={`Editar «${panel.material.title}»`} onClose={() => onBackToTask(panel.task.id)}>
          {!isDraft && <p className="config-hint">{LIVE_TEXT_HINT}</p>}
          <MaterialForm material={panel.material} onSaved={() => onTaskChanged(panel.task.id)} />
        </Panel>
      )
    case 'deletePhase':
      return (
        <DeletePanel
          name={panel.phase.name} text={deletePhaseText(panel.phase)}
          remove={() => deletePhase(panel.phase.id)} onDeleted={onSaved} onClose={onClose}
        />
      )
    case 'deleteTask':
      return (
        <DeletePanel
          name={panel.task.name} text={deleteTaskText(panel.task)}
          remove={() => deleteTask(panel.task.id)} onDeleted={onSaved} onClose={() => onBackToTask(panel.task.id)}
        />
      )
    case 'deleteMaterial':
      return (
        <DeletePanel
          name={panel.material.title} text="Se quita de esta tarea. No se puede deshacer."
          remove={() => deleteMaterial(panel.material.id)}
          onDeleted={() => onTaskChanged(panel.task.id)} onClose={() => onBackToTask(panel.task.id)}
        />
      )
    case 'orderProblems':
      return (
        <Panel title="No se ha podido ordenar" onClose={onClose} isCentered>
          <Problems problems={panel.problems} />
          <div className="config-actions">
            <button type="button" className="button" onClick={onSaved}>Volver a cargar</button>
          </div>
        </Panel>
      )
    default:
      return null
  }
}

const ARCHIVE_TEXT = 'Las profes que la tengan pendiente dejan de verla y reciben un aviso. Quien ya la hizo la conserva.'
const RECOVER_TEXT = 'Vuelve al recorrido y avisamos a las profes que la tienen pendiente. Las que ya han pasado de esa fase reciben lo obligatorio como tarea extra, sin volver atrás. A quien ya trabaja no le cambia nada.'

// Panels that archive or recover something teachers already follow.
function ArchivePanels({ panel, version, onClose, onChanged, onBackToTask, onTaskChanged }) {
  switch (panel?.type) {
    case 'archivePhase': {
      const { phase } = panel
      return (
        <ArchivePanel
          name={phase.name} text={ARCHIVE_TEXT} loadImpact={() => getPhaseImpact(phase.id)} versionId={version.id}
          isFinal={phase.tasks.some((task) => task.isFinal)}
          canBeFinal={(candidate) => candidate.phaseId !== phase.id}
          archive={(request) => archivePhase(phase.id, request)}
          onArchived={(result) => onChanged(`La fase «${phase.name}» está archivada.`, result)} onClose={onClose}
        />
      )
    }
    case 'archiveTask': {
      const { task } = panel
      return (
        <ArchivePanel
          name={task.name} text={ARCHIVE_TEXT} loadImpact={() => getTaskImpact(task.id)} versionId={version.id} isFinal={task.isFinal}
          archive={(request) => archiveTask(task.id, request)}
          onArchived={(result) => onChanged(`La tarea «${task.name}» está archivada.`, result)}
          onClose={() => onBackToTask(task.id)}
        />
      )
    }
    case 'archiveMaterial':
      return (
        <ArchivePanel
          name={panel.material.title} text="Las profes dejan de verlo. No les llega ningún aviso." reasonHint="Solo lo ve el equipo."
          archive={(request) => archiveMaterial(panel.material.id, request)}
          onArchived={() => onTaskChanged(panel.task.id)} onClose={() => onBackToTask(panel.task.id)}
        />
      )
    case 'recoverPhase':
      return (
        <RecoverPanel
          name={panel.phase.name} text={RECOVER_TEXT} loadImpact={() => getPhaseRecoveryImpact(panel.phase.id)} recover={() => unarchivePhase(panel.phase.id)}
          onRecovered={(result) => onChanged(`La fase «${panel.phase.name}» vuelve al recorrido.`, result)} onClose={onClose}
        />
      )
    case 'recoverTask':
      return (
        <RecoverPanel
          name={panel.task.name} text={RECOVER_TEXT} loadImpact={() => getTaskRecoveryImpact(panel.task.id)} recover={() => unarchiveTask(panel.task.id)}
          onRecovered={(result) => onChanged(`La tarea «${panel.task.name}» vuelve al recorrido.`, result)} onClose={onClose}
        />
      )
    case 'recoverMaterial':
      return (
        <RecoverPanel
          name={panel.material.title} text="Las profes vuelven a verlo. Avisamos a las que aún no han hecho esta tarea."
          recover={() => unarchiveMaterial(panel.material.id)}
          onRecovered={() => onTaskChanged(panel.task.id)} onClose={() => onBackToTask(panel.task.id)}
        />
      )
    case 'changeDone':
      return (
        <Panel title="Hecho" onClose={onClose} isCentered>
          <div className="config-form" role="status">
            <p>{panel.message}</p>
            <p><strong>{notifiedText(panel.notifiedTeachers)}</strong></p>
            <div className="config-actions">
              <button type="button" className="button" onClick={onClose}>Entendido</button>
            </div>
          </div>
        </Panel>
      )
    default:
      return null
  }
}

function notifiedText(count) {
  if (count === 0) return 'Ninguna profe la tenía pendiente: no hemos avisado a nadie.'
  return count === 1 ? 'Avisada 1 profe.' : `Avisadas ${count} profes.`
}

function pendingText(count) {
  if (count === 0) return 'Ninguna profe la tiene pendiente: no avisaremos a nadie. Quien ya la hizo la conserva.'
  return count === 1
    ? '1 profe la tiene pendiente: deja de verla y recibe un aviso. Quien ya la hizo la conserva.'
    : `${count} profes la tienen pendiente: dejan de verla y reciben un aviso. Quien ya la hizo la conserva.`
}

// Only informative: null while it loads or if it fails, and the general text still holds.
function useImpact(loadImpact) {
  const [impact, setImpact] = useState(null)
  useEffect(() => { loadImpact?.().then(setImpact).catch(() => setImpact(null)) }, [])
  return impact
}

// Archiving the final task (or its phase) asks for the new one here: a journey always has one.
function ArchivePanel({ name, text, reasonHint = 'Lo leen las profes en su aviso.', loadImpact, versionId, isFinal = false, canBeFinal = () => true, archive, onArchived, onClose }) {
  const [reason, setReason] = useState('')
  const [newFinalTaskId, setNewFinalTaskId] = useState('')
  const [candidates, setCandidates] = useState(null)
  const [loadProblems, setLoadProblems] = useState([])
  const impact = useImpact(loadImpact)
  const { problems, isSaving, handleSubmit } = useSubmit(
    () => archive({ reason: reason.trim(), newFinalTaskId: newFinalTaskId ? Number(newFinalTaskId) : null }), onArchived,
  )

  useEffect(() => {
    if (!isFinal) return
    getFinalTaskCandidates(versionId)
      .then((loaded) => setCandidates(loaded.filter(canBeFinal)))
      .catch((error) => setLoadProblems(problemsOf(error)))
  }, [])

  const isBlocked = isFinal && candidates?.length === 0
  const isReady = reason.trim() !== '' && (!isFinal || newFinalTaskId !== '')
  return (
    <Panel title={`¿Archivar «${name}»?`} onClose={onClose} isCentered>
      {isBlocked ? (
        <div className="config-form">
          <p>Aquí está la tarea final del recorrido y ninguna otra puede ocupar su lugar. Crea una versión nueva para cambiarla.</p>
          <div className="config-actions">
            <button type="button" className="button" onClick={onClose}>Entendido</button>
          </div>
        </div>
      ) : (
        <form className="config-form" onSubmit={handleSubmit}>
          <p role="status">{impact ? pendingText(impact.pendingTeachers) : text}</p>
          <div className="field">
            <label htmlFor="archive-reason" className="field__label">Motivo</label>
            <textarea
              id="archive-reason" className="field__input" rows={2} required maxLength={500} placeholder="Ej.: Ya no lo piden en Irlanda"
              value={reason} onChange={(event) => setReason(event.target.value)}
            />
            <p className="config-hint">{reasonHint}</p>
          </div>
          {isFinal && (
            <FinalTaskSelect candidates={candidates ?? []} value={newFinalTaskId} onChange={setNewFinalTaskId} />
          )}
          <Problems problems={[...loadProblems, ...problems]} />
          <div className="config-actions">
            <SaveButton isSaving={isSaving} isDisabled={!isReady} label="Archivar" />
            <button type="button" className="button button--ghost" onClick={onClose}>Cancelar</button>
          </div>
        </form>
      )}
    </Panel>
  )
}

function FinalTaskSelect({ candidates, value, onChange }) {
  return (
    <div className="field">
      <label htmlFor="new-final-task" className="field__label">Nueva tarea final del recorrido</label>
      <select id="new-final-task" className="field__input" value={value} required onChange={(event) => onChange(event.target.value)}>
        <option value="">Elige una tarea</option>
        {candidates.map((task) => <option key={task.id} value={task.id}>{task.name} ({task.phaseName})</option>)}
      </select>
      <p className="config-hint">Aquí está la tarea final. Al validar la nueva, la profe pasará a «trabajando». Solo salen las que ninguna profe en curso ha hecho.</p>
    </div>
  )
}

function recoveryText({ pendingTeachers, extraTeachers }) {
  if (pendingTeachers === 0) return 'Vuelve al recorrido. Ninguna profe la tiene pendiente: no avisaremos a nadie.'
  const notified = pendingTeachers === 1 ? 'avisamos a 1 profe que la tiene pendiente' : `avisamos a ${pendingTeachers} profes que la tienen pendiente`
  const extra = extraTeachers === 1
    ? ' A 1 le llegará como tarea extra, porque ya pasó de esa fase: no vuelve atrás.'
    : ` A ${extraTeachers} les llegará como tarea extra, porque ya pasaron de esa fase: no vuelven atrás.`
  return `Vuelve al recorrido y ${notified}.${extraTeachers > 0 ? extra : ''} A quien ya trabaja no le cambia nada.`
}

function RecoverPanel({ name, text, loadImpact, recover, onRecovered, onClose }) {
  const impact = useImpact(loadImpact)
  const { problems, isSaving, handleSubmit } = useSubmit(recover, onRecovered)
  return (
    <Panel title={`¿Recuperar «${name}»?`} onClose={onClose} isCentered>
      <form className="config-form" onSubmit={handleSubmit}>
        <p role="status">{impact ? recoveryText(impact) : text}</p>
        <Problems problems={problems} />
        <div className="config-actions">
          <SaveButton isSaving={isSaving} label="Recuperar" />
          <button type="button" className="button button--ghost" onClick={onClose}>Cancelar</button>
        </div>
      </form>
    </Panel>
  )
}

// Folded at the end of its phase, version or task: out of the way, but one click from coming back.
function ArchivedItems({ title, items, detailOf, onRecover }) {
  if (items.length === 0) return null
  return (
    <details className="config-archived">
      <summary className="config-archived__summary">{title} ({items.length})</summary>
      <ul className="config-list">
        {items.map((item) => {
          const name = item.name ?? item.title
          return (
            <li key={item.id} className="config-list__row config-archived__item">
              <span className="config-list__name">
                {name}
                <span className="config-program__summary">
                  {[detailOf?.(item), new Date(item.archivedAt).toLocaleDateString('es-ES', DATE_FORMAT), item.archiveReason]
                    .filter(Boolean).join(' · ')}
                </span>
              </span>
              <button type="button" className="button button--ghost" aria-label={`Recuperar «${name}»`} onClick={() => onRecover(item)}>
                Recuperar
              </button>
            </li>
          )
        })}
      </ul>
    </details>
  )
}

function deletePhaseText(phase) {
  if (phase.tasks.length === 0) return 'La fase está vacía. No se puede deshacer.'
  return `Se elimina con ${pluralize(phase.tasks.length, 'tarea', 'tareas')} y sus materiales. No se puede deshacer.`
}

function deleteTaskText(task) {
  if (task.materials.length === 0) return 'Se quita de este borrador. No se puede deshacer.'
  return `Se elimina con ${pluralize(task.materials.length, 'material', 'materiales')}. No se puede deshacer.`
}

function DeletePanel({ name, text, remove, onDeleted, onClose }) {
  const { problems, isSaving, handleSubmit } = useSubmit(remove, onDeleted)
  return (
    <Panel title={`¿Eliminar «${name}»?`} onClose={onClose} isCentered>
      <form className="config-form" onSubmit={handleSubmit}>
        <p>{text}</p>
        <Problems problems={problems} />
        <div className="config-actions">
          <SaveButton isSaving={isSaving} label="Eliminar" />
          <button type="button" className="button button--ghost" onClick={onClose}>Cancelar</button>
        </div>
      </form>
    </Panel>
  )
}

// Teachers in progress keep their journey: the count says how many, so retiring does not look like cutting them off.
function RetirePanel({ version, onSaved, onClose }) {
  const [teacherCount, setTeacherCount] = useState(null)
  const { problems, isSaving, handleSubmit } = useSubmit(() => retireProgram(version.programId), onSaved)

  useEffect(() => {
    // Only informative: without the number the text still holds.
    countAudience({ scope: 'program', programId: version.programId })
      .then((audience) => setTeacherCount(audience.teacherCount))
      .catch(() => setTeacherCount(null))
  }, [])

  return (
    <Panel title={`¿Retirar ${programLabel(version)}?`} onClose={onClose} isCentered>
      <form className="config-form" onSubmit={handleSubmit}>
        <p>Úsalo cuando ya no ofrezcas este programa: no se podrá copiar ni publicar. {inProgressText(teacherCount)}</p>
        <p className="config-hint">Puedes reactivarlo cuando quieras.</p>
        <Problems problems={problems} />
        <div className="config-actions">
          <SaveButton isSaving={isSaving} label="Retirar" />
          <button type="button" className="button button--ghost" onClick={onClose}>Cancelar</button>
        </div>
      </form>
    </Panel>
  )
}

function inProgressText(teacherCount) {
  if (teacherCount === null) return 'Las profes en curso siguen hasta terminar.'
  if (teacherCount === 0) return 'Ahora no tiene profes en curso.'
  return teacherCount === 1 ? 'La profe en curso sigue hasta terminar.' : `Las ${teacherCount} profes en curso siguen hasta terminar.`
}

function ReactivatePanel({ version, onSaved, onClose }) {
  const { problems, isSaving, handleSubmit } = useSubmit(() => reactivateProgram(version.programId), onSaved)
  return (
    <Panel title={`¿Reactivar ${programLabel(version)}?`} onClose={onClose} isCentered>
      <form className="config-form" onSubmit={handleSubmit}>
        <p>Vuelves a ofrecer este programa: se podrá copiar y publicar otra vez.</p>
        <Problems problems={problems} />
        <div className="config-actions">
          <SaveButton isSaving={isSaving} label="Reactivar" />
          <button type="button" className="button button--ghost" onClick={onClose}>Cancelar</button>
        </div>
      </form>
    </Panel>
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

// A published version keeps its structure: those changes go into a new draft, copied from it or empty (ADR-010).
function NewVersionBox({ version, onOpenVersion }) {
  const [problems, setProblems] = useState([])
  const draft = version.versions.find((candidate) => candidate.status === 'borrador')

  async function openNewDraft(createDraft) {
    try {
      const created = await createDraft()
      onOpenVersion(created.id)
    } catch (error) {
      setProblems(problemsOf(error))
    }
  }

  return (
    <div className="card config-new-version">
      <p>
        Aquí puedes corregir textos, añadir materiales, cambiar qué tareas valida el equipo y archivar lo que ya no haga falta: afecta también a las profes que ya siguen esta versión.
        Para añadir u ordenar fases y tareas, crea una versión nueva, que empieza como copia de esta: la siguen las profes que empiecen después de publicarla.
      </p>
      {draft && (
        <button type="button" className="button button--ghost" onClick={() => onOpenVersion(draft.id)}>
          Seguir con la versión {draft.number} en borrador
        </button>
      )}
      {!draft && version.isProgramActive && (
        <div className="config-actions">
          <button type="button" className="button" onClick={() => openNewDraft(() => copyVersion(version.id))}>
            Crear versión nueva
          </button>
          <button type="button" className="button button--ghost" onClick={() => openNewDraft(() => createEmptyVersion(version.programId))}>
            Empezar con una versión vacía
          </button>
        </div>
      )}
      {!version.isProgramActive && <p className="config-hint">{RETIRED_HINT}</p>}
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

function PhaseCard({ phase, position, isLast, isDraft, onAddTask, onOpenTask, onEdit, onDelete, onArchive, onRecoverTask, onMove, onMoveTask }) {
  const tasks = sortByOrder(phase.tasks).filter(isLive)
  return (
    <section className="card config-phase" aria-labelledby={`phase-${phase.id}`}>
      <div className="config-phase__head">
        <h2 id={`phase-${phase.id}`} className="config-phase__title">
          <span className="config-phase__number" aria-hidden="true">{position}</span>
          {phase.name}
        </h2>
        <div className="config-row-actions">
          {isDraft && <MoveButtons name={phase.name} isFirst={position === 1} isLast={isLast} onMove={onMove} />}
          <IconButton icon="✎" label={`Editar «${phase.name}»`} onClick={onEdit} />
          {isDraft
            ? <DeleteButton name={phase.name} onClick={onDelete} />
            : <ArchiveButton name={phase.name} onClick={onArchive} />}
        </div>
      </div>
      {tasks.length === 0 ? (
        <p className="config-problem"><span aria-hidden="true">⚠</span> Esta fase no tiene tareas. Añade al menos una antes de publicar.</p>
      ) : (
        <ul className="config-tasks">
          {tasks.map((task, index) => (
            <li key={task.id} className="config-task-row">
              <TaskButton task={task} onOpen={() => onOpenTask(task)} />
              {isDraft && (
                <div className="config-row-actions">
                  <MoveButtons
                    name={task.name} isFirst={index === 0} isLast={index === tasks.length - 1}
                    onMove={(offset) => onMoveTask(task, offset)}
                  />
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      {isDraft && (
        <button type="button" className="button button--ghost config-add" onClick={onAddTask}>+ Añadir tarea</button>
      )}
      <ArchivedItems title="Tareas archivadas" items={sortByOrder(phase.tasks).filter(isArchived)} onRecover={onRecoverTask} />
    </section>
  )
}

function DeleteButton({ name, onClick }) {
  return (
    <button type="button" className="button button--ghost" aria-label={`Eliminar «${name}»`} onClick={onClick}>Eliminar</button>
  )
}

function ArchiveButton({ name, onClick }) {
  return (
    <button type="button" className="button button--ghost" aria-label={`Archivar «${name}»`} onClick={onClick}>Archivar</button>
  )
}

function TaskButton({ task, onOpen }) {
  const materialCount = task.materials.filter(isLive).length
  return (
    <button type="button" className="config-task" onClick={onOpen}>
      <span className="config-task__name">
        {task.isFinal && <span aria-hidden="true">🏁 </span>}
        {task.name}
      </span>
      <span className="config-task__meta">
        {task.isNew && <span className="tag config-new">✨ Nueva</span>}
        {task.isFinal && <span className="tag config-final">Final del recorrido</span>}
        {!task.isMandatory && <span className="tag">Opcional</span>}
        {task.requiresValidation && !task.isFinal && <span className="tag">La valida el equipo</span>}
        {materialCount > 0 && <span className="tag">{pluralize(materialCount, 'material', 'materiales')}</span>}
      </span>
    </button>
  )
}

function PublishCard({ version, onPublished }) {
  const [isConfirming, setIsConfirming] = useState(false)
  const [problems, setProblems] = useState([])
  const failingCodes = new Set(version.publishIssues.map((issue) => issue.code))
  const canPublish = failingCodes.size === 0 && version.isProgramActive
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
      {!canPublish && (
        <p className="config-hint">{version.isProgramActive ? 'Completa la lista para poder publicar.' : RETIRED_HINT}</p>
      )}
      {version.isProgramActive && <MobilePublishBar pendingCount={pendingCount} onPublish={() => setIsConfirming(true)} />}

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
          <span aria-hidden="true">⚠</span> {pendingCount === 1 ? 'Falta 1 cosa' : `Faltan ${pendingCount} cosas`} para publicar · <u>Ver</u>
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

function TextAreaField({ id, label, hint, value, onChange, ...textareaProps }) {
  return (
    <div className="field">
      <label htmlFor={id} className="field__label">{label}</label>
      <textarea id={id} className="field__input" rows={2} value={value} onChange={(event) => onChange(event.target.value)} {...textareaProps} />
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

function SaveButton({ isSaving, label, isDisabled = false }) {
  return <button type="submit" className="button" disabled={isSaving || isDisabled}>{isSaving ? 'Guardando…' : label}</button>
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

function CountryEditForm({ country, onSaved }) {
  const [name, setName] = useState(country.name)
  const [isActive, setIsActive] = useState(country.isActive)
  const { problems, isSaving, handleSubmit } = useSubmit(
    () => updateCountry(country.id, { name: name.trim(), isActive }), onSaved,
  )

  return (
    <form className="config-form" onSubmit={handleSubmit}>
      <TextField id="country-name" label="Nombre del país" value={name} onChange={setName} required maxLength={100} />
      <CheckField
        id="country-active" label="Activo" hint="Si lo desactivas, no se pueden crear programas nuevos en este país. Los que ya hay siguen igual."
        checked={isActive} onChange={setIsActive}
      />
      <Problems problems={problems} />
      <SaveButton isSaving={isSaving} label="Guardar cambios" />
    </form>
  )
}

function NameForm({ label, hint, initialName, maxLength, save, onSaved }) {
  const [name, setName] = useState(initialName)
  const { problems, isSaving, handleSubmit } = useSubmit(() => save(name.trim()), onSaved)

  return (
    <form className="config-form" onSubmit={handleSubmit}>
      <TextField id="edit-name" label={label} hint={hint} value={name} onChange={setName} required maxLength={maxLength} />
      <Problems problems={problems} />
      <SaveButton isSaving={isSaving} label="Guardar cambios" />
    </form>
  )
}

// What a new program can start from: versions in use, with something in them, of programs still offered.
function copyOptions(programs) {
  return programs.filter((program) => program.isActive).flatMap((program) => program.versions
    .filter((version) => version.status !== 'reemplazada' && version.phaseCount > 0)
    .map((version) => ({
      id: version.id,
      label: `${program.countryName} · ${program.name} · v${version.number}${version.status === 'borrador' ? ' (en borrador)' : ''}`,
    })))
}

function ProgramForm({ country, programs, onSaved }) {
  const [name, setName] = useState('')
  const [copyFromVersionId, setCopyFromVersionId] = useState('')
  const options = copyOptions(programs)
  const source = options.find((option) => option.id === Number(copyFromVersionId))
  const { problems, isSaving, handleSubmit } = useSubmit(
    () => createProgram({ countryId: country.id, name: name.trim(), copyFromVersionId: source?.id ?? null }),
    (program) => onSaved(program.draftVersionId, source?.label),
  )

  return (
    <form className="config-form" onSubmit={handleSubmit}>
      <TextField id="program-name" label="Nombre del programa" value={name} onChange={setName} required maxLength={100} placeholder="Ej.: Primaria" />
      <div className="field">
        <label htmlFor="program-source" className="field__label">Punto de partida</label>
        <select id="program-source" className="field__input" value={copyFromVersionId} onChange={(event) => setCopyFromVersionId(event.target.value)}>
          <option value="">Empezar desde cero</option>
          <optgroup label="Copiar de otro programa">
            {options.map((option) => <option key={option.id} value={option.id}>{option.label}</option>)}
          </optgroup>
        </select>
        <p className="config-hint">Si copias, trae sus fases, tareas y materiales. Puedes cambiarlos sin tocar el original.</p>
      </div>
      <p className="config-hint">Se crea en borrador: ninguna profe lo verá hasta que lo publiques.</p>
      <Problems problems={problems} />
      <SaveButton isSaving={isSaving} label="Crear programa" />
    </form>
  )
}

const EMPTY_EXTRA_TASK = { name: '', description: '', requiresValidation: false, message: '' }

// The select holds one value per audience: "all", "country-1" or "program-2".
function toAudience(value) {
  const [scope, id] = value.split('-')
  if (scope === 'country') return { scope, countryId: Number(id) }
  if (scope === 'program') return { scope, programId: Number(id) }
  return { scope }
}

function SendTaskForm({ countries, programs, onSent }) {
  const [audienceValue, setAudienceValue] = useState('')
  const [teacherCount, setTeacherCount] = useState(null)
  const [countProblems, setCountProblems] = useState([])
  const [task, setTask] = useState(EMPTY_EXTRA_TASK)
  const { problems, isSaving, handleSubmit } = useSubmit(send, onSent)

  async function send() {
    const name = task.name.trim()
    const result = await sendExtraTask({
      name, description: task.description.trim() || null, requiresValidation: task.requiresValidation,
      message: task.message.trim(), audience: toAudience(audienceValue),
    })
    return `«${name}»: enviada a ${pluralize(result.teacherCount, 'profe', 'profes')}${audienceSuffix(audienceValue, countries, programs)}.`
  }

  useEffect(() => {
    setTeacherCount(null)
    setCountProblems([])
    if (!audienceValue) return undefined
    // A slow count of the previous choice must not replace the current one.
    let isCurrent = true
    countAudience(toAudience(audienceValue))
      .then((audience) => { if (isCurrent) setTeacherCount(audience.teacherCount) })
      .catch((error) => { if (isCurrent) setCountProblems(problemsOf(error)) })
    return () => { isCurrent = false }
  }, [audienceValue])

  function update(field, value) {
    setTask((current) => ({ ...current, [field]: value }))
  }

  return (
    <form className="config-form" onSubmit={handleSubmit}>
      <p className="config-hint">Una tarea extra para algo puntual. Cada profe la recibe en su fase actual, con un aviso, sin que cambie su avance.</p>
      <div className="field">
        <label htmlFor="audience" className="field__label">¿A quién?</label>
        <select id="audience" className="field__input" value={audienceValue} required onChange={(event) => setAudienceValue(event.target.value)}>
          <option value="">Elige a qué profes</option>
          <option value="all">Todas las profes en curso</option>
          <optgroup label="Un país">
            {countries.map((country) => <option key={country.id} value={`country-${country.id}`}>{country.name}</option>)}
          </optgroup>
          <optgroup label="Un programa">
            {programs.map((program) => (
              <option key={program.id} value={`program-${program.id}`}>{program.countryName} · {program.name}</option>
            ))}
          </optgroup>
        </select>
        {teacherCount !== null && <p role="status"><strong>{audienceText(teacherCount)}</strong></p>}
      </div>
      <TextField id="extra-name" label="Nombre de la tarea" value={task.name} onChange={(value) => update('name', value)} required maxLength={150} placeholder="Ej.: Pedir el certificado nuevo" />
      <TextAreaField id="extra-description" label="Descripción (opcional)" value={task.description} onChange={(value) => update('description', value)} />
      <CheckField id="extra-validation" label="La valida el equipo" hint="La profe la marca como hecha y el equipo confirma que está bien." checked={task.requiresValidation} onChange={(value) => update('requiresValidation', value)} />
      <TextAreaField
        id="extra-message" label="Mensaje para la profe" hint="Lo lee en su aviso: cuéntale por qué se la pides."
        value={task.message} onChange={(value) => update('message', value)} required maxLength={500}
        placeholder="Ej.: Irlanda pide un certificado nuevo desde enero"
      />
      <Problems problems={[...countProblems, ...problems]} />
      <SaveButton isSaving={isSaving} isDisabled={!teacherCount} label={teacherCount ? `Enviar a ${pluralize(teacherCount, 'profe', 'profes')}` : 'Enviar tarea'} />
    </form>
  )
}

function audienceSuffix(audienceValue, countries, programs) {
  const { countryId, programId } = toAudience(audienceValue)
  const country = countries.find((candidate) => candidate.id === countryId)
  if (country) return ` de ${country.name}`
  const program = programs.find((candidate) => candidate.id === programId)
  return program ? ` de ${program.countryName} · ${program.name}` : ' en curso'
}

function audienceText(teacherCount) {
  if (teacherCount === 0) return 'Ahora no hay profes en curso ahí.'
  return `Se añadirá a ${pluralize(teacherCount, 'profe', 'profes')}.`
}

function UndoSendForm({ send, onUndone, onClose }) {
  const [reason, setReason] = useState('')
  const { problems, isSaving, handleSubmit } = useSubmit(() => undoExtraTaskSend(send.id, reason.trim()), onUndone)
  return (
    <form className="config-form" onSubmit={handleSubmit}>
      <p>{ARCHIVE_TEXT}</p>
      <TextAreaField
        id="undo-reason" label="Motivo" hint="Lo leen las profes en su aviso." value={reason} onChange={setReason}
        required maxLength={500} placeholder="Ej.: Al final no hace falta"
      />
      <Problems problems={problems} />
      <div className="config-actions">
        <SaveButton isSaving={isSaving} isDisabled={reason.trim() === ''} label="Deshacer envío" />
        <button type="button" className="button button--ghost" onClick={onClose}>Cancelar</button>
      </div>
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

const EMPTY_TASK = {
  name: '', description: '', isMilestone: false, isMandatory: true, requiresValidation: false, isFinal: false,
}

function toTaskFields({ name, description, isMilestone, isMandatory, requiresValidation, isFinal }) {
  return { name, description: description ?? '', isMilestone, isMandatory, requiresValidation, isFinal }
}

// Adds a task to `phase`, or edits `task`. In a published version only its texts change.
function TaskForm({ phase, task: savedTask, isStructureLocked = false, onSaved }) {
  const [task, setTask] = useState(savedTask ? toTaskFields(savedTask) : EMPTY_TASK)
  const { problems, isSaving, handleSubmit } = useSubmit(save, onSaved)
  const autoHint = 'Se marca sola en la tarea final del recorrido.'

  function save() {
    const fields = { ...task, name: task.name.trim(), description: task.description.trim() || null }
    if (savedTask) return updateTask(savedTask.id, fields)
    return addTask(phase.id, { ...fields, order: nextOrder(phase.tasks) })
  }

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
      {isStructureLocked && <p className="config-hint">{LIVE_TEXT_HINT} Lo que tiene candado no se puede cambiar en una versión publicada: para eso, crea una versión nueva.</p>}
      <CheckField id="task-mandatory" label="Obligatoria" hint="Si no lo es, no cuenta como retraso cuando la profe no la hace." checked={task.isMandatory} isLocked={isStructureLocked} onChange={(value) => update('isMandatory', value)} />
      <CheckField id="task-milestone" label="Hito" hint={task.isFinal ? autoHint : 'Un paso clave del proceso: sirve para medir cuánto dura cada parte.'} checked={task.isMilestone} isLocked={isStructureLocked || task.isFinal} onChange={(value) => update('isMilestone', value)} />
      <CheckField id="task-validation" label="La valida el equipo" hint={task.isFinal ? autoHint : 'La profe la marca como hecha y el equipo confirma que está bien.'} checked={task.requiresValidation} isLocked={task.isFinal} onChange={(value) => update('requiresValidation', value)} />
      {isStructureLocked && task.requiresValidation !== savedTask.requiresValidation && (
        <ValidationChange taskId={savedTask.id} requiresValidation={task.requiresValidation} />
      )}
      <div className="config-final-box">
        <CheckField id="task-final" label="Tarea final del recorrido" hint="La última del proceso: confirma que la profe ha empezado a trabajar. Solo puede haber una." checked={task.isFinal} isLocked={isStructureLocked} onChange={updateIsFinal} />
      </div>
      <Problems problems={problems} />
      <SaveButton isSaving={isSaving} label={savedTask ? 'Guardar cambios' : 'Añadir tarea'} />
    </form>
  )
}

// In a published version, what the new value does to the teachers who had already done the task.
function ValidationChange({ taskId, requiresValidation }) {
  const count = useImpact(() => getTaskImpact(taskId))?.completedTeachers
  return <p className="config-notice" role="status">{validationChangeText(requiresValidation, count)}</p>
}

function validationChangeText(requiresValidation, count) {
  if (requiresValidation) {
    if (count === undefined) return 'Las profes que ya la marcaron como hecha pasarán a la cola de validación, sin perder avance.'
    if (count === 0) return 'Ninguna profe en curso la tiene hecha sin validar: la cola de validación no cambia ahora.'
    return count === 1
      ? '1 profe ya la marcó como hecha: pasará a la cola de validación, sin perder avance.'
      : `${count} profes ya la marcaron como hecha: pasarán a la cola de validación, sin perder avance.`
  }
  if (count === undefined) return 'Las que esperan validación salen de la cola y cuentan como hechas.'
  if (count === 0) return 'Ninguna profe está esperando esta validación: la cola no cambia.'
  return count === 1
    ? '1 profe espera esta validación: sale de la cola y su tarea cuenta como hecha.'
    : `${count} profes esperan esta validación: salen de la cola y su tarea cuenta como hecha.`
}

function TaskDetail({
  task, isDraft, onMaterialAdded, onEdit, onDelete, onArchive,
  onEditMaterial, onDeleteMaterial, onArchiveMaterial, onRecoverMaterial,
}) {
  const materials = task.materials.filter(isLive)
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
      <div className="config-actions">
        <button type="button" className="button button--ghost" onClick={onEdit}>Editar tarea</button>
        {isDraft
          ? <button type="button" className="button button--ghost" onClick={onDelete}>Eliminar tarea</button>
          : <button type="button" className="button button--ghost" onClick={onArchive}>Archivar tarea</button>}
      </div>
      <h3 className="eyebrow">Materiales</h3>
      {materials.length === 0 ? (
        <p className="empty">Esta tarea no tiene materiales.</p>
      ) : (
        <ul className="config-list">
          {materials.map((material) => (
            <li key={material.id} className="config-list__row">
              <a href={material.url} target="_blank" rel="noreferrer">{material.title}</a>
              <span className="tag">{MATERIAL_TYPES.find((type) => type.value === material.type)?.label}</span>
              <div className="config-row-actions">
                <IconButton icon="✎" label={`Editar «${material.title}»`} onClick={() => onEditMaterial(material)} />
                {isDraft
                  ? <DeleteButton name={material.title} onClick={() => onDeleteMaterial(material)} />
                  : <ArchiveButton name={material.title} onClick={() => onArchiveMaterial(material)} />}
              </div>
            </li>
          ))}
        </ul>
      )}
      <ArchivedItems title="Materiales archivados" items={task.materials.filter(isArchived)} onRecover={onRecoverMaterial} />
      <MaterialForm
        taskId={task.id} onSaved={onMaterialAdded}
        hint={isDraft ? undefined : 'Avisamos a las profes que aún no han hecho esta tarea.'}
      />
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

const EMPTY_MATERIAL = { title: '', type: 'video', url: '' }

// Adds a material to the task `taskId`, or edits `material`.
function MaterialForm({ taskId, material: savedMaterial, hint, onSaved }) {
  const [material, setMaterial] = useState(savedMaterial ?? EMPTY_MATERIAL)
  const [isTypeChosen, setIsTypeChosen] = useState(Boolean(savedMaterial))
  const { problems, isSaving, handleSubmit } = useSubmit(save, finish)

  function save() {
    const fields = { title: material.title.trim(), type: material.type, url: material.url }
    return savedMaterial ? updateMaterial(savedMaterial.id, fields) : addMaterial(taskId, fields)
  }

  function finish() {
    if (!savedMaterial) {
      setMaterial(EMPTY_MATERIAL)
      setIsTypeChosen(false)
    }
    onSaved()
  }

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
    <form className={savedMaterial ? 'config-form' : 'config-form config-form--nested'} onSubmit={handleSubmit}>
      {!savedMaterial && <h3 className="eyebrow">Añadir material</h3>}
      {hint && <p className="config-hint">{hint}</p>}
      <TextField id="material-title" label="Título" value={material.title} onChange={(value) => update('title', value)} required maxLength={200} placeholder="Ej.: Guía paso a paso" />
      <div className="field">
        <label htmlFor="material-type" className="field__label">Tipo</label>
        <select id="material-type" className="field__input" value={material.type} onChange={(event) => chooseType(event.target.value)}>
          {MATERIAL_TYPES.map((type) => <option key={type.value} value={type.value}>{type.label}</option>)}
        </select>
      </div>
      <TextField id="material-url" label="Enlace" type="url" value={material.url} onChange={updateUrl} required maxLength={500} placeholder="Pega el enlace de Drive o YouTube" />
      <Problems problems={problems} />
      <SaveButton isSaving={isSaving} label={savedMaterial ? 'Guardar cambios' : 'Añadir material'} />
    </form>
  )
}
