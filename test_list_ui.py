import unittest
from unittest.mock import patch
from PIL import Image
import panel_app
import radar_ui as ui
from radar_data import Contact

class ListTests(unittest.TestCase):
 def test_order_stable_and_reentry_nearest(self):
  app=object.__new__(panel_app.App)
  app.view='list';app.range_nm=60
  a=Contact('a',lat=37,lon=-122,dst=2)
  b=Contact('b',lat=37,lon=-122,dst=4)
  app.contacts=[a,b];app.selected_hex='b'
  self.assertEqual([c.hex for c in app.view_contacts()],['a','b'])
  b.dst=1;app.contacts=[b,a]
  self.assertEqual([c.hex for c in app.view_contacts()],['a','b'])
  self.assertEqual(app.sel.hex,'b')
  app.view='map';app.view_contacts();app.view='list'
  self.assertEqual([c.hex for c in app.view_contacts()],['b','a'])
 def test_level_unmarked_climb_beside_altitude(self):
  cs=[Contact(str(i),cs='TEST'+str(i),lat=37,lon=-122,dst=i+1,vs=v,alt=12000) for i,v in enumerate((0,900,-900))]
  state=ui.UI(view='list',contacts=cs,selected=0)
  with patch.object(ui,'text',wraps=ui.text) as text:
   im=Image.frombytes('1',(400,240),ui.render(state))
   trends=[c for c in text.call_args_list if c.args[1] in ('=','▲','▼')]
   self.assertEqual([c.args[1] for c in trends],['▲','▼'])
   self.assertTrue(all(c.args[2]==202 for c in trends))
   self.assertIsNone(im.crop((0,215,400,240)).getbbox())
