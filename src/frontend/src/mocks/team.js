// Stands in for the API of the team view (docs/arquitectura/Contrato API.md).
// The snapshot is a sample of real API answers over db/seed.sql; the pending and rejected tasks are made up, the seed has none.
// shortcut: reviewing a task does not move the teacher to another phase or close her case; only the API owns those rules.
import snapshot from './team.json' with { type: 'json' }

const PACES = ['on_track', 'slow', 'stalled']

const { phases: publishedPhases, teachers } = structuredClone(snapshot)

const isPending = (task) => task.requiresValidation && task.progressStatus === 'completada'
const findTeacher = (teacherCode) => teachers.find((teacher) => teacher.teacherCode === teacherCode)
const currentPhaseOf = (teacher) => teacher.phases.find((phase) => phase.id === teacher.currentPhaseId)
const countPaces = (rows) => Object.fromEntries(PACES.map((pace) => [pace, rows.filter((row) => row.pace === pace).length]))

function toRow(teacher) {
  const { teacherCode, programId, program, country, status, daysInCurrentPhase, progressPercent, pace, slowTaskName } = teacher
  const { id, name, order } = currentPhaseOf(teacher)
  return {
    teacherCode, programId, program, country, status, phaseId: id, phaseName: name, phaseOrder: order,
    daysInPhase: daysInCurrentPhase, progressPercent, pace, slowTaskName,
  }
}

function pendingOf(teacher) {
  return teacher.phases.flatMap((phase) => phase.tasks.filter(isPending).map((task) => ({
    progressId: task.progressId,
    teacherCode: teacher.teacherCode,
    programId: teacher.programId,
    program: teacher.program,
    country: teacher.country,
    phaseName: phase.name,
    taskName: task.name,
    submittedAt: task.completedAt,
  })))
}

export function getOverview() {
  const rows = teachers.map(toRow)
  return {
    counts: countPaces(rows),
    teachers: rows,
    distribution: publishedPhases.map((phase) => {
      const here = rows.filter((row) => row.programId === phase.programId && row.phaseOrder === phase.order)
      return { ...phase, teachers: here.length, counts: countPaces(here) }
    }),
    pendingValidations: teachers.flatMap(pendingOf).sort((a, b) => a.submittedAt.localeCompare(b.submittedAt)),
  }
}

export function getTeacher(teacherCode) {
  const teacher = findTeacher(teacherCode)
  if (!teacher) return null
  const { contacts, ...file } = teacher
  return file
}

export function getContacts(teacherCode) {
  return findTeacher(teacherCode)?.contacts ?? null
}

export function review(progressId, decision, note = null) {
  const tasks = teachers.flatMap((teacher) => teacher.phases.flatMap((phase) => phase.tasks))
  Object.assign(tasks.find((task) => task.progressId === progressId), { progressStatus: decision, note })
}

export function addExtraTask(teacherCode, { name, message }) {
  const { tasks } = currentPhaseOf(findTeacher(teacherCode))
  tasks.push({
    id: `extra-${tasks.length}`, name, description: message, order: tasks.length + 1,
    isRequired: false, isMilestone: false, requiresValidation: false, isFinal: false, isExtra: true, isArchived: false,
    progressId: null, progressStatus: null, completedAt: null, note: null, pace: null, materials: [],
  })
}
