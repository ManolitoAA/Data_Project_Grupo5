// Single data-access module: the only file that knows URLs.
// Empty VITE_API_URL -> in-memory mocks; any value -> real API with fetch.
import teachersMock from './mocks/teachers.json'
import * as teamMock from './mocks/team.js'

const API_URL = import.meta.env.VITE_API_URL
const MOCK_DELAY_MS = 150
const DONE_STATUSES = ['completada', 'validada']

const mockTeachers = structuredClone(teachersMock)

async function request(path, options = {}) {
  const response = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options.headers },
  })
  if (response.status === 404) return null
  if (!response.ok) throw new Error(`API ${response.status} en ${path}`)
  return response.json()
}

// `request` turns a 404 into null, which is right for a read but would hide a change that was not saved.
async function send(path, body) {
  const result = await request(path, { method: 'POST', body: JSON.stringify(body) })
  if (result === null) throw new Error(`API 404 en ${path}`)
  return result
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

export async function getAdminOverview() {
  if (API_URL) return request('/admin/overview')
  return mockResponse(teamMock.getOverview())
}

export async function getAdminTeacher(teacherCode) {
  if (API_URL) return request(`/admin/teachers/${encodeURIComponent(teacherCode)}`)
  return mockResponse(teamMock.getTeacher(teacherCode))
}

// decision: 'validada', 'rechazada' (needs a note) or 'completada' (undoes a validation).
export async function reviewTask(progressId, decision, note) {
  if (API_URL) {
    return send(`/admin/validations/${encodeURIComponent(progressId)}`, { decision, note })
  }
  teamMock.review(progressId, decision, note)
  return mockResponse(null)
}

export async function addExtraTask(teacherCode, extraTask) {
  if (API_URL) return send(`/admin/teachers/${encodeURIComponent(teacherCode)}/extra-tasks`, extraTask)
  teamMock.addExtraTask(teacherCode, extraTask)
  return mockResponse(null)
}
