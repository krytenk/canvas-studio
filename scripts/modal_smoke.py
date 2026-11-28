"""Actual app/worker/GUI with an isolated fake Modal SDK; no cloud/GPU calls.
Verifies PNG/MP4 delivery and normal project use, not model quality.
"""
import argparse,datetime,json,os,re,subprocess,sys,time
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
FAKE='''import os,json,hashlib,types
from pathlib import Path
class Pending(Exception):pass
exception=types.SimpleNamespace(TimeoutError=Pending)
def folder():return Path(os.environ['CANVAS_MODAL_FAKE'])
class Call:
 def __init__(self,id):self.object_id=id
 def get(self,timeout=None):
  row=json.loads((folder()/(self.object_id+'.json')).read_text());spec=row['spec'];path=folder()/(self.object_id+('.png' if spec['model']['task']=='image' else '.mp4'))
  if spec['model']['task']=='image':
   from PIL import Image
   Image.new('RGB',(spec['width'],spec['height']),'#315d67').save(path)
  elif not path.exists():
   import subprocess
   subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color=c=teal:s='+str(spec['width'])+'x'+str(spec['height'])+':r='+str(spec['fps']),'-frames:v',str(spec['frames']),'-c:v','libx264','-pix_fmt','yuv420p',str(path)],check=True)
  content=path.read_bytes();refs=spec.get('references',[]);receipt={'model':spec['model'],'output_sha256':hashlib.sha256(content).hexdigest(),'reference_used':bool(refs),'references':[{'sha256':r['sha256']} for r in refs],'reference_set_sha256':hashlib.sha256(json.dumps([r['sha256'] for r in refs],separators=(',',':')).encode()).hexdigest(),'fixture_only':True}
  return {'nonce':row['nonce'],'content':content,'receipt':receipt}
 def cancel(self,terminate_containers=False):pass
class Preparation(Call):
 def get(self,timeout=None):
  from studio_inference import weight_key
  row=json.loads((folder()/(self.object_id+'.json')).read_text());return {'cache_key':weight_key(row['spec'])}
class Function:
 def __init__(self,name):self.name=name
 @classmethod
 def from_name(cls,app,name):return cls(name)
 def spawn(self,spec,payloads=None,nonce=None):
  if self.name=='prepare_weights':
   id='prep-fixture-'+str(len(list(folder().glob('prep-*.json')))+1);(folder()/(id+'.json')).write_text(json.dumps({'spec':spec}));return Preparation(id)
  refs=spec.get('references',[]);assert len(refs)==len(payloads)
  assert all(hashlib.sha256(p).hexdigest()==r['sha256'] for p,r in zip(payloads,refs))
  id='fc-fixture-'+str(len(list(folder().glob('fc-*.json')))+1)
  (folder()/(id+'.json')).write_text(json.dumps({'spec':spec,'nonce':nonce}));return Call(id)
class FunctionCall:
 @classmethod
 def from_id(cls,id):return Preparation(id) if id.startswith('prep-') else Call(id)
'''
NETWORK='''import io,json,urllib.request,types
def offline_urlopen(request,*args,**kwargs):
 url=request.full_url if hasattr(request,'full_url') else str(request)
 if url.startswith('https://huggingface.co/api/models/') and '/revision/' in url:
  return io.BytesIO(json.dumps({'siblings':[{'rfilename':'transformer/diffusion_pytorch_model.safetensors','size':1024},{'rfilename':'model_index.json','size':100}]}).encode())
 raise RuntimeError('Unexpected external network request in offline fixture')
urllib.request.urlopen=offline_urlopen
urllib.request.build_opener=lambda *args,**kwargs:types.SimpleNamespace(open=offline_urlopen)
'''
def run(binary,chrome):
 qa=ROOT/'qa/modal';qa.mkdir(parents=True,exist_ok=True);session=qa/('run-'+str(time.time_ns()));session.mkdir();stub=session/'fake-sdk';stub.mkdir();(stub/'modal.py').write_text(FAKE);(stub/'sitecustomize.py').write_text(NETWORK)
 data=session/'data';connections=data/'canvas-studio/ai';connections.mkdir(parents=True)
 (connections/'connections.json').write_text(json.dumps({'compute_backend':'modal','modal_enabled':'true','modal_budget_usd':'20','modal_credit_month':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m')}))
 env={**os.environ,'XDG_DATA_HOME':str(data),'CANVAS_STUDIO_PROFILE':'personal','CANVAS_STUDIO_AI_PYTHON':sys.executable,'PYTHONPATH':str(stub),'CANVAS_MODAL_FAKE':str(stub),'MODAL_TOKEN_ID':'offline-fixture-id','MODAL_TOKEN_SECRET':'offline-fixture-secret'}
 log=(session/'server.log').open('w');server=subprocess.Popen([str(binary),'--serve-browser','--port','0'],env=env,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT)
 try:
  url=None
  for _ in range(100):
   match=re.search(r'http://127\.0\.0\.1:\d+/#[a-f0-9]+',(session/'server.log').read_text())
   if match:url=match[0];break
   assert server.poll() is None;time.sleep(.1)
  assert url;errors=[];external=[]
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=pw.chromium.executable_path if chrome=='chromium' else chrome,headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':1000},accept_downloads=True)
   page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:external.append(r.url) if not r.url.startswith(('http://127.0.0.1:','blob:','data:')) else None);page.goto(url)
   page.get_by_role('button',name='Image and video generation',exact=True).click();page.locator('#ai-model-select').select_option('Qwen/Qwen-Image-2512')
   page.get_by_label('Your prompt',exact=True).fill('A clearly synthetic teal product proof, offline test only')
   page.get_by_role('button',name='Generate',exact=True).click();page.locator('.ai-creation').get_by_role('button',name='Use in design',exact=True).wait_for(timeout=60000)
   page.screenshot(path=qa/'image-ready.png',full_page=True)
   image=qa/'fixture.png'
   with page.expect_download() as downloaded:page.locator('.ai-creation').get_by_role('button',name='Download',exact=True).click()
   downloaded.value.save_as(image);page.locator('.ai-creation').get_by_role('button',name='Use in design',exact=True).click();page.wait_for_function('()=>state.elements.some(e=>e.type==="image")');page.locator('#generation-studio').wait_for(state='hidden')
   page.get_by_role('button',name='Image and video generation',exact=True).click();page.get_by_role('button',name='Video',exact=True).click();page.locator('#ai-model-select').select_option('Wan-AI/Wan2.2-I2V-A14B-Diffusers')
   page.locator('#ai-reference-file').set_input_files(image);page.wait_for_function('()=>aiReferences.length===1&&!aiReferenceBusy');page.get_by_label('Your prompt',exact=True).fill('A gentle camera move on the synthetic product fixture')
   page.get_by_role('button',name='Generate',exact=True).click();page.locator('.ai-creation').get_by_role('button',name='Use in video',exact=True).wait_for(timeout=60000)
   page.screenshot(path=qa/'video-ready.png',full_page=True);page.locator('.ai-creation').get_by_role('button',name='Use in video',exact=True).click();page.wait_for_function('()=>state.timeline.assets.length>0 || Object.keys(state.timeline.assets).length>0')
   with page.expect_download() as downloaded:page.get_by_role('button',name='Save editable copy',exact=True).click()
   downloaded.value.save_as(qa/'modal-fixture.canvas');subprocess.run([str(binary),'--verify-project',str(qa/'modal-fixture.canvas')],env=env,check=True,capture_output=True)
   assert len(list(stub.glob('fc-*.json')))==2,'Unexpected duplicate GPU submission';assert len(list(stub.glob('prep-*.json')))==2,'Unexpected duplicate CPU preparation';assert not errors,errors;assert not external,external;browser.close()
  report={'offline_fixture_only':True,'actual_studio_worker':'passed','modal_image_delivery_and_design_import':'passed','reference_video_delivery_and_timeline_import':'passed','portable_native_reopen':'passed','two_gpu_submissions_and_two_cpu_preparations':'passed','no_browser_external_requests':'passed','page_errors':errors}
  (qa/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
 finally:server.terminate();server.wait(timeout=10);log.close()
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--binary',default='./canvas-studio');p.add_argument('--chrome',default='/usr/bin/google-chrome');a=p.parse_args();run(Path(a.binary).resolve(),a.chrome)
