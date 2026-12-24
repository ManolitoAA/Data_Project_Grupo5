import assert from 'node:assert/strict'
import { test } from 'node:test'
import * as mock from './mocks/team.js'
import { contactsInPhase, findTeachers, findWorstPhase, oldestFirst, phaseHistory, summarize } from './team.js'

const teachers = [
  { teacherCode: 'P-1', name: 'Ana', phaseId: 1, pace: 'on_track', daysInPhase: 5 },
  { teacherCode: 'P-2', name: 'Bea', phaseId: 1, pace: 'stalled', daysInPhase: 40 },
  { teacherCode: 'P-3', name: 'Cris', phaseId: 2, pace: null, daysInPhase: 90 },
  { teacherCode: 'P-4', name: 'Dani', phaseId: 1, pace: 'stalled', daysInPhase: 60 },
]
const codes = (list) => list.map((teacher) => teacher.teacherCode)

test('the list puts stalled teachers first and those without history last', () => {
  assert.deepEqual(codes(findTeachers(teachers, {})), ['P-4', 'P-2', 'P-1', 'P-3'])
})

test('pace, phase and search filters combine', () => {
  assert.deepEqual(codes(findTeachers(teachers, { pace: 'stalled', phaseId: 1, search: ' bea ' })), ['P-2'])
  assert.deepEqual(codes(findTeachers(teachers, { search: 'p-3' })), ['P-3'])
})

test('the summary counts every teacher once and finds the worst phase', () => {
  const summary = summarize([{ name: 'Primaria', phases: [{ id: 1, name: 'Uno' }, { id: 2, name: 'Dos' }] }], teachers)
  assert.equal(summary[0].total, 4)
  assert.deepEqual(summary[0].phases[0].paces, [{ pace: 'stalled', count: 2 }, { pace: 'on_track', count: 1 }])
  assert.equal(findWorstPhase(summary).name, 'Uno')
  assert.equal(findWorstPhase(summarize([], [])), null)
})

test('the history orders tasks and contacts by date and leaves open tasks last', () => {
  const phase = {
    startedAt: '2026-01-01',
    completedAt: null,
    tasks: [{ id: 1, status: 'rechazada', date: '2026-01-02' }, { id: 2, status: 'validada', date: '2026-01-05' }],
  }
  const contacts = contactsInPhase([{ date: '2025-12-30' }, { date: '2026-01-03' }], phase, false)
  assert.deepEqual(phaseHistory(phase, contacts).map((entry) => entry.key), ['contact-2026-01-03-0', 'task-2', 'task-1'])
})

test('mock: validating takes the task out of the queue and undoing brings it back', () => {
  const [oldest] = oldestFirst(mock.getOverview().pendingValidations)
  const isPending = () => mock.getOverview().pendingValidations.some((item) => item.progressId === oldest.progressId)
  mock.review(oldest.progressId, 'validada')
  assert.equal(isPending(), false)
  mock.review(oldest.progressId, 'completada')
  assert.equal(isPending(), true)
})

test('mock: a teacher finishes only when the team validates the final task', () => {
  const { pendingValidations, teachers: active } = mock.getOverview()
  const last = pendingValidations.find(({ teacherCode, taskName }) => mock.getTeacher(teacherCode).phases.at(-1).tasks.at(-1).name === taskName)
  assert.ok(active.some((teacher) => teacher.teacherCode === last.teacherCode))
  mock.review(last.progressId, 'validada')
  assert.equal(mock.getTeacher(last.teacherCode).status, 'trabajando')
})
