import View from '@/views/student/ApplicationHistory.vue'
import { api, ok, render, click, dialog } from '../helpers'
test('only rejected records with notes offer a popup and retain offer statuses',async () => {
  const rows = [{application_id:1,status:'Rejected',has_rejection_reason:true},
    {application_id:2,status:'Rejected',has_rejection_reason:false},
    {application_id:3,status:'Selected',offer_status:'Accepted'}]
  api.get.mockResolvedValueOnce(ok({applications:rows,placement_history:rows})).mockResolvedValue(ok({reason:'Private explanation'}))
  const v = await render(View)
  const records = v.findAll('tbody tr')
  expect(records[0].text()).toContain('View rejection reason')
  expect(records[1].text()).not.toContain('View rejection reason')
  expect(records[2].text()).toContain('Accepted')
  await click('View rejection reason')
  expect(dialog().textContent).toContain('Private explanation')
  expect(records[0].text()).not.toContain('Private explanation')
  await click('Close',dialog())
  expect(dialog()).toBeNull()
})
