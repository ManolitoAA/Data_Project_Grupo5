import { useState } from 'react'
import { describeWait } from '../team.js'

// shortcut: the whole queue is loaded at once; paginate it in the API if it grows to hundreds.
const VISIBLE_ITEMS = 4

export default function ValidationQueue({ items, describeProgram, openTeacherCode, onOpen }) {
  const [isShowingAll, setIsShowingAll] = useState(false)
  const visible = isShowingAll ? items : items.slice(0, VISIBLE_ITEMS)
  return (
    <section className="card queue" aria-labelledby="queue-title">
      <div className="card__head">
        <h2 id="queue-title" className="eyebrow">Pendientes de validar</h2>
        {items.length > 0 && <span className="badge">{items.length}</span>}
      </div>
      {items.length === 0
        ? <p className="empty">No hay tareas pendientes. Todo al día.</p>
        : (
          <>
            <p className="hint">Las más antiguas primero.</p>
            <ul className="people">
              {visible.map((item) => (
                <li key={item.progressId}>
                  <button
                    type="button"
                    className="person person--pending"
                    data-teacher={item.teacherCode}
                    aria-pressed={item.teacherCode === openTeacherCode}
                    onClick={() => onOpen(item.teacherCode)}
                  >
                    <span className="person__name">{item.taskName}</span>
                    <span className="person__meta">{item.teacherCode} · {describeProgram(item)} · {describeWait(item.submittedAt)}</span>
                    <span className="person__go" aria-hidden="true">→</span>
                  </button>
                </li>
              ))}
            </ul>
            {items.length > VISIBLE_ITEMS && (
              <button type="button" className="button button--ghost button--wide" onClick={() => setIsShowingAll(!isShowingAll)}>
                {isShowingAll ? 'Ver menos' : `Ver las ${items.length - VISIBLE_ITEMS} restantes`}
              </button>
            )}
          </>
        )}
    </section>
  )
}
