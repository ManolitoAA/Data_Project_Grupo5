// Rules of the team view, without React so they can be tested with `npm test`.
export const ALL_PROGRAMS = ''
export const PACES = ['stalled', 'slow', 'on_track']
// `null`: the phase has too few finished cases to compare.
const URGENCY = [...PACES, null]

export function plural(count, one, many) {
  return `${count} ${count === 1 ? one : many}`
}

export function formatDate(isoDate) {
  const date = new Date(isoDate)
  const isThisYear = date.getFullYear() === new Date().getFullYear()
  return date.toLocaleDateString('es-ES', { day: 'numeric', month: 'short', ...(!isThisYear && { year: 'numeric' }) })
}

export function inProgram(items, program) {
  return program === ALL_PROGRAMS ? items : items.filter((item) => item.program === program)
}

export function countByPace(teachers) {
  return URGENCY.map((pace) => ({ pace, count: teachers.filter((teacher) => teacher.pace === pace).length }))
}

export function findTeachers(teachers, { pace, phaseId, search = '' }) {
  const text = search.trim().toLowerCase()
  return teachers
    .filter((teacher) => (!pace || teacher.pace === pace)
      && (!phaseId || teacher.phaseId === phaseId)
      && `${teacher.name} ${teacher.teacherCode}`.toLowerCase().includes(text))
    .sort((a, b) => URGENCY.indexOf(a.pace) - URGENCY.indexOf(b.pace) || b.daysInPhase - a.daysInPhase)
}

export function oldestFirst(pendingValidations) {
  return [...pendingValidations].sort((a, b) => a.submittedAt.localeCompare(b.submittedAt))
}

export function summarize(programs, teachers) {
  return programs.map((program) => {
    const phases = program.phases.map((phase) => {
      const here = teachers.filter((teacher) => teacher.phaseId === phase.id)
      const paces = countByPace(here).filter(({ count }) => count > 0)
      return { ...phase, program: program.name, total: here.length, paces, stalled: here.filter((teacher) => teacher.pace === 'stalled').length }
    })
    return { name: program.name, phases, total: phases.reduce((sum, phase) => sum + phase.total, 0) }
  })
}

export function findWorstPhase(summary) {
  const [worst] = summary.flatMap((program) => program.phases).sort((a, b) => b.stalled - a.stalled)
  return worst?.stalled ? worst : null
}

// Tasks already done and contacts, by date; whatever is still to do goes last.
export function phaseHistory(phase, contacts) {
  const done = phase.tasks.filter((task) => task.date && task.status !== 'rechazada')
  const entries = [
    ...done.map((task) => ({ key: `task-${task.id}`, date: task.date, task })),
    ...contacts.map((contact, index) => ({ key: `contact-${contact.date}-${index}`, date: contact.date, contact })),
  ].sort((a, b) => a.date.localeCompare(b.date))
  const open = phase.tasks.filter((task) => !done.includes(task)).map((task) => ({ key: `task-${task.id}`, task }))
  return [...entries, ...open]
}

// A contact belongs to the phase the teacher was in that day.
export function contactsInPhase(contacts, phase, isFirstPhase) {
  return contacts.filter(({ date }) => (isFirstPhase || date > phase.startedAt) && (!phase.completedAt || date <= phase.completedAt))
}
