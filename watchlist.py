"""Silent watchlist evaluator. No network, background polling or input hooks."""
import json
import math
from pathlib import Path
from radar_data import haversine_nm

class Watchlist:
    def __init__(self,path=None):
        self.path=Path(path) if path else Path(__file__).with_name('watchlist.json')
        self.inside=set();self.last={};self.signature=None
        self.config={'enabled':False,'rules':[]};self.error=None
    def reload(self):
        try:
            raw=self.path.read_text()
            if raw==self.signature:return
            cfg=json.loads(raw)
            cooldown=float(cfg.get('cooldown_seconds',900))
            if not math.isfinite(cooldown) or cooldown<0:raise ValueError('Invalid cooldown')
            rules=cfg.get('rules',[])
            if not isinstance(rules,list) or len(rules)>50:raise ValueError('Maximum 50 rules')
            names=set()
            for rule in rules:
                name=rule['name']
                if not isinstance(name,str) or not name or name in names:raise ValueError('Rule names must be unique')
                names.add(name)
                radius=float(rule['radius_nm'])
                if not math.isfinite(radius) or not 0<radius<=250:raise ValueError('Radius must be 0-250 NM')
                if not (rule.get('types') or rule.get('registrations')):raise ValueError('Rule needs types or registrations')
                for field in ('types','registrations'):
                    values=rule.get(field,[])
                    if not isinstance(values,list) or not all(isinstance(v,str) for v in values):raise ValueError('Matches must be lists of strings')
            self.config=cfg;self.signature=raw;self.error=None
        except (OSError,ValueError,TypeError,KeyError) as exc:
            self.error=str(exc);self.config={'enabled':False,'rules':[]}
    def evaluate(self,contacts,home,now):
        self.reload()
        if not self.config.get('enabled'):return []
        notices=[]
        # Missing/stale observations do not count as leaving range. Re-arm only
        # on a fresh outside observation; avoids repeat alerts after feed gaps.
        for rule in self.config['rules']:
            types={v.strip().upper() for v in rule.get('types',[])}
            regs={v.strip().upper() for v in rule.get('registrations',[])}
            for c in contacts:
                if c.gnd or c.seen_pos is None or not math.isfinite(c.seen_pos) or not 0<=c.seen_pos<=30:continue
                if not all(math.isfinite(v) for v in (c.lat,c.lon)):continue
                if (c.actype or '').upper() not in types and (c.reg or '').upper() not in regs:continue
                key=(rule['name'],c.hex)
                distance=haversine_nm(*home,c.lat,c.lon)
                radius=float(rule['radius_nm'])
                if distance>radius+2:
                    self.inside.discard(key)
                elif distance<=radius and key not in self.inside:
                    self.inside.add(key)
                    if now-self.last.get(key,float('-inf'))>=float(self.config.get('cooldown_seconds',900)):
                        self.last[key]=now
                        notices.append(f"WATCH {rule['name']}: {c.label} {distance:.0f} NM")
        # Keep memory bounded; forgotten old entries can notify again later.
        if len(self.last)>4096:
            keep=set(sorted(self.last,key=self.last.get,reverse=True)[:2048])
            self.last={k:self.last[k] for k in keep};self.inside.intersection_update(keep)
        return notices
