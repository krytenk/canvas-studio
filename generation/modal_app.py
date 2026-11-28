"""Deploy with the official Modal SDK after reviewing the credit-only setup guide.
Importing this file does not deploy, build an image or execute a GPU function.
"""
import os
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
 .add_local_file(HERE/'studio_modal_runtime.py','/opt/canvas/studio_modal_runtime.py'))

# Optional: created directly by the owner in Modal. No values are put in source.
secret_name=os.environ.get('CANVAS_MODAL_PROVIDER_SECRET','')
secrets=[modal.Secret.from_name(secret_name)] if secret_name else []
limits=dict(image=image,cpu=2,memory=98304,ephemeral_disk=524288,
 timeout=900,startup_timeout=600,min_containers=0,max_containers=1,
 buffer_containers=0,scaledown_window=2,retries=0,single_use_containers=True,
 secrets=secrets)

@app.function(gpu='L40S',**limits)
def infer_l40s(spec,payloads,nonce):
 from studio_modal_runtime import infer_remote
 return infer_remote(spec,payloads,nonce)

@app.function(gpu=['A100-80GB','H100'],**limits)
def infer_a10080(spec,payloads,nonce):
 from studio_modal_runtime import infer_remote
 return infer_remote(spec,payloads,nonce)

@app.function(gpu='H100',**limits)
def infer_h100(spec,payloads,nonce):
 from studio_modal_runtime import infer_remote
 return infer_remote(spec,payloads,nonce)
