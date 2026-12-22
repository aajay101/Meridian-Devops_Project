<template>
  <AssessmentResult v-if="showResult" :exam-id="examId" :expired="expired" :confirmed="confirmed" />
  <div v-else>
    <PageHeader :title="exam?.title || 'Assessment'" :subtitle="exam ? exam.company + ' · ' + exam.drive : ''" />
    <SectionCard>
    <template v-if="finished">
      <p role="status">{{ finished }}</p>
      <router-link to="/student/dashboard" class="btn btn-primary">Back to Dashboard</router-link>
    </template>
    <div v-else-if="verifyingExpiry" class="alert alert-info mb-0" role="status">
      {{ expiryNotice }}
      <button v-if="retryExpiry" class="btn btn-sm btn-outline-primary mt-2" @click="confirmExpiry()">
        Retry Examination Status
      </button>
    </div>
    <template v-else-if="question">
      <div v-if="submitting || submissionNotice" class="alert alert-info" role="status">
        <span v-if="submitting || checking" class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>
        {{ submitting ? 'Submitting your answers…' : submissionNotice }}
        <button v-if="uncertain && !checking" class="btn btn-sm btn-outline-primary mt-2" @click="checkSubmission()">
          Retry Submission Status
        </button>
      </div>
      <p v-if="storageWarning" class="alert alert-warning" role="alert">
        Temporary backup is unavailable in this tab. Keep the exam open until your answers are saved.
      </p>
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-2">
        <strong>Question {{ index + 1 }} of {{ questions.length }}</strong>
        <span>{{ answered }} answered · {{ questions.length - answered }} unanswered · {{ marked.length }} marked for review</span>
        <div v-if="!submitting && !uncertain" class="d-flex align-items-center gap-2 small">
          <span role="status" :class="saveStatus === 'Saved' ? 'text-success fw-semibold' : 'text-secondary'">
            <i v-if="saveStatus === 'Saved'" class="bi bi-check-circle-fill" aria-hidden="true"></i>
            {{ saveStatus }}
          </span>
          <button v-if="paused" class="btn btn-sm btn-outline-secondary" @click="retrySave">
            <i class="bi bi-arrow-clockwise"></i> Retry save
          </button>
        </div>
        <strong role="timer" class="fs-5" :class="{ 'text-danger': remaining <= 300 }">
          {{ Math.floor(remaining / 60) }}:{{ String(remaining % 60).padStart(2, '0') }} remaining
        </strong>
      </div>
      <p v-if="error" class="text-danger mt-3" role="alert">{{ error }}</p>
      <div v-if="remaining < 60" class="alert alert-warning mt-3" role="alert">
        <i class="bi bi-exclamation-triangle"></i> Less than a minute remains. Only saved answers will be graded at expiry.
      </div>
      <SectionCard v-if="conflict" title="Answer conflict" class="mt-3">
        <div class="alert alert-warning" role="alert">
          Another tab saved different answers or review flags. Choose which version to keep for each question.
        </div>
        <div class="overflow-auto conflict-list">
          <fieldset v-for="q in differences" :key="q.id" class="mb-3">
            <legend class="fs-6 fw-medium text-break">
              {{ q.number }}. <span class="exam-text">{{ q.question }}</span>
            </legend>
            <div class="row g-2">
              <div v-for="side in ['local', 'saved']" :key="side" class="col-md-6">
                <label class="d-flex gap-2 border rounded p-2 h-100 text-break">
                  <input v-model="choices[q.id]" type="radio" class="form-check-input flex-shrink-0"
                         :name="'choice-' + q.id" :value="side">
                  <span>
                    <strong>{{ side === 'local' ? 'This tab' : 'Latest saved' }}</strong>
                    <span class="d-block exam-text">{{ describe(q, side) }}</span>
                  </span>
                </label>
              </div>
            </div>
          </fieldset>
        </div>
        <button class="btn btn-primary btn-sm mt-2" :disabled="differences.some(q => !choices[q.id])"
                @click="applyChoices">Apply choices and review</button>
      </SectionCard>
      <div v-else-if="needsReview" class="alert alert-info mt-3">
        <label class="d-flex gap-2">
          <input type="checkbox" class="form-check-input" @change="needsReview = false">
          I have reviewed my answers after resolving the conflict.
        </label>
      </div>
      <div ref="navigation" class="d-flex gap-2 flex-wrap mt-3 mb-4 p-1 overflow-auto question-list" role="navigation" aria-label="Question navigation">
        <button v-for="(q, i) in questions" :key="q.id" class="btn btn-sm"
                :class="[marked.includes(q.id) ? 'marked-question' : answers[q.id]?.length ? 'btn-success' : 'btn-outline-secondary',
                         { 'current-question': index === i }]"
                :aria-current="index === i ? 'step' : undefined"
                :aria-label="'Question ' + (i + 1) + (answers[q.id]?.length ? ', answered' : ', unanswered') + (marked.includes(q.id) ? ', marked for review' : '')"
                @click="index = i">
          <i v-if="marked.includes(q.id)" class="bi bi-flag-fill" aria-hidden="true"></i>
          {{ i + 1 }}
          <i v-if="answers[q.id]?.length" class="bi bi-check-lg" aria-hidden="true"></i>
        </button>
      </div>
      <fieldset :key="question.id" :disabled="verifyingExpiry || submitting || uncertain || !!conflict">
        <legend class="fs-5 text-break exam-text">{{ question.question }}</legend>
        <p><strong>{{ question.question_type }} · {{ question.marks }} {{ question.marks === 1 ? 'mark' : 'marks' }}</strong> ·
          {{ question.question_type === 'MCQ' ? 'Select one answer.' : 'Select all correct answers. Partial credit applies only if you select no incorrect options.' }}</p>
        <label v-for="(option, letter) in question.options" :key="letter"
               class="d-flex align-items-start gap-2 border rounded p-3 mb-2 text-break">
          <input class="form-check-input flex-shrink-0" name="answer"
                 :type="question.question_type === 'MCQ' ? 'radio' : 'checkbox'"
                 :checked="answers[question.id]?.includes(letter)"
                 @change="select(letter, $event.target.checked)">
          <strong>{{ letter }}.</strong> <span class="exam-text">{{ option }}</span>
        </label>
        <div class="d-flex flex-wrap gap-3 align-items-center">
          <button class="btn btn-link px-0" @click="update([])">Clear answer</button>
          <button type="button" class="btn btn-sm" :class="isMarked ? 'marked-question' : 'btn-outline-secondary'"
                  :aria-pressed="isMarked" @click="toggleMark">
            <i class="bi" :class="isMarked ? 'bi-flag-fill' : 'bi-flag'" aria-hidden="true"></i>
            {{ isMarked ? 'Marked for review · Unmark' : 'Mark for review' }}
          </button>
        </div>
      </fieldset>
      <div class="d-flex gap-2 flex-wrap justify-content-center align-items-center mt-3">
        <button class="btn btn-outline-secondary" :disabled="!index" @click="index--">Previous</button>
        <button v-if="index < questions.length - 1" class="btn btn-primary" @click="index++">Next</button>
        <button v-else class="btn btn-primary" :disabled="verifyingExpiry || submitting || uncertain || !!conflict || needsReview"
                @click="confirming = true">Submit Test</button>
      </div>
      <ConfirmDialog :show="confirming" title="Submit Test"
                     :message="(questions.length - answered) + ' unanswered. ' + marked.length + ' marked for review. Marked answers are graded normally. Submission is final. Continue?'"
                     confirm-text="Submit Test" :loading="submitting"
                     @cancel="confirming = false" @confirm="submit" />
    </template>
    <div v-else class="table-skeleton">
      <div v-for="n in 4" :key="n" class="skeleton-row"></div>
    </div>
    </SectionCard>
    <ConfirmDialog :show="leaving" title="Leave examination?"
                   message="You have unsaved answers. Leaving this examination may cause your latest changes to be lost."
                   cancel-text="Stay on Exam" confirm-text="Leave Exam" confirm-variant="danger"
                   @cancel="resolveLeave(false)" @confirm="resolveLeave(true)" />
  </div>
</template>

<script setup>
import { computed, inject, watch, onMounted, onUnmounted, ref } from 'vue'
import { onBeforeRouteLeave, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { clearAccountDrafts, readDraft, removeDraft, writeDraft } from '@/stores/assessmentDraft'
import {
  getExamStatus, getResult, localDeadline, remainingSeconds, recordEvent, saveAnswers, startAttempt, submitAnswers
} from '@/api/assessments'
import AssessmentResult from './AssessmentResult.vue'
import PageHeader from '@/components/common/PageHeader.vue'
import SectionCard from '@/components/common/SectionCard.vue'
import ConfirmDialog from '@/components/common/ConfirmDialog.vue'

const route = useRoute()
const examId = route.params.id
const showResult = ref(route.query.result === '1')
const expired = ref(false)
const verifyingExpiry = ref(false)
const expiryNotice = ref('')
const retryExpiry = ref(false)
let expiryTimer
let expiryRequest = false
const confirmed = ref(null)
const navigation = ref(null)
const conflict = ref(null)
const choices = ref({})
const needsReview = ref(false)
const paused = ref(false)
const exam = ref(null)
const questions = ref([])
const answers = ref({})
const marked = ref([])
const current = computed(() => ({ answers: answers.value, marked: marked.value }))
const index = ref(0)
const question = computed(() => questions.value[index.value])
const isMarked = computed(() => marked.value.includes(question.value?.id))
const answered = computed(() => questions.value.filter(q => answers.value[q.id]?.length).length)
const remaining = ref(0)
const saveStatus = ref('Saved')
const error = ref('')
const finished = ref('')
const submitting = ref(false)
const confirming = ref(false)
let deadline
let clock
let saveTimer
let revision = 0
let acknowledged = { answers: {}, marked: [] }
let pending = null
let saveController
const activityQueue = []
const activityController = new AbortController()
let sending = false
let eventTimer

const auth = useAuthStore()
const toast = inject('toast')
const userId = auth.user?.user_id
const uncertain = ref(false)
const checking = ref(false)
const leaving = ref(false)
const storageWarning = ref(false)
const submissionNotice = ref('')
const requests = new AbortController()
let attemptId
let leaveDecision
let checkTimer
let syncTimer
let syncing = false
let latestTime = -Infinity
let lastSync = 0
let protectedChanges = false

function warnBeforeUnload(event) {
  event.preventDefault()
  event.returnValue = ''
}

function resolveLeave(allow) {
  leaving.value = false
  leaveDecision?.(allow)
  leaveDecision = null
}

function confirmLeave() {
  if (!protectedChanges) return true
  if (leaveDecision) return false
  confirming.value = false
  leaving.value = true
  return new Promise(resolve => { leaveDecision = resolve })
}

onBeforeRouteLeave(confirmLeave)

function protect(enabled) {
  if (enabled === protectedChanges) return
  protectedChanges = enabled
  if (enabled) window.addEventListener('beforeunload', warnBeforeUnload)
  else {
    window.removeEventListener('beforeunload', warnBeforeUnload)
    resolveLeave(true)
  }
}

function backup() {
  if (!attemptId || requests.signal.aborted || showResult.value || finished.value) return
  const dirty = !!pending || !!conflict.value || !sameSnapshot(current.value, acknowledged)
  protect(dirty)
  if (!dirty) {
    removeDraft(userId, examId)
    storageWarning.value = false
    return
  }
  storageWarning.value = !writeDraft(userId, examId, attemptId, revision, answers.value, marked.value, pending, needsReview.value)
}

function recover(data) {
  const draft = readDraft(userId, examId, attemptId, questions.value)
  if (!draft || sameSnapshot(draft, data)) {
    acknowledge(data, data.revision)
    return
  }
  answers.value = draft.answers
  marked.value = draft.marked
  needsReview.value = draft.needsReview === true
  revision = draft.revision
  pending = draft.pending && { ...draft.pending, retries: 0 }
  if (draft.revision === data.revision) {
    // The start response is authoritative. An old save that commits later
    // will be reconciled using its original snapshot and revision.
    acknowledged = snapshot(data)
    backup()
  } else {
    reconcile({ ...data, error: 'stale_answers' })
  }
  if (conflict.value) toast.warning('Recovered answers differ from saved answers. Review each change.')
  else {
    toast.success('Your previously unsaved answers have been recovered.')
    save()
  }
}

function stopForAccess(message) {
  finished.value = message
  confirming.value = false
  uncertain.value = false
  cleanup()
}

function accessError(err) {
  const status = err.response?.status
  if (err.response?.data?.error === 'account_changed') {
    clearAccountDrafts(userId)
    stopForAccess('The signed-in account has changed. Reload the dashboard.')
  } else if (status === 401) stopForAccess('Your session has expired. Please sign in again.')
  else if (status === 403 || status === 404) {
    stopForAccess('You no longer have access to this examination. Return to your dashboard.')
  } else return false
  return true
}

watch(() => auth.user?.user_id, current => {
  if (current !== userId) {
    removeDraft(userId, examId)
    showResult.value = false
    stopForAccess('The signed-in account has changed.')
  }
}, { flush: 'sync' })

function adjustClock(data, sent) {
  const timestamp = Date.parse(data?.server_time)
  if (requests.signal.aborted || verifyingExpiry.value || !Number.isFinite(timestamp) || timestamp <= latestTime) return
  latestTime = timestamp
  lastSync = performance.now()
  deadline = localDeadline(exam.value.ends_at, data.server_time, sent)
  tick()
}

function queueSync() {
  if (document.hidden || requests.signal.aborted) return
  tick()
  if (verifyingExpiry.value) return
  clearTimeout(syncTimer)
  syncTimer = setTimeout(syncClock, 300)
}

async function syncClock() {
  if (document.hidden || syncing || requests.signal.aborted || submitting.value || checking.value) return
  if (uncertain.value || verifyingExpiry.value) return
  syncing = true
  const sent = performance.now()
  try {
    const { data } = await getExamStatus(examId, requests.signal)
    if (requests.signal.aborted || verifyingExpiry.value) return
    if (data.attempt_id !== attemptId) {
      stopForAccess('This examination attempt has changed. Return to your dashboard.')
      return
    }
    if (data.status === 'Completed' && data.submitted_at) {
      expired.value = data.submitted_at === data.ends_at
      finish()
    } else adjustClock(data, sent)
  } catch (err) {
    if (!requests.signal.aborted && !verifyingExpiry.value) accessError(err)
  } finally {
    syncing = false
  }
}

function reconnect() {
  if (verifyingExpiry.value) {
    if (retryExpiry.value) confirmExpiry()
    return
  }
  if (uncertain.value) checkSubmission()
  else {
    queueSync()
    retrySave()
  }
}

watch(index, () => {
  navigation.value?.querySelector('[aria-current="step"]')?.scrollIntoView({ block: 'nearest' })
}, { flush: 'post' })

function select(letter, checked) {
  const q = question.value
  const values = answers.value[q.id] || []
  if (q.question_type === 'MCQ') update([letter])
  else update(checked ? [...values, letter] : values.filter(v => v !== letter))
}

function canEdit() {
  return !submitting.value && !uncertain.value && !conflict.value && !requests.signal.aborted && remaining.value > 0
}

function toggleMark() {
  if (!canEdit()) return
  const id = question.value.id
  marked.value = isMarked.value ? marked.value.filter(q => q !== id) : [...marked.value, id]
  backup()
  save()
}

function update(values) {
  if (!canEdit()) return
  answers.value[question.value.id] = values
  backup()
  save()
}

function tick() {
  if (verifyingExpiry.value || requests.signal.aborted) return
  remaining.value = remainingSeconds(deadline)
  if (remaining.value) return

  // The local clock can run ahead. Freeze the UI, keeping the unresolved
  // snapshot and the backup until the server confirms the outcome.
  verifyingExpiry.value = true
  confirming.value = false
  stopSaving()
  clearTimeout(syncTimer)
  confirmExpiry()
}

async function confirmExpiry(retry = 0) {
  if (!verifyingExpiry.value || expiryRequest || requests.signal.aborted) return
  expiryRequest = true
  retryExpiry.value = false
  expiryNotice.value = 'Checking examination status…'
  const sent = performance.now()
  try {
    const { data } = await getExamStatus(examId, requests.signal)
    if (requests.signal.aborted) return
    if (data?.success !== true) {
      expiryNotice.value = 'Could not verify the examination status. Editing remains paused.'
      retryExpiry.value = true
      return
    }
    if (data.attempt_id !== attemptId || String(data.assessment_id) !== examId) {
      stopForAccess('Unable to match this examination attempt. Return to your dashboard.')
      return
    }
    const serverTime = Date.parse(data.server_time)
    const end = Date.parse(data.ends_at)
    const submitted = data.status === 'Completed' || !!data.submitted_at
    if (submitted || data.state === 'Completed' || serverTime >= end) {
      expired.value = !submitted || data.submitted_at === data.ends_at
      finish()
      return
    }
    if (data.state === 'Active' && data.status === 'In Progress' &&
        serverTime >= latestTime && end > serverTime) {
      const corrected = localDeadline(data.ends_at, data.server_time, sent)
      const seconds = remainingSeconds(corrected)
      if (seconds > 0) {
        latestTime = serverTime
        lastSync = performance.now()
        exam.value.ends_at = data.ends_at
        deadline = corrected
        remaining.value = seconds
        verifyingExpiry.value = false
        save()
        return
      }
    }
    // An active response may have used up its last fraction of a second
    // in transit. Check again without briefly enabling edits.
  } catch (err) {
    if (requests.signal.aborted || accessError(err)) return
    if (!temporary(err)) {
      expiryNotice.value = 'Could not verify the examination status. Editing remains paused.'
      retryExpiry.value = true
      return
    }
  } finally {
    expiryRequest = false
  }
  if (retry < 2) {
    expiryNotice.value = 'Checking examination status again shortly. Editing is paused.'
    expiryTimer = setTimeout(() => confirmExpiry(retry + 1), 1000 * (retry + 1))
  } else {
    expiryNotice.value = 'Examination status is unconfirmed. Check your connection and retry.'
    retryExpiry.value = true
  }
}

function finish() {
  removeDraft(userId, examId)
  showResult.value = true
  confirming.value = false
  cleanup()
}

// Choices are replaced on edit. A shallow copy therefore freezes each request
// independently of the live answer collection, including edits made offline.
function sameSelection(left = [], right = []) {
  return left.length === right.length && left.every(label => right.includes(label))
}

function snapshot(source) {
  return { answers: { ...source.answers }, marked: [...source.marked] }
}

function sameSnapshot(left, right) {
  return sameSelection(left.marked, right.marked) &&
    questions.value.every(q => sameSelection(left.answers[q.id], right.answers[q.id]))
}

function acknowledge(saved, version) {
  revision = version
  acknowledged = snapshot(saved)
  pending = null
  paused.value = false
  error.value = ''
  saveStatus.value = sameSnapshot(current.value, acknowledged) ? 'Saved' : 'Unsaved Changes'
  backup()
}

const differences = computed(() => conflict.value
  ? questions.value.map((q, i) => ({ ...q, number: i + 1 })).filter(q =>
    !sameSelection(answers.value[q.id], conflict.value.answers[q.id]) ||
    marked.value.includes(q.id) !== conflict.value.marked.includes(q.id))
  : [])

function describe(q, side) {
  const source = side === 'local' ? current.value : conflict.value
  const answer = source.answers[q.id]?.map(label => label + '. ' + q.options[label]).join('\n') || 'Unanswered'
  return answer + (source.marked.includes(q.id) ? '\nMarked for review' : '\nUnmarked')
}

function reconcile(data) {
  if (data.error !== 'stale_answers') {
    if (data.submitted || data.expired) {
      expired.value = data.expired && (!data.submitted || data.submitted_at === data.ends_at)
      finish()
    } else {
      paused.value = true
      saveStatus.value = 'Unsaved Changes'
      error.value = data.error || 'Unable to confirm your attempt.'
    }
    return
  }
  const accepted = pending && data.revision === pending.revision + 1 &&
    sameSnapshot(pending, data)
  if (accepted || sameSnapshot(current.value, data)) {
    acknowledge(data, data.revision)
    return
  }
  choices.value = {}
  conflict.value = data
  confirming.value = false
  paused.value = false
  error.value = ''
  saveStatus.value = 'Answer conflict'
  backup()
}

function applyChoices() {
  if (verifyingExpiry.value || !conflict.value || differences.value.some(q => !choices.value[q.id])) return
  const server = conflict.value
  const merged = { ...server.answers }
  const flags = new Set(server.marked)
  index.value = differences.value[0].number - 1
  for (const q of differences.value) {
    if (choices.value[q.id] !== 'local') continue
    merged[q.id] = answers.value[q.id] || []
    if (marked.value.includes(q.id)) flags.add(q.id)
    else flags.delete(q.id)
  }
  answers.value = merged
  marked.value = [...flags]
  conflict.value = null
  needsReview.value = true
  acknowledge(server, server.revision)
  save()
}

function temporary(err) {
  const status = err.response?.status
  return !status || status === 408 || status === 429 || status >= 500
}

function retrySave() {
  if (!paused.value || submitting.value) return
  paused.value = false
  if (pending) pending.retries = 0
  save()
}

function scheduleRetry(err) {
  const interrupted = temporary(err)
  saveStatus.value = interrupted ? 'Connection interrupted' : 'Unsaved Changes'
  if (interrupted && pending.retries < 3) {
    error.value = 'Unsaved changes. Retrying automatically.'
    saveTimer = setTimeout(() => {
      saveTimer = null
      save()
    }, 1000 * 2 ** pending.retries++)
  } else {
    paused.value = true
    error.value = interrupted ? 'Unsaved changes. Check your connection and retry.'
      : err.response?.data?.error || 'Could not save your answers.'
  }
}

async function save() {
  if (requests.signal.aborted || verifyingExpiry.value || uncertain.value || conflict.value || submitting.value ||
      saveController || saveTimer || paused.value) return
  if (!pending && sameSnapshot(current.value, acknowledged)) {
    saveStatus.value = 'Saved'
    return
  }
  pending ??= { ...snapshot(current.value), revision, retries: 0 }
  backup()
  const sent = performance.now()
  const request = pending
  const controller = new AbortController()
  saveController = controller
  saveStatus.value = 'Saving…'
  error.value = ''
  try {
    const { data } = await saveAnswers(examId, request, controller.signal)
    if (controller.signal.aborted) return
    adjustClock(data, sent)
    if (!controller.signal.aborted) acknowledge(request, data.revision)
  } catch (err) {
    if (controller.signal.aborted || accessError(err)) return
    adjustClock(err.response?.data, sent)
    if (controller.signal.aborted) return
    if (err.response?.status === 409) reconcile(err.response.data)
    else scheduleRetry(err)
  } finally {
    if (saveController === controller) saveController = null
  }
  // Only a successful acknowledgement can trigger an immediate follow-up.
  if (!pending && !sameSnapshot(current.value, acknowledged)) save()
}

function stopSaving() {
  clearTimeout(saveTimer)
  saveTimer = null
  saveController?.abort()
  saveController = null
}

function resumeSaving() {
  uncertain.value = false
  checking.value = false
  paused.value = false
  if (pending) pending.retries = 0
  save()
}

async function checkSubmission(retry = 0) {
  if (checking.value || requests.signal.aborted || submitting.value) return
  clearTimeout(checkTimer)
  uncertain.value = true
  checking.value = true
  submissionNotice.value = 'Checking your submission status. Please wait…'
  const sent = performance.now()
  try {
    const { data } = await getResult(examId, requests.signal)
    if (requests.signal.aborted) return
    if (data.attempt_id === attemptId && data.status === 'Completed' && data.submitted_at) {
      confirmed.value = data
      expired.value = data.submitted_at === data.ends_at
      finish()
    } else stopForAccess('Unable to match this submission to your attempt.')
  } catch (err) {
    if (requests.signal.aborted || accessError(err)) return
    const data = err.response?.data
    if (err.response?.status === 409 && data?.error === 'attempt_in_progress' &&
        data.attempt_id === attemptId && data.state === 'Active') {
      adjustClock(data, sent)
      if (requests.signal.aborted) return
      submissionNotice.value = 'Your attempt is still open. Review your answers and submit again.'
      resumeSaving()
    } else if (temporary(err) && retry < 2) {
      submissionNotice.value = 'Connection interrupted. Checking your submission again shortly…'
      checkTimer = setTimeout(() => checkSubmission(retry + 1), 2000 * (retry + 1))
    } else {
      submissionNotice.value = 'Submission is unconfirmed. Your answers are still here. Reconnect and check the status before submitting again.'
    }
  } finally {
    checking.value = false
  }
}

async function submit() {
  if (verifyingExpiry.value || submitting.value || uncertain.value || requests.signal.aborted || conflict.value || needsReview.value) return
  submitting.value = true
  confirming.value = false
  error.value = ''
  submissionNotice.value = ''
  stopSaving()
  backup()
  const submission = snapshot(current.value)
  let verify = false
  try {
    // At most one retry after recognizing our own committed autosave.
    for (let tries = 0; tries < 2; tries++) {
      const sent = performance.now()
      try {
        await submitAnswers(examId, { ...submission, revision }, requests.signal)
        if (!requests.signal.aborted) finish()
        return
      } catch (err) {
        if (requests.signal.aborted || accessError(err)) return
        const data = err.response?.data
        if (err.response?.status === 409 && data?.error === 'stale_answers') {
          adjustClock(data, sent)
          if (requests.signal.aborted || verifyingExpiry.value) return
          reconcile(data)
          if (conflict.value) return
          if (!tries) continue
          submissionNotice.value = 'Answers synchronized. Review and submit again.'
        } else if (temporary(err) || err.response?.status === 409) {
          verify = true
        } else {
          submissionNotice.value = data?.error || 'Submission was rejected. Review your answers and try again.'
        }
        break
      }
    }
  } finally {
    submitting.value = false
    if (!requests.signal.aborted && !conflict.value) {
      if (verify) checkSubmission()
      else resumeSaving()
    }
  }
}

function record(event) {
  if (!exam.value || requests.signal.aborted || verifyingExpiry.value || uncertain.value || submitting.value || activityQueue.length >= 64) return
  const kind = event.type === 'visibilitychange' ? document.visibilityState : event.type
  const id = Array.from(crypto.getRandomValues(new Uint8Array(16)),
    byte => byte.toString(16).padStart(2, '0')).join('')
  activityQueue.push({ id, kind, retries: 0 })
  sendActivity()
}

async function sendActivity() {
  if (sending || eventTimer || requests.signal.aborted || !activityQueue.length) return
  sending = true
  const event = activityQueue[0]
  try {
    const sent = performance.now()
    const { data } = await recordEvent(examId, event.kind, event.id, activityController.signal)
    adjustClock(data, sent)
  } catch (err) {
    if (requests.signal.aborted) return
    if (err.response?.status === 409 && (err.response.data?.submitted || err.response.data?.expired)) {
      reconcile(err.response.data)
      return
    }
    if (temporary(err) && event.retries < 2) {
      event.retries++
      eventTimer = setTimeout(() => {
        eventTimer = null
        sendActivity()
      }, event.retries * 1000)
      return
    }
    if ([401, 403, 409].includes(err.response?.status)) {
      activityQueue.length = 0
      return
    }
  } finally {
    sending = false
  }
  activityQueue.shift()
  sendActivity()
}

let periodicSync

onMounted(async () => {
  if (showResult.value) return
  auth.setLogoutGuard(confirmLeave)
  const sent = performance.now()
  try {
    const { data } = await startAttempt(examId, requests.signal)
    if (requests.signal.aborted) return
    if (userId !== data.user_id || data.assessment.state !== 'Active' ||
        String(data.assessment.id) !== examId || !data.attempt_id) {
      stopForAccess('Cannot resume this examination. Return to your dashboard.')
      return
    }
    attemptId = data.attempt_id
    exam.value = data.assessment
    answers.value = data.answers
    marked.value = data.marked
    questions.value = data.questions
    adjustClock(data, sent)
    if (requests.signal.aborted) return
    recover(data)
    clock = setInterval(tick, 500)
    periodicSync = setInterval(() => {
      if (performance.now() - lastSync > 30000) queueSync()
    }, 45000)
    document.addEventListener('visibilitychange', record)
    document.addEventListener('visibilitychange', queueSync)
    window.addEventListener('blur', record)
    window.addEventListener('focus', record)
    window.addEventListener('focus', queueSync)
    window.addEventListener('online', reconnect)
  } catch (err) {
    if (requests.signal.aborted || accessError(err)) return
    const data = err.response?.data
    if (err.response?.status === 409 && data.has_attempt && (data.submitted || data.expired)) {
      expired.value = data.expired && (!data.submitted || data.submitted_at === data.ends_at)
      finish()
    } else {
      finished.value = data?.error || 'Unable to open the assessment. Please try again from your dashboard.'
    }
  }
})

onUnmounted(cleanup)

function cleanup() {
  stopSaving()
  requests.abort()
  protect(false)
  auth.setLogoutGuard(null)
  clearTimeout(syncTimer)
  clearTimeout(checkTimer)
  clearTimeout(expiryTimer)
  clearTimeout(eventTimer)
  activityController.abort()
  activityQueue.length = 0
  clearInterval(clock)
  clearInterval(periodicSync)
  document.removeEventListener('visibilitychange', record)
  document.removeEventListener('visibilitychange', queueSync)
  window.removeEventListener('blur', record)
  window.removeEventListener('focus', record)
  window.removeEventListener('focus', queueSync)
  window.removeEventListener('online', reconnect)
}
</script>

<style scoped>
.exam-text { white-space: pre-wrap; }
.conflict-list { max-height: 40vh; }
.question-list { max-height: min(12rem, 28vh); }
.question-list .btn { min-width: 2.5rem; }
.btn.marked-question, .btn.marked-question:hover, .btn.marked-question:focus {
  background-color: var(--bs-orange, #fd7e14);
  border-color: #c45a00;
  color: #212529;
}
.current-question {
  outline: 2px solid var(--color-primary);
  outline-offset: 2px;
}
</style>
