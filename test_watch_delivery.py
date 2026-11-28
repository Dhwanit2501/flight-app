import unittest,tempfile,time
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import watch_delivery as wd
class DeliveryTests(unittest.TestCase):
 def test_state_and_queue(self):
  with tempfile.TemporaryDirectory() as tmp,patch.object(wd,'ROOT',Path(tmp)):
   w=SimpleNamespace(inside={('A380','abc')},last={('A380','abc'):time.time()})
   wd.commit(w,['TEST'])
   restored=SimpleNamespace(inside=set(),last={});wd.load(restored)
   self.assertEqual(restored.inside,w.inside);self.assertEqual(restored.last,w.last)
   self.assertEqual(wd.pending()[0]['message'],'TEST')
 def test_old_alert_expires(self):
  with tempfile.TemporaryDirectory() as tmp,patch.object(wd,'ROOT',Path(tmp)):
   wd.save(Path(tmp)/('a'*32+'.json'),{'created':time.time()-400,'message':'old'})
   self.assertEqual(wd.pending(),[])
