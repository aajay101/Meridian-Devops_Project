<template>
  <div>
    <PageHeader :title="result?.title || 'Assessment Result'"
                :subtitle="result ? result.company + ' · ' + result.drive : ''">
      <template #action>
        <router-link to="/student/dashboard" class="btn btn-outline-secondary">
          <i class="bi bi-arrow-left"></i> Back to Dashboard
        </router-link>
      </template>
    </PageHeader>
    <div v-if="expired" class="alert alert-info" role="status">
      Time has expired. Only successfully saved answers count toward your result.
    </div>
    <div v-if="error" class="alert alert-warning" role="alert">
      {{ error }}
      <button class="btn btn-sm btn-outline-secondary" :disabled="loading" @click="fetchResult">Retry</button>
    </div>
    <div v-if="!result && loading" class="skeleton-card"></div>
    <template v-if="result">
      <SectionCard title="Submission" class="mb-4">
        <template #headerAction><StatusBadge :status="result.status" /></template>
        <div class="d-flex gap-3 flex-wrap">
          <span>{{ result.question_count }} questions</span>
          <span>{{ result.maximum }} total marks</span>
          <span>Submitted {{ formatTime(result.submitted_at, result.timezone) }} ({{ result.timezone }})</span>
          <StatusBadge :status="result.application_status" />
          <RejectionReason v-if="result.application_status === 'Rejected' && result.has_rejection_reason"
                           :key="result.application_id" :application-id="result.application_id" />
        </div>
      </SectionCard>
      <SectionCard v-if="result.pending" title="Result Pending">
        <p>Results available {{ formatTime(result.release_at, result.timezone) }} ({{ result.timezone }})</p>
        <p class="mb-0 text-secondary">
          <i class="bi bi-clock"></i> {{ remaining > 0 ? 'Available in ' + countdown : 'Checking availability…' }}
          You can also return later through Assessment History.
        </p>
      </SectionCard>
      <div v-else class="row g-3">
        <div class="col-md-4">
          <StatCard label="Marks Obtained" :value="result.score + ' / ' + result.maximum" icon="bi bi-journal-check" color="primary" />
        </div>
        <div class="col-md-4">
          <StatCard label="Percentage" :value="result.percentage + '%'" icon="bi bi-bar-chart" color="info" />
        </div>
        <div class="col-md-4">
          <SectionCard title="Qualification"><StatusBadge :status="result.qualification" /></SectionCard>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { formatTime, getResult } from '@/api/assessments'
import { useAuthStore } from '@/stores/auth'
import { removeDraft } from '@/stores/assessmentDraft'
import PageHeader from '@/components/common/PageHeader.vue'
import SectionCard from '@/components/common/SectionCard.vue'
import StatusBadge from '@/components/common/StatusBadge.vue'
import StatCard from '@/components/common/StatCard.vue'
import RejectionReason from './RejectionReason.vue'

const props = defineProps({ examId: String, expired: Boolean, confirmed: Object })
const userId = useAuthStore().user?.user_id
const controller = new AbortController()
const result = ref(null)
const error = ref('')
const loading = ref(false)
const remaining = ref(0)
const countdown = computed(() => {
  const s = remaining.value
  return [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60].map(n => String(n).padStart(2, '0')).join(':')
})
let timer
let disposed = false

function displayResult(data) {
  result.value = data.result
  removeDraft(userId, props.examId)
  if (!result.value.pending) return
  const release = performance.now() + Date.parse(result.value.release_at) - Date.parse(data.server_time)
  function tick() {
    remaining.value = Math.max(0, Math.ceil((release - performance.now()) / 1000))
    timer = setTimeout(remaining.value ? tick : fetchResult, remaining.value ? 1000 : 250)
  }
  tick()
}

async function fetchResult() {
  if (loading.value || disposed) return
  clearTimeout(timer)
  loading.value = true
  error.value = ''
  try {
    const { data } = await getResult(props.examId, controller.signal)
    if (!disposed) displayResult(data)
  } catch (err) {
    if (disposed) return
    const status = err.response?.status
    if (status === 409 && err.response.data.error === 'attempt_in_progress' && props.expired) {
      error.value = 'Finalizing your attempt…'
      timer = setTimeout(fetchResult, 2000)
    } else if (status === 409 && err.response.data.error === 'attempt_in_progress') {
      error.value = 'This attempt is still open. Resume it from your dashboard.'
    } else if (!status || status >= 500) {
      error.value = 'Unable to retrieve your result. Retrying shortly.'
      timer = setTimeout(fetchResult, 10000)
    } else {
      error.value = err.response?.data?.error || 'Result unavailable.'
    }
  } finally {
    loading.value = false
  }
}
onMounted(() => {
  if (props.confirmed) displayResult(props.confirmed)
  else fetchResult()
})
onUnmounted(() => {
  disposed = true
  controller.abort()
  clearTimeout(timer)
})
</script>
