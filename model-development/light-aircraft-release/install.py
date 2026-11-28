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
elif any('return "'+kind+'"' in old for kind in ('pa28','r44','c550','dhc6')):
 raise SystemExit('Existing light-aircraft mappings differ; refusing to overwrite.')
else:
 if old.count(anchor)!=1: raise SystemExit('Mapping anchor mismatch; refusing to modify.')
 new=old.replace(anchor,block+anchor)
compile(new,str(target),'exec')
backup=root/'model-development'/('backup-light-'+time.strftime('%Y%m%d-%H%M%S'))
backup.mkdir(parents=True,exist_ok=False)
shutil.copy2(target,backup/'radar_3d.py')
tests=root/'test_core.py'
test_old=tests.read_text()
old_case='("B77W", "E195", "R44", None)'
new_case='("B77W", "E195", "R22", None)'
if old_case not in test_old and new_case not in test_old:
 raise SystemExit('Unexpected test fixture; refusing to install.')
shutil.copy2(tests,backup/'test_core.py')
test_new=test_old.replace(old_case,new_case)
assets=root/'assets/aircraft'
for kind in ('pa28','r44','c550','dhc6'):
 src=base/kind/f'interactive-{kind}.mesh'
 if not src.exists(): raise SystemExit('Extract the entire release archive first.')
 dest=assets/src.name
 if dest.exists():shutil.copy2(dest,backup/dest.name)
 staged=dest.with_suffix('.mesh.new');shutil.copyfile(src,staged);staged.chmod(0o644);os.replace(staged,dest)
 # Keep source, build scripts, licence and attribution beside deployed assets.
 shutil.copytree(base/kind,assets/('fg-'+kind),dirs_exist_ok=True)
staged=target.with_suffix('.py.new');staged.write_text(new);staged.chmod(target.stat().st_mode & 0o777);os.replace(staged,target)
staged=tests.with_suffix('.py.new');staged.write_text(test_new);staged.chmod(tests.stat().st_mode & 0o777);os.replace(staged,tests)
print('Installed P28A, R44, C550 and DHC6 mappings. Backup:',backup)
print('Now run as your normal user: systemctl --user restart lapis-flight-radar.service')
