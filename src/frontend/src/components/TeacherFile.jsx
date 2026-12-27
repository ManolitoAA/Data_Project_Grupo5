import { useEffect, useRef, useState } from 'react'
import FormDialog from './FormDialog.jsx'
import ProgressBar from './ProgressBar.jsx'
import TeacherHistory from './TeacherHistory.jsx'
import TrafficLight from './TrafficLight.jsx'
import { CAN_ADD_EXTRA_TASKS } from '../api.js'
import { countryName, formatDate, plural } from '../team.js'

function Pace({ teacher }) {
  if (teacher.status === 'trabajando') return <p className="status__pace status__pace--on_track">Ya trabaja en Irlanda. Recorrido completado.</p>
  if (teacher.status === 'pausada') return <p><strong>En pausa</strong> desde el {formatDate(teacher.statusSince)}</p>
  return (
    <p>
      <TrafficLight pace={teacher.pace} />
      {teacher.daysInCurrentPhase !== null && <> · lleva <strong>{plural(teacher.daysInCurrentPhase, 'día', 'días')}</strong> en esta fase</>}
    </p>
  )
}

function PendingTask({ task, isBusy, onValidate, onReject }) {
  return (
    <div className="pending">
      <div>
        <p>Pendiente de validar: <strong>{task.name}</strong></p>
        <p className="hint">La marcó el {formatDate(task.completedAt)}</p>
      </div>
      <div className="actions">
        <button type="button" className="button" disabled={isBusy} onClick={() => onValidate(task)}>Validar</button>
        <button type="button" className="button button--ghost" disabled={isBusy} onClick={() => onReject(task)}>Rechazar</button>
      </div>
    </div>
  )
}

function Facts({ teacher }) {
  const facts = [['Empezó', formatDate(teacher.startedAt)]]
  // Contacts come oldest first; null means the API does not have them yet (#38).
  if (teacher.contacts) {
    const lastContact = teacher.contacts.at(-1)
    facts.unshift(['Último contacto', lastContact ? formatDate(lastContact.date) : 'Sin registrar'])
  }
  return (
    <dl className="facts">
      {facts.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
    </dl>
  )
}

export default function TeacherFile({ teacher, isBusy, hasFocus, onReview, onAddExtraTask, onClose }) {
  const headingRef = useRef(null)
  const [rejectedTask, setRejectedTask] = useState(null)
  const [isAddingTask, setIsAddingTask] = useState(false)
  const pendingTasks = teacher.phases.flatMap((phase) => phase.tasks)
    .filter((task) => task.requiresValidation && !task.isArchived && task.progressStatus === 'completada')

  useEffect(() => {
    if (hasFocus) headingRef.current.focus({ preventScroll: true })
  }, [hasFocus, teacher.teacherCode])

  return (
    <section className="card file" aria-labelledby="file-name">
      <button type="button" className="button button--ghost file__back" onClick={onClose}>← Volver a la lista</button>
      <div>
        <h2 id="file-name" className="file__name" ref={headingRef} tabIndex={-1}>{teacher.teacherCode}</h2>
        <p className="hint">{teacher.program} · {countryName(teacher.country)}</p>
      </div>
      <Pace teacher={teacher} />
      <ProgressBar percent={teacher.progressPercent} />
      {teacher.slowTaskName && <p><span className="tag tag--slow">Tarea lenta: {teacher.slowTaskName}</span></p>}
      {pendingTasks.map((task) => (
        <PendingTask key={task.id} task={task} isBusy={isBusy} onValidate={() => onReview(task, 'validada')} onReject={setRejectedTask} />
      ))}
      <Facts teacher={teacher} />
      <div>
        <h3 className="eyebrow">Recorrido</h3>
        <TeacherHistory key={teacher.teacherCode} teacher={teacher} />
      </div>
      {CAN_ADD_EXTRA_TASKS && teacher.currentPhaseId && (
        <button type="button" className="button button--ghost file__add" disabled={isBusy} onClick={() => setIsAddingTask(true)}>+ Añadir tarea extra</button>
      )}

      {rejectedTask && (
        <FormDialog
          title={`Rechazar «${rejectedTask.name}»`}
          fields={[{ name: 'note', label: 'Motivo (lo verá la profe)', isLong: true }]}
          submitLabel="Rechazar"
          onSubmit={({ note }) => onReview(rejectedTask, 'rechazada', note)}
          onClose={() => setRejectedTask(null)}
        />
      )}
      {isAddingTask && (
        <FormDialog
          title="Tarea extra"
          fields={[{ name: 'name', label: 'Tarea' }, { name: 'message', label: 'Mensaje para la profe', isLong: true }]}
          submitLabel="Añadir"
          onSubmit={onAddExtraTask}
          onClose={() => setIsAddingTask(false)}
        />
      )}
    </section>
  )
}
