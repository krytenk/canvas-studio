"""No network, credentials, GPU or cloud storage. Exercise the paid-job boundary."""
import copy,hashlib,json,os,sys,tempfile,types,unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'generation'))
import studio_ai as ai
import studio_modal as transport
import studio_modal_runtime as runtime

class Pending(Exception):pass
class ModalTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.env=patch.dict(os.environ,{'XDG_DATA_HOME':self.temp.name,'MODAL_TOKEN_ID':'offline-test-id','MODAL_TOKEN_SECRET':'offline-test-secret'});self.env.start();self.addCleanup(self.env.stop)
  transport.write(transport.root()/'connections.json',{'modal_enabled':'true','modal_budget_usd':'20','modal_credit_month':transport.month()})
  self.request={'document_id':'test-document','model_id':'SG161222/RealVisXL_V5.0','prompt':'An adult fashion editorial, evening dress, full coverage','compute':'modal'}
  self.spec=ai.spec(self.request);self.folder=Path(self.temp.name)/'job';self.folder.mkdir()
  self.call=Mock(object_id='fc-test-call');self.prep=Mock(object_id='fc-prepare-call');self.prep_function=Mock();self.prep_function.spawn.return_value=self.prep
  self.modal=types.SimpleNamespace(Function=Mock(),FunctionCall=Mock(),exception=types.SimpleNamespace(TimeoutError=Pending))
  self.gpu_function=self.modal.Function.from_name.return_value;self.gpu_function.spawn.return_value=self.call
  self.modal.Function.from_name.side_effect=lambda app,name:self.prep_function if name=='prepare_weights' else self.gpu_function
  self.modal.FunctionCall.from_id.side_effect=lambda id:self.prep if id=='fc-prepare-call' else self.call
  self.modal.FunctionCall.from_id.return_value=self.call
  self.sdk=patch.object(transport,'sdk',return_value=self.modal);self.sdk.start();self.addCleanup(self.sdk.stop)
 def result(self,run_id):
  data=transport.record(run_id,'test-document');content=b'PNG output fixture'
  return {'nonce':data['nonce'],'content':content,'receipt':{'model':self.spec['model'],'output_sha256':hashlib.sha256(content).hexdigest()}}
 def submit(self):
  run=transport.submit(self.spec,self.folder,'test-document',lambda _:None);transport.start_gpu(run,'test-document');return run
 def test_poll_and_resume_do_not_submit_twice(self):
  run=self.submit();self.call.get.side_effect=[Pending(),self.result(run)]
  out=transport.create({**self.request,'run_id':run},self.folder,ai.spec,lambda _:None)
  self.assertEqual(out['compute'],'modal');self.assertTrue((self.folder/'frame.png').is_file())
  self.modal.Function.from_name.return_value.spawn.assert_called_once()
  self.assertEqual(transport.record(run,'test-document')['state'],'complete')
 def test_repeat_submission_uses_the_same_local_intent(self):
  self.assertEqual(self.submit(),self.submit());self.modal.Function.from_name.return_value.spawn.assert_called_once()
 def test_ambiguous_submission_blocks_new_gpu_jobs(self):
  self.modal.Function.from_name.return_value.spawn.side_effect=TimeoutError('response lost')
  with self.assertRaisesRegex(ValueError,'not confirmed'):self.submit()
  other=Path(self.temp.name)/'other';other.mkdir()
  with self.assertRaisesRegex(ValueError,'needs attention'):transport.submit(self.spec,other,'another-document',lambda _:None)
  self.modal.Function.from_name.return_value.spawn.assert_called_once()
 def test_wrong_document_cannot_poll_or_cancel(self):
  run=self.submit()
  with self.assertRaisesRegex(ValueError,'another document'):transport.cancel(run,'someone-else')
  self.modal.FunctionCall.from_id.assert_not_called()
 def test_zero_or_stale_budget_never_calls_modal(self):
  for changes in [{'modal_budget_usd':'0'},{'modal_credit_month':'2000-01'},{'modal_enabled':'false'},{'modal_budget_usd':'nan'},{'modal_budget_usd':'26'}]:
   current={'modal_enabled':'true','modal_budget_usd':'20','modal_credit_month':transport.month(),**changes};transport.write(transport.root()/'connections.json',current)
   with self.assertRaises(ValueError):self.submit()
  self.modal.Function.from_name.assert_not_called()
 def test_active_job_and_conservative_total_reservations(self):
  run=self.submit();data=transport.record(run,'test-document')
  with self.assertRaisesRegex(ValueError,'needs attention'):transport.reserve('run-'+'b'*24,'other',self.spec)
  data.update(state='complete',reserved_usd=20);transport.write(transport.record_path(run),data)
  with self.assertRaisesRegex(ValueError,'reserved'):transport.reserve('run-'+'b'*24,'other',self.spec)
 def test_credit_status_accepts_reviewed_23_and_explains_zero_allowance(self):
  transport.write(transport.root()/'connections.json',{'modal_enabled':'true','modal_budget_usd':'23','modal_credit_month':transport.month()})
  status=transport.credit_status();self.assertTrue(status['ready']);self.assertEqual(status['available_usd'],23)
  transport.write(transport.root()/'connections.json',{'modal_enabled':'true','modal_budget_usd':'0','modal_credit_month':transport.month()})
  self.assertIn('does not buy credits',transport.credit_status()['reason']);self.modal.Function.from_name.assert_not_called()
 def test_batch_revision_is_checked_before_any_cloud_submission(self):
  with self.assertRaisesRegex(ValueError,'revision changed'):ai.spec({**self.request,'expected_model_revision':'different'})
  self.modal.Function.from_name.assert_not_called()
 def test_hash_revision_nonce_and_empty_result_are_rejected(self):
  run=self.submit();data=transport.record(run,'test-document')
  for bad in ['hash','model','nonce','empty']:
   value=copy.deepcopy(self.result(run))
   if bad=='hash':value['content']+=b'tampered'
   elif bad=='model':value['receipt']['model']['revision']='a'*40
   elif bad=='nonce':value['nonce']='different'
   else:value['content']=b''
   with self.assertRaises(ValueError):transport.verify_result(value,data,self.folder)
  self.assertFalse((self.folder/'frame.png').exists())
 def test_cancel_terminates_remote_container_and_keeps_allowance(self):
  run=self.submit();transport.cancel(run,'test-document')
  self.call.cancel.assert_called_once_with(terminate_containers=True)
  self.assertEqual(transport.record(run,'test-document')['reserved_usd'],2.5)
 def test_payload_paths_are_portable_and_all_references_are_preserved(self):
  model=copy.deepcopy(next(m for m in ai.catalog()['models'] if m['pipeline']=='WanVACEPipeline'))
  spec={**self.spec,'model':model,'frames':9,'fps':8,'references':[]}
  for i in range(2):
   p=Path(self.temp.name)/f'private-reference-{i}.png';p.write_bytes(bytes([i+1])*5)
   spec['references'].append({'path':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
  run=transport.submit(spec,self.folder,'test-document',lambda _:None);transport.start_gpu(run,'test-document')
  sent,payloads,_=self.modal.Function.from_name.return_value.spawn.call_args.args
  self.assertEqual(len(payloads),2);self.assertTrue(all(not str(r['path']).startswith(self.temp.name) for r in sent['references']))
 def test_runtime_rejects_missing_or_modified_reference_set(self):
  spec=copy.deepcopy(self.spec);spec['references']=[{'path':'reference.png','sha256':'a'*64}]
  spec['model']=copy.deepcopy(next(m for m in ai.catalog()['models'] if m['pipeline']=='Flux2KleinPipeline'))
  with self.assertRaisesRegex(ValueError,'incomplete'):runtime.infer_remote(spec,[],'b'*32)
  with self.assertRaisesRegex(ValueError,'integrity'):runtime.infer_remote(spec,[b'wrong'],'b'*32)
 def test_modal_gpu_selection_targets_larger_single_gpu_memory(self):
  self.assertEqual(transport.gpu_for({'vram_gb':24}),'l40s')
  self.assertEqual(transport.gpu_for({'vram_gb':48}),'a10080')
  self.assertEqual(transport.gpu_for({'modal_gpu':'h100','vram_gb':80}),'h100')
 def test_large_video_presets_cover_verified_original_weight_sizes(self):
  for id in ('Wan-AI/Wan2.2-T2V-A14B-Diffusers','Wan-AI/Wan2.2-I2V-A14B-Diffusers'):
   request={**self.request,'model_id':id}
   if 'I2V' in id:
    p=Path(self.temp.name)/'input.png';p.write_bytes(b'reference fixture');request['reference']=str(p)
   spec=ai.spec(request)
   self.assertGreaterEqual(spec['download_limit_gb'],118)
   ai.validate(spec)
 def test_authentication_failure_releases_only_an_unsubmitted_reservation(self):
  class AuthError(Exception):pass
  self.modal.exception.AuthError=AuthError
  self.prep_function.spawn.side_effect=AuthError('not signed in')
  with self.assertRaisesRegex(ValueError,'no GPU job was submitted'):transport.submit(self.spec,self.folder,'test-document',lambda _:None)
  rows=[json.loads(p.read_text()) for p in (transport.root()/'runs').glob('run-*.json')]
  self.assertEqual(rows[0]['state'],'not_submitted');self.assertEqual(rows[0]['reserved_usd'],0)
  self.assertFalse((self.folder/'modal-intent.json').exists())
 def test_cpu_preparation_precedes_gpu_and_receives_no_user_content(self):
  self.prep.get.return_value={'cache_key':transport.weight_key(self.spec)}
  # The result helper binds the dynamically created run nonce.
  self.call.get.side_effect=lambda timeout:self.result(next((transport.root()/'runs').glob('run-*.json')).stem)
  transport.create(self.request,self.folder,ai.spec,lambda _:None)
  sent=self.prep_function.spawn.call_args.args[0]
  self.assertEqual(set(sent),{'model','precision','download_limit_gb'})
  self.prep.get.assert_called_once();self.gpu_function.spawn.assert_called_once()
 def test_wrong_prepared_model_never_allocates_gpu(self):
  self.prep.get.return_value={'cache_key':'wrong'}
  with self.assertRaisesRegex(ValueError,'no GPU'):transport.create(self.request,self.folder,ai.spec,lambda _:None)
  self.gpu_function.spawn.assert_not_called()
 def test_pending_preparation_resumes_without_another_cpu_job(self):
  run=transport.submit(self.spec,self.folder,'test-document',lambda _:None)
  self.prep.get.side_effect=[Pending(),{'cache_key':transport.weight_key(self.spec)}];self.call.get.return_value=self.result(run)
  transport.create({**self.request,'run_id':run},self.folder,ai.spec,lambda _:None)
  self.prep_function.spawn.assert_called_once();self.gpu_function.spawn.assert_called_once()
 def test_cancel_during_cpu_preparation_never_starts_gpu(self):
  run=transport.submit(self.spec,self.folder,'test-document',lambda _:None);transport.cancel(run,'test-document')
  self.prep.cancel.assert_called_once_with(terminate_containers=True);self.gpu_function.spawn.assert_not_called()
 def test_only_verified_completed_calls_release_provisional_allowance(self):
  row={'state':'complete','call_id':'known','reserved_usd':2.5,'created_at':100,'completed_at':150}
  self.assertEqual(transport.allowance_charge(row),.28)
  for change in ({'state':'running'},{'state':'cancelled'},{'state':'unconfirmed'},{'call_id':None},{'completed_at':float('nan')},{'completed_at':99},{'reserved_usd':float('nan')},{'reserved_usd':'invalid'}):self.assertEqual(transport.allowance_charge({**row,**change}),2.5)
  self.assertEqual(transport.allowance_charge({**row,'completed_at':10000}),2.5)
 def test_completed_short_calls_do_not_permanently_exhaust_the_allowance(self):
  transport.write(transport.root()/'connections.json',{'modal_enabled':'true','modal_budget_usd':'5','modal_credit_month':transport.month()})
  for digit in ('a','b'):
   data={'compute':'modal','state':'complete','call_id':'known','document_id':'older','reserved_usd':2.5,'created_at':100,'completed_at':150,'credit_month':transport.month()}
   transport.write(transport.record_path('run-'+digit*24),data)
  new=transport.reserve('run-'+'c'*24,'test-document',self.spec)
  self.assertEqual(new['reserved_usd'],2.5)
 def test_invalid_reference_is_rejected_before_reservation_or_upload(self):
  spec=copy.deepcopy(self.spec);spec['model']=copy.deepcopy(next(m for m in ai.catalog()['models'] if m['pipeline']=='Flux2KleinPipeline'))
  spec['references']=[{'path':str(Path(self.temp.name)/'missing.png'),'sha256':'a'*64}]
  with self.assertRaisesRegex(ValueError,'missing'):transport.submit(spec,self.folder,'test-document',lambda _:None)
  self.assertEqual(list((transport.root()/'runs').glob('run-*.json')),[]);self.modal.Function.from_name.assert_not_called()

if __name__=='__main__':unittest.main(verbosity=2)
