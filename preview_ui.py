"""Deterministic UI review sheet: python preview_ui.py /tmp/radar-ui.png."""
import sys
from PIL import Image, ImageDraw
import radar_ui as ui
from radar_data import Contact, Route, Airframe


def main():
    contacts = [Contact(str(i), cs=cs, actype=kind, lat=37.63 + i * .02,
                        lon=-122.41 + i * .07, dst=2.1 + i * 3.2,
                        alt=alt, spd=spd, trk=45 + i * 35, vs=vs,
                        reg="N123AB", dir=85, squawk="1200")
                for i, (cs, kind, alt, spd, vs) in enumerate([
                    ("UAL1234", "B738", 12500, 312, 1200),
                    ("SWA285", "B737", 18200, 380, 0),
                    ("SKW5826", "E175", 8300, 220, -800),
                    ("N172SP", "C172", 3200, 98, 0),
                    ("DAL1082", "A321", 24500, 412, 1000),
                    ("ASA342", "B739", 28000, 440, 0),
                    ("BAW285", "B77W", 32000, 468, 0),
                    ("AFR084", "B789", 34000, 475, 0)])]
    c = contacts[1]
    c.track = [(37.40, -122.5), (37.53, -122.42), (c.lat, c.lon)]
    route = Route("SWA285", origin_code="SFO", dest_code="LAX",
                  origin_lat=37.62, origin_lon=-122.38,
                  dest_lat=33.94, dest_lon=-118.41,
                  origin_city="San Francisco", dest_city="Los Angeles")
    sheet = Image.new("RGB", (824, 790), "#20262b")
    sd = ImageDraw.Draw(sheet)
    for i, view in enumerate(("path", "map", "list", "detail", "model")):
        state = ui.UI(view=view, contacts=contacts, selected=1,
                      center=(37.63, -122.41), map_center=(37.65, -122.34),
                      zoom=9.0, zoom_nm=25, range_nm=25, age=4,
                      route=route, place_label="SAN BRUNO, CA", attribution="OSM",
                      airframe=Airframe("1", model="Boeing 737-800", owner="Southwest Airlines"))
        frame = Image.frombytes("1", (400, 240), ui.render(state))
        x, y = 8 + (i % 2) * 408, 20 + (i // 2) * 260
        sd.text((x, y - 15), view.upper(), fill="white")
        sheet.paste(frame.convert("RGB"), (x, y))
    sheet.save(sys.argv[1] if len(sys.argv) > 1 else "/tmp/radar-ui.png")


if __name__ == "__main__":
    main()
