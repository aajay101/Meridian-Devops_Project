import api from './axios'
import { useAuthStore } from '@/stores/auth'

const drivePath = id => '/api/company/drives/' + id + '/assessment'
const studentPath = '/api/student/assessments'
const examPath = id => studentPath + '/' + id
const upload = { headers: { 'Content-Type': 'multipart/form-data' } }
export const questionTemplate = 'data:text/csv;charset=utf-8,' + encodeURIComponent(
  'question_type,question,option_a,option_b,option_c,option_d,correct_answers,marks\r\n'
)

function options(timeout, signal) {
  return { timeout, signal, headers: { 'X-Assessment-User': useAuthStore().user?.user_id } }
}

export const getAssessment = (id, signal) => api.get(drivePath(id), options(15000, signal))
export const getAssessmentResults = (id, signal) =>
  api.get(drivePath(id) + '/results', options(10000, signal))
export const createAssessment = (id, form) => api.post(drivePath(id), form, upload)
export const editAssessment = (id, form) => api.patch(drivePath(id), form, upload)
export const deleteDraft = id => api.delete(drivePath(id))
export const activateAssessment = id => api.post(drivePath(id) + '/start')
export const getActivity = (id, attempt) => api.get(drivePath(id) + '/attempts/' + attempt + '/activity')

export const getAssessments = () => api.get(studentPath, options(10000))
export const getResult = (id, signal) => api.get(examPath(id) + '/result', options(10000, signal))
export const getExamStatus = (id, signal) => api.get(examPath(id) + '/status', options(8000, signal))
export const startAttempt = (id, signal) => api.post(examPath(id) + '/start', null, options(15000, signal))
export const saveAnswers = (id, { answers, marked, revision }, signal) =>
  api.post(examPath(id) + '/save', { answers, marked, revision }, options(8000, signal))
export const submitAnswers = (id, { answers, marked, revision }, signal) =>
  api.post(examPath(id) + '/submit', { answers, marked, revision }, options(15000, signal))
export const recordEvent = (id, kind, eventId, signal) =>
  api.post(examPath(id) + '/activity', { kind, event_id: eventId }, options(5000, signal))

export const formatTime = (value, timeZone) => value ? new Date(value).toLocaleString('en-US', {
  timeZone,
  month: 'short', day: 'numeric', year: 'numeric', hour: '2-digit', minute: '2-digit', second: '2-digit'
}) : '—'

// Cap the transit estimate so a slow database write or a suspended tab
// cannot move the countdown forward by half the entire wait.
export function localDeadline(endsAt, serverTime, sentAt) {
  const now = performance.now()
  const transit = Math.min(500, (now - sentAt) / 2)
  return now + Date.parse(endsAt) - Date.parse(serverTime) - transit
}

export function remainingSeconds(deadline) {
  return Math.max(0, Math.ceil((deadline - performance.now()) / 1000))
}
