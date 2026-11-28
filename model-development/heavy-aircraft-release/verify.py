"""Verify staged heavy-aircraft mappings and meshes without installing."""
import sys, importlib.util, unittest, time, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import radar_3d, interactive_aircraft as ia
# Apply the release patch to the currently installed module in memory.
text=(ROOT/'radar_3d.py').read_text()
patch=(Path(__file__).parent/'mapping-block.txt').read_text()
if 'return "b744", "747-400  3D"' not in text:
 text=text.replace('    if code == "C172":',patch+'    if code == "C172":')
exec(compile(text,str(ROOT/'radar_3d.py'),'exec'),radar_3d.__dict__)
with tempfile.TemporaryDirectory() as tmp:
 assets=Path(tmp)
 for p in ia.ROOT.iterdir(): (assets/p.name).symlink_to(p.resolve())
 for kind in ('b744','a388'):
  p=assets/f'interactive-{kind}.mesh'
  if p.exists():p.unlink()
  p.symlink_to((ROOT/f'model-development/{kind}/interactive-{kind}.mesh').resolve())
 ia.ROOT=assets;ia.geometry.cache_clear();ia.render.cache_clear()
 assert radar_3d.model_for('B744')==('b744','747-400  3D')
 assert radar_3d.model_for('A388')==('a388','A380-800  3D')
 assert radar_3d.model_for('B748')==('b744','B748 / B744 REF')
 from PIL import Image
 import radar_ui as ui
 from radar_data import Contact
 for kind,code in [('b744','B744'),('a388','A388')]:
  start=time.monotonic();n=0
  for yaw in (0,35,90,180,270):
   for pitch in (-30,27,70):
    for zoom in (.75,1,2):
     frame=ia.render(kind,yaw,pitch,zoom);assert frame.getbbox();n+=1
  print(kind,n,'frames, mean ms',round((time.monotonic()-start)*1000/n,1))
  state=ui.UI(view='model',contacts=[Contact('abc123',cs=code+' PREVIEW',actype=code,lat=37,lon=-122)],selected=0)
  frame=Image.frombytes('1',(400,240),ui.render(state))
  assert not frame.crop((0,215,400,240)).getbbox()
  frame.save('/tmp/'+kind+'-release-page.png')
 suite=unittest.defaultTestLoader.discover(str(ROOT),pattern='test_core.py')
 result=unittest.TextTestRunner().run(suite)
 if not result.wasSuccessful():sys.exit(1)
