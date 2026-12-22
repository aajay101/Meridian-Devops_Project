import View from '@/views/student/AssessmentResult.vue'
import { api, ok, exam, result, stamp, render, tick } from '../helpers'
test('pending result counts down then reveals weighted grade and reason control', async () => {
  api.get.mockResolvedValueOnce(ok({result:{...exam,status:'Completed',application_status:'Applied',
    qualification:'Pending',pending:true,release_at:stamp(2)}}))
    .mockResolvedValue(ok({result:{...result,application_status:'Rejected',has_rejection_reason:true}}))
  const v = await render(View,{examId:'1'})
  expect(v.text()).toContain('00:00:02')
  expect(v.text()).not.toContain('Qualified')
  await tick(2500)
  for (const text of ['3.5 / 5.5','63.64%','Qualified','Rejected','View rejection reason']) expect(v.text()).toContain(text)
})
