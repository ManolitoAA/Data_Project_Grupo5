// Comprueba las evidencias de prueba de una PR (ver CONTRIBUTING.md, §Evidencias de prueba).
// `evaluate` es una función pura: recibe los datos de la PR y devuelve lo que falta.
// El workflow .github/workflows/evidencias.yml la llama con los datos de la API de GitHub.

const REQUIRED_REVIEWS = { develop: 1, main: 2 };
const REVIEW_HEADING = /^##\s*Evidencias de revisi[oó]n\s*$/im;
const MIN_EVIDENCE_CHARS = 20;

function stripComments(text) {
  return (text ?? '').replace(/<!--[\s\S]*?-->/g, '');
}

// Devuelve el texto de un apartado `## Título` de la descripción, sin comentarios.
function section(body, title) {
  const lines = stripComments(body).split(/\r?\n/);
  const start = lines.findIndex((l) => new RegExp(`^##\\s*${title}\\s*$`, 'i').test(l.trim()));
  if (start === -1) return null;
  const rest = lines.slice(start + 1);
  const end = rest.findIndex((l) => /^##\s/.test(l));
  return (end === -1 ? rest : rest.slice(0, end)).join('\n').trim();
}

function hasContent(text) {
  return (text ?? '').replace(/\s+/g, ' ').trim().length >= MIN_EVIDENCE_CHARS;
}

// Último estado de aprobación de cada revisor (los COMMENTED no cambian la aprobación).
function latestApprovalStates(reviews) {
  const states = new Map();
  const sorted = [...reviews].sort((a, b) => new Date(a.submitted_at) - new Date(b.submitted_at));
  for (const r of sorted) {
    if (['APPROVED', 'CHANGES_REQUESTED', 'DISMISSED'].includes(r.state)) {
      states.set(r.user, r);
    }
  }
  return states;
}

function reviewerHasEvidence(reviews, user, headSha) {
  return reviews.some((r) => {
    if (r.user !== user || r.commit_id !== headSha) return false;
    const body = stripComments(r.body);
    const match = body.match(REVIEW_HEADING);
    return match !== null && hasContent(body.slice(match.index + match[0].length));
  });
}

function evaluate({ body, baseRef, author, headSha, reviews }) {
  const required = REQUIRED_REVIEWS[baseRef];
  if (required === undefined) {
    return { applies: false, missing: [], validReviewers: [], required: 0 };
  }

  const missing = [];

  const criteria = section(body, 'Criterios de aceptaci[oó]n');
  if (criteria === null) {
    missing.push('Falta el apartado `## Criterios de aceptación` en la descripción de la PR.');
  } else {
    const boxes = criteria.match(/^\s*[-*]\s+\[[ xX]\]/gm) ?? [];
    const unchecked = criteria.match(/^\s*[-*]\s+\[ \]/gm) ?? [];
    if (boxes.length === 0) {
      missing.push('`## Criterios de aceptación` no tiene ninguna casilla (`- [x] ...`).');
    } else if (unchecked.length > 0) {
      missing.push(`Hay ${unchecked.length} criterio(s) de aceptación sin marcar.`);
    }
  }

  const authorEvidence = section(body, 'Evidencias del autor');
  if (authorEvidence === null) {
    missing.push('Falta el apartado `## Evidencias del autor` en la descripción de la PR.');
  } else if (!hasContent(authorEvidence)) {
    missing.push('`## Evidencias del autor` está vacío: indica qué ejecutaste y qué resultado obtuviste.');
  }

  const others = reviews.filter((r) => r.user !== author);
  const validReviewers = [...latestApprovalStates(others).values()]
    .filter((r) => r.state === 'APPROVED' && r.commit_id === headSha)
    .map((r) => r.user)
    .filter((user) => reviewerHasEvidence(others, user, headSha));

  if (validReviewers.length < required) {
    missing.push(
      `Hacen falta ${required} aprobación(es) con \`## Evidencias de revisión\` sobre el último commit ` +
        `(${headSha.slice(0, 7)}); hay ${validReviewers.length}.`
    );
  }

  return { applies: true, missing, validReviewers, required };
}

module.exports = { evaluate };
