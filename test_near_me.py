import unittest,asyncio
from radar_data import Contact
from near_me import choose,describe
from panel_app import Input,KEY_UP,KEY_DOWN
class NearMeTests(unittest.TestCase):
 def contact(self,hex='a',**kw):
  args=dict(lat=0,lon=.1,seen_pos=2,spd=100,trk=270);args.update(kw);return Contact(hex,**args)
 def test_fresh_nearest(self):
  old=self.contact('old',lon=.01,seen_pos=40)
  near=self.contact('near',lon=.05)
  self.assertIs(choose([old,self.contact(),near],(0,0),20,2),near)
 def test_missing_stale_outside(self):
  self.assertIsNone(choose([self.contact(seen_pos=None)],(0,0),20,1))
  self.assertIsNone(choose([self.contact()],(0,0),20,40))
  self.assertIsNone(choose([self.contact()],(0,0),1,1))
 def test_motion(self):
  self.assertIn('E APPROACHING',describe(self.contact(),(0,0)))
  self.assertIn('RECEDING',describe(self.contact(trk=90),(0,0)))
  self.assertIn('UNKNOWN',describe(self.contact(spd=None),(0,0)))
 def test_hold_down_triggers_near_me(self):
  q=asyncio.Queue();inp=Input(q)
  inp.handle_button('Pressed',[103]);inp.handle_button('LongPress',[[103]])
  self.assertEqual(q.get_nowait(),'zoom_in');self.assertEqual(q.get_nowait(),'near_me')
 def test_hold_up_hides_and_does_not_trigger_near_me(self):
  # Up's long press is reported by the hardware (measured: Pressed then
  # LongPress ~0.5s later on code 108) and hides the app.
  q=asyncio.Queue();inp=Input(q)
  inp.handle_button('Pressed',[108]);inp.handle_button('LongPress',[108])
  self.assertEqual(q.get_nowait(),'zoom_out');self.assertEqual(q.get_nowait(),'hide_app')
  self.assertTrue(q.empty())
