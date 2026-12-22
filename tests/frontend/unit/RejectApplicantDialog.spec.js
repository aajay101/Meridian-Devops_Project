import View from '@/views/company/RejectApplicantDialog.vue'
import { render, tick, button, click, dialog } from '../helpers'
test('trimmed required note, limit, busy and cancellation',async () => {
  const v = await render(View,{show:true,student:'Alice'})
  const field = dialog().querySelector('textarea')
  expect(field.required).toBe(true)
  expect(field.maxLength).toBe(2000)
  for (const value of ['','   ','x'.repeat(2001),' Note ']) {
    field.value=value
    field.dispatchEvent(new Event('input'))
    await tick()
    expect(button('Reject').disabled).toBe(value!==' Note ')
  }
  await click('Reject')
  expect(v.emitted('confirm')).toEqual([['Note']])
  await v.setProps({loading:true})
  expect(button('Reject').disabled).toBe(true)
  await v.setProps({loading:false})
  await click('Cancel')
  expect(v.emitted('cancel')).toHaveLength(1)
})
