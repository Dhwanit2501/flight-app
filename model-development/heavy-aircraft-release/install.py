#!/usr/bin/env python3
"""Run with sudo python3 install.py /absolute/path/to/flightradar.
Installs staged assets and a minimal selection patch. Does not restart service.
"""
import sys,shutil,os,time,hashlib
from pathlib import Path
base=Path(__file__).resolve().parent
root=Path(sys.argv[1]).resolve()
target=root/'radar_3d.py'
old=target.read_text()
block=(base/'mapping-block.txt').read_text()
anchor='    if code == "C172":'
if block in old: new=old
elif 'return "b744"' in old or 'return "a388"' in old:
 raise SystemExit('Existing heavy-aircraft mappings differ; refusing to overwrite.')
else:
 if old.count(anchor)!=1: raise SystemExit('Mapping anchor mismatch; refusing to modify.')
 new=old.replace(anchor,block+anchor)
compile(new,str(target),'exec')
backup=root/'model-development'/('backup-heavy-'+time.strftime('%Y%m%d-%H%M%S'))
backup.mkdir(parents=True,exist_ok=False)
shutil.copy2(target,backup/'radar_3d.py')
assets=root/'assets/aircraft'
for kind in ('b744','a388'):
 src=base/kind/f'interactive-{kind}.mesh'
 if not src.exists(): raise SystemExit('Extract the entire release archive first.')
 dest=assets/src.name
 if dest.exists():shutil.copy2(dest,backup/dest.name)
 staged=dest.with_suffix('.mesh.new');shutil.copyfile(src,staged);staged.chmod(0o644);os.replace(staged,dest)
 # Keep source, build scripts, licence and attribution beside deployed assets.
 shutil.copytree(base/kind,assets/('fg-'+kind),dirs_exist_ok=True)
staged=target.with_suffix('.py.new');staged.write_text(new);staged.chmod(target.stat().st_mode & 0o777);os.replace(staged,target)
print('Installed B744 and A388. Backup:',backup)
print('Now run as your normal user: systemctl --user restart lapis-flight-radar.service')
