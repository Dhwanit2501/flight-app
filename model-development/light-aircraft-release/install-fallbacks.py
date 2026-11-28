#!/usr/bin/env python3
"""Install approved reference fallbacks. Run with sudo and flightradar path.
--check tests the patch without writing installed files.
"""
import sys, os, shutil, time, struct
from pathlib import Path
REPLACEMENTS = {
 'return "prop", "LIGHT / APPROX"': 'return "pa28", "PA28 REF / APPROX"',
 'return "heli", "ROTOR / APPROX"': 'return "r44", "R44 REF / APPROX"',
 'return "turboprop", "TURBOPROP / APPROX"': 'return "dhc6", "DHC6 REF / APPROX"',
 'return "jet", (f"{code} / APPROX" if code else "GENERIC / APPROX")': 'return "c550", "C550 REF / APPROX"',
}
def patched(text):
 for old,new in REPLACEMENTS.items():
  if new in text and old not in text:continue
  if text.count(old)!=1:raise ValueError('Unexpected mapping code; refusing to overwrite: '+old)
  text=text.replace(old,new)
 return text

def main():
 root=Path(sys.argv[1]).resolve();target=root/'radar_3d.py'
 for kind in ('pa28','r44','dhc6','c550'):
  path=root/f'assets/aircraft/interactive-{kind}.mesh'
  with path.open('rb') as f:magic,count,_,_=struct.unpack('<4sIff',f.read(16))
  if magic!=b'LPM1' or path.stat().st_size!=16+76*count:raise ValueError('Invalid mesh: '+str(path))
 old=target.read_text();new=patched(old);compile(new,str(target),'exec')
 if '--check' in sys.argv:print('All four assets and mapping patch verified. No files changed.');return
 if new==old:print('Fallback mappings already installed.');return
 backup=root/'model-development'/('backup-fallbacks-'+time.strftime('%Y%m%d-%H%M%S'))
 backup.mkdir(parents=True,exist_ok=False);shutil.copy2(target,backup/'radar_3d.py')
 staged=target.with_suffix('.py.new')
 staged.write_text(new);staged.chmod(target.stat().st_mode & 0o777);os.replace(staged,target)
 print('Installed approved reference fallbacks. Backup:',backup)
 print('Restart as your normal user: systemctl --user restart lapis-flight-radar.service')
if __name__=='__main__':main()
