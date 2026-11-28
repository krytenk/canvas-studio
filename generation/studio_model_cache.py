"""Bounded model-only cache. One CPU writer; GPU workers only read committed entries.
No prompts, references, outputs or account credentials are stored in this tree.
"""
import json,os,shutil,time
from pathlib import Path
from studio_inference import weight_key,plan_weights,fetch_weights,REPO,SUPPORTED

CAPACITY=256*1024**3
RESERVE=3*1024**3

def validate_recipe(r):
 m=r['model']
 import re
 if not REPO.fullmatch(m['id']) or not re.fullmatch('[a-f0-9]{64}' if m.get('provider')=='civitai' else '[a-f0-9]{40}',m['revision']):raise ValueError('Cache requires pinned model identities')
 if m['pipeline'] not in SUPPORTED or not m.get('runnable') or r['precision'] not in ('fp16','bf16','fp32'):raise ValueError('Unsupported cache recipe')
 if not 2<=float(r['download_limit_gb'])<=160:raise ValueError('Invalid weight allowance')
 return r

def bytes_used(path):
 return sum(p.stat().st_size for p in Path(path).rglob('*') if p.is_file() and not p.is_symlink())

class WeightCache:
 def __init__(self,root,capacity=CAPACITY,reserve=RESERVE):
  self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.capacity=capacity;self.reserve=reserve
 def lookup(self,r):
  validate_recipe(r);key=weight_key(r);entry=self.root/key;manifest=entry/'ready.json'
  if not manifest.is_file():return None
  try:
   row=json.loads(manifest.read_text())
   if row.get('schema')!=1 or not row.get('checks') or row['key']!=key or not 0<row['weight_bytes']<=float(r['download_limit_gb'])*1024**3:return None
   for item in row['checks']:
    path=entry/item['path']
    if not path.resolve().is_relative_to(entry.resolve()) or not path.is_file() or path.stat().st_size!=item['size']:return None
   prepared=dict(row['prepared'])
   for name in ('snapshot','checkpoint'):
    if prepared.get(name):
     p=entry/prepared[name]
     if not p.resolve().is_relative_to(entry.resolve()):return None
     prepared[name]=str(p)
   for item in prepared['files']:
    path=Path(prepared['snapshot'])/item['rfilename']
    if not path.resolve().is_relative_to(entry.resolve()) or not path.is_file() or item['size'] and path.stat().st_size!=item['size']:return None
   return {**prepared,'cache_key':key,'weight_cache_hit':True}
  except (OSError,ValueError,KeyError,TypeError):return None
 def prepare(self,r,planner=plan_weights,fetcher=fetch_weights):
  validate_recipe(r);key=weight_key(r);hit=self.lookup(r)
  if hit:
   os.utime(self.root/key/'ready.json',None)
   return {'cache_key':key,'weight_bytes':hit['weight_bytes'],'weight_cache_hit':True}
  # A previous interrupted download is regenerable model data, never user media.
  for p in self.root.iterdir():
   if p.is_dir() and len(p.name)==64 and all(c in '0123456789abcdef' for c in p.name) and (p.name==key or not (p/'ready.json').exists()):shutil.rmtree(p)
  plan=planner(r);expected=plan['weight_bytes']
  if not 0<expected<=min(self.capacity-self.reserve,float(r['download_limit_gb'])*1024**3):raise ValueError('Model exceeds the bounded cache allowance')
  entries=sorted((p for p in self.root.iterdir() if p.is_dir() and (p/'ready.json').is_file()),key=lambda p:(p/'ready.json').stat().st_mtime)
  while bytes_used(self.root)+expected+self.reserve>self.capacity and entries:shutil.rmtree(entries.pop(0))
  if bytes_used(self.root)+expected+self.reserve>self.capacity:raise ValueError('Weight cache is full; no download was started')
  entry=self.root/key;entry.mkdir()
  try:
   prepared=fetcher(r,plan,entry/'hf');checks=[]
   for p in entry.rglob('*'):
    if p.is_file() and not p.is_symlink():checks.append({'path':str(p.relative_to(entry)),'size':p.stat().st_size})
   if bytes_used(self.root)>self.capacity-self.reserve:raise ValueError('Prepared model exceeded the cache capacity')
   relative=dict(prepared)
   for name in ('snapshot','checkpoint'):
    if relative.get(name):relative[name]=str(Path(relative[name]).resolve().relative_to(entry.resolve()))
   row={'schema':1,'key':key,'weight_bytes':expected,'prepared':relative,'checks':checks,'prepared_at':time.time()}
   temporary=entry/'ready.tmp';temporary.write_text(json.dumps(row));temporary.replace(entry/'ready.json')
  except BaseException:
   shutil.rmtree(entry,ignore_errors=True);raise
  return {'cache_key':key,'weight_bytes':expected,'weight_cache_hit':False}
