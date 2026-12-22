<template>
  <SectionCard title="Assessments" class="mb-4">
    <template #headerAction>
      <button class="btn btn-sm btn-outline-primary" @click="refresh" :disabled="loading">Refresh</button>
    </template>
    <p v-if="error" class="text-danger" role="alert">{{ error }}</p>
    <div v-if="initial" class="skeleton-row"></div>
    <EmptyState v-else-if="!available.length && !error" icon="bi bi-journal-check" title="No upcoming assessments"
                description="Assessments for drives you apply to will appear here." />
    <div v-for="item in available" :key="item.id"
         class="d-flex flex-wrap justify-content-between align-items-center gap-3 py-3 border-top">
      <div class="text-break">
        <strong>{{ item.title }}</strong> · {{ item.company }} · {{ item.drive }}
        <div class="small">{{ item.question_count }} questions · {{ item.maximum }} marks · {{ item.duration_minutes }} minutes</div>
        <div v-if="item.scheduled_date" class="small fw-semibold">
          Assessment day · {{ item.scheduled_date }} ({{ item.timezone }})
        </div>
        <div v-if="item.starts_at" class="small text-secondary">
          {{ item.status === 'In Progress' ? 'Your deadline' : 'Closes' }} · {{ formatTime(item.ends_at, item.timezone) }} ({{ item.timezone }})
        </div>
        <StatusBadge :status="item.state === 'Draft' ? 'Waiting for Company' : item.status === 'In Progress' ? item.status : item.availability" />
      </div>
      <button class="btn btn-primary" :disabled="item.availability !== 'Open' || ended(item)" @click="openExam(item)">
        {{ item.status === 'In Progress' ? 'Resume Test' : 'Start Test' }}
      </button>
    </div>
  </SectionCard>
  <ConfirmDialog :show="!!instructions" title="Examination Instructions"
                 :message="instructions?.title || ''" confirm-text="Start Test"
                 :confirm-disabled="!canStart" @cancel="instructions = null" @confirm="start">
    <div v-if="instructions" class="small mt-2">
      <strong>{{ instructions.company }}</strong> · {{ instructions.drive }}
      <div>{{ instructions.question_count }} questions · {{ instructions.maximum }} marks</div>
      <div class="mt-2">Configured duration · {{ instructions.duration_minutes }} minutes</div>
      <div v-if="instructions.scheduled_date">Assessment day · {{ instructions.scheduled_date }} ({{ instructions.timezone }})</div>
      <div>Closes {{ formatTime(instructions.closes_at, instructions.timezone) }} ({{ instructions.timezone }})</div>
      <div v-if="canStart" class="fw-semibold mt-1" :class="{ 'text-danger': remaining <= 300 }" role="timer">
        <i class="bi bi-clock"></i> Maximum time if started now · {{ countdown }}
      </div>
      <div v-else class="alert alert-warning mt-2" role="status">
        {{ remaining === 0 ? 'The examination has ended.' : 'This test is no longer available to start. Check your dashboard.' }}
      </div>
      <ol class="mt-3 mb-0 ps-3">
        <li>You have one attempt. Your timer starts when you begin and continues if you leave. The closing time still applies.</li>
        <li>Each question shows its marks. For MCQ, select the single correct option for full marks.</li>
        <li>For MSQ, each correct option earns an equal share. Any incorrect selection or a blank answer earns zero for that question.</li>
        <li>Scores are rounded to four decimal places and percentages to two, with ties rounded up.</li>
        <li>Answers save automatically. At the deadline, the exam ends and only successfully saved answers are graded.</li>
        <li>You cannot change submitted answers.</li>
      </ol>
    </div>
  </ConfirmDialog>
  <SectionCard title="Assessment History" class="mb-4">
    <div v-if="initial" class="skeleton-row"></div>
    <p v-else-if="error && !history.length" class="text-danger">History unavailable. Refresh assessments to retry.</p>
    <EmptyState v-else-if="!history.length" icon="bi bi-clock-history" title="No past assessments"
                description="Completed and missed assessments will appear here." />
    <div v-else class="table-responsive">
      <table class="table table-hover align-middle mb-0">
        <thead><tr>
          <th>Company / Drive</th><th>Assessment</th><th>Exam date</th>
          <th>Submitted</th><th>Attempt</th><th>Marks</th><th>Percentage</th><th>Qualification</th><th>Application</th><th>Action</th>
        </tr></thead>
        <tbody>
          <tr v-for="item in history" :key="item.id">
            <td>{{ item.company }}<br>{{ item.drive }}</td>
            <td>{{ item.title }}</td><td>{{ item.scheduled_date || formatTime(item.starts_at, item.timezone) }} ({{ item.timezone }})</td>
            <td>{{ formatTime(item.submitted_at, item.timezone) }}</td>
            <td><StatusBadge :status="item.status" /><StatusBadge v-if="item.pending" status="Result Pending" /></td>
            <td v-if="item.score != null">{{ item.score }} / {{ item.maximum }}</td>
            <td v-else>— / {{ item.maximum }}</td>
            <td>{{ item.percentage == null ? '—' : item.percentage + '%' }}</td>
            <td><StatusBadge :status="item.qualification" /></td>
            <td><StatusBadge :status="item.application_status" /></td>
            <td>
              <router-link v-if="item.status === 'Completed'" class="btn btn-sm btn-outline-primary text-nowrap"
                           :to="{ name: 'StudentExam', params: { id: item.id }, query: { result: '1' } }">
                View Result
              </router-link>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </SectionCard>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import SectionCard from '@/components/common/SectionCard.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import ConfirmDialog from '@/components/common/ConfirmDialog.vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { clearOtherDrafts, removeDraft } from '@/stores/assessmentDraft'
import { getAssessments, formatTime, localDeadline } from '@/api/assessments'

const items = ref([])
const error = ref('')
const past = item => ['Completed', 'Missed'].includes(item.status)
const available = computed(() => items.value.filter(item => !past(item)))
const history = computed(() => items.value.filter(past))
const initial = ref(true)
const auth = useAuthStore()
const router = useRouter()
const instructions = ref(null)
const now = ref(performance.now())
const ended = item => item.ends_at && item.deadline <= now.value
const remaining = computed(() => instructions.value
  ? Math.min(instructions.value.duration_minutes * 60, Math.max(0, Math.ceil((instructions.value.deadline - now.value) / 1000))) : 0)
const countdown = computed(() => Math.floor(remaining.value / 60) + ':' + String(remaining.value % 60).padStart(2, '0'))
const canStart = computed(() => remaining.value > 0 && available.value.some(item =>
  item.id === instructions.value?.id && item.availability === 'Open' && item.status === 'Not Started'))
let clock
let timer
let disposed = false
let refreshQueued = false

function openExam(item) {
  now.value = performance.now()
  if (ended(item) || item.availability !== 'Open') return refresh()
  if (item.status === 'In Progress') router.push({ name: 'StudentExam', params: { id: item.id } })
  else if (item.status === 'Not Started') instructions.value = item
}

function start() {
  now.value = performance.now()
  if (!canStart.value) return refresh()
  const id = instructions.value.id
  instructions.value = null
  router.push({ name: 'StudentExam', params: { id } })
}

function tick() {
  const previous = now.value
  now.value = performance.now()
  if (available.value.some(item => (item.deadline > previous && ended(item)) ||
      (item.opens > previous && item.opens <= now.value))) refresh()
}

const loading = ref(false)

async function refresh() {
  if (loading.value) {
    refreshQueued = true
    return
  }
  loading.value = true
  const sent = performance.now()
  const userId = auth.user?.user_id
  try {
    const { data } = await getAssessments()
    if (disposed || auth.user?.user_id !== userId) return
    now.value = performance.now()
    items.value = data.assessments.map(item => ({
      ...item, deadline: item.ends_at ? localDeadline(item.ends_at, data.server_time, sent) : null,
      opens: item.availability === 'Scheduled' ? localDeadline(item.starts_at, data.server_time, sent) : null
    }))
    for (const item of items.value) {
      if (past(item)) removeDraft(userId, item.id)
      if (instructions.value?.id === item.id) instructions.value = item
    }
    error.value = ''
  } catch (err) {
    if (disposed) return
    if (err.response?.data?.error === 'account_changed') {
      clearOtherDrafts()
      instructions.value = null
      items.value = []
      error.value = 'The signed-in account has changed. Reload the dashboard.'
      clearInterval(timer)
    } else error.value = 'Could not refresh assessments. Please try again.'
  } finally {
    loading.value = false
    initial.value = false
    if (refreshQueued && !disposed) {
      refreshQueued = false
      refresh()
    }
  }
}

onMounted(() => {
  refresh()
  clock = setInterval(tick, 1000)
  document.addEventListener('visibilitychange', onVisible)
  timer = setInterval(() => { if (!document.hidden) refresh() }, 15000)
})
function onVisible() {
  if (!document.hidden) refresh()
}
onUnmounted(() => {
  disposed = true
  clearInterval(timer)
  clearInterval(clock)
  document.removeEventListener('visibilitychange', onVisible)
})
</script>
