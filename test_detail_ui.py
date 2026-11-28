import unittest
from unittest.mock import patch
from PIL import Image
import radar_ui as ui
from radar_data import Contact,Airframe
class DetailTests(unittest.TestCase):
 def test_identity_owner_and_missing_photo(self):
  c=Contact('abc123',cs='UAL1234',actype='B738',reg='N123AB',lat=37,lon=-122,alt=12000,dst=5,dir=90)
  state=ui.UI(view='detail',contacts=[c],selected=0,airframe=Airframe('abc123',owner='Example Leasing'))
  with patch.object(ui,'header',wraps=ui.header) as h,patch.object(ui,'text',wraps=ui.text) as t:
   frame=Image.frombytes('1',(400,240),ui.render(state))
   self.assertEqual(h.call_args.kwargs['right'],'N123AB / B738')
   strings=[c.args[1] for c in t.call_args_list]
   self.assertIn('NO PHOTO',strings)
   self.assertTrue(any('OWNER: EXAMPLE LEASING' in s for s in strings))
   self.assertIsNone(frame.crop((0,215,400,240)).getbbox())
