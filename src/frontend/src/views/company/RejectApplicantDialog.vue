<template>
  <ConfirmDialog :show="show" title="Reject Applicant" confirm-text="Reject" confirm-variant="danger"
                 :message="'This permanently rejects ' + student + ' for this drive. The student can view your reason.'"
                 :loading="loading" :confirm-disabled="disabled || !valid"
                 @cancel="!loading && emit('cancel')" @confirm="confirm">
    <label class="form-label w-100 mt-3">
      Rejection reason (required)
      <textarea v-model="note" class="form-control mt-1" rows="4" required
                :maxlength="limit" :disabled="loading"></textarea>
      <span class="form-text">{{ note.length }} / {{ limit }} characters</span>
    </label>
  </ConfirmDialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import ConfirmDialog from '@/components/common/ConfirmDialog.vue'

const props = defineProps({ show: Boolean, student: String, loading: Boolean, disabled: Boolean })
const emit = defineEmits(['confirm', 'cancel'])
const limit = 2000
const note = ref('')
const valid = computed(() => note.value.trim().length > 0 && note.value.length <= limit)
watch(() => props.show, () => { note.value = '' })

function confirm() {
  if (!props.loading && !props.disabled && valid.value) emit('confirm', note.value.trim())
}
</script>
