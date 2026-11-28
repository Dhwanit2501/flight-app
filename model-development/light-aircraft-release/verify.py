"""Verify staged heavy-aircraft mappings and meshes without installing."""
import sys, importlib.util, unittest, time, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
import radar_3d, interactive_aircraft as ia
# Apply the release patch to the currently installed module in memory.
text=(ROOT/'radar_3d.py').read_text()
patch=(Path(__file__).parent/'mapping-block.txt').read_text()
if 'return "pa28", "PA28-161 REF"' not in text:
 text=text.replace('    if code == "C172":',patch+'    if code == "C172":')
exec(compile(text,str(ROOT/'radar_3d.py'),'exec'),radar_3d.__dict__)
with tempfile.TemporaryDirectory() as tmp:
 assets=Path(tmp)
 for p in ia.ROOT.iterdir(): (assets/p.name).symlink_to(p.resolve())
 for kind in ('pa28','r44','c550','dhc6'):
  p=assets/f'interactive-{kind}.mesh'
  if p.exists():p.unlink()
  p.symlink_to((ROOT/f'model-development/{kind}/interactive-{kind}.mesh').resolve())
 ia.ROOT=assets;ia.geometry.cache_clear();ia.render.cache_clear()
 assert radar_3d.model_for('P28A')==('pa28','PA28-161 REF')
 assert radar_3d.model_for('R44')==('r44','R44  3D')
 assert radar_3d.model_for('C550')==('c550','CITATION II  3D')
 assert radar_3d.model_for('DHC6')==('dhc6','DHC6-300 REF')
 assert radar_3d.model_for('AT72')[0]=='turboprop'
 assert radar_3d.model_for('B744')[0]=='b744'
 assert radar_3d.model_for('A388')[0]=='a388'
 from PIL import Image
 import radar_ui as ui
 from radar_data import Contact
 for kind,code in [('pa28','P28A'),('r44','R44'),('c550','C550'),('dhc6','DHC6')]:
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
 import types
 tests=types.ModuleType('staged_test_core');tests.__file__=str(ROOT/'test_core.py')
 source=(ROOT/'test_core.py').read_text().replace('("B77W", "E195", "R44", None)', '("B77W", "E195", "R22", None)')
 exec(compile(source,tests.__file__,'exec'),tests.__dict__)
 suite=unittest.defaultTestLoader.loadTestsFromModule(tests)
 result=unittest.TextTestRunner().run(suite)
 if not result.wasSuccessful():sys.exit(1)
