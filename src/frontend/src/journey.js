// Rules of the teacher view, without React so they can be tested with `npm test`.
const CHECKED_STATUSES = ['completada', 'validada']

export function isTaskDone(task) {
  return CHECKED_STATUSES.includes(task.progressStatus)
}

// The team's queue leaves archived tasks out, so nobody is going to validate them.
export function isAwaitingValidation(task) {
  return task.progressStatus === 'completada' && Boolean(task.requiresValidation) && !task.isArchived
}

// Same rule as counts_towards_phase in the API: optional, extra and archived tasks never hold a phase back.
function getPhaseTasks(phase) {
  return phase.tasks.filter((task) => task.isRequired && !task.isExtra && !task.isArchived)
}

// The last phase stays "current" until the team validates its final task, even with everything handed in.
export function isPhaseAwaitingConfirmation(phase) {
  if (phase.state !== 'done' && phase.state !== 'current') return false
  const tasks = getPhaseTasks(phase)
  return tasks.every(isTaskDone) && tasks.some(isAwaitingValidation)
}

// The day her last task was done. A task just marked has no date until the API answers: better none than a wrong one.
export function getHandedInDate(phase) {
  const dates = getPhaseTasks(phase).map((task) => task.completedAt)
  return dates.every(Boolean) ? dates.sort().at(-1) : null
}

export function findTasksToCorrect(journey) {
  if (journey.status !== 'activa') return []
  return journey.phases.flatMap((phase) => phase.tasks
    .filter((task) => task.progressStatus === 'rechazada' && !task.isArchived)
    .map((task) => ({ ...task, phaseName: phase.name })))
}

const shortDateFormatter = new Intl.DateTimeFormat('es-ES', { day: 'numeric', month: 'short' })

export function formatShortDate(value) {
  if (!value) return ''
  const date = new Date(`${value}T00:00:00`)
  return Number.isNaN(date.getTime()) ? value : shortDateFormatter.format(date)
}
