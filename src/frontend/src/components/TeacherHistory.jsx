import { useState } from 'react'
import { countDoneTasks, getTaskStatusLabel, isTaskDone } from './TaskChecklist.jsx'
import { contactsInPhase, formatDate, phaseHistory } from '../team.js'

const STATE_LABELS = { done: 'Hecha', current: 'Está aquí', next: 'Más adelante', archived: 'Ya no es necesaria' }
const CHANNEL_LABELS = { llamada: 'Llamada', whatsapp: 'WhatsApp', email: 'Email' }

function phaseDates(phase) {
  if (phase.completedAt) return ` · ${formatDate(phase.completedAt)}`
  return phase.startedAt ? ` · Desde ${formatDate(phase.startedAt)}` : ''
}

function TaskEntry({ task, date, isFuture }) {
  const note = task.isExtra ? task.description : task.progressStatus === 'rechazada' && task.note
  const details = [!isFuture && getTaskStatusLabel(task), date && formatDate(date)].filter(Boolean).join(' · ')
  return (
    <li className={`timeline__subitem ${isTaskDone(task) ? 'timeline__subitem--done' : ''}`}>
      <span className="timeline__dot" aria-hidden="true" />
      <div className="timeline__subtext">
        <p className="timeline__subname">
          {task.name}
          {task.isExtra && <> <span className="tag tag--extra">Pedido adicional</span></>}
          {task.isArchived && <> <span className="tag tag--archived">Ya no es necesaria</span></>}
        </p>
        {details && <p className="timeline__submeta">{details}</p>}
        {note && <p className="timeline__submeta">«{note}»</p>}
      </div>
    </li>
  )
}

function ContactEntry({ contact }) {
  return (
    <li className="timeline__subitem timeline__subitem--contact">
      <span className="timeline__dot" aria-hidden="true" />
      <div className="timeline__subtext">
        <p className="timeline__subname">{CHANNEL_LABELS[contact.channel]} <span className="tag tag--contact">Equipo</span></p>
        <p className="timeline__submeta">{[contact.by, formatDate(contact.date)].filter(Boolean).join(' · ')}</p>
        {contact.note && <p className="timeline__submeta">{contact.note}</p>}
      </div>
    </li>
  )
}

// Same look as the teacher's own timeline (PhaseTimeline), plus what only the team needs: contacts and notes.
export default function TeacherHistory({ teacher }) {
  const [expandedPhaseId, setExpandedPhaseId] = useState(teacher.currentPhaseId)
  const firstPhase = teacher.phases.find((phase) => phase.state !== 'archived')
  return (
    <ol className="timeline">
      {teacher.phases.map((phase) => {
        const isExpanded = phase.id === expandedPhaseId
        return (
          <li key={phase.id} className={`timeline__step timeline__step--${phase.state}`}>
            <button
              type="button"
              className="timeline__button"
              aria-expanded={isExpanded}
              aria-current={phase.state === 'current' ? 'step' : undefined}
              onClick={() => setExpandedPhaseId(isExpanded ? null : phase.id)}
            >
              <span className="timeline__marker" aria-hidden="true">{phase.state === 'done' ? '✓' : phase.order}</span>
              <span className="timeline__text">
                <span className="timeline__name">{phase.name}</span>
                <span className="timeline__state">
                  {STATE_LABELS[phase.state]} · {countDoneTasks(phase.tasks)}/{phase.tasks.length}{phaseDates(phase)}
                </span>
              </span>
              <span className="timeline__chevron" aria-hidden="true">{isExpanded ? '▾' : '▸'}</span>
            </button>
            {isExpanded && (
              <ul className="timeline__sublist">
                {phaseHistory(phase, contactsInPhase(teacher.contacts ?? [], phase, phase === firstPhase)).map(({ key, date, task, contact }) => (
                  contact
                    ? <ContactEntry key={key} contact={contact} />
                    : <TaskEntry key={key} task={task} date={date} isFuture={phase.state === 'next'} />
                ))}
              </ul>
            )}
          </li>
        )
      })}
    </ol>
  )
}
