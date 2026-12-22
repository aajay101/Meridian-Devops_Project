import View from '@/views/student/StudentExam.vue'
import { api, ok, exam, questions, start, done, stamp, render, tick, button, click, dialog } from '../helpers'
import { useAuthStore } from '@/stores/auth'
import { onBeforeRouteLeave } from 'vue-router'

// StudentExam edits the answer map it receives. Each HTTP response needs its own copy.
const startResponse = data => ok(structuredClone(data))
const draftKey = 'meridian:assessment:draft:7:1'
const firstAnswer = 'input[name="answer"][type="radio"]'

async function chooseA(view) {
  const radio = view.get(firstAnswer)
  expect(radio.element.closest('label').textContent).toContain('A.')
  expect(radio.element.checked).toBe(false)
  await radio.setValue(true)
  await tick()
  expect(api.post.mock.calls.at(-1)[0]).toBe('/api/student/assessments/1/save')
  expect(api.post.mock.calls.at(-1)[1]).toMatchObject({ answers: { 1: ['A'] }, revision: 0 })
}

async function open(data=start) {
  api.post.mockResolvedValueOnce(startResponse(data)).mockResolvedValue(ok({revision:1}))
  return render(View)
}

test('selection, review, navigation, clear and final confirmation', async () => {
  const v = await open()
  expect(button('Submit Test')).toBeUndefined()
  expect(button('Previous').disabled).toBe(true)
  expect(button('1').classList.contains('btn-outline-secondary')).toBe(true)
  await v.get('input[type=radio]').setValue()
  await tick()
  expect(button('1').classList.contains('btn-success')).toBe(true)
  expect(v.text()).toContain('Saved')
  await click('Mark for review')
  expect(button('1').classList.contains('marked-question')).toBe(true)
  expect(v.get('input[type=radio]').element.checked).toBe(true)
  expect(api.post.mock.calls.at(-1)[1]).toMatchObject({marked:[1],answers:{1:['A']}})
  await click('Marked for review · Unmark')
  await click('Clear answer')
  expect(v.get('input[type=radio]').element.checked).toBe(false)
  await click('Next')
  for (const option of v.findAll('input[type=checkbox]').slice(0,2)) await option.setValue()
  await tick()
  expect(api.post.mock.calls.at(-1)[1].answers[2]).toEqual(['A','B'])
  await click('Previous')
  await click('Next')
  await click('Submit Test')
  expect(dialog().textContent).toContain('1 unanswered')
  await click('Cancel',dialog())
  expect(dialog()).toBeNull()
})

test('server timer turns red then waits for authoritative expiry and retries', async () => {
  const v = await open({...start,assessment:{...exam,ends_at:stamp(301)}})
  expect(v.get('[role=timer]').text()).toContain('5:01')
  await tick(1000)
  expect(v.get('[role=timer]').classes()).toContain('text-danger')
  api.get.mockRejectedValue(new Error('offline'))
  api.post.mockRejectedValue(new Error('offline'))
  await chooseA(v)
  await tick(304000)
  expect(button('Retry Examination Status')).toBeTruthy()
  expect(sessionStorage.length).toBe(1)
  expect(v.find('input').exists()).toBe(false)
  api.get.mockResolvedValueOnce(ok({...exam,assessment_id:1,attempt_id:8,status:'In Progress',ends_at:stamp(3)}))
  await click('Retry Examination Status')
  expect(v.get('input').element.disabled).toBe(false)
  api.get.mockResolvedValue(ok(done))
  await tick(4000)
  expect(v.text()).toContain('3.5 / 5.5')
  expect(sessionStorage.length).toBe(0)
})

test('lost submit response recovers without a duplicate attempt', async () => {
  const v = await open({...start,questions:questions.slice(0,1)})
  api.post.mockRejectedValueOnce(new Error('lost'))
  api.get.mockResolvedValue(ok(done))
  await click('Submit Test')
  await click('Submit Test',dialog())
  expect(v.text()).toContain('Qualified')
  expect(api.post.mock.calls.map(c=>c[0])).toEqual(['/api/student/assessments/1/start','/api/student/assessments/1/submit'])
})

test('failed save retries, warns, survives remount and reconnects', async () => {
  const v = await open()
  api.post.mockRejectedValue(new Error('offline'))
  await chooseA(v)
  await tick(8000)
  expect(api.post.mock.calls.filter(c=>c[0].endsWith('/save'))).toHaveLength(4)
  const pending = onBeforeRouteLeave.mock.calls[0][0]()
  await tick()
  await click('Stay on Exam',dialog())
  expect(await pending).toBe(false)
  v.unmount()
  expect(sessionStorage.length).toBe(1)
  api.post.mockResolvedValueOnce(startResponse(start))
  const restored = await render(View)
  expect(restored.get(firstAnswer).element.checked).toBe(true)
  expect(JSON.parse(sessionStorage.getItem(draftKey)).answers).toEqual({1:['A']})
  // Exhaust automatic retries so only the online event can restart this save.
  await tick(8000)
  expect(button('Retry save')).toBeTruthy()
  api.post.mockClear().mockResolvedValue(ok({revision:1}))
  api.get.mockResolvedValue(ok({attempt_id:8,status:'In Progress'}))
  window.dispatchEvent(new Event('online'))
  await tick(350)
  expect(api.post).toHaveBeenCalledTimes(1)
  expect(api.post.mock.calls[0][0]).toBe('/api/student/assessments/1/save')
  expect(api.post.mock.calls[0][1]).toMatchObject({revision:0,answers:{1:['A']}})
  expect(restored.text()).toContain('Saved')
  expect(sessionStorage.length).toBe(0)
})

test('revision conflict requires a choice and review', async () => {
  const v = await open()
  api.post.mockRejectedValueOnce({response:{status:409,data:{error:'stale_answers',answers:{1:['B']},marked:[],revision:2}}})
  await chooseA(v)
  expect(v.text()).toContain('Latest saved')
  expect(button('Apply choices and review').disabled).toBe(true)
  await v.get('input[name="choice-1"][value="local"]').setValue(true)
  api.post.mockResolvedValueOnce(ok({revision:3}))
  await click('Apply choices and review')
  expect(api.post.mock.calls.at(-1)[1]).toMatchObject({revision:2,answers:{1:['A']}})
  expect(v.text()).toContain('I have reviewed')
})

test('focus logs once and listeners and timers stop after unmount', async () => {
  const v = await open()
  window.dispatchEvent(new Event('blur'))
  await tick()
  expect(api.post.mock.calls.at(-1)[1].kind).toBe('blur')
  v.unmount()
  api.post.mockClear()
  window.dispatchEvent(new Event('blur'))
  await tick(50000)
  expect(api.post).not.toHaveBeenCalled()
  expect(api.get).not.toHaveBeenCalled()
})

test('account change removes the previous unsaved draft', async () => {
  const v = await open()
  api.post.mockRejectedValue(new Error('offline'))
  await chooseA(v)
  expect(sessionStorage.length).toBe(1)
  expect(JSON.parse(sessionStorage.getItem(draftKey))).toMatchObject({
    userId:7, examId:'1', attemptId:8, revision:0, answers:{1:['A']}
  })
  useAuthStore().user = { user_id:8 }
  await tick()
  expect(sessionStorage.length).toBe(0)
  expect(v.text()).not.toContain('Language?')
})

test('online event resumes a paused save without resetting revision',async () => {
  await open()
  api.post.mockRejectedValue(new Error('offline'))
  await click('Mark for review')
  await tick(8000)
  expect(button('Retry save')).toBeTruthy()
  api.post.mockResolvedValue(ok({revision:1}))
  api.get.mockResolvedValue(ok({attempt_id:8,status:'In Progress'}))
  window.dispatchEvent(new Event('online'))
  await tick(350)
  expect(api.post.mock.calls.at(-1)[1]).toMatchObject({revision:0,marked:[1]})
  expect(sessionStorage.length).toBe(0)
})
