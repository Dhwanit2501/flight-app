"""Bounded local aggregates; no network and no raw track storage."""
import datetime as dt
import math
import sqlite3
import time
from pathlib import Path
from radar_data import haversine_nm

class TrafficStats:
    def __init__(self,path):
        self.path=Path(path);self.previous=None;self.pruned=None
    def connect(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        db=sqlite3.connect(self.path,timeout=.2)
        db.execute('CREATE TABLE IF NOT EXISTS aircraft(day TEXT, hex TEXT, type TEXT, label TEXT, nearest REAL, PRIMARY KEY(day,hex))')
        db.execute('CREATE TABLE IF NOT EXISTS coverage(day TEXT PRIMARY KEY, seconds REAL NOT NULL)')
        return db
    def pause(self):
        self.previous=None
    def record(self,contacts,home,now=None):
        now=time.time() if now is None else now
        day=dt.datetime.fromtimestamp(now).date().isoformat()
        seconds=0
        if self.previous is not None:
            gap=now-self.previous
            if 0<gap<=30:
                midnight=dt.datetime.combine(dt.date.fromisoformat(day),dt.time()).timestamp()
                seconds=min(gap,now-midnight)
        db=self.connect()
        try:
            with db:
                db.execute('INSERT INTO coverage VALUES (?,?) ON CONFLICT(day) DO UPDATE SET seconds=seconds+excluded.seconds',(day,seconds))
                for c in contacts:
                    if c.gnd or not c.hex or c.seen_pos is None or not math.isfinite(c.seen_pos) or not 0<=c.seen_pos<=30:continue
                    if not all(math.isfinite(v) for v in (c.lat,c.lon)):continue
                    distance=haversine_nm(*home,c.lat,c.lon)
                    db.execute('INSERT INTO aircraft VALUES (?,?,?,?,?) ON CONFLICT(day,hex) DO UPDATE SET type=CASE WHEN excluded.type<>\'\' THEN excluded.type ELSE aircraft.type END, label=CASE WHEN excluded.nearest<aircraft.nearest THEN excluded.label ELSE aircraft.label END, nearest=min(aircraft.nearest,excluded.nearest)',(day,c.hex,(c.actype or '').upper(),c.label,distance))
                if self.pruned!=day:
                    cutoff=(dt.date.fromisoformat(day)-dt.timedelta(days=29)).isoformat()
                    db.execute('DELETE FROM aircraft WHERE day<?',(cutoff,));db.execute('DELETE FROM coverage WHERE day<?',(cutoff,))
            self.previous=now;self.pruned=day
        finally:db.close()
    def summary(self,now=None):
        day=dt.datetime.fromtimestamp(time.time() if now is None else now).date().isoformat()
        db=self.connect()
        try:
            count=db.execute('SELECT count(*) FROM aircraft WHERE day=?',(day,)).fetchone()[0]
            top=db.execute("SELECT CASE WHEN type='' THEN 'UNKNOWN' ELSE type END AS kind,count(*) FROM aircraft WHERE day=? GROUP BY kind ORDER BY count(*) DESC,kind LIMIT 3",(day,)).fetchall()
            nearest=db.execute('SELECT label,nearest FROM aircraft WHERE day=? ORDER BY nearest,hex LIMIT 1',(day,)).fetchone()
            coverage=db.execute('SELECT seconds FROM coverage WHERE day=?',(day,)).fetchone()
            return dict(day=day,count=count,top=top,nearest=nearest,seconds=coverage[0] if coverage else 0)
        finally:db.close()
