import unittest,tempfile,json
from pathlib import Path
from radar_data import Contact
from watchlist import Watchlist
class WatchTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.path=Path(self.tmp.name)/'watch.json'
  self.path.write_text(json.dumps({'enabled':True,'cooldown_seconds':900,'rules':[{'name':'A380','types':['A388'],'radius_nm':50}]}))
  self.w=Watchlist(self.path)
 def c(self,**kw):
  args=dict(cs='TEST',actype='A388',lat=0,lon=.1,seen_pos=1);args.update(kw);return Contact('a',**args)
 def test_entry_stay_gap_and_reentry(self):
  self.assertEqual(len(self.w.evaluate([self.c()],(0,0),100)),1)
  self.assertEqual(self.w.evaluate([self.c()],(0,0),2000),[])
  self.w.evaluate([],(0,0),2100)
  self.assertEqual(self.w.evaluate([self.c()],(0,0),2200),[])
  self.w.evaluate([self.c(lon=2)],(0,0),2300)
  self.assertEqual(len(self.w.evaluate([self.c()],(0,0),2400)),1)
 def test_freshness_and_cooldown(self):
  self.assertEqual(self.w.evaluate([self.c(seen_pos=40)],(0,0),0),[])
  self.assertEqual(self.w.evaluate([self.c(seen_pos=None)],(0,0),0),[])
  self.w.evaluate([self.c()],(0,0),0);self.w.evaluate([self.c(lon=2)],(0,0),1)
  self.assertEqual(self.w.evaluate([self.c()],(0,0),2),[])
 def test_bad_config_disables_and_reload(self):
  self.path.write_text('{');self.assertEqual(self.w.evaluate([self.c()],(0,0),0),[]);self.assertTrue(self.w.error)
 def test_registration(self):
  self.path.write_text(json.dumps({'rules':[{'name':'My plane','registrations':['N123AB'],'radius_nm':10}],'enabled':True}))
  self.assertEqual(len(self.w.evaluate([self.c(actype='C172',reg='N123AB')],(0,0),0)),1)
