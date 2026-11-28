"""Fetch exact pinned upstream files into this prototype only; verify manifest."""
import hashlib, json, subprocess, tempfile, shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
COMMIT='e29b3054c194c3bf43ada1d3b519eb929fdb160f'
manifest=json.loads((HERE/'source-manifest.json').read_text())
with tempfile.TemporaryDirectory(prefix='citation-pinned-') as tmp:
 repo=Path(tmp)
 subprocess.run(['git','init','-q',tmp],check=True)
 subprocess.run(['git','-C',tmp,'fetch','--depth','1','https://github.com/reiszner/Citation.git',COMMIT],check=True)
 subprocess.run(['git','-C',tmp,'checkout','--detach','FETCH_HEAD'],check=True)
 for dst,entry in manifest.items():
  src=repo/entry['upstream']
  assert hashlib.sha256(src.read_bytes()).hexdigest()==entry['sha256'],dst
  target=HERE/dst;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,target)
print('Pinned originals verified and restored.')
