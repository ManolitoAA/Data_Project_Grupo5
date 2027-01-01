import assert from 'node:assert/strict'
import { test } from 'node:test'
import { findTasksToCorrect, getHandedInDate, isPhaseAwaitingConfirmation } from './journey.js'

const task = (fields) => ({
  isRequired: true, isExtra: false, isArchived: false, requiresValidation: true, progressStatus: 'validada', completedAt: '2026-12-01', ...fields,
})
const handedIn = task({ progressStatus: 'completada', completedAt: '2026-12-26' })
const phase = (tasks, state = 'done') => ({ name: 'Papeles', state, tasks })

test('a finished phase waits for confirmation until the team validates its tasks', () => {
  assert.equal(isPhaseAwaitingConfirmation(phase([task(), handedIn])), true)
  assert.equal(isPhaseAwaitingConfirmation(phase([task(), task()])), false)
  assert.equal(isPhaseAwaitingConfirmation(phase([task({ requiresValidation: false, progressStatus: 'completada' })])), false)
})

test('optional, extra and archived tasks do not leave a phase waiting for confirmation', () => {
  for (const fields of [{ isRequired: false }, { isExtra: true }, { isArchived: true }]) {
    assert.equal(isPhaseAwaitingConfirmation(phase([task(), { ...handedIn, ...fields }])), false)
  }
})

test('the current phase only waits for confirmation with everything handed in, and a future one never', () => {
  assert.equal(isPhaseAwaitingConfirmation(phase([task(), handedIn], 'current')), true)
  assert.equal(isPhaseAwaitingConfirmation(phase([task({ progressStatus: null }), handedIn], 'current')), false)
  assert.equal(isPhaseAwaitingConfirmation(phase([handedIn], 'next')), false)
})

test('a phase was handed in the day its last required task was done', () => {
  assert.equal(getHandedInDate(phase([handedIn, task(), task({ isExtra: true, completedAt: '2026-12-28' })])), '2026-12-26')
  assert.equal(getHandedInDate(phase([task(), task({ completedAt: null })])), null)
})

test('rejected tasks of any phase are to be corrected, only while the case is active', () => {
  const rejected = task({ name: 'C1 oficial', progressStatus: 'rechazada', note: 'Falta una página' })
  const journey = { status: 'activa', phases: [phase([rejected, handedIn]), phase([task({ progressStatus: 'rechazada', isArchived: true })])] }
  assert.deepEqual(findTasksToCorrect(journey).map(({ name, note, phaseName }) => [name, note, phaseName]), [['C1 oficial', 'Falta una página', 'Papeles']])
  assert.deepEqual(findTasksToCorrect({ ...journey, status: 'pausada' }), [])
})
