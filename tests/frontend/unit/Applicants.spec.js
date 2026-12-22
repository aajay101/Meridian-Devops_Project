import View from '@/views/company/Applicants.vue'
import { api, ok, render, button, click, dialog } from '../helpers'
test.each([false,true])('applicant details remain visible when eligibility is %s',async eligible => {
  api.get.mockImplementation(async url=>ok(url.endsWith('applicants')?{applicants:[
    {application_id:1,status:'Applied',student_name:'Alice',student_email:'alice@example.org',can_shortlist:eligible,can_reject:eligible}
  ]}:{drive:{job_title:'Engineer'}}))
  const v = await render(View)
  expect(v.text()).toContain('alice@example.org')
  for (const label of ['Shortlist','Reject']) expect(Boolean(button(label))).toBe(eligible)
  if (eligible) {
    await click('Reject')
    expect(dialog().querySelector('textarea').required).toBe(true)
  }
})
