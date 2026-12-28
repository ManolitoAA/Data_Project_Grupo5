import assert from 'node:assert/strict'
import { test } from 'node:test'
import * as mock from './mocks/team.js'
import { contactsInPhase, countryFlag, describeWait, findTeachers, findWorstPhase, inScope, listPrograms, phaseHistory, summarize } from './team.js'

const teachers = [
  { teacherCode: 'PN-AAA', programId: 2, program: 'Primaria', country: 'IE', phaseOrder: 1, pace: 'on_track', daysInPhase: 5 },
  { teacherCode: 'PN-BBB', programId: 2, program: 'Primaria', country: 'IE', phaseOrder: 1, pace: 'stalled', daysInPhase: 40 },
  { teacherCode: 'PN-CCC', programId: 2, program: 'Primaria', country: 'IE', phaseOrder: 2, pace: null, daysInPhase: 90 },
  { teacherCode: 'PN-DDD', programId: 1, program: 'Crèche', country: 'IE', phaseOrder: 1, pace: 'stalled', daysInPhase: 60 },
]
const codes = (list) => list.map((teacher) => teacher.teacherCode)

test('the list puts stalled teachers first and those without colour last', () => {
  assert.deepEqual(codes(findTeachers(teachers, {})), ['PN-DDD', 'PN-BBB', 'PN-AAA', 'PN-CCC'])
})

test('the queue says how many days a task has been waiting for the team', () => {
  const now = new Date(2026, 11, 27, 23, 30)
  assert.equal(describeWait('2026-12-27', now), 'enviada hoy')
  assert.equal(describeWait('2026-12-26', now), 'en espera 1 día')
  assert.equal(describeWait('2026-12-21', now), 'en espera 6 días')
})

test('pace, phase and search filters combine', () => {
  const phase = { programId: 2, program: 'Primaria', country: 'IE', order: 1 }
  assert.deepEqual(codes(findTeachers(teachers, { pace: 'stalled', phase })), ['PN-BBB'])
  assert.deepEqual(codes(findTeachers(teachers, { search: ' pn-c ' })), ['PN-CCC'])
})

test('programs with the same name in two countries are never mixed', () => {
  const irish = { programId: 2, program: 'Primaria', country: 'IE', order: 1, phaseOrder: 1, teachers: 3, counts: { on_track: 0, slow: 0, stalled: 0 } }
  const finnish = { ...irish, programId: 27, country: 'FI', teachers: 1 }
  const both = [irish, finnish]
  assert.deepEqual(listPrograms(both).map(({ id }) => id), [2, 27])
  assert.deepEqual(summarize(both).map(({ total }) => total), [3, 1])
  assert.deepEqual(inScope(both, {}), both)
  assert.deepEqual(inScope(both, { country: 'FI' }), [finnish])
  assert.deepEqual(inScope(both, { country: 'IE', programId: 2 }), [irish])
  assert.equal(findTeachers([{ ...irish, teacherCode: 'PN-IE' }, { ...finnish, teacherCode: 'PN-FI' }], { phase: finnish })[0].teacherCode, 'PN-FI')
})

test('the flag comes from the country code', () => {
  assert.equal(countryFlag('IE'), '🇮🇪')
  assert.equal(countryFlag('FI'), '🇫🇮')
})

test('the summary counts teachers without colour and finds the worst phase', () => {
  const distribution = [
    { programId: 2, program: 'Primaria', country: 'IE', order: 1, phaseName: 'Uno', teachers: 5, counts: { on_track: 2, slow: 0, stalled: 1 } },
    { programId: 2, program: 'Primaria', country: 'IE', order: 2, phaseName: 'Dos', teachers: 0, counts: { on_track: 0, slow: 0, stalled: 0 } },
  ]
  const [primaria] = summarize(distribution)
  assert.equal(primaria.total, 5)
  assert.deepEqual(primaria.phases[0].paces, [{ pace: 'stalled', count: 1 }, { pace: 'on_track', count: 2 }, { pace: null, count: 2 }])
  assert.equal(findWorstPhase(distribution).phaseName, 'Uno')
  assert.equal(findWorstPhase([]), null)
})

test('the history orders tasks and contacts by date and leaves open tasks last', () => {
  const phase = {
    startedAt: '2026-01-01',
    completedAt: null,
    tasks: [
      { id: 1, progressStatus: 'rechazada', completedAt: '2026-01-02' },
      { id: 2, progressStatus: 'validada', completedAt: '2026-01-05' },
    ],
  }
  const contacts = contactsInPhase([{ id: 8, date: '2025-12-30' }, { id: 9, date: '2026-01-03' }], phase, false)
  assert.deepEqual(phaseHistory(phase, contacts).map((entry) => entry.key), ['contact-9', 'task-2', 'task-1'])
})

test('a contact shows up in one phase only, never in a future one', () => {
  const contacts = [{ id: 1, date: '2025-12-30' }, { id: 2, date: '2026-02-01' }, { id: 3, date: '2026-02-02' }]
  const phases = [
    { startedAt: '2026-01-01', completedAt: '2026-02-01' },
    { startedAt: '2026-02-01', completedAt: null },
    { startedAt: null, completedAt: null },
  ]
  const ids = phases.map((phase, index) => contactsInPhase(contacts, phase, index === 0).map(({ id }) => id))
  assert.deepEqual(ids, [[1, 2], [3], []])
})

test('mock: validating takes the task out of the queue and undoing brings it back', () => {
  const [oldest] = mock.getOverview().pendingValidations
  const isPending = () => mock.getOverview().pendingValidations.some((item) => item.progressId === oldest.progressId)
  mock.review(oldest.progressId, 'validada')
  assert.equal(isPending(), false)
  mock.review(oldest.progressId, 'completada')
  assert.equal(isPending(), true)
})

test('mock: the distribution counts every teacher once', () => {
  const { teachers: rows, distribution } = mock.getOverview()
  assert.equal(distribution.reduce((sum, phase) => sum + phase.teachers, 0), rows.length)
})
