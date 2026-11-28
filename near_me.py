"""Fresh nearest-aircraft selection and horizontal radial motion estimates."""
import math
from radar_data import haversine_nm

def choose(contacts, home, radius, scan_age):
    if not math.isfinite(scan_age) or scan_age < 0 or scan_age > 30:
        return None
    candidates=[]
    for c in contacts:
        if c.gnd or c.seen_pos is None or not math.isfinite(c.seen_pos):continue
        if max(0,c.seen_pos)+scan_age>30:continue
        if not all(math.isfinite(v) for v in (c.lat,c.lon)):continue
        distance=haversine_nm(*home,c.lat,c.lon)
        if distance<=radius:candidates.append((distance,c.hex,c))
    return min(candidates,key=lambda x:(x[0],x[1]))[2] if candidates else None

def describe(c,home):
    lat1,lat2=map(math.radians,(home[0],c.lat));dl=math.radians(c.lon-home[1])
    bearing=math.degrees(math.atan2(math.sin(dl)*math.cos(lat2),math.cos(lat1)*math.sin(lat2)-math.sin(lat1)*math.cos(lat2)*math.cos(dl)))%360
    direction=('N','NE','E','SE','S','SW','W','NW')[int((bearing+22.5)//45)%8]
    motion='MOTION UNKNOWN'
    if c.spd is not None and c.trk is not None and all(math.isfinite(v) for v in (c.spd,c.trk)):
        radial=c.spd*math.cos(math.radians(c.trk-bearing))
        motion='RECEDING' if radial>15 else 'APPROACHING' if radial < -15 else 'PASSING / STEADY'
    return f'{haversine_nm(*home,c.lat,c.lon):.1f}NM {direction} {motion}'
