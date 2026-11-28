import unittest,tempfile,datetime
from pathlib import Path
from radar_data import Contact
from traffic_stats import TrafficStats
from PIL import Image
import radar_ui as ui
class StatsTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
  self.s=TrafficStats(Path(self.temp.name)/'stats.db')
  self.now=datetime.datetime(2026,9,23,12).timestamp()
 def contact(self,hex='a',**kw):
  args=dict(lat=0,lon=.1,cs='TEST',actype='B738',seen_pos=1);args.update(kw);return Contact(hex,**args)
 def test_unique_coverage_nearest_restart(self):
  self.s.record([self.contact()],(0,0),self.now)
  self.s.record([self.contact(lon=.05),self.contact('b')],(0,0),self.now+10)
  summary=self.s.summary(self.now)
  self.assertEqual(summary['count'],2);self.assertEqual(summary['seconds'],10)
  self.assertLess(summary['nearest'][1],4)
  self.assertEqual(TrafficStats(self.s.path).summary(self.now)['count'],2)
 def test_pause_gaps_and_stale(self):
  self.s.record([self.contact(seen_pos=50)],(0,0),self.now)
  self.s.record([], (0,0),self.now+100)
  self.s.pause();self.s.record([], (0,0),self.now+110)
  summary=self.s.summary(self.now);self.assertEqual(summary['count'],0);self.assertEqual(summary['seconds'],0)
 def test_new_day_and_render(self):
  self.s.record([self.contact()],(0,0),self.now)
  self.assertEqual(self.s.summary(self.now+86400)['count'],0)
  state=ui.UI(view='stats',stats=self.s.summary(self.now),place_label='SAN BRUNO')
  frame=Image.frombytes('1',(400,240),ui.render(state))
  self.assertIsNone(frame.crop((0,215,400,240)).getbbox())
