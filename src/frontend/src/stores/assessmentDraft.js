const prefix = 'meridian:assessment:draft:'
const key = (userId, examId) => prefix + userId + ':' + examId

// Storage can be disabled even when the sessionStorage property exists.
function clearDraftsMatching(matches) {
  try {
    for (let i = sessionStorage.length - 1; i >= 0; i--) {
      const name = sessionStorage.key(i)
      if (name?.startsWith(prefix) && matches(name)) sessionStorage.removeItem(name)
    }
  } catch { /* Storage is optional. */ }
}

export function clearOtherDrafts(userId) {
  clearDraftsMatching(name => userId == null || !name.startsWith(key(userId, '')))
}

export function clearAccountDrafts(userId) {
  if (userId != null) clearDraftsMatching(name => name.startsWith(key(userId, '')))
}

export function removeDraft(userId, examId) {
  try {
    sessionStorage.removeItem(key(userId, examId))
  } catch { /* Storage is optional. */ }
}

export function writeDraft(userId, examId, attemptId, revision, answers, marked, pending, needsReview) {
  try {
    sessionStorage.setItem(key(userId, examId), JSON.stringify({
      userId, examId, attemptId, revision, answers, marked, savedAt: Date.now(), needsReview,
      pending: pending ? { revision: pending.revision, answers: pending.answers, marked: pending.marked } : null
    }))
    return true
  } catch {
    // A previous snapshot at the same revision could otherwise undo a later edit.
    removeDraft(userId, examId)
    return false
  }
}

export function readDraft(userId, examId, attemptId, questions) {
  const types = new Map(questions.map(q => [String(q.id), q.question_type]))
  const validMarks = ids => Array.isArray(ids) && ids.length <= types.size &&
    ids.every(id => Number.isSafeInteger(id) && types.has(String(id))) && new Set(ids).size === ids.length
  function validAnswers(values) {
    return values && typeof values === 'object' && !Array.isArray(values) &&
      Object.entries(values).every(([id, labels]) =>
        types.has(id) && Array.isArray(labels) &&
        labels.length <= (types.get(id) === 'MCQ' ? 1 : 4) &&
        labels.every(label => ['A', 'B', 'C', 'D'].includes(label)) &&
        new Set(labels).size === labels.length)
  }
  try {
    const draft = JSON.parse(sessionStorage.getItem(key(userId, examId)))
    if (!draft) return null
    draft.marked ??= []
    if (draft.pending) draft.pending.marked ??= []
    if (draft.userId === userId && draft.examId === examId && draft.attemptId === attemptId &&
        Number.isSafeInteger(draft.savedAt) && Number.isSafeInteger(draft.revision) && draft.revision >= 0 &&
        validMarks(draft.marked) && validAnswers(draft.answers) && (draft.pending === null ||
          (draft.pending.revision === draft.revision && validMarks(draft.pending.marked) &&
            validAnswers(draft.pending.answers)))) return draft
  } catch { /* Ignore malformed or inaccessible backups. */ }
  removeDraft(userId, examId)
  return null
}
