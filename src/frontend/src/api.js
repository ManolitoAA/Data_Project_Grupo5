// Single data-access module: the only file that knows URLs.
// Empty VITE_API_URL -> in-memory mocks; any value -> real API with fetch.
import teachersMock from './mocks/teachers.json'
import configMock from './mocks/config.json'
import * as teamMock from './mocks/team.js'

const API_URL = import.meta.env.VITE_API_URL
const MOCK_DELAY_MS = 150
const DONE_STATUSES = ['completada', 'validada']

const mockTeachers = structuredClone(teachersMock)
const mockConfig = structuredClone(configMock)
const mockNews = {
  'PN-6LJFWD': [
    {
      id: 1,
      type: 'extraordinaria',
      message: 'El Teaching Council ha pedido un certificado médico adicional para continuar el trámite.',
      phaseName: 'Papeles',
      taskName: 'Certificado médico',
      createdAt: '2026-12-20T10:30:00Z',
      readAt: null,
    },
    {
      id: 2,
      type: 'archivo',
      message: 'Ya no hace falta rellenar el formulario antiguo de registro.',
      phaseName: 'Papeles',
      taskName: 'Formulario antiguo de registro',
      createdAt: '2026-12-18T09:00:00Z',
      readAt: null,
    },
  ],
}


async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options.headers },
  }).catch((cause) => {
    // The browser's own message is in English, and the configuration screen shows it as is.
    throw new Error('No hemos podido conectar con el servidor. Inténtalo de nuevo en un momento.', { cause })
  })
  // Reading something that does not exist is an empty result; saving on it is an error.
  if (response.status === 404 && !options.method) return null
  if (!response.ok) throw await toApiError(response, path)
  if (response.status === 204) return null
  return response.json()
}

// Business-rule errors carry one { code, message } per problem (docs/api/contrato-admin.md).
export class ApiError extends Error {
  constructor(status, problems) {
    super(problems.map((problem) => problem.message).join(' '))
    this.status = status
    this.problems = problems
  }
}

async function toApiError(response, path) {
  const body = await response.json().catch(() => null)
  const detail = body?.detail
  if (Array.isArray(detail) && detail.every((problem) => problem.message)) return new ApiError(response.status, detail)
  return new ApiError(response.status, [{ code: 'unexpected', message: `API ${response.status} en ${path}` }])
}

function mockResponse(value) {
  return new Promise((resolve) => setTimeout(() => resolve(structuredClone(value)), MOCK_DELAY_MS))
}

export async function getTeacherJourney(teacherCode) {
  if (API_URL) return request(`/teachers/${encodeURIComponent(teacherCode)}/journey`)
  return mockResponse(mockTeachers[teacherCode] ?? null)
}

export async function setTaskCompleted(teacherCode, taskId, isCompleted) {
  if (API_URL) {
    return request(`/teachers/${encodeURIComponent(teacherCode)}/tasks/${taskId}`, {
      method: 'PUT',
      body: JSON.stringify({ isCompleted }),
    })
  }
  const journey = mockTeachers[teacherCode]
  const tasks = journey.phases.flatMap((phase) => phase.tasks)
  const task = tasks.find((candidate) => candidate.id === taskId)
  task.progressStatus = isCompleted ? 'completada' : null
  task.note = null
  // Stands in for the API, which owns the real progress rule.
  const doneCount = tasks.filter((candidate) => DONE_STATUSES.includes(candidate.progressStatus)).length
  journey.progressPercent = Math.round((doneCount / tasks.length) * 100)
  return mockResponse(journey)
}
export async function getTeacherNews(teacherCode) {
  if (API_URL) return request(`/teachers/${encodeURIComponent(teacherCode)}/news`)
  const items = (mockNews[teacherCode] ?? []).filter((item) => !item.readAt)
  return mockResponse(items)
}
export async function markNewsAsRead(teacherCode, newsId) {
  if (API_URL) {
    return request(`/teachers/${encodeURIComponent(teacherCode)}/news/${newsId}/read`, {
      method: 'POST',
    })
  }
  const items = mockNews[teacherCode] ?? []
  const target = items.find((item) => item.id === newsId)
  if (target) target.readAt = new Date().toISOString()
  return mockResponse(null)
}

export async function getAdminOverview() {
  if (API_URL) return request('/admin/overview')
  return mockResponse(teamMock.getOverview())
}

export async function getAdminTeacher(teacherCode) {
  if (API_URL) return request(`/admin/teachers/${encodeURIComponent(teacherCode)}`)
  return mockResponse(teamMock.getTeacher(teacherCode))
}

// null when there is no such teacher.
export async function getTeacherContacts(teacherCode) {
  if (API_URL) return (await request(`/admin/teachers/${encodeURIComponent(teacherCode)}/contacts`))?.contacts ?? null
  return mockResponse(teamMock.getContacts(teacherCode))
}

// decision: 'validada', 'rechazada' (needs a note) or 'completada' (undoes a validation).
export async function reviewTask(progressId, decision, note) {
  if (API_URL) {
    return post(`/admin/validations/${progressId}`, { decision, note })
  }
  teamMock.review(progressId, decision, note)
  return mockResponse(null)
}

export async function addExtraTask(teacherCode, extraTask) {
  if (API_URL) return post(`/admin/teachers/${encodeURIComponent(teacherCode)}/extra-tasks`, extraTask)
  teamMock.addExtraTask(teacherCode, extraTask)
  return mockResponse(null)
}

// ---------- Journey configuration (/admin, issue #42) ----------

function post(path, body) {
  return request(path, { method: 'POST', body: JSON.stringify(body) })
}

function patch(path, changes) {
  return request(path, { method: 'PATCH', body: JSON.stringify(changes) })
}

function put(path, body) {
  return request(path, { method: 'PUT', body: JSON.stringify(body) })
}

function remove(path) {
  return request(path, { method: 'DELETE' })
}

function mockConflict(code, message) {
  return Promise.reject(new ApiError(409, [{ code, message }]))
}

let mockNextId = 100000
function nextMockId() {
  mockNextId += 1
  return mockNextId
}

function findMockVersion(versionId) {
  return mockConfig.versions.find((version) => version.id === versionId)
}

function findMockPhase(phaseId) {
  for (const version of mockConfig.versions) {
    const phase = version.phases.find((candidate) => candidate.id === phaseId)
    if (phase) return { version, phase }
  }
  return null
}

function findMockTask(taskId) {
  for (const version of mockConfig.versions) {
    for (const phase of version.phases) {
      const task = phase.tasks.find((candidate) => candidate.id === taskId)
      if (task) return { version, phase, task }
    }
  }
  return null
}

function findMockMaterial(materialId) {
  for (const task of mockConfig.versions.flatMap((version) => version.phases).flatMap((phase) => phase.tasks)) {
    const material = task.materials.find((candidate) => candidate.id === materialId)
    if (material) return { ...findMockTask(task.id), material }
  }
  return null
}

function mockVersionsOf(programId) {
  return mockConfig.versions
    .filter((version) => version.programId === programId)
    .sort((a, b) => a.number - b.number)
    .map(({ id, number, status, publishedAt, phases }) => {
      const livePhases = phases.filter((phase) => !phase.archivedAt)
      const taskCount = livePhases.flatMap((phase) => phase.tasks).filter((task) => !task.archivedAt).length
      return { id, number, status, publishedAt, phaseCount: livePhases.length, taskCount }
    })
}

function toMockProgram(program) {
  const versions = mockVersionsOf(program.id)
  const country = mockConfig.countries.find((candidate) => candidate.id === program.countryId)
  return {
    ...program,
    countryName: country.name,
    versions,
    draftVersionId: versions.find((version) => version.status === 'borrador')?.id ?? null,
    publishedVersionId: versions.find((version) => version.status === 'publicada')?.id ?? null,
  }
}

// Stands in for the API, which owns the real publish rule (docs/api/contrato-admin.md).
function mockPublishIssues(version) {
  const phases = version.phases.filter((phase) => !phase.archivedAt)
  const issues = phases.length === 0 ? [{ code: 'no_phases', message: 'El programa necesita al menos una fase.' }] : []
  phases
    .filter((phase) => phase.tasks.filter((task) => !task.archivedAt).length === 0)
    .forEach((phase) => issues.push({
      code: 'empty_phase',
      message: `La fase "${phase.name}" no tiene tareas. Añade al menos una antes de publicar.`,
    }))
  const finalTasks = phases.flatMap((phase) => phase.tasks).filter((task) => task.isFinal && !task.archivedAt)
  if (finalTasks.length === 0) {
    issues.push({
      code: 'missing_final_task',
      message: 'Falta la tarea final del recorrido: es la última del proceso y confirma que la profe ha empezado a trabajar (por ejemplo, "Empieza a trabajar"). Márcala antes de publicar.',
    })
  }
  if (finalTasks.length > 1) {
    const names = finalTasks.map((task) => `"${task.name}"`).join(', ')
    issues.push({
      code: 'multiple_final_tasks',
      message: `El recorrido solo puede tener una tarea final y hay ${finalTasks.length} (${names}). Deja marcada solo la que cierra el proceso.`,
    })
  }
  return issues
}

function toMockVersionTree(version) {
  const program = toMockProgram(mockConfig.programs.find((candidate) => candidate.id === version.programId))
  const publishIssues = version.status === 'borrador' ? mockPublishIssues(version) : []
  // A task is new when it was not copied from the previous version (no originId, like tarea.origen_id).
  const phases = version.phases.map((phase) => ({
    ...phase,
    tasks: phase.tasks.map((task) => ({ ...task, isNew: version.number > 1 && !task.originId })),
  }))
  return {
    ...version, phases, programName: program.name, countryName: program.countryName, isProgramActive: program.isActive, publishIssues,
    versions: program.versions,
  }
}

function rejectIfNotDraft(version) {
  if (version.status === 'borrador') return null
  return mockConflict(
    'version_not_draft',
    'No se puede cambiar una versión publicada: las profes ya la siguen. Crea una versión nueva para hacer cambios.',
  )
}

export async function getCountries() {
  if (API_URL) return request('/admin/countries')
  const countries = [...mockConfig.countries].sort((a, b) => a.name.localeCompare(b.name, 'es'))
  return mockResponse(countries)
}

export async function createCountry({ code, name }) {
  if (API_URL) return post('/admin/countries', { code, name })
  const upperCode = code.toUpperCase()
  const exists = mockConfig.countries.some(
    (country) => country.code === upperCode || country.name.toLowerCase() === name.toLowerCase(),
  )
  if (exists) return mockConflict('country_exists', 'Ya existe un país con ese código o nombre.')
  const country = { id: nextMockId(), code: upperCode, name, isActive: true }
  mockConfig.countries.push(country)
  return mockResponse(country)
}

export async function getPrograms() {
  if (API_URL) return request('/admin/programs')
  return mockResponse(mockConfig.programs.map(toMockProgram))
}

// With copyFromVersionId, version 1 starts as a copy of that version instead of empty.
export async function createProgram({ countryId, name, copyFromVersionId = null }) {
  if (API_URL) return post('/admin/programs', { countryId, name, copyFromVersionId })
  const exists = mockConfig.programs.some(
    (program) => program.countryId === countryId && program.name.toLowerCase() === name.toLowerCase(),
  )
  if (exists) return mockConflict('program_exists', 'Ya existe un programa con ese nombre en este país.')
  const program = { id: nextMockId(), countryId, name, isActive: true }
  mockConfig.programs.push(program)
  const phases = copyFromVersionId ? copyMockPhases(findMockVersion(copyFromVersionId).phases, () => null) : []
  addMockDraft(program.id, phases)
  return mockResponse(toMockProgram(program))
}

export async function getVersion(versionId) {
  if (API_URL) return request(`/admin/versions/${versionId}`)
  const version = findMockVersion(versionId)
  return mockResponse(version ? toMockVersionTree(version) : null)
}

export async function addPhase(versionId, { name, order }) {
  if (API_URL) return post(`/admin/versions/${versionId}/phases`, { name, order })
  const version = findMockVersion(versionId)
  const rejection = rejectIfNotDraft(version)
  if (rejection) return rejection
  const phase = { id: nextMockId(), name, order, archivedAt: null, tasks: [] }
  version.phases.push(phase)
  return mockResponse(phase)
}

export async function addTask(phaseId, task) {
  if (API_URL) return post(`/admin/phases/${phaseId}/tasks`, task)
  const { version, phase } = findMockPhase(phaseId)
  const rejection = rejectIfNotDraft(version)
  if (rejection) return rejection
  const created = { id: nextMockId(), ...task, originId: null, archivedAt: null, materials: [] }
  phase.tasks.push(created)
  return mockResponse(created)
}

export async function addMaterial(taskId, { title, type, url }) {
  if (API_URL) return post(`/admin/tasks/${taskId}/materials`, { title, type, url })
  const { task } = findMockTask(taskId)
  const material = { id: nextMockId(), title, type, url, archivedAt: null }
  task.materials.push(material)
  return mockResponse(material)
}

// ---------- Edit, reorder and delete ----------

function hasSameName(item, name) {
  return item.name.toLowerCase() === name.toLowerCase()
}

export async function updateCountry(countryId, changes) {
  if (API_URL) return patch(`/admin/countries/${countryId}`, changes)
  const country = mockConfig.countries.find((candidate) => candidate.id === countryId)
  const isRepeated = changes.name
    && mockConfig.countries.some((other) => other.id !== countryId && hasSameName(other, changes.name))
  if (isRepeated) return mockConflict('country_exists', 'Ya existe un país con ese código o nombre.')
  return mockResponse(Object.assign(country, changes))
}

export async function updateProgram(programId, changes) {
  if (API_URL) return patch(`/admin/programs/${programId}`, changes)
  const program = mockConfig.programs.find((candidate) => candidate.id === programId)
  const isRepeated = changes.name && mockConfig.programs.some(
    (other) => other.id !== programId && other.countryId === program.countryId && hasSameName(other, changes.name),
  )
  if (isRepeated) return mockConflict('program_exists', 'Ya existe un programa con ese nombre en este país.')
  return mockResponse(toMockProgram(Object.assign(program, changes)))
}

export async function updatePhase(phaseId, changes) {
  if (API_URL) return patch(`/admin/phases/${phaseId}`, changes)
  return mockResponse(Object.assign(findMockPhase(phaseId).phase, changes))
}

const LIVE_TASK_FIELDS = ['name', 'description', 'requiresValidation']

export async function updateTask(taskId, changes) {
  if (API_URL) return patch(`/admin/tasks/${taskId}`, changes)
  const { version, task } = findMockTask(taskId)
  const hasStructuralChange = Object.keys(changes)
    .some((field) => !LIVE_TASK_FIELDS.includes(field) && changes[field] !== task[field])
  if (version.status !== 'borrador' && hasStructuralChange) {
    return mockConflict(
      'structural_change_published',
      'En una versión publicada solo se corrigen textos y materiales, y si la tarea la valida el equipo. Para cambiar lo demás, crea una versión nueva.',
    )
  }
  return mockResponse(Object.assign(task, changes))
}

export async function updateMaterial(materialId, changes) {
  if (API_URL) return patch(`/admin/materials/${materialId}`, changes)
  return mockResponse(Object.assign(findMockMaterial(materialId).material, changes))
}

function removeFromMock(version, items, itemId) {
  if (version.status !== 'borrador') {
    return mockConflict('version_not_draft', 'En una versión publicada no se elimina: archívalo con un motivo.')
  }
  items.splice(items.findIndex((item) => item.id === itemId), 1)
  return mockResponse(null)
}

export async function deletePhase(phaseId) {
  if (API_URL) return remove(`/admin/phases/${phaseId}`)
  const { version } = findMockPhase(phaseId)
  return removeFromMock(version, version.phases, phaseId)
}

export async function deleteTask(taskId) {
  if (API_URL) return remove(`/admin/tasks/${taskId}`)
  const { version, phase } = findMockTask(taskId)
  return removeFromMock(version, phase.tasks, taskId)
}

export async function deleteMaterial(materialId) {
  if (API_URL) return remove(`/admin/materials/${materialId}`)
  const { version, task } = findMockMaterial(materialId)
  return removeFromMock(version, task.materials, materialId)
}

function numberInOrder(items, orderedIds) {
  items.forEach((item) => { item.order = orderedIds.indexOf(item.id) + 1 })
}

// Both return the whole version, already in the new order.
export async function reorderPhases(versionId, phaseIds) {
  if (API_URL) return put(`/admin/versions/${versionId}/phase-order`, { phaseIds })
  const version = findMockVersion(versionId)
  const rejection = rejectIfNotDraft(version)
  if (rejection) return rejection
  numberInOrder(version.phases, phaseIds)
  return mockResponse(toMockVersionTree(version))
}

export async function reorderTasks(phaseId, taskIds) {
  if (API_URL) return put(`/admin/phases/${phaseId}/task-order`, { taskIds })
  const { version, phase } = findMockPhase(phaseId)
  const rejection = rejectIfNotDraft(version)
  if (rejection) return rejection
  numberInOrder(phase.tasks, taskIds)
  return mockResponse(toMockVersionTree(version))
}

// ---------- Archive and recover (published and replaced versions) ----------

const MOCK_NOTIFIED_TEACHERS = 28
const MOCK_COMPLETED_TEACHERS = 6

function isLive(item) {
  return !item.archivedAt
}

function setMockArchived(version, item, reason, notifiedTeachers) {
  item.archivedAt = reason ? new Date().toISOString() : null
  item.archiveReason = reason
  return mockResponse({ version: toMockVersionTree(version), notifiedTeachers })
}

// Stands in for the API, which also leaves out what a teacher in progress has already done.
function mockFinalTaskCandidates(version) {
  return version.phases.filter(isLive).flatMap((phase) => phase.tasks
    .filter((task) => isLive(task) && task.isMilestone && task.requiresValidation && task.isMandatory && !task.isFinal)
    .map((task) => ({ id: task.id, name: task.name, phaseId: phase.id, phaseName: phase.name })))
}

function replaceMockFinalTask(version, newFinalTaskId) {
  if (!newFinalTaskId) return
  version.phases.flatMap((phase) => phase.tasks).forEach((task) => { task.isFinal = task.id === newFinalTaskId })
}

export async function getFinalTaskCandidates(versionId) {
  if (API_URL) return request(`/admin/versions/${versionId}/final-task-candidates`)
  return mockResponse(mockFinalTaskCandidates(findMockVersion(versionId)))
}

// Who a change would affect, to say it before saving.
export async function getPhaseImpact(phaseId) {
  if (API_URL) return request(`/admin/phases/${phaseId}/impact`)
  return mockResponse({ pendingTeachers: MOCK_NOTIFIED_TEACHERS })
}

export async function getTaskImpact(taskId) {
  if (API_URL) return request(`/admin/tasks/${taskId}/impact`)
  return mockResponse({ pendingTeachers: MOCK_NOTIFIED_TEACHERS, completedTeachers: MOCK_COMPLETED_TEACHERS })
}

const MOCK_EXTRA_TEACHERS = 12

export async function getPhaseRecoveryImpact(phaseId) {
  if (API_URL) return request(`/admin/phases/${phaseId}/recovery-impact`)
  return mockResponse({ pendingTeachers: MOCK_NOTIFIED_TEACHERS, extraTeachers: MOCK_EXTRA_TEACHERS })
}

export async function getTaskRecoveryImpact(taskId) {
  if (API_URL) return request(`/admin/tasks/${taskId}/recovery-impact`)
  return mockResponse({ pendingTeachers: MOCK_NOTIFIED_TEACHERS, extraTeachers: MOCK_EXTRA_TEACHERS })
}

// Archiving and recovering return { version, notifiedTeachers }.
export async function archivePhase(phaseId, { reason, newFinalTaskId }) {
  if (API_URL) return post(`/admin/phases/${phaseId}/archive`, { reason, newFinalTaskId })
  const { version, phase } = findMockPhase(phaseId)
  replaceMockFinalTask(version, newFinalTaskId)
  return setMockArchived(version, phase, reason, MOCK_NOTIFIED_TEACHERS)
}

export async function archiveTask(taskId, { reason, newFinalTaskId }) {
  if (API_URL) return post(`/admin/tasks/${taskId}/archive`, { reason, newFinalTaskId })
  const { version, phase, task } = findMockTask(taskId)
  if (phase.tasks.filter(isLive).length === 1) {
    return mockConflict('last_task_in_phase', 'Es la única tarea de la fase: archiva la fase entera.')
  }
  replaceMockFinalTask(version, newFinalTaskId)
  return setMockArchived(version, task, reason, MOCK_NOTIFIED_TEACHERS)
}

export async function archiveMaterial(materialId, { reason }) {
  if (API_URL) return post(`/admin/materials/${materialId}/archive`, { reason })
  const { version, material } = findMockMaterial(materialId)
  return setMockArchived(version, material, reason, 0)
}

export async function unarchivePhase(phaseId) {
  if (API_URL) return post(`/admin/phases/${phaseId}/unarchive`, {})
  const { version, phase } = findMockPhase(phaseId)
  return setMockArchived(version, phase, null, MOCK_NOTIFIED_TEACHERS)
}

export async function unarchiveTask(taskId) {
  if (API_URL) return post(`/admin/tasks/${taskId}/unarchive`, {})
  const { version, task } = findMockTask(taskId)
  return setMockArchived(version, task, null, MOCK_NOTIFIED_TEACHERS)
}

export async function unarchiveMaterial(materialId) {
  if (API_URL) return post(`/admin/materials/${materialId}/unarchive`, {})
  const { version, material } = findMockMaterial(materialId)
  return setMockArchived(version, material, null, 0)
}

export async function publishVersion(versionId) {
  if (API_URL) return post(`/admin/versions/${versionId}/publish`, {})
  const version = findMockVersion(versionId)
  const rejection = rejectIfRetired(version.programId)
  if (rejection) return rejection
  if (version.status !== 'borrador') {
    return mockConflict('version_not_draft', 'Esta versión ya está publicada. Para cambiarla, crea una versión nueva.')
  }
  const issues = mockPublishIssues(version)
  if (issues.length > 0) return Promise.reject(new ApiError(409, issues))
  mockConfig.versions
    .filter((candidate) => candidate.programId === version.programId && candidate.status === 'publicada')
    .forEach((candidate) => { candidate.status = 'reemplazada' })
  version.status = 'publicada'
  version.publishedAt = new Date().toISOString()
  return mockResponse(toMockVersionTree(version))
}

function copyMockPhases(phases, originOf) {
  return phases.filter((phase) => !phase.archivedAt).map((phase) => ({
    ...phase,
    id: nextMockId(),
    tasks: phase.tasks.filter((task) => !task.archivedAt).map((task) => ({
      ...task,
      id: nextMockId(),
      originId: originOf(task),
      materials: task.materials.filter((material) => !material.archivedAt)
        .map((material) => ({ ...material, id: nextMockId() })),
    })),
  }))
}

function addMockDraft(programId, phases) {
  const numbers = mockConfig.versions.filter((version) => version.programId === programId).map((version) => version.number)
  const draft = {
    id: nextMockId(), programId, number: Math.max(0, ...numbers) + 1, status: 'borrador', publishedAt: null, phases,
  }
  mockConfig.versions.push(draft)
  return draft
}

function rejectIfRetired(programId) {
  if (mockConfig.programs.find((program) => program.id === programId).isActive) return null
  return mockConflict('program_retired', 'Este programa está retirado: reactívalo antes de copiarlo o publicarlo.')
}

function rejectIfDraftExists(programId) {
  const hasDraft = mockConfig.versions.some((version) => version.programId === programId && version.status === 'borrador')
  if (!hasDraft) return null
  return mockConflict(
    'draft_exists',
    'Este programa ya tiene una versión en borrador. Termínala y publícala antes de crear otra.',
  )
}

export async function copyVersion(versionId) {
  if (API_URL) return post(`/admin/versions/${versionId}/copy`, {})
  const { programId, phases } = findMockVersion(versionId)
  const rejection = rejectIfRetired(programId) ?? rejectIfDraftExists(programId)
  if (rejection) return rejection
  return mockResponse(toMockVersionTree(addMockDraft(programId, copyMockPhases(phases, (task) => task.originId ?? task.id))))
}

export async function createEmptyVersion(programId) {
  if (API_URL) return post(`/admin/programs/${programId}/versions`, {})
  const rejection = rejectIfRetired(programId) ?? rejectIfDraftExists(programId)
  if (rejection) return rejection
  return mockResponse(toMockVersionTree(addMockDraft(programId, [])))
}

function setMockProgramActive(programId, isActive) {
  const program = mockConfig.programs.find((candidate) => candidate.id === programId)
  program.isActive = isActive
  return mockResponse(toMockProgram(program))
}

export async function retireProgram(programId) {
  if (API_URL) return post(`/admin/programs/${programId}/retire`, {})
  return setMockProgramActive(programId, false)
}

export async function reactivateProgram(programId) {
  if (API_URL) return post(`/admin/programs/${programId}/reactivate`, {})
  return setMockProgramActive(programId, true)
}

// ---------- Extra tasks for many teachers ----------

// Open cases per program in the seed (db/seed.sql).
const MOCK_OPEN_CASES = { 1: 60, 2: 54, 3: 37 }
const mockSends = []

function findMockAudience({ scope, programId, countryId }) {
  return mockConfig.programs
    .filter((program) => scope === 'all' || program.id === programId || program.countryId === countryId)
    .filter((program) => MOCK_OPEN_CASES[program.id])
}

function countMockAudience(audience) {
  return findMockAudience(audience).reduce((total, program) => total + MOCK_OPEN_CASES[program.id], 0)
}

// audience = { scope: 'program' | 'country' | 'all', programId?, countryId? }
export async function countAudience(audience) {
  if (API_URL) return request(`/admin/extra-tasks/audience?${new URLSearchParams(audience)}`)
  return mockResponse({ teacherCount: countMockAudience(audience) })
}

export async function sendExtraTask(task) {
  if (API_URL) return post('/admin/extra-tasks', task)
  const teacherCount = countMockAudience(task.audience)
  if (teacherCount === 0) return mockConflict('no_open_cases', 'No hay profes en curso en ese alcance.')
  mockSends.unshift({
    id: nextMockId(), name: task.name, createdAt: new Date().toISOString(), teacherCount, doneCount: 0, undoneAt: null,
    programs: findMockAudience(task.audience).map(toMockProgram).map((program) => `${program.countryName} · ${program.name}`),
  })
  return mockResponse({ teacherCount })
}

export async function getExtraTaskSends() {
  if (API_URL) return request('/admin/extra-tasks')
  return mockResponse(mockSends)
}

export async function undoExtraTaskSend(sendId, reason) {
  if (API_URL) return post(`/admin/extra-tasks/${sendId}/undo`, { reason })
  const send = mockSends.find((candidate) => candidate.id === sendId)
  if (send.undoneAt) return mockConflict('already_undone', 'Este envío ya se había deshecho.')
  send.undoneAt = new Date().toISOString()
  return mockResponse({ teacherCount: send.teacherCount - send.doneCount })
}
