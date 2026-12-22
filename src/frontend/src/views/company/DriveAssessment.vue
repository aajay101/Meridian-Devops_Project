<template>
  <SectionCard title="Company Assessment" class="mb-4">
    <template #headerAction>
      <button class="btn btn-sm btn-outline-secondary" :disabled="busy || editing" @click="refresh">
        <i class="bi bi-arrow-clockwise"></i> Refresh
      </button>
    </template>
    <p v-if="pollWarning" role="status" class="small text-secondary">{{ pollWarning }}</p>
    <div v-if="error" class="alert alert-danger" role="alert">{{ error }}</div>
    <div v-if="!loaded && busy" class="table-skeleton">
      <div v-for="n in 3" :key="n" class="skeleton-row"></div>
    </div>
    <form v-else-if="loaded && (!exam || editing)" class="row g-3" @submit.prevent="save">
      <label class="col-lg-6 form-label">Assessment title
        <input v-model="form.title" name="title" class="form-control mt-1" required maxlength="120">
      </label>
      <label class="col-lg-6 form-label">{{ exam ? 'Replace questions (optional)' : 'Questions CSV' }}
        <input name="questions" class="form-control mt-1" :required="!exam" type="file" accept=".csv,text/csv">
      </label>
      <div class="col-12 small text-secondary">
        <p class="mb-1">Upload a UTF-8 CSV with 1–250 questions, up to 1 MiB. Enter marks for every question, including zero. Use up to four decimal places.</p>
        <a class="btn btn-outline-secondary btn-sm mt-2" :href="questionTemplate" download="assessment-template.csv">
          <i class="bi bi-download"></i> Download CSV Template
        </a>
      </div>
      <label class="col-md-3 form-label">Assessment date
        <input class="form-control mt-1" name="scheduled_date" type="date" v-model="form.day" required :min="today">
        <span class="form-text">Students can start on this day ({{ zone }}) after publication. All attempts end by midnight.</span>
      </label>
      <label class="col-md-3 form-label">Duration per student (minutes)
        <input class="form-control mt-1" name="duration_minutes" type="number"
               v-model="form.duration" required min="1" max="1440">
      </label>
      <label class="col-md-3 form-label">Passing mark (optional)
        <input class="form-control mt-1" name="passing_mark" type="number" v-model="form.mark" min="0" step="0.0001">
        <span class="form-text">Cannot exceed the sum of question marks.</span>
      </label>
      <label class="col-md-3 form-label">Result delay (minutes after submission)
        <input class="form-control mt-1" name="delay_minutes" type="number"
               v-model="form.delay" min="0" max="43200" required>
      </label>
      <div class="d-flex gap-2 flex-wrap">
        <button class="btn btn-primary" :disabled="busy">
          <span v-if="busy" class="spinner-border spinner-border-sm"></span>
          {{ exam ? 'Save Changes' : 'Create Assessment' }}
        </button>
        <button v-if="editing" type="button" class="btn btn-secondary" :disabled="busy" @click="cancel">Cancel</button>
      </div>
    </form>
    <template v-else-if="exam">
      <div class="d-flex flex-wrap gap-2 align-items-center mb-2">
        <strong class="text-break">{{ exam.title }}</strong>
        <StatusBadge :status="exam.availability" />
      </div>
      <div class="d-flex flex-wrap gap-3 small text-secondary mb-3">
        <span>{{ exam.question_count }} questions · {{ exam.maximum }} marks</span>
        <span v-if="exam.scheduled_date">{{ exam.scheduled_date }} ({{ exam.timezone }})</span>
        <span><i class="bi bi-clock"></i> {{ exam.duration_minutes }} min</span>
        <span>{{ exam.passing_mark == null ? 'No Cutoff' : 'Passing mark ' + exam.passing_mark }}</span>
        <span>Results after {{ exam.delay_minutes }} min</span>
      </div>
      <details class="mb-3">
        <summary class="fw-medium">
          {{ exam.state === 'Draft' ? 'Preview questions and answers' : 'View Question Paper and Answer Key' }}
        </summary>
        <ol class="mt-3 overflow-auto preview">
          <li v-for="q in exam.questions" :key="q.id" class="mb-3 text-break">
            <strong>{{ q.question_type }} · {{ q.marks }} {{ q.marks === 1 ? 'mark' : 'marks' }}</strong> · <span class="paper-text">{{ q.question }}</span>
            <div v-for="(option, key) in q.options" :key="key">{{ key }}. <span class="paper-text">{{ option }}</span></div>
            <div class="text-success fw-medium">Correct answers · {{ q.correct_answers.join(', ') }}</div>
          </li>
        </ol>
      </details>
      <template v-if="exam.state === 'Draft'">
        <p class="small">{{ exam.applicant_count }} applicants · Publish to open on the selected day. Each timer starts when the student begins.</p>
        <div v-if="exam.activation_problem" class="alert alert-info">{{ exam.activation_problem }}</div>
        <div class="d-flex gap-2 flex-wrap">
          <button class="btn btn-primary" :disabled="busy || !!exam.activation_problem" @click="dialog = 'start'">
            <i class="bi bi-calendar-check"></i> Publish Assessment
          </button>
          <button class="btn btn-outline-secondary" :disabled="busy" @click="edit">
            <i class="bi bi-pencil"></i> Edit Draft
          </button>
          <button class="btn btn-outline-danger" :disabled="busy" @click="dialog = 'delete'">
            <i class="bi bi-trash"></i> Delete Draft
          </button>
        </div>
      </template>
      <p v-else class="mb-0 small text-secondary">{{ formatTime(exam.starts_at, zone) }} – {{ formatTime(exam.ends_at, zone) }} ({{ zone }})</p>
    </template>
    <ConfirmDialog :show="!!dialog" :loading="busy"
      :title="deleting ? 'Delete Assessment Draft' : 'Publish Assessment'"
      :message="deleting ? deleteMessage : 'Publish for ' + exam?.scheduled_date + ' (' + zone + ')? Questions and settings will be locked.'"
      :confirm-text="deleting ? 'Delete Draft' : 'Publish'" :confirm-variant="deleting ? 'danger' : 'primary'"
      @cancel="!busy && (dialog = '')" @confirm="confirm">
      <p v-if="deleting" class="mt-2 small">This permanently removes the draft and all associated questions. This action cannot be undone.</p>
    </ConfirmDialog>
  </SectionCard>
  <AssessmentResults v-if="exam?.results" :exam="exam" :drive-id="driveId" :busy="busy" :updated-at="updatedAt"
                     @acting="updatingApplicant = $event" @decided="updateApplication" @refresh="refresh" />
</template>

<script setup>
import { computed, inject, onMounted, onUnmounted, ref, watch } from 'vue'
import { useAuthStore } from '@/stores/auth'
import {
  activateAssessment, createAssessment, deleteDraft, editAssessment, formatTime, getAssessment, getAssessmentResults, questionTemplate
} from '@/api/assessments'
import SectionCard from '@/components/common/SectionCard.vue'
import ConfirmDialog from '@/components/common/ConfirmDialog.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import AssessmentResults from './AssessmentResults.vue'

const props = defineProps({ driveId: { type: Number, required: true } })
const toast = inject('toast')
const exam = ref(null)
const busy = ref(false)
const loaded = ref(false)
const editing = ref(false)
const zone = ref('')
const today = ref('')
const blankForm = () => ({ title: '', day: '', duration: 30, mark: '', delay: 0 })
const form = ref(blankForm())
const dialog = ref('')
const deleting = computed(() => dialog.value === 'delete')
const error = ref('')
const deleteMessage = computed(() => {
  const count = exam.value?.question_count
  return 'Delete “' + exam.value?.title + '” containing ' + count + (count === 1 ? ' question?' : ' questions?')
})
const auth = useAuthStore()
const account = auth.user?.user_id
const updatingApplicant = ref(false)
const updatedAt = ref(null)
const pollWarning = ref('')
const controller = new AbortController()
let pollTimer
let timer
let disposed = false
let queuedRefresh = false

function edit() {
  const draft = exam.value
  form.value = {
    title: draft.title, day: draft.scheduled_date || '', duration: draft.duration_minutes,
    mark: draft.passing_mark ?? '', delay: draft.delay_minutes
  }
  editing.value = true
}

function needsPoll() {
  return exam.value?.state === 'Active' || exam.value?.results?.some(row =>
    row.application_status === 'Applied' && row.status === 'Completed' && !row.can_shortlist)
}

function poll() {
  if (disposed || document.hidden || busy.value || updatingApplicant.value || !needsPoll()) return
  perform(null, '', true)
}

function schedulePoll() {
  clearTimeout(pollTimer)
  if (!disposed && !document.hidden && needsPoll()) {
    pollTimer = setTimeout(poll, 20000)
  }
}

function visibilityChanged() {
  clearTimeout(pollTimer)
  if (!document.hidden) poll()
}

async function perform(action, message, background = false) {
  if (busy.value || disposed || updatingApplicant.value) return
  clearTimeout(pollTimer)
  const removing = deleting.value && !!action
  let changed = false
  busy.value = true
  error.value = ''
  try {
    if (action) {
      await action()
      if (disposed) return
      changed = true
      dialog.value = ''
      form.value = blankForm()
      editing.value = false
      loaded.value = false
      exam.value = null
      toast.success(message)
    }
    const lightweight = !!exam.value?.results
    const request = lightweight ? getAssessmentResults : getAssessment
    const { data } = await request(props.driveId, controller.signal)
    if (disposed || updatingApplicant.value) return
    if (lightweight && data.assessment?.id !== exam.value.id) return
    exam.value = lightweight ? { ...exam.value, ...data.assessment } : data.assessment
    updatedAt.value = data.server_time
    zone.value = data.assessment?.timezone || data.timezone
    today.value = new Date(data.server_time).toLocaleDateString('sv-SE', { timeZone: zone.value })
    pollWarning.value = ''
    loaded.value = true
    clearTimeout(timer)
    const deadline = Date.parse(exam.value?.deadline) - Date.parse(data.server_time)
    if (exam.value?.activation_problem && deadline >= 0 && deadline < 2147480000) {
      timer = setTimeout(() => { if (!editing.value && !dialog.value) refresh() }, deadline + 1000)
    }
  } catch (err) {
    if (disposed) return
    if ([401, 403].includes(err.response?.status)) {
      stop()
      error.value = 'Assessment access is no longer available.'
    } else if (background) {
      pollWarning.value = 'Refresh interrupted. Showing the last available results. Retrying shortly.'
    } else if (removing && !changed) {
      error.value = err.response?.data?.error || 'Could not confirm draft deletion. Refresh before trying again.'
    } else {
      error.value = err.response?.data?.error || 'Unable to update assessment. Please refresh.'
    }
  } finally {
    busy.value = false
    if (action) dialog.value = ''
    schedulePoll()
    if (queuedRefresh && !disposed) {
      queuedRefresh = false
      refresh()
    }
  }
}

function updateApplication(id, status) {
  const row = exam.value?.results?.find(item => item.application_id === id)
  if (row) row.application_status = status
}

function refresh() {
  if (busy.value) queuedRefresh = true
  else perform()
}
function cancel() {
  editing.value = false
  refresh()
}
function save(event) {
  const data = new FormData(event.currentTarget)
  if (!data.get('questions')?.name) data.delete('questions')
  const action = editing.value ? editAssessment : createAssessment
  perform(() => action(props.driveId, data), 'Draft saved')
}
function confirm() {
  if (!dialog.value || busy.value || exam.value?.state !== 'Draft') return
  const action = deleting.value ? deleteDraft : activateAssessment
  perform(() => action(props.driveId), deleting.value ? 'Draft deleted' : 'Assessment published')
}
function stop() {
  disposed = true
  controller.abort()
  clearTimeout(timer)
  clearTimeout(pollTimer)
  document.removeEventListener('visibilitychange', visibilityChanged)
  exam.value = null
  loaded.value = false
  dialog.value = ''
}
watch(() => auth.user?.user_id, id => { if (id !== account) stop() }, { flush: 'sync' })
onMounted(() => {
  document.addEventListener('visibilitychange', visibilityChanged)
  refresh()
})
onUnmounted(stop)
</script>

<style scoped>
.preview { max-height: 50vh; }
.paper-text { white-space: pre-wrap; }
</style>
