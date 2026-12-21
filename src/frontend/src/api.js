// Single data-access module: the only file that knows URLs.
// Empty VITE_API_URL -> in-memory mocks; any value -> real API with fetch.
import teachersMock from './mocks/teachers.json'
import adminMock from './mocks/admin.json'

const API_URL = import.meta.env.VITE_API_URL
const MOCK_DELAY_MS = 150
const DONE_STATUSES = ['completada', 'validada']

const mockTeachers = structuredClone(teachersMock)
const mockAdmin = structuredClone(adminMock)

async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options.headers },
  })
  if (response.status === 404) return null
  if (!response.ok) throw new Error(`API ${response.status} en ${path}`)
  return response.json()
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

function filterOverview(overview, program) {
  if (!program) return overview
  const teachers = overview.teachers.filter((teacher) => teacher.program === program)
  const teacherCodes = new Set(teachers.map((teacher) => teacher.teacherCode))
  const counts = { on_track: 0, slow: 0, stalled: 0 }
  teachers.forEach((teacher) => { counts[teacher.pace] += 1 })
  return {
    counts,
    teachers,
    distribution: overview.distribution.filter((row) => row.program === program),
    pendingValidations: overview.pendingValidations.filter((item) => teacherCodes.has(item.teacherCode)),
  }
}

export async function getAdminOverview(program) {
  if (API_URL) {
    const query = program ? `?program=${encodeURIComponent(program)}` : ''
    return request(`/admin/overview${query}`)
  }
  return mockResponse(filterOverview(mockAdmin, program))
}

export async function reviewTask(progressId, decision, note) {
  if (API_URL) {
    return request(`/admin/validations/${progressId}`, {
      method: 'POST',
      body: JSON.stringify({ decision, note }),
    })
  }
  mockAdmin.pendingValidations = mockAdmin.pendingValidations.filter((item) => item.progressId !== progressId)
  return mockResponse(mockAdmin)
}
