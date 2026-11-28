import unittest
from unittest.mock import patch
from PIL import Image
import radar_ui as ui
from radar_data import Contact
class ModelLabelTests(unittest.TestCase):
 def test_prominent_names_and_reserved_area(self):
  for code,name in [('A320','AIRBUS A320'),('B744','BOEING 747-400'),('A388','AIRBUS A380-800'),('R44','ROBINSON R44')]:
   ui._model_chrome.cache_clear()
   state=ui.UI(view='model',contacts=[Contact('abc123',cs='TEST',actype=code,lat=37,lon=-122)],selected=0)
   with patch.object(ui,'text',wraps=ui.text) as text:
    im=Image.frombytes('1',(400,240),ui.render(state))
    calls=[c for c in text.call_args_list if c.args[1]==name]
    self.assertTrue(calls)
    self.assertEqual(calls[0].args[4],14)
    self.assertIsNone(im.crop((0,215,400,240)).getbbox())
