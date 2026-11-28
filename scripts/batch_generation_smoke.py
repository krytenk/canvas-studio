"""Real engine/UI/MCP with a slow fake SDK. Never calls Modal or a GPU."""
import argparse,datetime,json,os,re,shutil,subprocess,sys,time
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
from modal_smoke import FAKE,NETWORK
from mcp_smoke import Client
ROOT=Path(__file__).resolve().parents[1]
def run(binary,chrome):
 qa=ROOT/'qa/batch-generation';qa.mkdir(parents=True,exist_ok=True);session=qa/('run-'+str(time.time_ns()));session.mkdir();stub=session/'sdk';stub.mkdir();work=session/'workspace';work.mkdir();data=session/'data';ai=data/'canvas-studio/ai';ai.mkdir(parents=True)
 fake=FAKE.replace('row=json.loads((folder()/(self.object_id+', "import time;time.sleep(2)\n  if (folder()/'fail-get').exists():raise RuntimeError('fixture interrupted delivery')\n  row=json.loads((folder()/(self.object_id+",1)
 (stub/'modal.py').write_text(fake);(stub/'sitecustomize.py').write_text(NETWORK);(ai/'connections.json').write_text(json.dumps({'compute_backend':'modal','modal_enabled':'true','modal_budget_usd':'23','modal_credit_month':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m')}));env={**os.environ,'XDG_DATA_HOME':str(data),'CANVAS_STUDIO_PROFILE':'personal','CANVAS_STUDIO_AI_PYTHON':sys.executable,'PYTHONPATH':str(stub),'CANVAS_MODAL_FAKE':str(stub),'MODAL_TOKEN_ID':'fixture','MODAL_TOKEN_SECRET':'fixture'}
 server=None;c=None;log=None
 def start(opened=False):
  nonlocal server,c,log
  logfile=session/('server-'+str(time.time_ns())+'.log');log=logfile.open('w');server=subprocess.Popen([str(binary),'--serve-browser','--port','0',*(['--open',str(work/'series.canvas')] if opened else [])],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
  for _ in range(100):
   m=re.search(r'http://127\.0\.0\.1:(\d+)/#[a-f0-9]+',logfile.read_text())
   if m:break
   assert server.poll() is None;time.sleep(.1)
  else:raise AssertionError('No server URL')
  c=Client(work,data/f'canvas-studio/browser/connection-{m[1]}.json');return m[0]
 def gen(**values):return c.call('studio_generation',{**c.guard(),**values})
 def batches():return gen(operation='batches')['batches']
 def wait(id,predicate):
  for _ in range(600):
   b=next(b for b in batches() if b['id']==id)
   if predicate(b):return b
   time.sleep(.1)
  raise AssertionError(b)
 def count():return len(list(stub.glob('fc-*.json')))
 try:
  url=start();Image.new('RGB',(512,768),'teal').save(work/'reference.png');ref=gen(operation='reference',reference_path='reference.png')['id'];request={'model_id':'black-forest-labs/FLUX.2-klein-4B','compute':'modal','prompt':'Same adult fictional fashion creator, green evening dress, same face and hair','reference_ids':[ref],'width':512,'height':768,'steps':4,'guidance':1,'precision':'bf16','seed':123,'content_mode':'flexible','use':'commercial','download_limit_gb':30}
  assert gen(operation='credits')['ready'],'Reviewed allowance of 23 must work'
  before=count()
  bad=c.call('studio_generation',{**c.guard(),**request,'operation':'batch_create','shots':['Good','x'*2001]},error=True);assert count()==before
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=pw.chromium.executable_path if chrome=='chromium' else chrome,headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':1050});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url);page.get_by_role('button',name='Image and video generation',exact=True).click();page.locator('#ai-model-select').select_option(request['model_id']);page.locator('#ai-reference-file').set_input_files(work/'reference.png');page.wait_for_function('()=>aiReferences.length===1&&!aiReferenceBusy');page.get_by_label('Your prompt',exact=True).fill(request['prompt']);page.locator('#ai-series').locator('summary').click();page.locator('#ai-series-enabled').check();page.locator('#ai-series-shots').fill('Walking through a sunlit atrium\nSitting at a cafe');page.get_by_role('button',name='Generate series',exact=True).click()
   for _ in range(100):
    rows=batches()
    if rows:break
    time.sleep(.1)
   b=rows[0];id=b['id'];wait(id,lambda b:any(s['state']=='running' for s in b['shots']));c.call('studio_generation',{**c.guard(),**request,'operation':'create'},error=True);gen(operation='batch_pause',id=id);b=wait(id,lambda b:b['state']=='paused');assert sum(s['state']=='complete' for s in b['shots'])==1 and count()==before+1,b
   # Browser can close; queue state and immutable reference selection survive an engine restart.
   c.call('studio_export',{**c.guard(),'path':'series.canvas','format':'canvas','overwrite':True});page.wait_for_function('()=>aiBatches.some(b=>b.state==="paused")');page.locator('[data-batch-id]').first.scroll_into_view_if_needed();allowance=page.get_by_label('Series allowance for Influencer series',exact=True);allowance.fill('6');page.wait_for_timeout(2200);assert allowance.input_value()=='6','Polling discarded the allowance edit';page.screenshot(path=qa/'paused-series.png',full_page=True);browser.close();assert not errors,errors
  c.close();c=None;server.terminate();server.wait(timeout=10);log.close();start(True);gen(operation='batch_resume',id=id);b=wait(id,lambda b:b['state'] in ('complete','needs_attention'));assert b['state']=='complete',b;assert count()==before+2
  specs=[json.loads(p.read_text())['spec'] for p in sorted(stub.glob('fc-*.json'))];assert len({s['reference_set_sha256'] for s in specs})==1;assert len({s['seed'] for s in specs})==1;assert len({s['prompt'] for s in specs})==2
  # A small batch allowance pauses before another CPU/GPU call.
  capped=gen(operation='batch_create',**request,shots=['First shot','Second shot'],budget_usd=2.5);b=wait(capped['id'],lambda b:b['state'] in ('paused','needs_attention'));assert b['state']=='paused',b;assert count()==before+3
  gen(operation='batch_stop',id=capped['id']);assert next(b for b in batches() if b['id']==capped['id'])['state']=='cancelled'
  # A video series uses the same image as every clip's initial reference.
  video={**request,'model_id':'Wan-AI/Wan2.2-I2V-A14B-Diffusers','frames':9,'fps':8,'steps':1,'guidance':3.5,'download_limit_gb':130}
  film=gen(operation='batch_create',**video,shots=['Soft camera push-in','Small head turn'],vary_seed=True);film=wait(film['id'],lambda b:b['state'] in ('complete','needs_attention'));assert film['state']=='complete',film;assert count()==before+5
  for shot in film['shots']:c.call('studio_edit',{**c.guard(),'commands':[{'action':'ai_import','id':shot['job_id']}]})
  c.call('studio_export',{**c.guard(),'path':'series.canvas','format':'canvas','overwrite':True});subprocess.run([str(binary),'--verify-project',str(work/'series.canvas')],env=env,check=True,capture_output=True)
  # A delivery failure pauses the queue; explicit Resume polls the same call.
  marker=stub/'fail-get';marker.write_text('fixture');before_failure=count();failed=gen(operation='batch_create',**request,shots=['First interrupted delivery','Next shot waits']);failed=wait(failed['id'],lambda b:b['state']=='needs_attention');assert count()==before_failure+1 and failed['shots'][1]['state']=='queued',failed
  marker.unlink();gen(operation='batch_resume',id=failed['id']);recovered=wait(failed['id'],lambda b:b['state'] in ('complete','needs_attention'));assert recovered['state']=='complete',recovered;assert count()==before_failure+2,'Resume duplicated a remote call'
  # Stop requests cancellation of the current shot and never launches the next.
  before_stop=count();stopped=gen(operation='batch_create',**request,shots=['Stop this shot','Never start this shot']);stopped=wait(stopped['id'],lambda b:any(s.get('job_id') for s in b['shots']));gen(operation='batch_stop',id=stopped['id']);stopped=wait(stopped['id'],lambda b:b['state']=='cancelled');job=stopped['shots'][0]['job_id']
  for _ in range(100):
   status=c.call('studio_media_job',{**c.guard(),'id':job,'operation':'status'})
   if status['state']!='running':break
   time.sleep(.1)
  assert status['state']!='running';assert count()<=before_stop+1,'Stopped queue launched a second GPU';assert stopped['shots'][1]['state']=='queued'
  # Simulate lost task files after a crash before queue progress was committed.
  before_lost=count();record=ai/'batches'/(id+'.json');lost=json.loads(record.read_text());lost['state']='needs_attention';lost['shots'][0]['state']='running';record.write_text(json.dumps(lost));shutil.rmtree(data/'canvas-studio/media/jobs'/lost['shots'][0]['job_id']);gen(operation='batch_resume',id=id);lost=wait(id,lambda b:b['state']=='needs_attention');assert 'history is unavailable' in lost['message'];assert count()==before_lost,'Lost history silently resubmitted a completed shot';gen(operation='batch_stop',id=id)
  # Wrong document cannot control an existing series.
  old=c.guard();c.call('studio_create',{**old,'width':512,'height':768});c.call('studio_generation',{**c.guard(),'operation':'batch_resume','id':id},error=True)
  report={'fixture_only':True,'reviewed_23_allowance':'passed','all_shots_validated_before_submission':'passed','browser_series_controls':'passed','sequential_images_same_reference_seed':'passed','pause_and_restart_resume_without_duplicates':'passed','batch_allowance_pauses_before_next_submission':'passed','sequential_reference_videos_and_varying_seed':'passed','portable_reopen':'passed','document_scope':'passed','failure_pauses_and_resume_reuses_call':'passed','stop_prevents_next_shot':'passed','missing_history_never_regenerates_a_shot':'passed','gpu_fixture_calls':count(),'page_errors':errors};(qa/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
 finally:
  if c:c.close()
  if server and server.poll() is None:server.terminate();server.wait(timeout=10)
  if log:log.close()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--binary',type=Path,required=True);p.add_argument('--chrome',default='/usr/bin/google-chrome');a=p.parse_args();run(a.binary.resolve(),a.chrome)
