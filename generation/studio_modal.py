"""Credit-bounded Modal transport. Credentials are resolved by Modal's SDK.
No account token is returned, copied into a request or added to the document.
"""
import argparse,copy,datetime,fcntl,hashlib,importlib.util,json,math,os,re,secrets,time
from contextlib import contextmanager
from decimal import Decimal,ROUND_CEILING
from pathlib import Path
from studio_inference import reference_items,reference_fingerprint,validate,weight_recipe,weight_key

APP='canvas-studio-inference'
RESERVE_USD=2.50 # Conservative local allowance, not an invoice measurement.
FUNCTIONS={'l40s':'infer_l40s','a10080':'infer_a10080','h100':'infer_h100'}
MAX_OUTPUT=128*1024*1024

def month():return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m')
def root():
 path=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'canvas-studio/ai'
 path.mkdir(parents=True,exist_ok=True);path.chmod(0o700);return path
def write(path,value):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 temporary=path.with_name(path.name+'.tmp-'+str(os.getpid()));temporary.write_text(json.dumps(value));temporary.chmod(0o600);temporary.replace(path)
def config():
 path=root()/'connections.json';return json.loads(path.read_text()) if path.exists() else {}
def state(settings=None):
 s=config() if settings is None else settings
 return {'modal_sdk_installed':importlib.util.find_spec('modal') is not None,
  'modal_authenticated':(Path.home()/'.modal.toml').is_file() or bool(os.environ.get('MODAL_TOKEN_ID') and os.environ.get('MODAL_TOKEN_SECRET')),
  'modal_enabled':s.get('modal_enabled')=='true',
  'modal_budget_usd':s.get('modal_budget_usd','0'),
  'modal_credit_month':s.get('modal_credit_month',''),
  'modal_credit_current':s.get('modal_credit_month')==month()}
@contextmanager
def locked():
 with (root()/'modal.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX)
  yield
def record_path(run_id):
 if not isinstance(run_id,str) or not re.fullmatch(r'run-[a-f0-9]{24}',run_id):raise ValueError('Invalid Modal run identity')
 return root()/'runs'/(run_id+'.json')
def record(run_id,document):
 data=json.loads(record_path(run_id).read_text())
 if data.get('compute')!='modal' or data.get('document_id')!=document:raise ValueError('This Modal run belongs to another document')
 return data
def gpu_for(model):
 requested=model.get('modal_gpu')
 if requested in FUNCTIONS:return requested
 if model.get('pipeline') in ('StableDiffusionPipeline','StableDiffusionXLPipeline'):return 'l40s'
 return 'a10080' if (model.get('vram_gb') or 80)>32 else 'l40s'
def allowance_charge(row,fallback_end=None):
 """Conservative local bookkeeping, not the provider's invoice or balance.
 Unknown/failed/cancelled work keeps its full reservation. Completed, verified
 calls release unused provisional allowance using a generous elapsed-time rate.
 The provider zero spend limit remains the out-of-pocket enforcement boundary.
 """
 try:reserved=float(row.get('reserved_usd',RESERVE_USD))
 except (TypeError,ValueError):return RESERVE_USD
 if not math.isfinite(reserved) or reserved<0:return RESERVE_USD
 if row.get('state')!='complete' or not row.get('call_id') or reserved!=RESERVE_USD:return reserved
 try:
  end=float(row.get('completed_at',fallback_end));elapsed=end-float(row['created_at'])
  if not math.isfinite(elapsed) or elapsed<0:return reserved
  return min(reserved,float(((Decimal(str(elapsed))+90)*Decimal('0.002')).quantize(Decimal('.01'),rounding=ROUND_CEILING)))
 except (TypeError,ValueError,KeyError):return reserved

def credit_status(settings=None):
 s=config() if settings is None else settings
 try:budget=float(s.get('modal_budget_usd','0'))
 except (ValueError,TypeError):budget=0
 reason=''
 if s.get('modal_enabled')!='true':reason='Enable your connected Modal service in Connection settings.'
 elif s.get('modal_credit_month')!=month():reason='Review this month’s free credits and zero spend limit in Connection settings.'
 elif not math.isfinite(budget) or not 2.5<=budget<=25:reason='Set a local Modal allowance of US$2.50–25 in Connection settings. This allocates existing credits; it does not buy credits.'
 rows=[]
 for candidate in (root()/'runs').glob('run-*.json'):
  row=json.loads(candidate.read_text())
  if row.get('compute')=='modal':rows.append((row,candidate.stat().st_mtime))
 used=round(sum(allowance_charge(r,end) for r,end in rows if r.get('credit_month')==month()),2)
 if not reason and any(r.get('state') in ('submitting','unconfirmed','running') for r,_ in rows):reason='Another Modal job needs attention. Continue or cancel it before starting another GPU job.'
 available=round(max(0,budget-used),2) if math.isfinite(budget) else 0
 if not reason and available<RESERVE_USD:reason=f'Local allowance is already reserved; US${available:.2f} available; the next job needs a provisional US$2.50. Review actual free credits before changing the allowance.'
 return {'ready':not reason,'reason':reason,'allowance_usd':budget if math.isfinite(budget) else 0,'committed_usd':used,'available_usd':available,'next_reservation_usd':RESERVE_USD,'estimated_not_invoice':True}
def reserve(run_id,document,spec):
 with locked():
  path=record_path(run_id)
  if path.exists():return record(run_id,document)
  status=credit_status()
  if not status['ready']:raise ValueError(status['reason'])
  data={'compute':'modal','document_id':document,'model':spec['model'],'spec':spec,
   'credit_month':month(),'reserved_usd':RESERVE_USD,'state':'submitting',
   'nonce':secrets.token_hex(16),'gpu':gpu_for(spec['model']),'created_at':time.time()}
  write(path,data);return data
def sdk():
 os.environ.setdefault('MODAL_PROFILE','canvas-studio')
 try:import modal;return modal
 except ImportError:raise ValueError('Install the Modal SDK with scripts/setup_generation.py first') from None
def submit(spec,folder,document,progress):
 validate(spec);folder=Path(folder)
 # Stable local identity is written before the remote RPC; retry never spawns twice.
 intent=folder/'modal-intent.json'
 if intent.exists():run_id=json.loads(intent.read_text())['run_id'];return run_id
 for location,digest in reference_items(spec):
  source=Path(location)
  if not source.is_file() or source.stat().st_size>25_000_000:raise ValueError('Reference image is missing or too large')
  content=source.read_bytes()
  if hashlib.sha256(content).hexdigest()!=digest:raise ValueError('Reference image changed before submission')
 if not state()['modal_authenticated']:raise ValueError('Connect the official Modal SDK once before generating')
 run_id='run-'+secrets.token_hex(12)
 data=reserve(run_id,document,spec);write(intent,{'run_id':run_id})
 progress({'phase':'Connecting to Modal','run_id':run_id,'compute':'modal','automatic':True})
 try:
  call=sdk().Function.from_name(APP,'prepare_weights').spawn(weight_recipe(spec))
  data.update(prepare_call_id=call.object_id,state='running');write(record_path(run_id),data)
 except Exception as error:
  no_submission=tuple(t for name in ('AuthError','NotFoundError') if isinstance((t:=getattr(sdk().exception,name,None)),type))
  if no_submission and isinstance(error,no_submission):
   data.update(state='not_submitted',reserved_usd=0);write(record_path(run_id),data);intent.unlink(missing_ok=True)
   raise ValueError('Modal login or deployment needs setup. Reconnect the SDK or deploy the private worker, then choose Generate; no GPU job was submitted') from None
  data['state']='unconfirmed';write(record_path(run_id),data)
  raise ValueError('Modal submission was not confirmed. No automatic retry was made. Check the Modal app before starting another job') from None
 return run_id
def start_gpu(run_id,document):
 data=record(run_id,document)
 if data.get('call_id'):return data
 if data.get('gpu_submission_started'):raise ValueError('GPU submission was unconfirmed; check Modal instead of resubmitting')
 # Recheck every reference after CPU preparation; keep private local paths off Modal.
 spec=data['spec'];portable=copy.deepcopy(spec);payloads=[]
 for location,digest in reference_items(spec):
  p=Path(location)
  if not p.is_file() or p.stat().st_size>25_000_000:raise ValueError('Reference is missing or too large')
  content=p.read_bytes()
  if hashlib.sha256(content).hexdigest()!=digest:raise ValueError('Reference changed during model preparation')
  payloads.append(content)
 portable.pop('reference',None);portable.pop('references',None)
 if payloads:portable['references']=[{'path':f'reference-{i}.png','sha256':digest} for i,(_,digest) in enumerate(reference_items(spec))]
 data['gpu_submission_started']=True;write(record_path(run_id),data)
 try:
  call=sdk().Function.from_name(APP,FUNCTIONS[data['gpu']]).spawn(portable,payloads,data['nonce'])
  data.update(call_id=call.object_id,state='running');write(record_path(run_id),data)
 except Exception:
  data['state']='unconfirmed';write(record_path(run_id),data)
  raise ValueError('Modal GPU submission was not confirmed. No automatic retry was made; check the Modal app') from None
 return data

def verify_result(result,data,folder):
 if not isinstance(result,dict) or result.get('nonce')!=data['nonce']:raise ValueError('Modal result identity does not match this generation')
 content=result.get('content');receipt=result.get('receipt',{});model=data['model']
 if not isinstance(content,bytes) or not content or len(content)>MAX_OUTPUT:raise ValueError('Modal output is empty or exceeds the portable media limit')
 if hashlib.sha256(content).hexdigest()!=receipt.get('output_sha256'):raise ValueError('Modal output failed its integrity check')
 if any(receipt.get('model',{}).get(key)!=model.get(key) for key in ('id','revision','pipeline')):raise ValueError('Modal returned a different model revision')
 refs=reference_items(data['spec']);actual=receipt.get('references',[])
 if refs and ([r.get('sha256') for r in actual]!=[digest for _,digest in refs] or receipt.get('reference_set_sha256')!=reference_fingerprint(data['spec'])):raise ValueError('Modal result did not use the complete reference set')
 folder=Path(folder);folder.mkdir(parents=True,exist_ok=True);name='frame.png' if model['task']=='image' else 'movie.mp4'
 temporary=folder/(name+'.partial');temporary.write_bytes(content);temporary.replace(folder/name);write(folder/'receipt.json',receipt)
 return {'task':model['task'],'model':model['id'],'receipt':receipt,'compute':'modal','downloaded':True}
def create(v,folder,spec_factory,progress):
 document=v['document_id'];run_id=v.get('run_id')
 if not run_id:run_id=submit(spec_factory(v),folder,document,progress)
 data=record(run_id,document)
 if not data.get('call_id') and not data.get('prepare_call_id'):raise ValueError('Modal submission is unconfirmed; check Modal before retrying')
 modal=sdk();began=time.monotonic()
 while time.monotonic()-began<3000:
  if (Path(folder)/'cancel').exists():cancel(run_id,document);raise ValueError('Modal generation cancelled')
  preparing=not data.get('call_id')
  if preparing and data.get('gpu_submission_started'):raise ValueError('GPU submission was unconfirmed; check Modal instead of resubmitting')
  call=modal.FunctionCall.from_id(data.get('call_id') or data['prepare_call_id'])
  progress({'phase':'Preparing model files on CPU' if preparing else 'Generating on Modal','run_id':run_id,'compute':'modal','automatic':True})
  try:result=call.get(timeout=5)
  except (TimeoutError,modal.exception.TimeoutError):continue
  except Exception:
   raise ValueError('Modal needs attention. Continue this same generation or check/cancel it in Modal; no duplicate job was submitted') from None
  if preparing:
   if not isinstance(result,dict) or result.get('cache_key')!=weight_key(data['spec']):raise ValueError('Prepared model identity did not match this generation; no GPU was submitted')
   data['preparation']=result;write(record_path(run_id),data)
   data=start_gpu(run_id,document);continue
  out=verify_result(result,data,folder);data['state']='complete';data.setdefault('completed_at',time.time());write(record_path(run_id),data)
  return {**out,'allowance_usd':allowance_charge(data),'preparation':data.get('preparation'),'run_id':run_id,'automatic':True,'url':'https://modal.com/apps'}
 raise ValueError('Modal is still working. Continue this same generation or stop it in Modal')
def cancel(run_id,document):
 data=record(run_id,document)
 if data.get('gpu_submission_started') and not data.get('call_id'):raise ValueError('GPU submission was unconfirmed; stop the job from the Modal dashboard')
 active=data.get('call_id') or data.get('prepare_call_id')
 if not active:raise ValueError('Submission was unconfirmed; stop the job from the Modal dashboard')
 sdk().FunctionCall.from_id(active).cancel(terminate_containers=True)
 data['state']='cancelled';write(record_path(run_id),data);return {'cancelled':True}
def status(run_id,document):
 data=record(run_id,document)
 if data['state'] in ('complete','cancelled','not_submitted'):remote=data['state']
 elif data.get('gpu_submission_started') and not data.get('call_id'):remote='unconfirmed'
 elif not (data.get('call_id') or data.get('prepare_call_id')):remote='unconfirmed'
 else:
  modal=sdk()
  try:modal.FunctionCall.from_id(data.get('call_id') or data['prepare_call_id']).get(timeout=0);remote='complete' if data.get('call_id') else 'model_ready'
  except (TimeoutError,modal.exception.TimeoutError):remote='running'
  except Exception:remote='needs_attention'
 return {'compute':'modal','run_id':run_id,'remote_state':remote}

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--cancel-run',required=True);parser.add_argument('--document',required=True);args=parser.parse_args()
 try:cancel(args.cancel_run,args.document)
 except Exception:raise SystemExit('Modal cancellation could not be confirmed; check the Modal dashboard') from None
