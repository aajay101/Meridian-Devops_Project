import View from '@/views/student/RejectionReason.vue'
import { api, ok, render, tick, click, dialog } from '../helpers'
import { useAuthStore } from '@/stores/auth'
test('lazy popup, failure, retry, plain text, X and account change',async () => {
  let resolve
  api.get.mockReturnValueOnce(new Promise(r=>{resolve=r})).mockRejectedValueOnce(new Error('lost'))
    .mockResolvedValue(ok({reason:'<b>literal</b>'+'x'.repeat(1800)}))
  const v = await render(View,{applicationId:2})
  expect(api.get).not.toHaveBeenCalled()
  await click('View rejection reason')
  expect(dialog().textContent).toContain('Loading')
  dialog().querySelector('[aria-label=Close]').click()
  await tick()
  resolve(ok({reason:'old'}))
  await tick()
  expect(dialog()).toBeNull()
  await click('View rejection reason')
  expect(dialog().textContent).toContain('Could not load')
  await click('Retry')
  expect(dialog().querySelector('b')).toBeNull()
  expect(dialog().textContent).toContain('<b>literal</b>')
  expect(v.text()).not.toContain('literal')
  useAuthStore().user = {user_id:9}
  await tick()
  expect(dialog()).toBeNull()
  expect(document.body.textContent).not.toContain('literal')
})
