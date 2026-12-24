import { contactsInPhase, formatDate, phaseHistory, plural } from '../team.js'

const DAY_MS = 24 * 60 * 60 * 1000
const DONE_LABELS = { completada: 'Hecha', validada: 'Validada' }

function TaskTag({ task }) {
  if (task.isExtra) return <span className="tag tag--extra">Extra</span>
  if (task.status === 'rechazada') return <span className="tag tag--rejected">Rechazada</span>
  if (task.status === 'completada' && task.requiresValidation) return <span className="tag tag--wait">Por validar</span>
  return null
}

function TaskEntry({ task, date }) {
  const note = task.message ?? (task.status === 'rechazada' ? task.note : null)
  return (
    <li className={`history__item ${date ? '' : 'history__item--open'}`}>
      <p className="history__text">{task.name} <TaskTag task={task} /></p>
      {date && <p className="hint">{DONE_LABELS[task.status]}{task.validatedBy && ` por ${task.validatedBy}`} · {formatDate(date)}</p>}
      {note && <p className="history__note">«{note}»</p>}
    </li>
  )
}

function ContactEntry({ contact }) {
  return (
    <li className="history__item history__item--contact">
      <p>{contact.channel}: {contact.note}</p>
      <p className="hint">{contact.by} · {formatDate(contact.date)}</p>
    </li>
  )
}

function PhaseEntries({ phase, contacts }) {
  return (
    <ul className="history__items">
      {phaseHistory(phase, contacts).map(({ key, date, task, contact }) => (
        contact ? <ContactEntry key={key} contact={contact} /> : <TaskEntry key={key} task={task} date={date} />
      ))}
    </ul>
  )
}

export default function TeacherHistory({ teacher }) {
  const reached = teacher.phases.filter((phase) => phase.state !== 'next')
  return (
    <ol className="history">
      {reached.map((phase, index) => {
        const contacts = contactsInPhase(teacher.contacts, phase, index === 0)
        if (phase.state === 'current') {
          return (
            <li key={phase.id} className="history__phase history__phase--current">
              <p className="history__title">{phase.name}</p>
              <p className="hint">Está aquí · {plural(teacher.daysInPhase, 'día', 'días')}</p>
              <PhaseEntries phase={phase} contacts={contacts} />
            </li>
          )
        }
        const duration = Math.round((new Date(phase.completedAt) - new Date(phase.startedAt)) / DAY_MS)
        return (
          <li key={phase.id} className="history__phase">
            <details>
              <summary>
                <span className="history__title">{phase.name}</span>
                <span className="hint">Terminada el {formatDate(phase.completedAt)} · {plural(duration, 'día', 'días')}</span>
              </summary>
              <PhaseEntries phase={phase} contacts={contacts} />
            </details>
          </li>
        )
      })}
    </ol>
  )
}
