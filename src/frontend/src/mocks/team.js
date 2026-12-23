// Stands in for the API of the team view (#13): it owns the rules the backend will own.
// The snapshot comes from db/seed.sql; pending, rejected and slow tasks and contacts are made up, the seed has none yet.
import snapshot from './team.json' with { type: 'json' }

const VALIDATOR = 'Staff Demo 1'
const DAY_MS = 24 * 60 * 60 * 1000
const DONE_STATUSES = ['completada', 'validada']

const { programs, teachers, today } = structuredClone(snapshot)

const isDone = (task) => DONE_STATUSES.includes(task.status)
const isPending = (task) => task.requiresValidation && task.status === 'completada'
const daysBetween = (from, to) => Math.max(0, Math.round((new Date(to) - new Date(from)) / DAY_MS))
const findTeacher = (teacherCode) => teachers.find((teacher) => teacher.teacherCode === teacherCode)
const progressIdOf = (teacher, taskId) => `${teacher.teacherCode}:${taskId}`

// ADR-008. A phase with fewer than 20 finished cases has no thresholds, so it has no colour.
function paceOf(phase, days) {
  if (phase.normalDays === null) return null
  if (days > phase.stalledDays) return 'stalled'
  return days > phase.normalDays ? 'slow' : 'on_track'
}

function buildPhases(teacher) {
  let startedAt = teacher.startedAt
  let hasCurrent = false
  const { phases } = programs.find((program) => program.name === teacher.program)
  return phases.map((phase, index) => {
    const tasks = phase.tasks.map((task) => ({
      ...task, status: null, ...teacher.progress[task.id], progressId: progressIdOf(teacher, task.id),
    }))
    if (hasCurrent) return { ...phase, tasks, state: 'next', startedAt: null, completedAt: null }
    // ADR-005: nobody is working in Ireland until the team validates the final task.
    const isWaitingForTheEnd = index === phases.length - 1 && tasks.some(isPending)
    if (!tasks.every(isDone) || isWaitingForTheEnd) {
      hasCurrent = true
      const extraTasks = teacher.extraTasks ?? []
      return { ...phase, tasks: [...tasks, ...extraTasks], state: 'current', startedAt, completedAt: null }
    }
    const completedAt = tasks.map((task) => task.date).sort().at(-1)
    const donePhase = { ...phase, tasks, state: 'done', startedAt, completedAt }
    startedAt = completedAt
    return donePhase
  })
}

function buildTeacher(teacher) {
  const phases = buildPhases(teacher)
  const currentPhase = phases.find((phase) => phase.state === 'current') ?? null
  const daysInPhase = currentPhase && daysBetween(currentPhase.startedAt, today)
  const { teacherCode, name, email, city, program, startedAt, slowTaskName, contacts } = teacher
  return {
    teacherCode, name, email, city, program, startedAt, contacts, phases, daysInPhase,
    status: currentPhase ? 'activa' : 'trabajando',
    slowTaskName: slowTaskName ?? null,
    pace: currentPhase && paceOf(currentPhase, daysInPhase),
  }
}

export function getOverview() {
  const active = teachers.map(buildTeacher).filter((teacher) => teacher.status === 'activa')
  return {
    programs: programs.map(({ name, phases }) => ({
      name, phases: phases.map(({ id, name: phaseName, normalDays }) => ({ id, name: phaseName, normalDays })),
    })),
    teachers: active.map(({ teacherCode, name, program, phases, daysInPhase, pace, slowTaskName }) => {
      const currentPhase = phases.find((phase) => phase.state === 'current')
      return { teacherCode, name, program, phaseId: currentPhase.id, phaseName: currentPhase.name, daysInPhase, pace, slowTaskName }
    }),
    pendingValidations: active.flatMap((teacher) => teacher.phases
      .flatMap((phase) => phase.tasks)
      .filter(isPending)
      .map((task) => ({
        progressId: task.progressId,
        teacherCode: teacher.teacherCode,
        teacherName: teacher.name,
        program: teacher.program,
        taskName: task.name,
        submittedAt: task.date,
      }))),
  }
}

export function getTeacher(teacherCode) {
  const teacher = findTeacher(teacherCode)
  return teacher ? buildTeacher(teacher) : null
}

export function review(progressId, decision, note) {
  const [teacherCode, taskId] = progressId.split(':')
  const { progress } = findTeacher(teacherCode)
  progress[taskId] = {
    status: decision,
    date: progress[taskId].date,
    ...(note && { note }),
    ...(decision === 'validada' && { validatedBy: VALIDATOR }),
  }
}

export function addExtraTask(teacherCode, { name, message }) {
  const teacher = findTeacher(teacherCode)
  teacher.extraTasks ??= []
  const id = `extra-${teacher.extraTasks.length + 1}`
  teacher.extraTasks.push({ id, name, message, isExtra: true, requiresValidation: false, status: null, progressId: progressIdOf(teacher, id) })
}
