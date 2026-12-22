<template>
  <button type="button" class="btn btn-sm btn-outline-secondary" aria-haspopup="dialog" @click="open">
    View rejection reason
  </button>
  <ConfirmDialog :show="visible" title="Rejection reason" cancel-text="Close"
                 :show-confirm="!!error" confirm-text="Retry" @cancel="close" @confirm="loadReason">
    <div v-if="loading" class="small text-secondary" role="status">
      <span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>Loading…
    </div>
    <div v-else-if="error" class="small text-danger" role="alert">{{ error }}</div>
    <div v-else class="reason" tabindex="0">{{ reason }}</div>
  </ConfirmDialog>
</template>

<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import { getRejectionReason } from '@/api/student'
import ConfirmDialog from '@/components/common/ConfirmDialog.vue'
import { useAuthStore } from '@/stores/auth'

const props = defineProps({ applicationId: { type: Number, required: true } })
const auth = useAuthStore()
const visible = ref(false)
let request
const reason = ref('')
const loading = ref(false)
const error = ref('')

function open() {
  if (visible.value) return
  visible.value = true
  loadReason()
}

function close() {
  request?.abort()
  request = null
  visible.value = false
  loading.value = false
  reason.value = ''
  error.value = ''
}

async function loadReason() {
  if (loading.value || !visible.value) return
  const controller = new AbortController()
  request = controller
  loading.value = true
  error.value = ''
  try {
    const { data } = await getRejectionReason(props.applicationId, controller.signal)
    if (!controller.signal.aborted) reason.value = data.reason
  } catch {
    if (!controller.signal.aborted) error.value = 'Could not load the rejection reason. Please try again.'
  } finally {
    if (request === controller) {
      request = null
      loading.value = false
    }
  }
}

watch([() => props.applicationId, () => auth.user?.user_id], close, { flush: 'sync' })
onBeforeUnmount(close)
</script>

<style scoped>
.reason { white-space: pre-wrap; overflow-wrap: anywhere; line-height: 1.6; }
</style>
