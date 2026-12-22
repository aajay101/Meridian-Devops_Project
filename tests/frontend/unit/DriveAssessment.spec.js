import View from '@/views/company/DriveAssessment.vue'
import { api, ok, exam, questions, result, render, tick, click, dialog } from '../helpers'
const draft = {...exam,state:'Draft',availability:'Draft',questions:questions.map(q=>({...q,correct_answers:['A']})),applicant_count:2}

test('required upload, exact template and creation payload',async () => {
  api.get.mockResolvedValueOnce(ok({assessment:null,timezone:exam.timezone})).mockResolvedValue(ok({assessment:draft}))
  api.post.mockResolvedValue(ok({}))
  const v = await render(View,{driveId:1})
  expect(decodeURIComponent(v.get('a[download]').attributes('href').split(',')[1]).trim()).toBe(
    'question_type,question,option_a,option_b,option_c,option_d,correct_answers,marks')
  for (const name of ['title','questions','scheduled_date','duration_minutes','delay_minutes'])
    expect(v.get('[name='+name+']').element.required).toBe(true)
  await v.get('[name=title]').setValue('Skills')
  await v.get('[name=scheduled_date]').setValue(exam.scheduled_date)
  const file = new File(['sample'],'questions.csv',{type:'text/csv'})
  const Native = FormData
  vi.stubGlobal('FormData',class extends Native {
    constructor(form) { super(form); this.set('questions',file) }
  })
  try {
    await v.get('form').trigger('submit')
    await tick()
    const payload = api.post.mock.calls[0][1]
    expect(payload.get('title')).toBe('Skills')
    expect(payload.get('questions').name).toBe('questions.csv')
    expect(v.text()).toContain('5.5 marks')
  } finally { vi.unstubAllGlobals() }
})

test('draft preview, update and publish',async () => {
  api.get.mockResolvedValue(ok({assessment:draft}))
  api.patch.mockResolvedValue(ok({}))
  api.post.mockResolvedValue(ok({}))
  const v = await render(View,{driveId:1})
  expect(v.text()).toContain('2.5 marks')
  await click('Edit Draft')
  expect(v.get('[name=title]').element.value).toBe('Skills')
  await v.get('[name=title]').setValue('Edited')
  await click('Save Changes')
  expect(api.patch.mock.calls[0][1].get('title')).toBe('Edited')
  await click('Publish Assessment')
  await click('Publish',dialog())
  expect(api.post).toHaveBeenCalledWith('/api/company/drives/1/assessment/start')
})

test('poll retains search',async () => {
  const row = {...result,student:'Alice',can_shortlist:true}
  api.get.mockResolvedValue(ok({assessment:{...exam,questions:[],results:[row]}}))
  const v = await render(View,{driveId:1})
  await v.get('input[type=search]').setValue('Bob')
  await tick(20000)
  expect(api.get.mock.calls.at(-1)[0]).toContain('/results')
  expect(v.get('input[type=search]').element.value).toBe('Bob')
  expect(v.text()).toContain('No matching applicants')
})
