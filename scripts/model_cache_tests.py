"""Offline cache capacity, identity, failure recovery and warm-reference isolation."""
import copy,json,sys,tempfile,types,unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'generation'))
import studio_inference as infer
from studio_model_cache import WeightCache
import studio_ai as ai

class CacheTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.cache=WeightCache(self.root/'weights',capacity=2000,reserve=5)
  self.spec=ai.spec({'model_id':'SG161222/RealVisXL_V5.0','prompt':'First request','width':256,'height':256,'device':'cpu','precision':'fp32','offload':False})
  self.recipe=infer.weight_recipe(self.spec);self.planner=Mock(return_value={'weight_bytes':40,'files':[{'rfilename':'unet/model.safetensors','size':40}]});self.fetcher=Mock(side_effect=self.fetch)
 def fetch(self,r,plan,folder):
  folder=Path(folder);folder.mkdir(parents=True);(folder/'unet').mkdir();(folder/'unet/model.safetensors').write_bytes(b'x'*plan['weight_bytes']);return {**plan,'snapshot':str(folder),'checkpoint':None}
 def prepare(self,r=None):return self.cache.prepare(r or self.recipe,self.planner,self.fetcher)
 def test_hit_skips_provider_and_download(self):
  self.assertFalse(self.prepare()['weight_cache_hit']);self.assertTrue(self.prepare()['weight_cache_hit']);self.planner.assert_called_once();self.fetcher.assert_called_once()
 def test_truncated_file_is_not_a_hit(self):
  self.prepare();hit=self.cache.lookup(self.recipe);(Path(hit['snapshot'])/'unet/model.safetensors').write_bytes(b'bad');self.assertIsNone(self.cache.lookup(self.recipe))
 def test_provider_resolved_volume_mount_alias_is_portable(self):
  alias=self.root/'mount';alias.symlink_to(self.cache.root,target_is_directory=True);self.cache=WeightCache(alias,capacity=2000,reserve=5)
  def resolved_fetch(r,plan,folder):
   result=self.fetch(r,plan,folder);result['snapshot']=str(Path(result['snapshot']).resolve());return result
  self.fetcher.side_effect=resolved_fetch;self.prepare();hit=self.cache.lookup(self.recipe)
  self.assertIsNotNone(hit);self.assertTrue(Path(hit['snapshot']).is_dir())
 def test_revision_and_precision_have_distinct_disk_keys(self):
  self.prepare();other=copy.deepcopy(self.recipe);other['model']['revision']='a'*40
  self.assertIsNone(self.cache.lookup(other));other=copy.deepcopy(self.recipe);other['precision']='bf16';self.assertIsNone(self.cache.lookup(other))
 def test_lru_evicts_only_regenerable_weights(self):
  # Manifest overhead is real, so use realistic capacity with a deliberately small budget.
  self.cache=WeightCache(self.root/'weights',capacity=2000,reserve=5);self.planner.return_value['weight_bytes']=900;self.planner.return_value['files'][0]['size']=900
  first=self.prepare();other=copy.deepcopy(self.recipe);other['model']['revision']='b'*40;self.prepare(other)
  self.assertFalse((self.cache.root/first['cache_key']).exists());self.assertIsNotNone(self.cache.lookup(other))
 def test_oversize_is_rejected_before_fetch(self):
  self.planner.return_value['weight_bytes']=2001
  with self.assertRaisesRegex(ValueError,'allowance'):self.prepare()
  self.fetcher.assert_not_called()
 def test_interrupted_download_cannot_poison_next_generation(self):
  self.fetcher.side_effect=RuntimeError('provider interrupted')
  with self.assertRaises(RuntimeError):self.prepare()
  self.assertEqual(list(self.cache.root.iterdir()),[])
  self.fetcher.side_effect=self.fetch;self.assertFalse(self.prepare()['weight_cache_hit'])
 def test_manifest_path_cannot_escape_cache(self):
  self.prepare();path=self.cache.root/infer.weight_key(self.recipe)/'ready.json';row=json.loads(path.read_text());row['prepared']['snapshot']='../../outside';path.write_text(json.dumps(row));self.assertIsNone(self.cache.lookup(self.recipe))
 def test_warm_key_ignores_prompt_seed_photos_but_separates_loader_settings(self):
  other={**self.spec,'prompt':'Different request','seed':12,'references':[{'path':'private.png','sha256':'a'*64}]}
  self.assertEqual(infer.pipeline_key(self.spec),infer.pipeline_key(other))
  for changed in ({'precision':'bf16'},{'offload':True},{'quantization':'nf4'},{'adapters':[{'id':'different'}]}):self.assertNotEqual(infer.pipeline_key(self.spec),infer.pipeline_key({**self.spec,**changed}))
 def test_warm_pipeline_does_not_reuse_previous_prompt_or_reference(self):
  from PIL import Image
  model=copy.deepcopy(self.spec['model']);model['pipeline']='Flux2KleinPipeline';spec={**self.spec,'model':model};calls=[]
  class Generator:
   def __init__(self,device):self.device=device
   def manual_seed(self,seed):self.seed=seed;return self
  class Pipe:
   def __call__(self,prompt,image=None,**kwargs):
    if prompt=='fail':raise RuntimeError('sampling interrupted')
    calls.append((prompt,image.getpixel((0,0)),kwargs['generator'].seed));return types.SimpleNamespace(images=[image.copy()])
  torch=types.SimpleNamespace(float16='fp16',bfloat16='bf16',float32='fp32',cuda=types.SimpleNamespace(is_available=lambda:False),Generator=Generator,__version__='fixture')
  hub=types.SimpleNamespace(HfApi=Mock(),snapshot_download=Mock());diffusers=types.SimpleNamespace(__version__='fixture');cache={};prepared={'snapshot':'offline','files':[],'weight_bytes':1}
  with patch.dict(sys.modules,{'torch':torch,'huggingface_hub':hub,'diffusers':diffusers}),patch.object(infer,'load_pipeline',return_value=Pipe()) as loader:
   for index,color in enumerate(('red','blue')):
    photo=self.root/(color+'.png');Image.new('RGB',(256,256),color).save(photo)
    import hashlib
    request={**spec,'prompt':color,'seed':index,'reference':str(photo),'reference_sha256':hashlib.sha256(photo.read_bytes()).hexdigest()}
    _,receipt=infer.run(request,self.root/('out'+color),self.root/'local',prepared=prepared,pipeline_cache=cache)
    self.assertEqual(receipt['performance']['pipeline_reused'],index==1)
   loader.assert_called_once();hub.HfApi.assert_not_called();hub.snapshot_download.assert_not_called()
   with self.assertRaisesRegex(RuntimeError,'sampling interrupted'):infer.run({**request,'prompt':'fail'},self.root/'failed',self.root/'local',prepared=prepared,pipeline_cache=cache)
   self.assertEqual(cache,{})
  self.assertEqual(calls,[('red',(255,0,0),0),('blue',(0,0,255),1)])

if __name__=='__main__':unittest.main(verbosity=2)
