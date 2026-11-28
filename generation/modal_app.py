"""Deploy with the official Modal SDK after reviewing the credit-only setup guide.
Importing this file does not deploy, build an image or execute a GPU function.
"""
import os,time
from pathlib import Path
import modal

HERE=Path(__file__).resolve().parent
app=modal.App('canvas-studio-inference')
image=(modal.Image.debian_slim(python_version='3.11')
 .apt_install('ffmpeg','libgl1','libglib2.0-0')
 .pip_install('torch==2.9.1','diffusers==0.43.0','transformers==5.24.1',
  'accelerate==1.16.0','safetensors','sentencepiece','ftfy==6.3.1','protobuf',
  'imageio[ffmpeg]','peft==0.22.0','bitsandbytes==0.50.2','Pillow')
 .env({'PYTHONPATH':'/opt/canvas','HF_HUB_DISABLE_TELEMETRY':'1','DO_NOT_TRACK':'1'})
 .add_local_file(HERE/'studio_inference.py','/opt/canvas/studio_inference.py')
 .add_local_file(HERE/'studio_modal_runtime.py','/opt/canvas/studio_modal_runtime.py')
 .add_local_file(HERE/'studio_model_cache.py','/opt/canvas/studio_model_cache.py'))

# Optional: created directly by the owner in Modal. No values are put in source.
secret_name=os.environ.get('CANVAS_MODAL_PROVIDER_SECRET','')
secrets=[modal.Secret.from_name(secret_name)] if secret_name else []
volume=modal.Volume.from_name('canvas-studio-model-cache-v1',create_if_missing=True,version=2)

@app.function(image=image,cpu=2,memory=8192,ephemeral_disk=524288,timeout=1200,startup_timeout=600,min_containers=0,max_containers=1,buffer_containers=0,scaledown_window=2,retries=0,single_use_containers=True,volumes={'/models':volume},secrets=secrets)
def prepare_weights(recipe):
 from studio_model_cache import WeightCache
 volume.reload()
 began=time.monotonic()
 try:result=WeightCache('/models').prepare(recipe)
 finally:volume.commit()
 return {**result,'prepare_seconds':round(time.monotonic()-began,3)}

def cached_infer(spec,payloads,nonce):
 from studio_modal_runtime import infer_remote,PIPELINES,clear_pipeline
 from studio_inference import pipeline_key,weight_recipe,validate
 validate(spec)
 from studio_model_cache import WeightCache
 if PIPELINES.get('key')!=pipeline_key(spec):
  clear_pipeline();volume.reload()
 prepared=WeightCache('/models').lookup(weight_recipe(spec))
 if prepared is None:
  # Compatibility for already-running 1.23 clients; 1.24 prepares before GPU allocation.
  prepare_weights.remote(weight_recipe(spec));volume.reload();prepared=WeightCache('/models').lookup(weight_recipe(spec))
 if prepared is None:raise ValueError('Prepared model cache is missing or changed')
 return infer_remote(spec,payloads,nonce,prepared=prepared)

limits=dict(image=image,cpu=2,memory=98304,ephemeral_disk=524288,
 timeout=900,startup_timeout=600,min_containers=0,max_containers=1,
 buffer_containers=0,scaledown_window=30,retries=0,single_use_containers=False,
 volumes={'/models':volume},secrets=secrets)

@app.function(gpu='L40S',**limits)
def infer_l40s(spec,payloads,nonce):
 return cached_infer(spec,payloads,nonce)

@app.function(gpu=['A100-80GB','H100'],**limits)
def infer_a10080(spec,payloads,nonce):
 return cached_infer(spec,payloads,nonce)

@app.function(gpu='H100',**limits)
def infer_h100(spec,payloads,nonce):
 return cached_infer(spec,payloads,nonce)
