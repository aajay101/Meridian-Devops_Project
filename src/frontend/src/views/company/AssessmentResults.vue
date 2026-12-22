<template>
  <div class="row g-3 mb-4">
    <div v-for="s in stats" :key="s.label" class="col-sm-6 col-xl-3">
      <StatCard v-bind="s" :class="{ 'average-score': s.label === 'Average Score' }" />
    </div>
  </div>
  <SectionCard title="Applicant Results" class="mb-4">
    <template #headerAction>
      <button class="btn btn-sm btn-outline-secondary" :disabled="acting || busy" @click="refresh">
        <i class="bi bi-arrow-clockwise"></i> Refresh
      </button>
    </template>
    <p v-if="updatedAt" class="small text-secondary">Last updated {{ formatTime(updatedAt) }} ({{ exam.timezone }})</p>
    <div class="row g-2 mb-3">
      <div class="col-md-6 col-xl-3">
        <input v-model.trim="search" class="form-control" type="search" aria-label="Search students" placeholder="Search by student name">
      </div>
      <div class="col-md-6 col-xl-3">
        <select v-model="status" class="form-select" aria-label="Attempt status">
          <option value="">All attempts</option>
          <option v-for="item in statuses" :key="item">{{ item }}</option>
        </select>
      </div>
      <div class="col-md-6 col-xl-3">
        <select v-model="qualification" class="form-select" aria-label="Qualification">
          <option value="">All qualifications</option>
          <option v-for="item in qualifications" :key="item">{{ item }}</option>
        </select>
      </div>
      <div class="col-md-6 col-xl-3">
        <select v-model="order" class="form-select" aria-label="Sort by marks">
          <option value="">Application order</option>
          <option value="desc">Highest score first</option>
          <option value="asc">Lowest score first</option>
        </select>
      </div>
    </div>
    <p class="small text-secondary">Focus changes are informational only. They do not affect marks or eligibility.</p>
    <EmptyState v-if="!rows.length" icon="bi bi-people" title="No matching applicants" description="Try another name or filter." />
    <div v-else class="table-responsive">
      <table class="table table-hover align-middle mb-0">
        <thead><tr>
          <th>Student</th><th>Marks</th><th>Percentage</th><th>Qualification</th><th>Attempt</th>
          <th>Submitted</th><th>Focus losses</th><th>Application</th><th>Actions</th>
        </tr></thead>
        <tbody>
          <template v-for="r in rows" :key="r.application_id">
            <tr>
              <td class="fw-medium data-value">{{ r.student }}</td>
              <td class="text-nowrap data-value">{{ r.score ?? '—' }} / {{ r.maximum }}</td>
              <td class="data-value">{{ r.percentage == null ? '—' : r.percentage + '%' }}</td>
              <td><StatusBadge :status="r.qualification" /></td>
              <td><StatusBadge :status="r.status" /></td>
              <td class="small">{{ formatTime(r.submitted_at) }}</td>
              <td>{{ r.focus_losses }}</td>
              <td><StatusBadge :status="r.application_status" /></td>
              <td>
                <div class="d-flex flex-column flex-xl-row gap-2 text-nowrap">
                  <button v-if="r.attempt_id" class="btn btn-sm btn-outline-secondary px-2"
                          :aria-expanded="opened === r.attempt_id" @click="toggle(r.attempt_id)">
                    <i class="bi bi-clock-history"></i> {{ opened === r.attempt_id ? 'Hide Activity' : 'View Activity' }}
                  </button>
                  <button v-if="canDecide(r)"
                          class="btn btn-sm btn-outline-success px-2" :disabled="acting || busy"
                          @click="decision = { id: r.application_id, action: 'Shortlist' }">
                    <i class="bi bi-check-lg"></i> Shortlist
                  </button>
                  <button v-if="canDecide(r)" class="btn btn-sm btn-outline-danger px-2" :disabled="acting || busy"
                          @click="decision = { id: r.application_id, action: 'Reject' }">
                    <i class="bi bi-x-lg"></i> Reject
                  </button>
                </div>
                <div v-if="r.application_status === 'Applied' && !r.can_shortlist" class="small text-secondary mt-1">
                  {{ r.status === 'Completed' ? 'Decisions available after ' + formatTime(r.release_at) : 'Assessment not completed' }}
                </div>
              </td>
            </tr>
            <tr v-if="opened && opened === r.attempt_id">
              <td colspan="9">
                <div v-if="activityError" class="alert alert-danger">{{ activityError }}</div>
                <div v-else-if="!activity" class="skeleton-row"></div>
                <div v-else class="p-2">
                  <strong>{{ activity.student }} · {{ activity.title }}</strong>
                  <p class="small text-secondary">
                    {{ activity.focus_losses }} focus losses · Exam start {{ formatTime(activity.starts_at) }} ·
                    Joined {{ formatTime(activity.started_at) }} · Submitted {{ formatTime(activity.submitted_at) }}
                  </p>
                  <div class="overflow-auto timeline">
                    <p v-if="!activity.events.length">No recorded activity.</p>
                    <div v-for="(event, i) in activity.events" :key="i" class="small py-1">
                      <time class="data-value me-3">{{ formatTime(event.at) }}</time>{{ labels[event.kind] }}
                    </div>
                  </div>
                </div>
              </td>
            </tr>
          </template>
        </tbody>
      </table>
    </div>
    <RejectApplicantDialog :show="!!target && rejecting" :student="target?.student"
                           :loading="acting" :disabled="busy || !eligible"
                           @cancel="decision = null" @confirm="applyDecision" />
    <ConfirmDialog :show="!!target && !rejecting" title="Shortlist Applicant"
                   :message="'Shortlist ' + target?.student + '?'"
                   confirm-text="Shortlist" confirm-variant="success"
                   :loading="acting" :confirm-disabled="busy || !eligible"
                   @cancel="!acting && (decision = null)" @confirm="applyDecision" />
  </SectionCard>
</template>

<script setup>
import { computed, inject, ref } from 'vue'
import { rejectApplicant, shortlistApplicant } from '@/api/company'
import { formatTime as formatTimestamp, getActivity } from '@/api/assessments'
import StatCard from '@/components/common/StatCard.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import SectionCard from '@/components/common/SectionCard.vue'
import EmptyState from '@/components/common/EmptyState.vue'
import ConfirmDialog from '@/components/common/ConfirmDialog.vue'
import RejectApplicantDialog from './RejectApplicantDialog.vue'

const props = defineProps({ exam: Object, driveId: Number, busy: Boolean, updatedAt: String })
const formatTime = value => formatTimestamp(value, props.exam.timezone)
const emit = defineEmits(['refresh', 'acting', 'decided'])
const toast = inject('toast')
const search = ref('')
const status = ref('')
const qualification = ref('')
const order = ref('')
const decision = ref(null)
const rejecting = computed(() => decision.value?.action === 'Reject')
// Polling can replace the results while the confirmation dialog is open.
const target = computed(() => decision.value && props.exam.results.find(r => r.application_id === decision.value.id))
const canDecide = row => row?.application_status === 'Applied' && row.can_shortlist
const eligible = computed(() => canDecide(target.value))
const acting = ref(false)
const opened = ref(null)
const activity = ref(null)
const activityError = ref('')
const statuses = ['Not Started', 'In Progress', 'Completed', 'Missed']
const qualifications = ['Qualified', 'Below Cutoff', 'No Cutoff', 'Pending', 'Missed']
const labels = {
  blur: 'Window lost focus', focus: 'Window regained focus',
  hidden: 'Assessment tab hidden', visible: 'Assessment tab visible'
}

const stats = computed(() => {
  const all = props.exam.results
  const completed = all.filter(r => r.status === 'Completed')
  const average = props.exam.average_score != null
    ? props.exam.average_score + ' / ' + props.exam.maximum
    : '—'
  const noCutoff = props.exam.passing_mark == null
  const count = label => all.filter(r => r.status === label || r.qualification === label).length
  return [
    { label: 'Total Applicants', value: all.length, icon: 'bi bi-people-fill', color: 'primary' },
    { label: 'Not Started', value: count('Not Started'), icon: 'bi bi-clock', color: 'primary' },
    { label: 'In Progress', value: count('In Progress'), icon: 'bi bi-pencil', color: 'info' },
    { label: 'Completed', value: completed.length, icon: 'bi bi-check-circle-fill', color: 'success' },
    { label: 'Missed', value: count('Missed'), icon: 'bi bi-calendar-x', color: 'warning' },
    { label: 'Qualified', value: noCutoff ? 'N/A' : count('Qualified'), icon: 'bi bi-award', color: 'success' },
    { label: 'Below Cutoff', value: noCutoff ? 'N/A' : count('Below Cutoff'), icon: 'bi bi-dash-circle', color: 'warning' },
    { label: 'Average Score', value: average, icon: 'bi bi-bar-chart', color: 'info' }
  ]
})

const rows = computed(() => {
  const list = props.exam.results.filter(r => r.student.toLowerCase().includes(search.value.toLowerCase()) &&
    (!status.value || r.status === status.value) && (!qualification.value || r.qualification === qualification.value))
  if (order.value) list.sort((a, b) => {
    if (a.score == null || b.score == null) return Number(a.score == null) - Number(b.score == null)
    return order.value === 'asc' ? a.score - b.score : b.score - a.score
  })
  return list
})

function refresh() {
  emit('refresh')
}

async function toggle(id) {
  opened.value = opened.value === id ? null : id
  activity.value = null
  activityError.value = ''
  if (!opened.value) return
  try {
    const { data } = await getActivity(props.driveId, id)
    if (opened.value === id) activity.value = data
  } catch {
    if (opened.value === id) activityError.value = 'Unable to load activity. Close and retry.'
  }
}

async function applyDecision(note) {
  if (acting.value || props.busy || !eligible.value) return
  acting.value = true
  emit('acting', true)
  try {
    const id = target.value.application_id
    if (rejecting.value) await rejectApplicant(id, note, 'Applied')
    else await shortlistApplicant(id)
    emit('decided', id, rejecting.value ? 'Rejected' : 'Shortlisted')
    toast.success(rejecting.value ? 'Applicant rejected' : 'Applicant shortlisted')
  } catch (err) {
    const reason = err.response?.data?.error
    if (reason === 'already_finalized') toast.error('The application status changed. Review the latest status.')
    else if (reason === 'assessment_incomplete') toast.error('Wait for the assessment result to be released.')
    else toast.error('Could not ' + decision.value.action.toLowerCase() + ' this applicant. Check the current application status.')
  } finally {
    decision.value = null
    acting.value = false
    emit('acting', false)
    refresh()
  }
}
</script>

<style scoped>
.average-score :deep(.stat-card-value) { font-size: var(--text-lg); }
.timeline { max-height: 16rem; }
</style>
