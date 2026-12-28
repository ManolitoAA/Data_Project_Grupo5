// Rules of the team view, without React so they can be tested with `npm test`.
export const ALL = ''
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

// Programs are matched by id: the same name ("Primaria") can exist in several countries.
export function inScope(items, { country = ALL, programId = ALL }) {
  return items.filter((item) => (country === ALL || item.country === country) && (programId === ALL || item.programId === programId))
}

export function listPrograms(distribution) {
  const programs = distribution.map(({ programId, program, country }) => [programId, { id: programId, name: program, country }])
  return [...new Map(programs).values()]
}

const countryNames = new Intl.DisplayNames('es', { type: 'region' })

export function countryName(code) {
  return countryNames.of(code)
}

// A flag emoji is the two letters of the code as "regional indicators". Chrome on Windows shows the letters instead.
export function countryFlag(code) {
  return String.fromCodePoint(...[...code].map((letter) => letter.codePointAt(0) - 'A'.codePointAt(0) + 0x1f1e6))
}

// Phases are matched by position: a teacher on an older version of the program has other phase ids (ADR-010).
export function findTeachers(teachers, { pace, phase, search = '' }) {
  const text = search.trim().toLowerCase()
  return teachers
    .filter((teacher) => (!pace || teacher.pace === pace)
      && (!phase || (teacher.programId === phase.programId && teacher.phaseOrder === phase.order))
      && teacher.teacherCode.toLowerCase().includes(text))
    .sort((a, b) => URGENCY.indexOf(a.pace) - URGENCY.indexOf(b.pace) || b.daysInPhase - a.daysInPhase)
}

export function summarize(distribution) {
  return listPrograms(distribution).map((program) => {
    const phases = inScope(distribution, { programId: program.id }).map((phase) => {
      const withPace = PACES.map((pace) => ({ pace, count: phase.counts[pace] }))
      const unknown = phase.teachers - withPace.reduce((sum, { count }) => sum + count, 0)
      return { ...phase, paces: [...withPace, { pace: null, count: unknown }].filter(({ count }) => count > 0) }
    })
    return { ...program, phases, total: phases.reduce((sum, phase) => sum + phase.teachers, 0) }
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
