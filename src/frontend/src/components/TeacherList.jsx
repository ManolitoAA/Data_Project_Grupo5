import { useState } from 'react'
import TrafficLight from './TrafficLight.jsx'
import { findTeachers, plural } from '../team.js'

const PAGE_SIZE = 10

export default function TeacherList({ teachers, describeProgram, filter, filterLabel, openTeacherCode, onOpen, onClearFilter }) {
  const [search, setSearch] = useState('')
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE)
  const found = findTeachers(teachers, { ...filter, search })
  const hiddenCount = found.length - visibleCount
  return (
    <section className="card" aria-labelledby="teachers-title">
      <div className="card__head">
        <h2 id="teachers-title" className="eyebrow">Profes</h2>
        <div className="search">
          <input
            type="search"
            className="field__input search__input"
            placeholder="Buscar código…"
            aria-label="Buscar profe por código"
            value={search}
            onChange={(event) => { setSearch(event.target.value); setVisibleCount(PAGE_SIZE) }}
          />
        </div>
      </div>
      {filterLabel && (
        <div className="focus-bar">
          <p className="focus-bar__text" role="status">Mostrando <strong>{filterLabel}</strong> ({found.length})</p>
          <button type="button" className="focus-bar__clear" onClick={onClearFilter} aria-label="Quitar filtro">✕</button>
        </div>
      )}
      {found.length === 0 && <p className="empty">No hay profes aquí ahora mismo.</p>}
      <ul className="people">
        {found.slice(0, visibleCount).map((teacher) => (
          <li key={teacher.teacherCode}>
            <button
              type="button"
              className="person"
              data-teacher={teacher.teacherCode}
              aria-pressed={teacher.teacherCode === openTeacherCode}
              onClick={() => onOpen(teacher.teacherCode)}
            >
              <span className="person__name">{teacher.teacherCode}</span>
              <span className="person__days">{teacher.daysInPhase !== null && plural(teacher.daysInPhase, 'día', 'días')}</span>
              <span className="person__meta">{[describeProgram(teacher), teacher.phaseName].filter(Boolean).join(' · ')}</span>
              {teacher.status === 'pausada' ? <span className="traffic traffic--unknown">En pausa</span> : <TrafficLight pace={teacher.pace} />}
              {teacher.slowTaskName && <span className="person__tag"><span className="tag tag--slow">Tarea lenta: {teacher.slowTaskName}</span></span>}
            </button>
          </li>
        ))}
      </ul>
      {hiddenCount > 0 && (
        <button type="button" className="button button--ghost button--wide" onClick={() => setVisibleCount(visibleCount + PAGE_SIZE)}>
          Ver más (quedan {hiddenCount})
        </button>
      )}
    </section>
  )
}
