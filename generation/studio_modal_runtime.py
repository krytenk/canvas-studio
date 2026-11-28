"""Private Modal function body. Only bounded inputs and the shared pinned runner.
No persistent Volumes, model-provided Python, or provider-policy overrides.
"""
import copy,gc,hashlib,json,tempfile,time
from pathlib import Path

MAX_OUTPUT=128*1024*1024
PIPELINES={}

def clear_pipeline():
 PIPELINES.clear();gc.collect()
 try:
  import torch
  if torch.cuda.is_available():torch.cuda.empty_cache()
 except ImportError:pass


def infer_remote(spec,payloads,nonce,*,prepared=None):
 from studio_inference import validate,reference_items,run
 spec=copy.deepcopy(spec);validate(spec)
 if not isinstance(nonce,str) or len(nonce)!=32:raise ValueError('Invalid request identity')
 expected=reference_items(spec)
 if len(expected)!=len(payloads):raise ValueError('Reference set is incomplete')
 with tempfile.TemporaryDirectory(prefix='canvas-studio-') as temporary:
  folder=Path(temporary);references=[]
  for index,((_,digest),content) in enumerate(zip(expected,payloads)):
   if not isinstance(content,bytes) or len(content)>25_000_000 or hashlib.sha256(content).hexdigest()!=digest:raise ValueError('Reference integrity failed')
   path=folder/f'reference-{index}.png';path.write_bytes(content);references.append({'path':str(path),'sha256':digest})
  spec.pop('reference',None);spec.pop('references',None)
  if references:spec['references']=references
  try:output,receipt=run(spec,folder/'output',folder/'weights',prepared=prepared,pipeline_cache=PIPELINES if prepared is not None else None)
  except BaseException:
   clear_pipeline();raise
  if prepared is not None:receipt['performance']['weight_cache_hit']=prepared.get('weight_cache_hit',True)
  if output.stat().st_size>MAX_OUTPUT:raise ValueError('Result exceeds the portable media limit')
  return {'schema':1,'nonce':nonce,'content':output.read_bytes(),'receipt':receipt}
