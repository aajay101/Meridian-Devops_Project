import View from '@/views/student/DashboardAssessments.vue'
import { api, ok, exam, result, stamp, render, tick, button, click, dialog } from '../helpers'
import { useRouter } from 'vue-router'
test('scheduled, open, resume and weighted history', async () => {
  const item = {...exam,status:'Not Started'}
  api.get.mockResolvedValueOnce(ok({assessments:[{...item,availability:'Scheduled',starts_at:stamp(100)}]}))
    .mockResolvedValueOnce(ok({assessments:[item]}))
    .mockResolvedValue(ok({assessments:[{...item,status:'In Progress'}, {...result,id:2}]}))
  const v = await render(View)
  expect(v.text()).toContain('2032-01-15')
  expect(button('Start Test').disabled).toBe(true)
  await tick(15000)
  await click('Start Test')
  expect(dialog().textContent).toContain('30:00')
  expect(dialog().textContent).toContain('MSQ')
  expect(api.post).not.toHaveBeenCalled()
  await click('Cancel',dialog())
  await tick(15000)
  expect(v.text()).toContain('3.5 / 5.5')
  await click('Resume Test')
  expect(useRouter().push).toHaveBeenCalledWith({name:'StudentExam',params:{id:1}})
})
