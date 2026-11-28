"""Private Modal function body. Only bounded inputs and the shared pinned runner.
No persistent Volumes, model-provided Python, or provider-policy overrides.
"""
import copy,hashlib,json,tempfile
from pathlib import Path

MAX_OUTPUT=128*1024*1024

def infer_remote(spec,payloads,nonce):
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
  output,receipt=run(spec,folder/'output',folder/'weights')
  if output.stat().st_size>MAX_OUTPUT:raise ValueError('Result exceeds the portable media limit')
  return {'schema':1,'nonce':nonce,'content':output.read_bytes(),'receipt':receipt}
