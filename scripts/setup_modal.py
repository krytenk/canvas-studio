"""Owner-only setup. No credentials are printed or copied to the repository.
Cloud build/deploy and GPU execution consume Modal credits; review account limits.
"""
import argparse,datetime,json,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
 p=argparse.ArgumentParser();p.add_argument('--deploy',action='store_true');p.add_argument('--credits-only-reviewed',action='store_true');p.add_argument('--free-storage-reviewed',action='store_true');p.add_argument('--credit-balance',type=float,default=0);p.add_argument('--allowance',type=float,default=0);p.add_argument('--enable-personal',action='store_true');p.add_argument('--provider-secret',default='');a=p.parse_args()
 python=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'canvas-studio/generation-tools/bin/python'
 if not python.is_file():raise SystemExit('Run python3 scripts/setup_generation.py first.')
 if not a.deploy:raise SystemExit('Review docs/MODAL-GENERATION.md. Use --deploy only after SDK login and verified account spending controls.')
 if not a.credits_only_reviewed or not a.free_storage_reviewed or not 2.5<=a.allowance<=25 or not a.credit_balance>=a.allowance+5:raise SystemExit('Review the zero spend limit, included free storage and provide an allowance of US$2.50–25 with at least US$5 credit buffer.')
 sdk_config=Path.home()/'.modal.toml'
 if sdk_config.is_file():sdk_config.chmod(0o600)
 env={**os.environ,'MODAL_PROFILE':'canvas-studio'}
 if a.provider_secret:
  import re
  if not re.fullmatch('[A-Za-z0-9_-]{1,100}',a.provider_secret):raise SystemExit('Use a Modal Secret name, not a token value.')
  env['CANVAS_MODAL_PROVIDER_SECRET']=a.provider_secret
 subprocess.run([str(python),'-m','modal','deploy',str(ROOT/'generation/modal_app.py')],env=env,check=True,cwd=ROOT)
 folder=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'canvas-studio/ai';folder.mkdir(parents=True,exist_ok=True);folder.chmod(0o700)
 path=folder/'connections.json';s=json.loads(path.read_text()) if path.exists() else {}
 s.update(compute_backend='modal',modal_enabled='true',modal_budget_usd=str(a.allowance),modal_credit_month=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m'))
 temporary=folder/'modal-setup.tmp';temporary.write_text(json.dumps(s));temporary.chmod(0o600);temporary.replace(path)
 if a.enable_personal:
  pref=Path(os.environ.get('XDG_CONFIG_HOME',Path.home()/'.config'))/'canvas-studio';pref.mkdir(parents=True,exist_ok=True);pref.chmod(0o700)
  (pref/'profile').write_text('personal\n');(pref/'profile').chmod(0o600)
 print('Private Modal deployment configured. Reopen Canvas Studio, choose a model and Generate. No GPU function was invoked by this setup command.')

if __name__=='__main__':main()
