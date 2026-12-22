import { mount, flushPromises } from '@vue/test-utils'
export { default as api } from '@/api/axios'
export const stamp = seconds => new Date(Date.UTC(2032,0,15,4,30,seconds)).toISOString()
export const ok = data => ({ data: { success:true, server_time:stamp(0), ...data } })
export const exam = { id:1, title:'Skills', state:'Active', availability:'Open', company:'Lab',
  drive:'Engineer', maximum:5.5, question_count:2, duration_minutes:30, delay_minutes:0,
  passing_mark:3, scheduled_date:'2032-01-15', timezone:'Asia/Kolkata',
  starts_at:stamp(-3600), ends_at:stamp(1800), closes_at:stamp(50400) }
export const questions = ['MCQ','MSQ'].map((question_type,i) => ({
  id:i+1, question_type, question:['Language?', 'Numbers?'][i], marks:i?3:2.5,
  options:{ A:'First', B:'Second', C:'Third', D:'Fourth' }
}))
export const result = { ...exam, application_id:9, status:'Completed', application_status:'Applied',
  submitted_at:stamp(0), score:3.5, percentage:63.64, qualification:'Qualified' }
export const start = { assessment:exam, questions, user_id:7, attempt_id:8, revision:0, answers:{}, marked:[] }
export const done = { result, assessment_id:1, attempt_id:8, status:'Completed', submitted_at:stamp(0), ends_at:stamp(1800) }
export const tick = async (ms=0) => { await vi.advanceTimersByTimeAsync(ms); await flushPromises() }
export async function render(component, props={}) {
  const view = mount(component,{ props, attachTo: document.body })
  await tick()
  return view
}
export const button = (label, root=document) => [...root.querySelectorAll('button')].find(b => b.textContent.trim()===label)
export const click = async (label, root) => { button(label,root).click(); await tick() }
export const dialog = () => document.querySelector('[aria-modal="true"]')
