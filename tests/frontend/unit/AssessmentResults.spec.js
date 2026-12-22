import View from '@/views/company/AssessmentResults.vue'
import { api, ok, exam, result, render, tick, button, click, dialog } from '../helpers'
const rows = [{...result,student:'Alice',can_shortlist:true},
  {...result,application_id:10,student:'Bob',score:1,qualification:'Below Cutoff',can_shortlist:true}]
const props = {driveId:1,exam:{...exam,results:rows,average_score:2.25}}

test('statistics, sort, filter and search preserve applicant details',async () => {
  const v = await render(View,props)
  expect(v.text()).toContain('2.25 / 5.5')
  for (const label of ['Qualified: 1', 'Below Cutoff: 1', 'Completed: 2']) {
    expect(v.find(`[aria-label="${label}"]`).exists()).toBe(true)
  }
  await v.get('[aria-label="Sort by marks"]').setValue('asc')
  expect(v.get('tbody tr').text()).toContain('Bob')
  await v.get('[aria-label=Qualification]').setValue('Qualified')
  expect(v.text()).not.toContain('Bob')
  await v.get('[type=search]').setValue('Bob')
  expect(v.text()).toContain('No matching applicants')
})

test.each(['Not Started','In Progress','Missed','Completed'])('no decisions for unavailable %s',async status=>{
  const v = await render(View,{...props,exam:{...exam,results:[{...rows[0],status,can_shortlist:false}]}})
  expect(v.text()).toContain('Alice')
  expect(button('Shortlist')).toBeUndefined()
  expect(button('Reject')).toBeUndefined()
})

test.each([[0,'Shortlist'],[0,'Reject'],[1,'Shortlist'],[1,'Reject']])('manual decision row %i %s',async (index,label)=>{
  api.post.mockResolvedValue(ok({}))
  const v = await render(View,props)
  await click(label,v.findAll('tbody tr')[index].element)
  if (label==='Reject') {
    const field = dialog().querySelector('textarea')
    field.value=' Reason '
    field.dispatchEvent(new Event('input'))
    await tick()
  }
  await click(label,dialog())
  expect(api.post.mock.calls[0][0]).toBe('/api/company/application/'+rows[index].application_id+'/'+label.toLowerCase())
  if(label==='Reject') expect(api.post.mock.calls[0][1].remarks).toBe('Reason')
  expect(v.emitted('refresh')).toHaveLength(1)
})
