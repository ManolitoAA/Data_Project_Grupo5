// Tests de evidencias.js. Ejecutar: node --test .github/scripts/evidencias.test.js
// Usa el runner de tests que trae Node (node:test), sin dependencias.

const test = require('node:test');
const assert = require('node:assert');
const { evaluate } = require('./evidencias.js');

const HEAD = 'abc1234def';
const BODY = [
  '## Issue relacionada',
  'Closes #24',
  '',
  '## Criterios de aceptación',
  '<!-- copia de la issue -->',
  '- [x] El check falla sin evidencias',
  '- [X] Develop pide 1 aprobación',
  '',
  '## Evidencias del autor',
  'Ejecuté node --test .github/scripts/: todos los casos OK, 0 fallos.',
  '',
  '## Checklist',
  '- [ ] casilla sin marcar fuera del apartado de criterios',
].join('\n');

function review(user, overrides = {}) {
  return {
    user,
    state: 'APPROVED',
    commit_id: HEAD,
    submitted_at: '2026-12-20T10:00:00Z',
    body: '## Evidencias de revisión\nProbé en local siguiendo las instrucciones: todo OK.',
    ...overrides,
  };
}

function run(overrides = {}) {
  return evaluate({
    body: BODY,
    baseRef: 'develop',
    author: 'autora',
    headSha: HEAD,
    reviews: [review('revisor')],
    ...overrides,
  });
}

test('PR completa a develop pasa', () => {
  assert.deepStrictEqual(run().missing, []);
});

test('no aplica a ramas destino que no son develop ni main', () => {
  assert.strictEqual(run({ baseRef: 'feature/x' }).applies, false);
});

test('falla sin el apartado de criterios', () => {
  const result = run({ body: BODY.replace('## Criterios de aceptación', '## Otra cosa') });
  assert.match(result.missing.join(), /Criterios de aceptación/);
});

test('falla con un criterio sin marcar', () => {
  const result = run({ body: BODY.replace('- [X] Develop', '- [ ] Develop') });
  assert.match(result.missing.join(), /sin marcar/);
});

test('falla si los criterios no tienen casillas', () => {
  const result = run({ body: BODY.replace(/- \[[xX]\] /g, '* ') });
  assert.match(result.missing.join(), /ninguna casilla/);
});

test('falla si las evidencias del autor solo tienen un comentario', () => {
  const body = BODY.replace(/Ejecuté .*\n/, '<!-- qué ejecutaste -->\n');
  assert.match(run({ body }).missing.join(), /Evidencias del autor/);
});

test('falla sin aprobaciones', () => {
  assert.strictEqual(run({ reviews: [] }).missing.length, 1);
});

test('no cuenta la aprobación del propio autor', () => {
  assert.strictEqual(run({ reviews: [review('autora')] }).validReviewers.length, 0);
});

test('no cuenta una aprobación sin evidencias', () => {
  assert.strictEqual(run({ reviews: [review('revisor', { body: 'LGTM' })] }).validReviewers.length, 0);
});

test('cuenta evidencias en un comentario previo y la aprobación después', () => {
  const reviews = [
    review('revisor', { state: 'COMMENTED' }),
    review('revisor', { body: '', submitted_at: '2026-12-20T11:00:00Z' }),
  ];
  assert.deepStrictEqual(run({ reviews }).missing, []);
});

test('no cuenta una aprobación sobre un commit anterior', () => {
  assert.strictEqual(run({ reviews: [review('revisor', { commit_id: 'old999' })] }).validReviewers.length, 0);
});

test('no cuenta si después de aprobar pidió cambios', () => {
  const reviews = [review('revisor'), review('revisor', { state: 'CHANGES_REQUESTED', submitted_at: '2026-12-20T12:00:00Z' })];
  assert.strictEqual(run({ reviews }).validReviewers.length, 0);
});

test('no cuenta una aprobación anulada', () => {
  const reviews = [review('revisor'), review('revisor', { state: 'DISMISSED', submitted_at: '2026-12-20T12:00:00Z' })];
  assert.strictEqual(run({ reviews }).validReviewers.length, 0);
});

test('main exige 2 aprobaciones con evidencias', () => {
  assert.strictEqual(run({ baseRef: 'main' }).missing.length, 1);
  assert.deepStrictEqual(run({ baseRef: 'main', reviews: [review('revisor'), review('javi')] }).missing, []);
});

test('no cuenta el encabezado de evidencias vacío', () => {
  const reviews = [review('revisor', { body: '## Evidencias de revisión\n' })];
  assert.strictEqual(run({ reviews }).validReviewers.length, 0);
});

test('descripción vacía: faltan criterios, evidencias del autor y revisión', () => {
  assert.strictEqual(run({ body: null, reviews: [] }).missing.length, 3);
});
