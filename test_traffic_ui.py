import unittest
from unittest.mock import patch
from PIL import Image,ImageDraw
import radar_ui as ui
from radar_data import Contact

class TrafficUITests(unittest.TestCase):
 def test_tags_do_not_overlap(self):
  im=Image.new('1',(400,240));d=ImageDraw.Draw(im);occupied=[(187,87,213,113)]
  first=ui._traffic_tag(d,'SELECTED',200,100,occupied)
  second=ui._traffic_tag(d,'CANDIDATE',202,102,occupied)
  self.assertIsNotNone(first)
  if second:
   self.assertFalse(first[0]<second[2] and first[2]>second[0] and first[1]<second[3] and first[3]>second[1])
 def test_selected_outside_cap_still_drawn(self):
  contacts=[Contact(str(i),cs='AC'+str(i),lat=37,lon=-122,actype='B738') for i in range(30)]
  state=ui.UI(view='map',contacts=contacts,selected=29,map_center=(37,-122),zoom=7,zoom_nm=60,range_nm=100)
  with patch.object(ui,'glyph',wraps=ui.glyph) as glyph,patch.object(ui,'header',wraps=ui.header) as header,patch.object(ui,'pulse_ring') as pulse:
   im=Image.frombytes('1',(400,240),ui.render(state))
   self.assertTrue(any(call.args[1].hex=='29' for call in glyph.call_args_list))
   self.assertEqual(header.call_args.args[1],'SCOPE 60 NM')
   pulse.assert_not_called()
   self.assertIsNone(im.crop((0,215,400,240)).getbbox())
