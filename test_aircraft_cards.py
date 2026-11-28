import unittest
from unittest.mock import patch
from PIL import Image
import radar_ui as ui
from radar_data import Contact
class CardTests(unittest.TestCase):
 def test_reference_is_explicit_and_renderer_not_called(self):
  state=ui.UI(view='model',model_card=True,contacts=[Contact('a',cs='TEST',actype='AT72',lat=37,lon=-122)],selected=0)
  with patch.object(ui.interactive_aircraft,'render') as render,patch.object(ui,'text',wraps=ui.text) as text:
   image=Image.frombytes('1',(400,240),ui.render(state))
   render.assert_not_called()
   strings=[c.args[1] for c in text.call_args_list]
   self.assertIn('DISPLAYED REFERENCE / NOT SELECTED TYPE',strings)
   self.assertIsNone(image.crop((0,215,400,240)).getbbox())
 def test_model_toggle(self):
  import panel_app
  app=object.__new__(panel_app.App)
  app.window_enabled=True;app.view='model';app.model_card=False;app.model_view_generation=0
  app.apply('open');self.assertTrue(app.model_card)
  app.apply('open');self.assertFalse(app.model_card)
