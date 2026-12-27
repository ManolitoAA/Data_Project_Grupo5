// Rules of the team view, without React so they can be tested with `npm test`.
export const ALL_PROGRAMS = ''
export const PACES = ['stalled', 'slow', 'on_track']
// `null`: the case is paused or its tasks have too little history to compare (ADR-012).
const URGENCY = [...PACES, null]

export function plural(count, one, many) {
  return `${count} ${count === 1 ? one : many}`
}

export function formatDate(isoDate) {
  const date = new Date(isoDate)
  const isThisYear = date.getFullYear() === new Date().getFullYear()
  return date.toLocaleDateString('es-ES', { day: 'numeric', month: 'short', ...(!isThisYear && { year: 'numeric' }) })
}

const DAY_MS = 24 * 60 * 60 * 1000

export function describeWait(isoDate, now = new Date()) {
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())
  const days = Math.round((today - Date.parse(isoDate)) / DAY_MS)
  return days <= 0 ? 'enviada hoy' : `en espera ${plural(days, 'día', 'días')}`
}

export function inProgram(items, program) {
  return program === ALL_PROGRAMS ? items : items.filter((item) => item.program === program)
}

// Phases are matched by position: a teacher on an older version of the program has other phase ids (ADR-010).
export function findTeachers(teachers, { pace, phase, search = '' }) {
  const text = search.trim().toLowerCase()
  return teachers
    .filter((teacher) => (!pace || teacher.pace === pace)
      && (!phase || (teacher.program === phase.program && teacher.phaseOrder === phase.order))
      && teacher.teacherCode.toLowerCase().includes(text))
    .sort((a, b) => URGENCY.indexOf(a.pace) - URGENCY.indexOf(b.pace) || b.daysInPhase - a.daysInPhase)
}

export function summarize(distribution) {
  return [...new Set(distribution.map((phase) => phase.program))].map((name) => {
    const phases = inProgram(distribution, name).map((phase) => {
      const withPace = PACES.map((pace) => ({ pace, count: phase.counts[pace] }))
      const unknown = phase.teachers - withPace.reduce((sum, { count }) => sum + count, 0)
      return { ...phase, paces: [...withPace, { pace: null, count: unknown }].filter(({ count }) => count > 0) }
    })
    return { name, phases, total: phases.reduce((sum, phase) => sum + phase.teachers, 0) }
  })
}

export function findWorstPhase(distribution) {
  const [worst] = [...distribution].sort((a, b) => b.counts.stalled - a.counts.stalled)
  return worst?.counts.stalled ? worst : null
}

// Tasks already done and contacts, by date; whatever is still to do goes last.
export function phaseHistory(phase, contacts) {
  const done = phase.tasks.filter((task) => task.completedAt && task.progressStatus !== 'rechazada')
  const entries = [
    ...done.map((task) => ({ key: `task-${task.id}`, date: task.completedAt, task })),
    ...contacts.map((contact) => ({ key: `contact-${contact.id}`, date: contact.date, contact })),
  ].sort((a, b) => a.date.localeCompare(b.date))
  const open = phase.tasks.filter((task) => !done.includes(task)).map((task) => ({ key: `task-${task.id}`, task }))
  return [...entries, ...open]
}

// A contact belongs to the phase the teacher was in that day; one from before she started, to the first phase.
export function contactsInPhase(contacts, phase, isFirstPhase) {
  return contacts.filter(({ date }) => (isFirstPhase || (phase.startedAt && date > phase.startedAt))
    && (!phase.completedAt || date <= phase.completedAt))
}
