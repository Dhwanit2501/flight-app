import unittest
from unittest.mock import patch
from PIL import Image, ImageDraw
import radar_ui as ui
from radar_data import Contact, Route

class PathUITests(unittest.TestCase):
 def setUp(self):
  self.c=Contact('abc123',cs='UAL1234',actype='B738',lat=36.7,lon=-121.3,alt=24000,spd=390)
  self.r=Route('UAL1234',origin_code='SFO',dest_code='LAX',origin_lat=37.62,origin_lon=-122.38,dest_lat=33.94,dest_lon=-118.41)
 def test_headers_and_reserved_pixels(self):
  for route,nm,status,title in [(self.r,60,'ROUTE','UAL1234'),(self.r,10,'FOLLOW','UAL1234'),(None,10,'TRACK ONLY','UAL1234')]:
   state=ui.UI(view='path',contacts=[self.c],selected=0,route=route,zoom_nm=nm,map_center=(36.7,-121.3),zoom=7)
   with patch.object(ui,'header',wraps=ui.header) as header,patch.object(ui,'pulse_ring') as pulse:
    frame=Image.frombytes('1',(400,240),ui.render(state))
    self.assertEqual(header.call_args.args[1],title)
    self.assertEqual(header.call_args.kwargs['right'],status)
    pulse.assert_not_called()
    self.assertIsNone(frame.crop((0,215,400,240)).getbbox())
 def test_dashes_survive_dense_route_sampling(self):
  image=Image.new('1',(400,240));draw=ImageDraw.Draw(image)
  # One-pixel segments must not each restart with an illuminated dash.
  points=[(float(i),0) for i in range(100)]
  self.c.track=[];self.c.lat=0;self.c.lon=0
  with patch.object(ui,'_route_points_through_contact',return_value=(points,50)):
   ui._draw_route(draw,ui.UI(),self.c,Route('X'),lambda a,b:(20+a,80+b))
  count=sum(bool(image.getpixel((x,80))) for x in range(20,120))
  self.assertGreater(count,30);self.assertLess(count,65)
