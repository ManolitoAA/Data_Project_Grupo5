import { useEffect, useRef, useState } from 'react'
import FormDialog from './FormDialog.jsx'
import TeacherHistory from './TeacherHistory.jsx'
import TrafficLight from './TrafficLight.jsx'
import { formatDate, plural } from '../team.js'

function PhaseSteps({ phases }) {
  return (
    <ol className="steps" aria-label="Fases">
      {phases.map((phase, index) => (
        <li key={phase.id} className={`steps__item steps__item--${phase.state}`} aria-current={phase.state === 'current' ? 'step' : undefined}>
          <span className="steps__marker">{phase.state === 'done' ? '✓' : index + 1}</span>
          {phase.name}
        </li>
      ))}
    </ol>
  )
}

function Pace({ teacher, currentPhase }) {
  if (!currentPhase) return <p className="status__pace status__pace--on_track">Ya trabaja en Irlanda. Recorrido completado.</p>
  return (
    <div>
      <p><TrafficLight pace={teacher.pace} /> · lleva <strong>{plural(teacher.daysInPhase, 'día', 'días')}</strong> en esta fase</p>
      <p className="hint">
        {currentPhase.normalDays === null
          ? 'Aún no hay histórico suficiente para comparar.'
          : `Lo normal es acabarla en ${currentPhase.normalDays} días.`}
      </p>
    </div>
  )
}

function PendingTask({ task, isBusy, onValidate, onReject }) {
  return (
    <div className="pending">
      <div>
        <p>Por validar: <strong>{task.name}</strong></p>
        <p className="hint">La marcó el {formatDate(task.date)}</p>
      </div>
      <div className="actions">
        <button type="button" className="button" disabled={isBusy} onClick={() => onValidate(task)}>Validar</button>
        <button type="button" className="button button--ghost" disabled={isBusy} onClick={() => onReject(task)}>Rechazar</button>
      </div>
    </div>
  )
}

function Facts({ teacher }) {
  const lastContact = teacher.contacts.at(-1)
  const facts = [
    ['Último contacto', lastContact ? `${lastContact.channel}, ${formatDate(lastContact.date)}` : 'Sin registrar'],
    ['Empezó', formatDate(teacher.startedAt)],
    ['Email', teacher.email],
    ['Ciudad', teacher.city || 'Sin indicar'],
  ]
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
  const currentPhase = teacher.phases.find((phase) => phase.state === 'current')
  const pendingTasks = teacher.phases.flatMap((phase) => phase.tasks)
    .filter((task) => task.requiresValidation && task.status === 'completada')

  useEffect(() => {
    if (hasFocus) headingRef.current.focus({ preventScroll: true })
  }, [hasFocus, teacher.teacherCode])

  return (
    <section className="card file" aria-labelledby="file-name">
      <button type="button" className="button button--ghost file__back" onClick={onClose}>← Volver a la lista</button>
      <div>
        <h2 id="file-name" className="file__name" ref={headingRef} tabIndex={-1}>{teacher.name}</h2>
        <p className="hint">{teacher.program} · {teacher.teacherCode}</p>
      </div>
      <PhaseSteps phases={teacher.phases} />
      <Pace teacher={teacher} currentPhase={currentPhase} />
      {teacher.slowTaskName && <p><span className="tag tag--slow">Tarea lenta: {teacher.slowTaskName}</span></p>}
      {pendingTasks.map((task) => (
        <PendingTask key={task.id} task={task} isBusy={isBusy} onValidate={() => onReview(task, 'validada')} onReject={setRejectedTask} />
      ))}
      <Facts teacher={teacher} />
      <div>
        <h3 className="eyebrow">Historial</h3>
        <TeacherHistory teacher={teacher} />
      </div>
      {currentPhase && (
        <button type="button" className="link-button" disabled={isBusy} onClick={() => setIsAddingTask(true)}>Añadir tarea extra para esta profe</button>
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
